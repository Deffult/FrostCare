"""Appointment reminders.

Reminders are generated when they come due, once per appointment, and are stored as
ordinary notifications. Nothing here claims to deliver anything outside the app.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Notification, TreatmentAppointment
from ..utils import aware, utcnow
from .notifications import notify


def ensure_due_reminders(db: Session, patient_user_id: str) -> int:
    now = utcnow()
    appointments = db.scalars(
        select(TreatmentAppointment).where(
            TreatmentAppointment.patient_user_id == patient_user_id,
            TreatmentAppointment.status == "scheduled",
        )
    ).all()

    created = 0
    for appointment in appointments:
        starts_at = aware(appointment.starts_at)
        if starts_at is None:
            continue
        remind_at = starts_at - timedelta(minutes=appointment.reminder_minutes_before)
        if not (remind_at <= now <= starts_at):
            continue
        link = f"appointment:{appointment.id}"
        existing = db.scalar(
            select(Notification.id).where(
                Notification.user_id == patient_user_id,
                Notification.category == "appointment_reminder",
                Notification.link == link,
            )
        )
        if existing:
            continue
        when = starts_at.astimezone().strftime("%d %b %Y, %H:%M")
        notify(
            db,
            user_id=patient_user_id,
            category="appointment_reminder",
            title=f"{appointment.title} on {when}",
            body="Open your treatment calendar for the preparation checklist.",
            link=link,
            commit=False,
        )
        created += 1
    if created:
        db.commit()
    return created
