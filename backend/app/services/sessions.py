"""Server-side session lifecycle."""
from __future__ import annotations

from datetime import timedelta

from fastapi import Request, Response
from sqlalchemy.orm import Session as DbSession

from ..config import settings
from ..models import Session as SessionModel
from ..models import User
from ..security import new_csrf_token, new_session_token
from ..utils import utcnow


def start_session(db: DbSession, user: User, request: Request, response: Response) -> str:
    raw_token, token_digest = new_session_token()
    raw_csrf, csrf_digest = new_csrf_token()
    session = SessionModel(
        user_id=user.id,
        token_hash=token_digest,
        csrf_hash=csrf_digest,
        expires_at=utcnow() + timedelta(hours=settings.session_ttl_hours),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:255],
    )
    db.add(session)
    user.last_login_at = utcnow()
    db.commit()

    max_age = settings.session_ttl_hours * 3600
    response.set_cookie(
        key=settings.session_cookie_name, value=raw_token, httponly=True,
        samesite="lax", secure=settings.cookie_secure, max_age=max_age, path="/",
    )
    # Readable by the frontend on purpose: double-submit CSRF pattern.
    response.set_cookie(
        key=settings.csrf_cookie_name, value=raw_csrf, httponly=False,
        samesite="lax", secure=settings.cookie_secure, max_age=max_age, path="/",
    )
    return raw_csrf


def end_session(db: DbSession, session: SessionModel, response: Response) -> None:
    session.revoked_at = utcnow()
    db.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")


def revoke_all(db: DbSession, user_id: str) -> int:
    sessions = db.query(SessionModel).filter(
        SessionModel.user_id == user_id, SessionModel.revoked_at.is_(None)
    ).all()
    for session in sessions:
        session.revoked_at = utcnow()
    db.commit()
    return len(sessions)
