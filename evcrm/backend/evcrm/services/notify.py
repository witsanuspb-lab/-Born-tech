"""Production Notifier: LINE push first, email fallback. Every send is written to message_log."""
from __future__ import annotations

import datetime as dt
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Customer, MessageLog, Reminder, ReminderChannel
from ..settings import Settings
from ..timeutil import local_today
from .flex import reminder_bubble
from .line import LineClient, LineError
from .messages import ReminderContent
from .reminders import SendError, SendResult

_AUTO = object()
RETRY_NS = uuid.UUID("6f1c6b0e-6a4f-4c39-9d0e-2f5b1a6c7e11")


class NoProviderConfigured(RuntimeError):
    pass


def month_start_utc(settings: Settings, today: dt.date | None = None) -> dt.datetime:
    d = (today or local_today()).replace(day=1)
    return dt.datetime(d.year, d.month, 1, tzinfo=ZoneInfo(settings.timezone))


def line_quota_used(db: Session, settings: Settings, today: dt.date | None = None) -> int:
    """LINE pushes this calendar month (Asia/Bangkok), from our own log."""
    return db.scalar(select(func.count(MessageLog.id)).where(
        MessageLog.channel == ReminderChannel.line, MessageLog.counts_quota.is_(True),
        MessageLog.ok.is_(True), MessageLog.created_at >= month_start_utc(settings, today))) or 0


def log_message(db: Session, **kw) -> MessageLog:
    m = MessageLog(**kw)
    db.add(m)
    db.flush()
    return m


class ProviderNotifier:
    def __init__(self, db: Session, settings: Settings, line: LineClient | None = None, email=_AUTO):
        """email: an EmailSender, None to disable email, or omitted to build from settings."""
        self.db, self.s = db, settings
        self.line = line if line is not None else LineClient(settings)
        if email is _AUTO:
            from .email import build_email_sender
            email = build_email_sender(settings)
        self.email = email

    @property
    def configured_channels(self) -> list[ReminderChannel]:
        out = []
        if self.line.configured:
            out.append(ReminderChannel.line)
        if self.email is not None:
            out.append(ReminderChannel.email)
        return out

    def channels_for(self, customer: Customer) -> list[ReminderChannel]:
        out = []
        if ReminderChannel.line in self.configured_channels and customer.line_user_id:
            out.append(ReminderChannel.line)
        if ReminderChannel.email in self.configured_channels and customer.email:
            out.append(ReminderChannel.email)
        return out

    def send(self, channel: ReminderChannel, reminder: Reminder, content: ReminderContent) -> SendResult:
        customer = reminder.policy.vehicle.customer
        if channel == ReminderChannel.line:
            return self._send_line(reminder, customer, content)
        if channel == ReminderChannel.email:
            return self._send_email(reminder, customer, content)
        raise SendError(f"channel {channel.value} not supported")

    def _send_line(self, reminder, customer, content) -> SendResult:
        if line_quota_used(self.db, self.s) >= self.s.line_monthly_quota:
            raise SendError("local quota count reached LINE_MONTHLY_QUOTA", quota_exhausted=True)
        retry_key = uuid.uuid5(RETRY_NS, f"reminder:{reminder.id}")
        try:
            msg_id = self.line.push(customer.line_user_id, [reminder_bubble(reminder.policy, content)], retry_key)
        except LineError as e:
            log_message(self.db, channel=ReminderChannel.line, kind="push", customer_id=customer.id,
                        reminder_id=reminder.id, recipient=customer.line_user_id, counts_quota=True,
                        ok=False, error=str(e))
            raise SendError(str(e), quota_exhausted=e.quota_exhausted) from e
        except Exception as e:  # network errors etc.
            raise SendError(f"LINE unreachable: {e}") from e
        log_message(self.db, channel=ReminderChannel.line, kind="push", customer_id=customer.id,
                    reminder_id=reminder.id, recipient=customer.line_user_id,
                    counts_quota=msg_id != "duplicate", provider_msg_id=msg_id)
        return SendResult(channel=ReminderChannel.line, provider_msg_id=msg_id)

    def _send_email(self, reminder, customer, content) -> SendResult:
        try:
            msg_id = self.email.send(customer.email, content.title, content.body)
        except Exception as e:
            log_message(self.db, channel=ReminderChannel.email, kind="email", customer_id=customer.id,
                        reminder_id=reminder.id, recipient=customer.email, ok=False, error=str(e))
            raise SendError(f"email: {e}") from e
        log_message(self.db, channel=ReminderChannel.email, kind="email", customer_id=customer.id,
                    reminder_id=reminder.id, recipient=customer.email, provider_msg_id=msg_id)
        return SendResult(channel=ReminderChannel.email, provider_msg_id=msg_id)


def build_notifier(settings: Settings, db: Session) -> ProviderNotifier:
    n = ProviderNotifier(db, settings)
    if not n.configured_channels:
        raise NoProviderConfigured(
            "no LINE or email provider configured; set LINE_* / EMAIL_* in .env or use --dry-run")
    return n
