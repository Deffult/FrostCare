"""Caregiver invitations, consent and notes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import AnyUser, get_current_user
from ..models import (
    CaregiverNote,
    CaregiverRelationship,
    PatientConsent,
    User,
)
from ..schemas import (
    CaregiverNoteIn,
    CaregiverNoteOut,
    ConsentPatch,
    InviteIn,
    RelationshipOut,
)
from ..services import access, audit, notifications
from ..utils import utcnow
from .common import resolve_patient_id

router = APIRouter(prefix="/api", tags=["caregivers"])

ALL_SCOPES = ("appointments", "symptoms", "tasks", "care_instructions", "notes")


def _serialize(db: Session, rel: CaregiverRelationship) -> RelationshipOut:
    caregiver = db.get(User, rel.caregiver_user_id)
    patient = db.get(User, rel.patient_user_id)
    consents = db.scalars(
        select(PatientConsent).where(PatientConsent.relationship_id == rel.id)
    ).all()
    return RelationshipOut(
        id=rel.id,
        caregiver_user_id=rel.caregiver_user_id,
        caregiver_name=caregiver.full_name if caregiver else "Unknown",
        caregiver_email=caregiver.email if caregiver else "",
        patient_user_id=rel.patient_user_id,
        patient_name=patient.full_name if patient else "Unknown",
        status=rel.status,
        relationship_label=rel.relationship_label,
        invited_at=rel.invited_at,
        accepted_at=rel.accepted_at,
        consents=[{"scope": c.scope, "granted": c.granted} for c in consents],
    )


def _require_own_relationship(db: Session, actor: User, relationship_id: str, request: Request) -> CaregiverRelationship:
    rel = db.get(CaregiverRelationship, relationship_id)
    if rel is None or rel.patient_user_id != actor.id or actor.role != "patient":
        access.require_patient_self(db, actor, actor.id if actor.role == "patient" else "unknown", request)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")
    return rel


@router.get("/patients/{patient_id}/caregivers", response_model=list[RelationshipOut])
def list_relationships(patient_id: str, request: Request, user: User = AnyUser,
                       db: Session = Depends(get_db)) -> list[RelationshipOut]:
    pid = resolve_patient_id(patient_id, user)
    access.require_patient_self(db, user, pid, request)
    relationships = db.scalars(
        select(CaregiverRelationship).where(CaregiverRelationship.patient_user_id == pid)
    ).all()
    return [_serialize(db, rel) for rel in relationships]


@router.post("/patients/{patient_id}/caregivers/invite", response_model=RelationshipOut,
             status_code=status.HTTP_201_CREATED)
def invite_caregiver(patient_id: str, payload: InviteIn, request: Request,
                     user: User = AnyUser, db: Session = Depends(get_db)) -> RelationshipOut:
    pid = resolve_patient_id(patient_id, user)
    access.require_patient_self(db, user, pid, request)

    caregiver = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    if caregiver is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No FrostCare account uses that email yet. Ask them to register as a caregiver first.",
        )
    if caregiver.role != "caregiver":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail="That account is not a caregiver account.")
    if caregiver.id == pid:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail="You cannot invite your own account.")

    existing = db.scalar(
        select(CaregiverRelationship).where(
            CaregiverRelationship.caregiver_user_id == caregiver.id,
            CaregiverRelationship.patient_user_id == pid,
        )
    )
    if existing and existing.status == "active":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That caregiver already has access.")
    if existing and existing.status == "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That caregiver already has a pending invitation.")

    if existing and existing.status == "revoked":
        existing.status = "pending"
        existing.revoked_at = None
        existing.invited_at = utcnow()
        existing.relationship_label = payload.relationship_label
        rel = existing
        db.query(PatientConsent).filter(PatientConsent.relationship_id == rel.id).delete()
    else:
        rel = CaregiverRelationship(
            caregiver_user_id=caregiver.id,
            patient_user_id=pid,
            relationship_label=payload.relationship_label,
            status="pending",
        )
        db.add(rel)
        db.flush()

    for scope in ALL_SCOPES:
        db.add(PatientConsent(relationship_id=rel.id, scope=scope, granted=scope in payload.scopes))
    db.commit()
    db.refresh(rel)

    notifications.notify(
        db,
        user_id=caregiver.id,
        category="invitation",
        title=f"{user.full_name} invited you as a caregiver",
        body="Accept the invitation to see only the information they choose to share.",
        link=f"invitation:{rel.id}",
    )
    audit.record(db, action="caregiver.invite", actor=user, resource_type="caregiver_relationship",
                 resource_id=rel.id, request=request, details={"caregiver": caregiver.id, "scopes": payload.scopes})
    return _serialize(db, rel)


@router.patch("/caregivers/{relationship_id}/consent", response_model=RelationshipOut)
def update_consent(relationship_id: str, payload: ConsentPatch, request: Request,
                   user: User = AnyUser, db: Session = Depends(get_db)) -> RelationshipOut:
    if user.role != "patient":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Only the patient can change consent.")
    rel = db.get(CaregiverRelationship, relationship_id)
    if rel is None or rel.patient_user_id != user.id:
        access.require_patient_self(db, user, "unknown", request)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")

    consent = db.scalar(
        select(PatientConsent).where(
            PatientConsent.relationship_id == rel.id, PatientConsent.scope == payload.scope
        )
    )
    if consent is None:
        consent = PatientConsent(relationship_id=rel.id, scope=payload.scope, granted=payload.granted)
        db.add(consent)
    consent.granted = payload.granted
    consent.granted_at = utcnow() if payload.granted else consent.granted_at
    consent.revoked_at = None if payload.granted else utcnow()
    db.commit()
    audit.record(db, action="caregiver.consent", actor=user, resource_type="patient_consent",
                 resource_id=consent.id, request=request,
                 details={"scope": payload.scope, "granted": payload.granted, "relationship": rel.id})
    return _serialize(db, rel)


@router.post("/caregivers/{relationship_id}/revoke", response_model=RelationshipOut)
def revoke_access(relationship_id: str, request: Request, user: User = AnyUser,
                  db: Session = Depends(get_db)) -> RelationshipOut:
    if user.role != "patient":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the patient can revoke access.")
    rel = db.get(CaregiverRelationship, relationship_id)
    if rel is None or rel.patient_user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")

    rel.status = "revoked"
    rel.revoked_at = utcnow()
    consents = db.scalars(select(PatientConsent).where(PatientConsent.relationship_id == rel.id)).all()
    for consent in consents:
        consent.granted = False
        consent.revoked_at = utcnow()
    db.commit()
    audit.record(db, action="caregiver.revoke", actor=user, resource_type="caregiver_relationship",
                 resource_id=rel.id, request=request, details={"caregiver": rel.caregiver_user_id})
    return _serialize(db, rel)


@router.get("/caregivers/invitations", response_model=list[RelationshipOut])
def my_invitations(request: Request, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> list[RelationshipOut]:
    if user.role != "caregiver":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only caregivers have invitations.")
    relationships = db.scalars(
        select(CaregiverRelationship)
        .where(CaregiverRelationship.caregiver_user_id == user.id)
        .order_by(CaregiverRelationship.invited_at.desc())
    ).all()
    return [_serialize(db, rel) for rel in relationships]


@router.post("/caregivers/invitations/{relationship_id}/accept", response_model=RelationshipOut)
def accept_invitation(relationship_id: str, request: Request, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)) -> RelationshipOut:
    if user.role != "caregiver":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only caregivers can accept invitations.")
    rel = db.get(CaregiverRelationship, relationship_id)
    if rel is None or rel.caregiver_user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")
    if rel.status == "revoked":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="This invitation was revoked by the patient.")
    if rel.status == "active":
        return _serialize(db, rel)

    rel.status = "active"
    rel.accepted_at = utcnow()
    db.commit()
    notifications.notify(
        db,
        user_id=rel.patient_user_id,
        category="system",
        title=f"{user.full_name} accepted your caregiver invitation",
        body="You can change or revoke what they can see at any time.",
        link=f"relationship:{rel.id}",
    )
    audit.record(db, action="caregiver.accept", actor=user, resource_type="caregiver_relationship",
                 resource_id=rel.id, request=request)
    return _serialize(db, rel)


@router.get("/caregivers/patients", response_model=list[RelationshipOut])
def my_patients(request: Request, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)) -> list[RelationshipOut]:
    if user.role != "caregiver":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only caregivers have patient lists.")
    relationships = db.scalars(
        select(CaregiverRelationship).where(
            CaregiverRelationship.caregiver_user_id == user.id,
            CaregiverRelationship.status == "active",
        )
    ).all()
    return [_serialize(db, rel) for rel in relationships]


@router.get("/patients/{patient_id}/caregiver-notes", response_model=list[CaregiverNoteOut])
def list_notes(patient_id: str, request: Request, user: User = AnyUser,
               db: Session = Depends(get_db)) -> list[CaregiverNote]:
    pid = resolve_patient_id(patient_id, user)
    access.require_patient_access(db, user, pid, "notes", request)
    notes = db.scalars(
        select(CaregiverNote).where(CaregiverNote.patient_user_id == pid).order_by(CaregiverNote.created_at.desc())
    ).all()
    return list(notes)


@router.post("/patients/{patient_id}/caregiver-notes", response_model=CaregiverNoteOut,
             status_code=status.HTTP_201_CREATED)
def create_note(patient_id: str, payload: CaregiverNoteIn, request: Request, user: User = AnyUser,
                db: Session = Depends(get_db)) -> CaregiverNote:
    pid = resolve_patient_id(patient_id, user)
    if user.role != "caregiver":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Caregiver notes are written by caregivers.")
    access.require_patient_access(db, user, pid, "notes", request)
    note = CaregiverNote(patient_user_id=pid, caregiver_user_id=user.id, body=payload.body.strip())
    db.add(note)
    db.commit()
    db.refresh(note)
    audit.record(db, action="caregiver_note.create", actor=user, resource_type="caregiver_note",
                 resource_id=note.id, request=request)
    return note
