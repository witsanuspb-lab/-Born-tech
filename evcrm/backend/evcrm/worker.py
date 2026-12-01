"""Daily reminder worker. Invoked by system cron at 08:00 Asia/Bangkok.

    python -m evcrm.worker run              # roll over lapsed, materialize, send
    python -m evcrm.worker run --dry-run    # log what would happen, write nothing
    python -m evcrm.worker run --date 2026-12-01 --dry-run
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import sys

from sqlalchemy import text
from sqlalchemy.orm import Session

from .db import SessionLocal
from .services.policies import rollover_lapsed
from .services.reminders import DryRunNotifier, Notifier, RunSummary, materialize, send_due
from .settings import Settings, get_settings
from .timeutil import local_today

log = logging.getLogger("evcrm.worker")
LOCK_KEY = 0x65766372  # "evcr": one worker at a time (Postgres advisory lock)


def default_notifier(settings: Settings) -> Notifier:
    from .services.notify import build_notifier  # providers wired in later steps
    return build_notifier(settings)


def run(db: Session, today: dt.date, settings: Settings, notifier: Notifier, dry_run: bool) -> RunSummary:
    summary = RunSummary()
    summary.lapsed = len(rollover_lapsed(db, today, settings.rollover_grace_days))
    created = materialize(db, today, settings)
    summary.created = len(created)
    if not dry_run:
        db.commit()
    send_due(db, today, notifier, summary, commit_each=not dry_run)
    if dry_run:
        db.rollback()  # nothing from a dry run is persisted
    else:
        db.commit()
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="evcrm.worker", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="process today's reminders")
    r.add_argument("--dry-run", action="store_true", help="log instead of sending; write nothing")
    r.add_argument("--date", type=dt.date.fromisoformat, help="pretend today is YYYY-MM-DD")
    r.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if args.verbose or args.dry_run else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = get_settings()
    today = args.date or local_today()
    notifier = DryRunNotifier() if args.dry_run else default_notifier(settings)

    with SessionLocal() as db:
        is_pg = db.get_bind().dialect.name == "postgresql"
        if is_pg and not db.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": LOCK_KEY}).scalar():
            log.warning("another worker is running; exiting")
            return 0
        try:
            summary = run(db, today, settings, notifier, args.dry_run)
        finally:
            if is_pg:
                db.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": LOCK_KEY})
                db.commit()

    for line in summary.details:
        log.info(line)
    log.info("%s%s: lapsed=%d created=%d sent=%d failed=%d skipped=%d",
             "[dry-run] " if args.dry_run else "", today, summary.lapsed, summary.created,
             summary.sent, summary.failed, summary.skipped)
    return 1 if summary.failed else 0


if __name__ == "__main__":
    sys.exit(main())
