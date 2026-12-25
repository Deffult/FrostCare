"""Notification feed."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Notification, User
from ..schemas import NotificationOut, UnreadCount
from ..services import notifications as service

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(request: Request, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)) -> list[Notification]:
    return service.for_user(db, user.id)


@router.get("/unread-count", response_model=UnreadCount)
def unread(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UnreadCount:
    return UnreadCount(unread=service.unread_count(db, user.id))


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: str, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)) -> Notification:
    notification = service.mark_read(db, user.id, notification_id)
    if notification is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    return notification


@router.post("/read-all", response_model=UnreadCount)
def mark_all_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UnreadCount:
    service.mark_all_read(db, user.id)
    return UnreadCount(unread=service.unread_count(db, user.id))
