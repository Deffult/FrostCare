"""Patient profile, dashboard, readiness checklist and weather."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import AnyUser, get_current_user
from ..models import (
    CareInstruction,
    Notification,
    PatientProfile,
    SymptomEntry,
    TreatmentAppointment,
    User,
    WeatherSnapshot,
)
from ..schemas import (
    AppointmentOut,
    DashboardOut,
    InstructionOut,
    NotificationOut,
    PatientProfileIn,
    PatientProfileOut,
    ReadinessOut,
    ReadinessPatch,
    SymptomOut,
    TaskOut,
    WeatherOut,
)
from ..services import access, audit, notifications as notification_service, readiness, reminders, weather
from ..utils import aware, utcnow
from .common import get_profile, resolve_patient_id

router = APIRouter(prefix="/api/patients", tags=["patients"])


def _require_self(db: Session, actor: User, patient_id: str, request: Request) -> None:
    access.require_patient_self(db, actor, patient_id, request)


@router.get("/{patient_id}/profile", response_model=PatientProfileOut)
def read_profile(patient_id: str, request: Request, user: User = AnyUser, db: Session = Depends(get_db)) -> PatientProfile:
    pid = resolve_patient_id(patient_id, user)
    if user.role == "clinician":
        access.require_patient_access(db, user, pid, "care_instructions", request)
    else:
        access.require_patient_self(db, user, pid, request)
    profile = get_profile(db, pid)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found.")
    return profile


@router.patch("/{patient_id}/profile", response_model=PatientProfileOut)
def update_profile(patient_id: str, payload: PatientProfileIn, request: Request,
                   user: User = AnyUser, db: Session = Depends(get_db)) -> PatientProfile:
    pid = resolve_patient_id(patient_id, user)
    _require_self(db, user, pid, request)
    profile = get_profile(db, pid)
    if profile is None:
        profile = PatientProfile(user_id=pid, timezone="Africa/Cairo")
        db.add(profile)
        db.flush()
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    audit.record(db, action="patient_profile.update", actor=user, resource_type="patient_profile",
                 resource_id=profile.id, request=request, details={"fields": list(payload.model_dump(exclude_unset=True))})
    return profile


@router.get("/{patient_id}/readiness", response_model=ReadinessOut)
def read_readiness(patient_id: str, request: Request, user: User = AnyUser,
                   db: Session = Depends(get_db)) -> ReadinessOut:
    pid = resolve_patient_id(patient_id, user)
    _require_self(db, user, pid, request)
    plan = readiness.get_or_create_plan(db, pid)
    return ReadinessOut(**readiness.serialize(plan))


@router.put("/{patient_id}/readiness", response_model=ReadinessOut)
def update_readiness(patient_id: str, payload: ReadinessPatch, request: Request,
                     user: User = AnyUser, db: Session = Depends(get_db)) -> ReadinessOut:
    pid = resolve_patient_id(patient_id, user)
    _require_self(db, user, pid, request)
    plan = readiness.get_or_create_plan(db, pid)
    submitted = [item.model_dump() for item in payload.items]
    for item in submitted:
        if item.get("done"):
            matching = next((i for i in plan.items if i["key"] == item["key"]), None)
            if matching and not matching.get("done_at"):
                item["done_at"] = utcnow().isoformat()
    try:
        plan.items = readiness.merge_items(plan.items, submitted)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    db.commit()
    db.refresh(plan)
    audit.record(db, action="readiness.update", actor=user, resource_type="readiness_plan",
                 resource_id=plan.id, request=request,
                 details={"completed": sum(1 for i in plan.items if i.get("done"))})
    return ReadinessOut(**readiness.serialize(plan))


@router.get("/{patient_id}/weather", response_model=WeatherOut)
def read_weather(patient_id: str, request: Request, user: User = AnyUser,
                 db: Session = Depends(get_db)) -> WeatherOut:
    pid = resolve_patient_id(patient_id, user)
    if user.role == "caregiver":
        access.require_patient_access(db, user, pid, "appointments", request)
    elif user.role == "clinician":
        access.require_patient_access(db, user, pid, "care_instructions", request)
    else:
        access.require_patient_self(db, user, pid, request)

    snapshot = db.scalar(
        select(WeatherSnapshot)
        .where(WeatherSnapshot.patient_user_id == pid)
        .order_by(WeatherSnapshot.fetched_at.desc())
        .limit(1)
    )
    if snapshot is None:
        return WeatherOut(
            status="unavailable",
            location_label="",
            provider="none",
            fetched_at=None,
            notice="No weather has been fetched for this patient yet.",
        )
    profile = get_profile(db, pid)
    payload = weather.to_payload(snapshot, user.preferred_language, profile.city_ar if profile else None)
    return WeatherOut(**payload)


@router.post("/{patient_id}/weather/refresh", response_model=WeatherOut)
def refresh_weather(patient_id: str, request: Request, user: User = AnyUser,
                    db: Session = Depends(get_db)) -> WeatherOut:
    pid = resolve_patient_id(patient_id, user)
    _require_self(db, user, pid, request)
    profile = get_profile(db, pid)
    if profile is None or profile.latitude is None or profile.longitude is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Set your location first (city or coordinates) in your profile.",
        )

    provider = weather.get_weather_provider()
    result = provider.fetch(profile.latitude, profile.longitude)
    snapshot = weather.store_snapshot(
        db,
        patient_user_id=pid,
        location_label=profile.city or f"{profile.latitude:.3f}, {profile.longitude:.3f}",
        latitude=profile.latitude,
        longitude=profile.longitude,
        result=result,
    )
    audit.record(db, action="weather.refresh", actor=user, resource_type="weather_snapshot",
                 resource_id=snapshot.id, request=request, details={"status": result.status})
    return WeatherOut(**weather.to_payload(snapshot, user.preferred_language, profile.city_ar))


@router.get("/{patient_id}/dashboard", response_model=DashboardOut)
def dashboard(patient_id: str, request: Request, user: User = AnyUser,
              db: Session = Depends(get_db)) -> DashboardOut:
    pid = resolve_patient_id(patient_id, user)
    _require_self(db, user, pid, request)

    reminders.ensure_due_reminders(db, pid)
    now = utcnow()

    appointments = db.scalars(
        select(TreatmentAppointment)
        .where(TreatmentAppointment.patient_user_id == pid,
               TreatmentAppointment.status == "scheduled")
        .order_by(TreatmentAppointment.starts_at)
        .limit(50)
    ).all()
    upcoming = [a for a in appointments if aware(a.starts_at) and aware(a.starts_at) >= now][:3]

    symptoms = db.scalars(
        select(SymptomEntry).where(SymptomEntry.patient_user_id == pid)
        .order_by(SymptomEntry.onset_at.desc()).limit(5)
    ).all()

    plan = readiness.get_or_create_plan(db, pid)
    from ..models import CareTask

    tasks = db.scalars(
        select(CareTask).where(CareTask.patient_user_id == pid, CareTask.status == "pending")
        .order_by(CareTask.created_at.desc()).limit(10)
    ).all()

    instructions = db.scalars(
        select(CareInstruction).where(CareInstruction.patient_user_id == pid)
        .order_by(CareInstruction.created_at.desc()).limit(3)
    ).all()

    notes = notification_service.for_user(db, pid, limit=5)
    snapshot = db.scalar(
        select(WeatherSnapshot).where(WeatherSnapshot.patient_user_id == pid)
        .order_by(WeatherSnapshot.fetched_at.desc()).limit(1)
    )
    profile = get_profile(db, pid)
    if snapshot is None and profile is not None and profile.latitude is not None and profile.longitude is not None:
        provider = weather.get_weather_provider()
        result = provider.fetch(profile.latitude, profile.longitude)
        snapshot = weather.store_snapshot(
            db,
            patient_user_id=pid,
            location_label=profile.city or f"{profile.latitude:.3f}, {profile.longitude:.3f}",
            latitude=profile.latitude,
            longitude=profile.longitude,
            result=result,
        )
    weather_payload = weather.to_payload(snapshot, user.preferred_language, profile.city_ar if profile else None) if snapshot else None

    return DashboardOut(
        greeting_name=user.full_name.split(" ")[0],
        greeting_name_ar=(user.name_ar or user.full_name).split(" ")[0],
        upcoming_appointments=[AppointmentOut.model_validate(a) for a in upcoming],
        recent_symptoms=[SymptomOut.model_validate(s) for s in symptoms],
        readiness=ReadinessOut(**readiness.serialize(plan)),
        pending_tasks=[TaskOut.model_validate(t) for t in tasks],
        instructions=[InstructionOut.model_validate(i) for i in instructions],
        notifications=[NotificationOut.model_validate(n) for n in notes],
        unread_notifications=notification_service.unread_count(db, pid),
        weather=WeatherOut(**weather_payload) if weather_payload else None,
    )


@router.get("/{patient_id}/audit")
def patient_audit(patient_id: str, request: Request, user: User = AnyUser,
                  db: Session = Depends(get_db), limit: int = Query(default=50, le=200)):
    pid = resolve_patient_id(patient_id, user)
    _require_self(db, user, pid, request)
    from ..models import AuditEvent
    from ..schemas import AuditOut

    events = db.scalars(
        select(AuditEvent)
        .where((AuditEvent.actor_user_id == pid) | (AuditEvent.resource_id == pid))
        .order_by(AuditEvent.created_at.desc())
        .limit(limit)
    ).all()
    return [AuditOut.model_validate(e) for e in events]
