"""Login rate limiting backed by the login_attempts table."""
from __future__ import annotations

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import LoginAttempt
from ..utils import utcnow


def _window_start():
    return utcnow() - timedelta(minutes=settings.login_rate_limit_window_minutes)


def recent_failures(db: Session, email: str, ip: str | None) -> int:
    conditions = [
        LoginAttempt.email == email.lower(),
        LoginAttempt.success.is_(False),
        LoginAttempt.created_at >= _window_start(),
    ]
    query = select(func.count(LoginAttempt.id)).where(*conditions)
    if ip:
        query = query.where(LoginAttempt.ip_address == ip)
    return db.scalar(query) or 0


def assert_login_allowed(db: Session, email: str, ip: str | None) -> None:
    failures = recent_failures(db, email, ip)
    if failures >= settings.login_rate_limit_max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Too many failed sign-in attempts. "
                f"Try again in {settings.login_rate_limit_window_minutes} minutes."
            ),
        )


def record_attempt(db: Session, email: str, ip: str | None, success: bool) -> None:
    db.add(LoginAttempt(email=email.lower(), ip_address=ip, success=success))
    db.commit()


def clear_failures(db: Session, email: str, ip: str | None) -> None:
    attempts = db.scalars(
        select(LoginAttempt).where(
            LoginAttempt.email == email.lower(),
            LoginAttempt.success.is_(False),
            LoginAttempt.created_at >= _window_start(),
        )
    ).all()
    for attempt in attempts:
        db.delete(attempt)
    db.commit()
