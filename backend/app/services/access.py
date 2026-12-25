"""Server-side, record-level authorization.

Every rule here is enforced on the server. The frontend only mirrors it for UX.
"""
from __future__ import annotations

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    CaregiverRelationship,
    ClinicianAssignment,
    PatientConsent,
    User,
)
from . import audit

SCOPES = ("appointments", "symptoms", "tasks", "care_instructions", "notes")


def _deny(request: Request | None, db: Session, actor: User, action: str, resource_id: str | None, reason: str) -> None:
    audit.record(
        db,
        action=action,
        actor=actor,
        resource_type="patient_record",
        resource_id=resource_id,
        outcome="deny",
        request=request,
        details={"reason": reason},
    )
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this record.")


def active_relationship(db: Session, caregiver_id: str, patient_id: str) -> CaregiverRelationship | None:
    return db.scalar(
        select(CaregiverRelationship).where(
            CaregiverRelationship.caregiver_user_id == caregiver_id,
            CaregiverRelationship.patient_user_id == patient_id,
            CaregiverRelationship.status == "active",
        )
    )


def consent_granted(db: Session, relationship_id: str, scope: str) -> bool:
    consent = db.scalar(
        select(PatientConsent).where(
            PatientConsent.relationship_id == relationship_id,
            PatientConsent.scope == scope,
        )
    )
    return bool(consent and consent.granted)


def clinician_assigned(db: Session, clinician_id: str, patient_id: str) -> bool:
    return db.scalar(
        select(ClinicianAssignment.id).where(
            ClinicianAssignment.clinician_user_id == clinician_id,
            ClinicianAssignment.patient_user_id == patient_id,
            ClinicianAssignment.active.is_(True),
        )
    ) is not None


def caregiver_can_access(db: Session, caregiver_id: str, patient_id: str, scope: str) -> bool:
    rel = active_relationship(db, caregiver_id, patient_id)
    if rel is None:
        return False
    return consent_granted(db, rel.id, scope)


def can_access(db: Session, actor: User, patient_id: str, scope: str) -> bool:
    if actor.role == "patient":
        return actor.id == patient_id
    if actor.role == "caregiver":
        return caregiver_can_access(db, actor.id, patient_id, scope)
    if actor.role == "clinician":
        return clinician_assigned(db, actor.id, patient_id)
    return False


def require_patient_access(
    db: Session, actor: User, patient_id: str, scope: str, request: Request | None = None
) -> None:
    """Raise 403 (and write a deny audit event) unless the actor may read this scope."""
    if not can_access(db, actor, patient_id, scope):
        _deny(request, db, actor, f"access.{scope}", patient_id, f"role={actor.role} scope={scope}")


def require_patient_self(db: Session, actor: User, patient_id: str, request: Request | None = None) -> None:
    if actor.role != "patient" or actor.id != patient_id:
        _deny(request, db, actor, "access.patient_self", patient_id, "not the patient")


def require_role(actor: User, role: str, request: Request | None = None) -> None:
    if actor.role != role:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This action is not available for your role.")
