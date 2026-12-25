"""Treatment calendar."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import AnyUser
from ..models import TreatmentAppointment, User
from ..schemas import AppointmentIn, AppointmentOut, AppointmentPatch, CancelIn
from ..services import access, audit, notifications
from ..utils import utcnow
from .common import resolve_patient_id

router = APIRouter(prefix="/api/patients", tags=["appointments"])


def _get_appointment(db: Session, patient_id: str, appointment_id: str) -> TreatmentAppointment:
    appointment = db.get(TreatmentAppointment, appointment_id)
    if appointment is None or appointment.patient_user_id != patient_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
    return appointment


@router.get("/{patient_id}/appointments", response_model=list[AppointmentOut])
def list_appointments(patient_id: str, request: Request, user: User = AnyUser,
                      db: Session = Depends(get_db)) -> list[TreatmentAppointment]:
    pid = resolve_patient_id(patient_id, user)
    access.require_patient_access(db, user, pid, "appointments", request)
    appointments = db.scalars(
        select(TreatmentAppointment)
        .where(TreatmentAppointment.patient_user_id == pid)
        .order_by(TreatmentAppointment.starts_at.desc())
    ).all()
    return list(appointments)


@router.post("/{patient_id}/appointments", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def create_appointment(patient_id: str, payload: AppointmentIn, request: Request,
                       user: User = AnyUser, db: Session = Depends(get_db)) -> TreatmentAppointment:
    pid = resolve_patient_id(patient_id, user)
    if user.role == "patient":
        access.require_patient_self(db, user, pid, request)
    elif user.role == "clinician":
        access.require_patient_access(db, user, pid, "appointments", request)
    else:
        access.require_patient_access(db, user, pid, "appointments", request)

    if payload.ends_at is not None and payload.ends_at <= payload.starts_at:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail="The end time must be after the start time.")

    appointment = TreatmentAppointment(
        patient_user_id=pid,
        created_by_user_id=user.id,
        title=payload.title.strip(),
        title_ar=payload.title_ar,
        appointment_type=payload.appointment_type,
        location=payload.location,
        location_ar=payload.location_ar,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        notes=payload.notes,
        preparation_checklist=[item.model_dump() for item in payload.preparation_checklist],
        reminder_minutes_before=payload.reminder_minutes_before,
    )
    db.add(appointment)
    db.commit()
    db.refresh(appointment)

    if user.id != pid:
        notifications.notify(
            db,
            user_id=pid,
            category="system",
            title=f"New appointment added: {appointment.title}",
            body="Your care team added an appointment to your calendar.",
            link=f"appointment:{appointment.id}",
        )
    audit.record(db, action="appointment.create", actor=user, resource_type="treatment_appointment",
                 resource_id=appointment.id, request=request,
                 details={"starts_at": appointment.starts_at.isoformat()})
    return appointment


@router.patch("/{patient_id}/appointments/{appointment_id}", response_model=AppointmentOut)
def update_appointment(patient_id: str, appointment_id: str, payload: AppointmentPatch, request: Request,
                       user: User = AnyUser, db: Session = Depends(get_db)) -> TreatmentAppointment:
    pid = resolve_patient_id(patient_id, user)
    access.require_patient_access(db, user, pid, "appointments", request)
    appointment = _get_appointment(db, pid, appointment_id)
    if user.role == "caregiver":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Caregivers can view appointments but cannot change them.")

    changes = payload.model_dump(exclude_unset=True)
    if "preparation_checklist" in changes and changes["preparation_checklist"] is not None:
        changes["preparation_checklist"] = [
            item.model_dump() if hasattr(item, "model_dump") else item
            for item in payload.preparation_checklist or []
        ]
    for field, value in changes.items():
        setattr(appointment, field, value)
    appointment.updated_at = utcnow()
    db.commit()
    db.refresh(appointment)
    audit.record(db, action="appointment.update", actor=user, resource_type="treatment_appointment",
                 resource_id=appointment.id, request=request, details={"fields": list(changes)})
    return appointment


@router.post("/{patient_id}/appointments/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_appointment(patient_id: str, appointment_id: str, payload: CancelIn, request: Request,
                       user: User = AnyUser, db: Session = Depends(get_db)) -> TreatmentAppointment:
    pid = resolve_patient_id(patient_id, user)
    if user.role == "patient":
        access.require_patient_self(db, user, pid, request)
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Only the patient can cancel an appointment here.")
    appointment = _get_appointment(db, pid, appointment_id)
    if appointment.status == "cancelled":
        return appointment
    appointment.status = "cancelled"
    appointment.cancelled_at = utcnow()
    appointment.cancellation_reason = payload.reason
    db.commit()
    db.refresh(appointment)
    audit.record(db, action="appointment.cancel", actor=user, resource_type="treatment_appointment",
                 resource_id=appointment.id, request=request, details={"reason": payload.reason})
    return appointment
