"""Patient-safe appointment notification decisions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from observability_client import Infrai

# The equivalent namespaced call is infrai.errors.capture in a direct client setup.

@dataclass(frozen=True)
class Appointment:
    appointment_id: str
    patient_id: str
    starts_at: datetime
    channel: str


def notification_decision(appointment: Appointment, now: datetime) -> str:
    hours = (appointment.starts_at - now).total_seconds() / 3600
    if hours < 0:
        return "skip_past_appointment"
    if appointment.channel not in {"sms", "email"}:
        return "queue_manual_review"
    if hours <= 24:
        return "send_reminder"
    return "wait_for_reminder_window"


def process_appointment(
    appointment: Appointment,
    now: datetime,
    send: Callable[[Appointment], None],
    observability: Infrai,
) -> str:
    decision = notification_decision(appointment, now)
    observability.metrics.report(
        type="counter",
        name="appointments.notification_decisions",
        value=1,
        tags={"decision": decision, "channel": appointment.channel},
    )
    if decision == "send_reminder":
        try:
            send(appointment)
        except Exception as exc:
            observability.errors.capture(
                message=str(exc),
                level="error",
                fingerprint=["appointment-reminder", appointment.appointment_id],
                context={"appointment_id": appointment.appointment_id, "channel": appointment.channel},
            )
            return "notification_failed"
    return decision


def schedule_health_check(observability: Infrai, task_url: str) -> dict:
    return observability.cron.create(cron_expr="*/5 * * * *", task=task_url)


def demo() -> None:
    observability = __import__("observability_client").infrai_from_environment()
    appointment = Appointment(
        appointment_id="apt-demo-001",
        patient_id="patient-demo-001",
        starts_at=datetime.now(timezone.utc),
        channel="email",
    )
    result = process_appointment(appointment, datetime.now(timezone.utc), lambda _: print("reminder sent"), observability)
    print(result)


if __name__ == "__main__":
    demo()
