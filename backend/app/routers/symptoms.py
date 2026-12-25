"""Symptom journal."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import AnyUser
from ..models import SymptomEntry, User
from ..schemas import SymptomIn, SymptomOut, SymptomPatch
from ..services import access, audit
from ..utils import utcnow
from .common import resolve_patient_id

router = APIRouter(prefix="/api/patients", tags=["symptoms"])


def _get_entry(db: Session, patient_id: str, symptom_id: str) -> SymptomEntry:
    entry = db.get(SymptomEntry, symptom_id)
    if entry is None or entry.patient_user_id != patient_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Symptom entry not found.")
    return entry


@router.get("/{patient_id}/symptoms", response_model=list[SymptomOut])
def list_symptoms(
    patient_id: str,
    request: Request,
    user: User = AnyUser,
    db: Session = Depends(get_db),
    limit: int = Query(default=100, le=500),
) -> list[SymptomEntry]:
    pid = resolve_patient_id(patient_id, user)
    access.require_patient_access(db, user, pid, "symptoms", request)
    entries = db.scalars(
        select(SymptomEntry)
        .where(SymptomEntry.patient_user_id == pid)
        .order_by(SymptomEntry.onset_at.desc())
        .limit(limit)
    ).all()
    return list(entries)


@router.post("/{patient_id}/symptoms", response_model=SymptomOut, status_code=status.HTTP_201_CREATED)
def create_symptom(patient_id: str, payload: SymptomIn, request: Request,
                   user: User = AnyUser, db: Session = Depends(get_db)) -> SymptomEntry:
    pid = resolve_patient_id(patient_id, user)
    # Only the patient records their own symptoms. Caregivers can see them when
    # consent is granted; they cannot author clinical entries on the patient's behalf.
    access.require_patient_self(db, user, pid, request)

    if payload.client_uuid:
        existing = db.scalar(select(SymptomEntry).where(SymptomEntry.client_uuid == payload.client_uuid))
        if existing is not None:
            if existing.patient_user_id != pid:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate idempotency key.")
            return existing

    entry = SymptomEntry(
        patient_user_id=pid,
        name=payload.name.strip(),
        name_ar=payload.name_ar,
        severity=payload.severity,
        onset_at=payload.onset_at,
        pattern=payload.pattern,
        notes=payload.notes,
        client_uuid=payload.client_uuid,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    audit.record(db, action="symptom.create", actor=user, resource_type="symptom_entry",
                 resource_id=entry.id, request=request,
                 details={"severity": entry.severity, "name": entry.name})
    return entry


@router.patch("/{patient_id}/symptoms/{symptom_id}", response_model=SymptomOut)
def update_symptom(patient_id: str, symptom_id: str, payload: SymptomPatch, request: Request,
                   user: User = AnyUser, db: Session = Depends(get_db)) -> SymptomEntry:
    pid = resolve_patient_id(patient_id, user)
    access.require_patient_self(db, user, pid, request)
    entry = _get_entry(db, pid, symptom_id)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(entry, field, value)
    entry.updated_at = utcnow()
    db.commit()
    db.refresh(entry)
    audit.record(db, action="symptom.update", actor=user, resource_type="symptom_entry",
                 resource_id=entry.id, request=request, details={"fields": list(changes)})
    return entry


@router.delete("/{patient_id}/symptoms/{symptom_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_symptom(patient_id: str, symptom_id: str, request: Request,
                   user: User = AnyUser, db: Session = Depends(get_db)) -> None:
    pid = resolve_patient_id(patient_id, user)
    access.require_patient_self(db, user, pid, request)
    entry = _get_entry(db, pid, symptom_id)
    db.delete(entry)
    db.commit()
    audit.record(db, action="symptom.delete", actor=user, resource_type="symptom_entry",
                 resource_id=symptom_id, request=request)
