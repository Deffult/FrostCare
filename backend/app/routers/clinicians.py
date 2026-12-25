"""Clinical portal: assigned patients, review, instructions, follow-ups, escalations."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import ClinicianUser
from ..models import (
    AuditEvent,
    CareInstruction,
    ClinicianAssignment,
    EscalationEvent,
    FollowUp,
    SymptomEntry,
    TreatmentAppointment,
    User,
)
from ..schemas import (
    AppointmentOut,
    AuditOut,
    ClinicianPatientDetail,
    EscalationIn,
    EscalationOut,
    FollowUpIn,
    FollowUpOut,
    InstructionOut,
    PatientProfileOut,
    PatientSummaryOut,
    ReviewIn,
    SymptomOut,
    UserOut,
    AssignmentIn,
)
from ..services import access, audit
from ..utils import aware, utcnow
from .common import get_profile

router = APIRouter(prefix="/api/clinician", tags=["clinician"])


def _assigned_patients(db: Session, clinician_id: str) -> list[str]:
    return list(
        db.scalars(
            select(ClinicianAssignment.patient_user_id).where(
                ClinicianAssignment.clinician_user_id == clinician_id,
                ClinicianAssignment.active.is_(True),
            )
        ).all()
    )


@router.get("/patients", response_model=list[PatientSummaryOut])
def list_patients(request: Request, user: User = ClinicianUser, db: Session = Depends(get_db)):
    summaries: list[PatientSummaryOut] = []
    since = utcnow() - timedelta(days=7)
    for patient_id in _assigned_patients(db, user.id):
        patient = db.get(User, patient_id)
        if patient is None:
            continue
        profile = get_profile(db, patient_id)
        upcoming = db.scalar(
            select(func.count(TreatmentAppointment.id)).where(
                TreatmentAppointment.patient_user_id == patient_id,
                TreatmentAppointment.status == "scheduled",
                TreatmentAppointment.starts_at >= since,
            )
        ) or 0
        recent = db.scalar(
            select(func.count(SymptomEntry.id)).where(
                SymptomEntry.patient_user_id == patient_id, SymptomEntry.onset_at >= since
            )
        ) or 0
        last_symptom = db.scalar(
            select(func.max(SymptomEntry.onset_at)).where(SymptomEntry.patient_user_id == patient_id)
        )
        summaries.append(
            PatientSummaryOut(
                patient_user_id=patient_id,
                full_name=patient.full_name,
                email=patient.email,
                treatment_context=profile.treatment_context if profile else None,
                city=profile.city if profile else None,
                upcoming_appointments=upcoming,
                symptoms_last_7_days=recent,
                last_symptom_at=last_symptom,
            )
        )
    return summaries


@router.post("/assignments", status_code=status.HTTP_201_CREATED)
def assign_patient(payload: AssignmentIn, request: Request, user: User = ClinicianUser,
                   db: Session = Depends(get_db)) -> dict:
    patient = db.scalar(select(User).where(User.email == payload.patient_email.lower().strip()))
    if patient is None or patient.role != "patient":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No patient account with that email.")
    existing = db.scalar(
        select(ClinicianAssignment).where(
            ClinicianAssignment.clinician_user_id == user.id,
            ClinicianAssignment.patient_user_id == patient.id,
        )
    )
    if existing:
        existing.active = True
        existing.ended_at = None
    else:
        db.add(ClinicianAssignment(clinician_user_id=user.id, patient_user_id=patient.id))
    db.commit()
    audit.record(db, action="clinician.assign", actor=user, resource_type="clinician_assignment",
                 resource_id=patient.id, request=request, details={"patient_id": patient.id})
    return {"patient_user_id": patient.id, "assigned": True}


@router.delete("/assignments/{patient_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def unassign_patient(patient_id: str, request: Request, user: User = ClinicianUser,
                     db: Session = Depends(get_db)) -> None:
    assignment = db.scalar(
        select(ClinicianAssignment).where(
            ClinicianAssignment.clinician_user_id == user.id,
            ClinicianAssignment.patient_user_id == patient_id,
            ClinicianAssignment.active.is_(True),
        )
    )
    if assignment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")
    assignment.active = False
    assignment.ended_at = utcnow()
    db.commit()
    audit.record(db, action="clinician.unassign", actor=user, resource_type="clinician_assignment",
                 resource_id=patient_id, request=request, details={"patient_id": patient_id})


@router.get("/patients/{patient_id}", response_model=ClinicianPatientDetail)
def patient_detail(patient_id: str, request: Request, user: User = ClinicianUser,
                   db: Session = Depends(get_db)) -> ClinicianPatientDetail:
    access.require_patient_access(db, user, patient_id, "care_instructions", request)
    patient = db.get(User, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")
    profile = get_profile(db, patient_id)

    appointments = db.scalars(
        select(TreatmentAppointment).where(TreatmentAppointment.patient_user_id == patient_id)
        .order_by(TreatmentAppointment.starts_at.desc()).limit(50)
    ).all()
    symptoms = db.scalars(
        select(SymptomEntry).where(SymptomEntry.patient_user_id == patient_id)
        .order_by(SymptomEntry.onset_at.desc()).limit(100)
    ).all()
    instructions = db.scalars(
        select(CareInstruction).where(CareInstruction.patient_user_id == patient_id)
        .order_by(CareInstruction.created_at.desc())
    ).all()
    follow_ups = db.scalars(
        select(FollowUp).where(FollowUp.patient_user_id == patient_id)
        .order_by(FollowUp.created_at.desc())
    ).all()
    escalations = db.scalars(
        select(EscalationEvent).where(EscalationEvent.patient_user_id == patient_id)
        .order_by(EscalationEvent.created_at.desc())
    ).all()

    audit.record(db, action="clinician.patient_view", actor=user, resource_type="patient_record",
                 resource_id=patient_id, request=request, details={"patient_id": patient_id})

    return ClinicianPatientDetail(
        patient=PatientProfileOut.model_validate(profile) if profile else None,
        user=UserOut.model_validate(patient),
        appointments=[AppointmentOut.model_validate(a) for a in appointments],
        symptoms=[SymptomOut.model_validate(s) for s in symptoms],
        instructions=[InstructionOut.model_validate(i) for i in instructions],
        follow_ups=[FollowUpOut.model_validate(f) for f in follow_ups],
        escalations=[EscalationOut.model_validate(e) for e in escalations],
    )


@router.post("/patients/{patient_id}/symptoms/{symptom_id}/review", response_model=SymptomOut)
def review_symptom(patient_id: str, symptom_id: str, payload: ReviewIn, request: Request,
                   user: User = ClinicianUser, db: Session = Depends(get_db)) -> SymptomEntry:
    access.require_patient_access(db, user, patient_id, "symptoms", request)
    entry = db.get(SymptomEntry, symptom_id)
    if entry is None or entry.patient_user_id != patient_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Symptom entry not found.")
    entry.clinician_reviewed_at = utcnow()
    entry.clinician_review_note = payload.note
    db.commit()
    db.refresh(entry)
    audit.record(db, action="symptom.review", actor=user, resource_type="symptom_entry",
                 resource_id=entry.id, request=request,
                 details={"patient_id": patient_id, "note": payload.note})
    return entry


@router.post("/patients/{patient_id}/follow-ups", response_model=FollowUpOut,
             status_code=status.HTTP_201_CREATED)
def create_follow_up(patient_id: str, payload: FollowUpIn, request: Request,
                     user: User = ClinicianUser, db: Session = Depends(get_db)) -> FollowUp:
    access.require_patient_access(db, user, patient_id, "care_instructions", request)
    follow_up = FollowUp(
        patient_user_id=patient_id,
        clinician_user_id=user.id,
        summary=payload.summary.strip(),
        due_at=payload.due_at,
    )
    db.add(follow_up)
    db.commit()
    db.refresh(follow_up)
    audit.record(db, action="follow_up.create", actor=user, resource_type="follow_up",
                 resource_id=follow_up.id, request=request, details={"patient_id": patient_id})
    return follow_up


@router.patch("/follow-ups/{follow_up_id}", response_model=FollowUpOut)
def update_follow_up(follow_up_id: str, request: Request, payload: ReviewIn,
                     user: User = ClinicianUser, db: Session = Depends(get_db)) -> FollowUp:
    follow_up = db.get(FollowUp, follow_up_id)
    if follow_up is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Follow-up not found.")
    access.require_patient_access(db, user, follow_up.patient_user_id, "care_instructions", request)
    follow_up.status = "closed"
    db.commit()
    db.refresh(follow_up)
    audit.record(db, action="follow_up.close", actor=user, resource_type="follow_up",
                 resource_id=follow_up.id, request=request, details={"patient_id": follow_up.patient_user_id})
    return follow_up


@router.post("/patients/{patient_id}/escalations", response_model=EscalationOut,
             status_code=status.HTTP_201_CREATED)
def create_escalation(patient_id: str, payload: EscalationIn, request: Request,
                      user: User = ClinicianUser, db: Session = Depends(get_db)) -> EscalationEvent:
    access.require_patient_access(db, user, patient_id, "care_instructions", request)
    event = EscalationEvent(
        patient_user_id=patient_id,
        clinician_user_id=user.id,
        label=payload.label.strip(),
        reason=payload.reason.strip(),
        action_taken=payload.action_taken,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    audit.record(db, action="escalation.create", actor=user, resource_type="escalation_event",
                 resource_id=event.id, request=request,
                 details={"patient_id": patient_id, "label": event.label})
    return event


@router.get("/patients/{patient_id}/audit", response_model=list[AuditOut])
def patient_audit(patient_id: str, request: Request, user: User = ClinicianUser,
                  db: Session = Depends(get_db), limit: int = Query(default=100, le=500)):
    access.require_patient_access(db, user, patient_id, "care_instructions", request)
    events = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.details["patient_id"].as_string() == patient_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(limit)
    ).all()
    return [AuditOut.model_validate(e) for e in events]
