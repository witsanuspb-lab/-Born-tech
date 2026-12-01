import datetime as dt

import pytest

from conftest import TODAY
from evcrm.models import (
    Consent, ConsentPurpose, Customer, Policy, PolicyKind, Reminder, ReminderChannel,
    ReminderStatus, Vehicle,
)
from evcrm.services.messages import build_reminder
from evcrm.services.reminders import (
    DryRunNotifier, RunSummary, SendError, SendResult, due_offsets, materialize,
    offsets_for, schedule_dates, send_due,
)
from evcrm.settings import Settings
from evcrm.worker import run

S = Settings(reminder_offsets="-60,-30,-14,-7,0,7", reminder_offsets_compulsory="")
END = dt.date(2027, 1, 27)  # TODAY + 60


# ------------------------------------------------------------ offset maths
def test_schedule_dates():
    d = schedule_dates(END, S.offsets)
    assert d == {-60: dt.date(2026, 11, 28), -30: dt.date(2026, 12, 28), -14: dt.date(2027, 1, 13),
                 -7: dt.date(2027, 1, 20), 0: END, 7: dt.date(2027, 2, 3)}


@pytest.mark.parametrize("end,expected", [
    (TODAY + dt.timedelta(days=61), []),
    (TODAY + dt.timedelta(days=60), [-60]),
    (TODAY + dt.timedelta(days=30), [-60, -30]),
    (TODAY, [-60, -30, -14, -7, 0]),
    (TODAY - dt.timedelta(days=7), [-60, -30, -14, -7, 0, 7]),
])
def test_due_offsets(end, expected):
    assert due_offsets(end, S.offsets, TODAY) == expected


def test_compulsory_offsets_can_be_trimmed():
    lean = Settings(reminder_offsets="-60,-30,-14,-7,0,7", reminder_offsets_compulsory="-60,-30,-7,0")
    assert offsets_for(PolicyKind.prb, lean) == [-60, -30, -7, 0]
    assert offsets_for(PolicyKind.voluntary, lean) == [-60, -30, -14, -7, 0, 7]
    assert offsets_for(PolicyKind.tax, S) == S.offsets


# ------------------------------------------------------------ fixtures
def make(db, *, kind=PolicyKind.voluntary, end=END, line=True, email=True, marketing=True,
         estimated=False):
    c = Customer(full_name="สมชาย", phone="0812345678",
                 line_user_id=f"U{id(object())}" if line else None,
                 email="s@example.com" if email else None)
    db.add(c)
    db.flush()
    if marketing is not None:
        db.add(Consent(customer_id=c.id, purpose=ConsentPurpose.marketing, granted=marketing, text_version="t"))
    v = Vehicle(customer_id=c.id, model="Atto 3", plate="1กข 1234")
    db.add(v)
    db.flush()
    p = Policy(vehicle_id=v.id, kind=kind, end_date=end, is_estimated=estimated)
    db.add(p)
    db.commit()
    return p


class FakeNotifier(DryRunNotifier):
    def __init__(self, fail=()):
        super().__init__()
        self.fail = dict(fail)

    def send(self, channel, reminder, content):
        if channel in self.fail:
            raise SendError("boom", quota_exhausted=self.fail[channel] == "quota")
        self.sent.append((channel, reminder.id, content.body))
        return SendResult(channel=channel, provider_msg_id=f"msg-{reminder.id}")


# ------------------------------------------------------------ materialize / idempotency
def test_materialize_only_latest_is_pending(db):
    p = make(db, end=TODAY + dt.timedelta(days=10))  # -60, -30 already past, -14 too
    rows = materialize(db, TODAY, S)
    got = {r.offset_days: r.status for r in rows}
    assert got == {-60: ReminderStatus.skipped, -30: ReminderStatus.skipped, -14: ReminderStatus.pending}
    assert all(r.end_date == p.end_date for r in rows)


def test_rerun_never_double_sends(db):
    make(db)
    n = FakeNotifier()
    for _ in range(3):
        run(db, TODAY, S, n, dry_run=False)
    assert len(n.sent) == 1
    assert db.query(Reminder).count() == 1
    r = db.query(Reminder).one()
    assert (r.status, r.channel, r.provider_msg_id) == (ReminderStatus.sent, ReminderChannel.line, f"msg-{r.id}")


def test_next_offset_goes_out_on_its_day(db):
    make(db)
    n = FakeNotifier()
    run(db, TODAY, S, n, dry_run=False)
    run(db, TODAY + dt.timedelta(days=29), S, n, dry_run=False)
    run(db, TODAY + dt.timedelta(days=30), S, n, dry_run=False)
    run(db, TODAY + dt.timedelta(days=30), S, n, dry_run=False)
    assert sorted(r.offset_days for r in db.query(Reminder)) == [-60, -30]
    assert len(n.sent) == 2


def test_date_change_gives_fresh_reminders(db):
    p = make(db)
    n = FakeNotifier()
    run(db, TODAY, S, n, dry_run=False)
    p.end_date = END + dt.timedelta(days=1)
    db.commit()
    run(db, TODAY + dt.timedelta(days=1), S, n, dry_run=False)  # -60 of the new date
    assert len(n.sent) == 2


def test_dry_run_writes_nothing(db):
    make(db)
    n = DryRunNotifier()
    summary = run(db, TODAY, S, n, dry_run=True)
    assert summary.sent == 1 and len(n.sent) == 1
    assert db.query(Reminder).count() == 0


# ------------------------------------------------------------ consent gate
@pytest.mark.parametrize("marketing,kind,expected", [
    (True, PolicyKind.voluntary, ReminderStatus.sent),
    (None, PolicyKind.voluntary, ReminderStatus.skipped),   # never asked
    (False, PolicyKind.voluntary, ReminderStatus.skipped),  # refused
    (False, PolicyKind.battery, ReminderStatus.skipped),
    (None, PolicyKind.prb, ReminderStatus.sent),            # service notice: no marketing consent needed
    (False, PolicyKind.tax, ReminderStatus.sent),
])
def test_consent_gate(db, marketing, kind, expected):
    make(db, marketing=marketing, kind=kind)
    n = FakeNotifier()
    run(db, TODAY, S, n, dry_run=False)
    r = db.query(Reminder).one()
    assert r.status == expected
    if expected == ReminderStatus.skipped:
        assert "marketing consent" in r.error and n.sent == []


def test_latest_consent_wins(db):
    p = make(db, marketing=True)
    db.add(Consent(customer_id=p.vehicle.customer_id, purpose=ConsentPurpose.marketing, granted=False,
                   text_version="t", granted_at=dt.datetime(2030, 1, 1, tzinfo=dt.timezone.utc)))
    db.commit()
    run(db, TODAY, S, FakeNotifier(), dry_run=False)
    assert db.query(Reminder).one().error == "marketing consent withdrawn"


def test_service_consent_withdrawn_is_respected(db):
    p = make(db, kind=PolicyKind.prb)
    db.add(Consent(customer_id=p.vehicle.customer_id, purpose=ConsentPurpose.service, granted=False, text_version="t"))
    db.commit()
    run(db, TODAY, S, FakeNotifier(), dry_run=False)
    assert db.query(Reminder).one().status == ReminderStatus.skipped


# ------------------------------------------------------------ channels
def test_email_fallback_when_line_fails(db):
    make(db)
    n = FakeNotifier(fail={ReminderChannel.line: "error"})
    run(db, TODAY, S, n, dry_run=False)
    r = db.query(Reminder).one()
    assert (r.status, r.channel) == (ReminderStatus.sent, ReminderChannel.email)
    assert "line: boom" in r.error


def test_quota_exhausted_stops_line_for_rest_of_run(db):
    make(db, kind=PolicyKind.prb)
    make(db, kind=PolicyKind.tax)
    n = FakeNotifier(fail={ReminderChannel.line: "quota"})
    calls = []
    orig = n.send
    n.send = lambda ch, r, c: (calls.append(ch), orig(ch, r, c))[1]
    run(db, TODAY, S, n, dry_run=False)
    assert calls.count(ReminderChannel.line) == 1  # second customer goes straight to email
    assert {r.channel for r in db.query(Reminder)} == {ReminderChannel.email}


def test_all_channels_fail_marks_failed(db):
    make(db, email=False)
    summary = run(db, TODAY, S, FakeNotifier(fail={ReminderChannel.line: "error"}), dry_run=False)
    assert summary.failed == 1 and db.query(Reminder).one().status == ReminderStatus.failed


def test_no_channel_is_skipped(db):
    make(db, line=False, email=False)
    run(db, TODAY, S, FakeNotifier(), dry_run=False)
    assert db.query(Reminder).one().error == "no contact channel"


def test_renewed_policy_pending_reminder_is_skipped(db):
    from evcrm.models import PolicyStatus
    p = make(db)
    materialize(db, TODAY, S)
    p.status = PolicyStatus.renewed
    db.commit()
    s = RunSummary()
    send_due(db, TODAY, FakeNotifier(), s)
    assert s.skipped == 1 and s.sent == 0


# ------------------------------------------------------------ copy
def test_estimated_copy_asks_for_confirmation(db):
    est = make(db, kind=PolicyKind.prb, estimated=True)
    real = make(db, kind=PolicyKind.prb)
    e, r = build_reminder(est, -30), build_reminder(real, -30)
    assert "เล่มทะเบียน" in e.body and "ประมาณ" in e.body and e.is_estimated
    assert "เล่มทะเบียน" not in r.body and "ครบกำหนดวันที่ 27 ม.ค. 2570 (อีก 30 วัน)" in r.body


def test_worker_cli_dry_run(engine, db, capsys):
    from evcrm.worker import main
    make(db)
    assert main(["run", "--dry-run", "--date", TODAY.isoformat()]) == 0
    assert db.query(Reminder).count() == 0


def test_daemon_schedule():
    import datetime as dt
    from zoneinfo import ZoneInfo
    from evcrm.worker import next_run_at
    bkk = ZoneInfo("Asia/Bangkok")
    at = dt.time(8, 0)
    assert next_run_at(dt.datetime(2026, 12, 1, 7, 59, tzinfo=bkk), at) == dt.datetime(2026, 12, 1, 8, 0, tzinfo=bkk)
    assert next_run_at(dt.datetime(2026, 12, 1, 8, 0, tzinfo=bkk), at) == dt.datetime(2026, 12, 2, 8, 0, tzinfo=bkk)
    assert next_run_at(dt.datetime(2026, 12, 31, 23, 0, tzinfo=bkk), at) == dt.datetime(2027, 1, 1, 8, 0, tzinfo=bkk)


def test_daemon_runs_at_time_and_survives_errors(monkeypatch):
    import datetime as dt
    from zoneinfo import ZoneInfo
    from evcrm import worker
    clock = [dt.datetime(2026, 12, 1, 7, 50, tzinfo=ZoneInfo("Asia/Bangkok"))]
    calls = []

    def fake_main(argv):
        calls.append(clock[0])
        raise RuntimeError("provider down")  # must not kill the daemon

    monkeypatch.setattr(worker, "main", fake_main)
    sleep = lambda s: clock.__setitem__(0, clock[0] + dt.timedelta(seconds=s))
    worker.daemon(dt.time(8, 0), sleep=sleep, now_fn=lambda: clock[0], max_runs=2)
    assert [c.strftime("%m-%d %H:%M") for c in calls] == ["12-01 08:00", "12-02 08:00"]
