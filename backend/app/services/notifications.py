"""Notification creation and read state."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Notification
from ..utils import utcnow

CATEGORIES = {
    "appointment_reminder",
    "caregiver_task",
    "care_instruction",
    "invitation",
    "sync_failure",
    "system",
}


def notify(
    db: Session,
    *,
    user_id: str,
    category: str,
    title: str,
    body: str | None = None,
    link: str | None = None,
    commit: bool = True,
) -> Notification:
    if category not in CATEGORIES:
        raise ValueError(f"Unknown notification category: {category}")
    notification = Notification(
        user_id=user_id, category=category, title=title, body=body, link=link
    )
    db.add(notification)
    if commit:
        db.commit()
        db.refresh(notification)
    return notification


def for_user(db: Session, user_id: str, limit: int = 50) -> list[Notification]:
    return list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
        )
    )


def unread_count(db: Session, user_id: str) -> int:
    return db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id, Notification.read_at.is_(None)
        )
    ) or 0


def mark_read(db: Session, user_id: str, notification_id: str) -> Notification | None:
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user_id:
        return None
    if notification.read_at is None:
        notification.read_at = utcnow()
        db.commit()
    return notification


def mark_all_read(db: Session, user_id: str) -> int:
    items = db.scalars(
        select(Notification).where(Notification.user_id == user_id, Notification.read_at.is_(None))
    ).all()
    for item in items:
        item.read_at = utcnow()
    db.commit()
    return len(items)
