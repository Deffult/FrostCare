"""Shared helpers for routers."""
from __future__ import annotations

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from ..models import PatientProfile, User


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def resolve_patient_id(patient_id: str, user: User) -> str:
    """Allow the literal 'me' for a signed-in patient."""
    if patient_id == "me":
        if user.role != "patient":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="'me' is only valid for a patient account.",
            )
        return user.id
    return patient_id


def get_user_or_404(db: Session, user_id: str) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return user


def get_profile(db: Session, patient_id: str) -> PatientProfile | None:
    return db.query(PatientProfile).filter(PatientProfile.user_id == patient_id).one_or_none()
