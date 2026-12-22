from datetime import datetime, timezone

from appointment_notifications import Appointment, notification_decision


def test_appointment_inside_24_hour_window_sends_a_reminder():
    now = datetime(2026, 1, 10, 9, tzinfo=timezone.utc)
    appointment = Appointment("apt-7", "patient-7", datetime(2026, 1, 10, 20, tzinfo=timezone.utc), "sms")

    assert notification_decision(appointment, now) == "send_reminder"
