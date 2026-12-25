"""SQLAlchemy models for FrostCare.

The 15 tables the brief names are all here. Six supporting tables were added for
behaviour the brief requires but does not model: server-side sessions (session
management / logout), login_attempts (rate limiting), caregiver_notes (caregiver
portal), follow_ups and escalation_events (clinical portal), and nothing else.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------
class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(160))
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # patient | caregiver | clinician
    preferred_language: Mapped[str] = mapped_column(String(5), default="en", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("role IN ('patient','caregiver','clinician')", name="ck_users_role"),
        Index("ix_users_role", "role"),
    )

    patient_profile: Mapped[PatientProfile | None] = relationship(back_populates="user", uselist=False)


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip_address: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))

    user: Mapped[User] = relationship()


class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    ip_address: Mapped[str | None] = mapped_column(String(64))
    success: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


# ---------------------------------------------------------------------------
# Patient / caregiver / clinician relationships
# ---------------------------------------------------------------------------
class PatientProfile(Base, TimestampMixin):
    __tablename__ = "patient_profiles"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    date_of_birth: Mapped[str | None] = mapped_column(String(10))  # ISO date, patient supplied
    treatment_context: Mapped[str | None] = mapped_column(String(160))  # free text, patient supplied
    treatment_phase: Mapped[str | None] = mapped_column(String(80))
    city: Mapped[str | None] = mapped_column(String(120))
    city_ar: Mapped[str | None] = mapped_column(String(120))
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Cairo", nullable=False)
    latitude: Mapped[float | None] = mapped_column()
    longitude: Mapped[float | None] = mapped_column()
    emergency_contact_name: Mapped[str | None] = mapped_column(String(160))
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(40))

    user: Mapped[User] = relationship(back_populates="patient_profile")


class CaregiverRelationship(Base, TimestampMixin):
    __tablename__ = "caregiver_relationships"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    caregiver_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)  # pending | active | revoked
    relationship_label: Mapped[str | None] = mapped_column(String(80))
    invited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("caregiver_user_id", "patient_user_id", name="uq_caregiver_patient"),
        CheckConstraint("status IN ('pending','active','revoked')", name="ck_caregiver_status"),
    )


class PatientConsent(Base):
    __tablename__ = "patient_consents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    relationship_id: Mapped[str] = mapped_column(
        ForeignKey("caregiver_relationships.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scope: Mapped[str] = mapped_column(String(40), nullable=False)  # appointments | symptoms | tasks | care_instructions | notes
    granted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    granted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("relationship_id", "scope", name="uq_consent_relationship_scope"),
        CheckConstraint(
            "scope IN ('appointments','symptoms','tasks','care_instructions','notes')",
            name="ck_consent_scope",
        ),
    )


class ClinicianAssignment(Base):
    __tablename__ = "clinician_assignments"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    clinician_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("clinician_user_id", "patient_user_id", name="uq_clinician_patient"),)


# ---------------------------------------------------------------------------
# Clinical records
# ---------------------------------------------------------------------------
class SymptomEntry(Base, TimestampMixin):
    __tablename__ = "symptom_entries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(120))
    severity: Mapped[int] = mapped_column(Integer, nullable=False)
    onset_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pattern: Mapped[str] = mapped_column(String(20), default="intermittent", nullable=False)  # continuous | intermittent
    notes: Mapped[str | None] = mapped_column(Text)
    client_uuid: Mapped[str | None] = mapped_column(String(64), unique=True)  # offline idempotency key
    source: Mapped[str] = mapped_column(String(20), default="web", nullable=False)  # web | offline_sync
    clinician_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    clinician_review_note: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint("severity >= 0 AND severity <= 10", name="ck_symptom_severity"),
        CheckConstraint("pattern IN ('continuous','intermittent')", name="ck_symptom_pattern"),
        Index("ix_symptom_patient_onset", "patient_user_id", "onset_at"),
    )


class TreatmentAppointment(Base, TimestampMixin):
    __tablename__ = "treatment_appointments"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    title_ar: Mapped[str | None] = mapped_column(String(160))
    appointment_type: Mapped[str] = mapped_column(String(60), default="treatment", nullable=False)
    location: Mapped[str | None] = mapped_column(String(200))
    location_ar: Mapped[str | None] = mapped_column(String(200))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="scheduled", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    preparation_checklist: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    reminder_minutes_before: Mapped[int] = mapped_column(Integer, default=1440, nullable=False)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_reason: Mapped[str | None] = mapped_column(String(255))

    __table_args__ = (
        CheckConstraint("status IN ('scheduled','completed','cancelled')", name="ck_appointment_status"),
        Index("ix_appointment_patient_start", "patient_user_id", "starts_at"),
    )


class CareTask(Base, TimestampMixin):
    __tablename__ = "care_tasks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    assigned_to_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    title_ar: Mapped[str | None] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (CheckConstraint("status IN ('pending','done','cancelled')", name="ck_task_status"),)


class CareInstruction(Base, TimestampMixin):
    __tablename__ = "care_instructions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    author_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    title_ar: Mapped[str | None] = mapped_column(String(160))
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    body_text_ar: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(5), default="en", nullable=False)
    superseded_by_id: Mapped[str | None] = mapped_column(ForeignKey("care_instructions.id"))

    __table_args__ = (Index("ix_instruction_patient", "patient_user_id", "created_at"),)


class AIExplanation(Base):
    __tablename__ = "ai_explanations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    instruction_id: Mapped[str] = mapped_column(
        ForeignKey("care_instructions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    requested_by_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str | None] = mapped_column(String(80))
    mode: Mapped[str] = mapped_column(String(10), nullable=False)  # live | demo
    language: Mapped[str] = mapped_column(String(5), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # ok | needs_review | error
    output: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    safety_flags: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class WeatherSnapshot(Base):
    __tablename__ = "weather_snapshots"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    location_label: Mapped[str] = mapped_column(String(160), nullable=False)
    latitude: Mapped[float] = mapped_column(nullable=False)
    longitude: Mapped[float] = mapped_column(nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # ok | unavailable
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(String(255))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (Index("ix_weather_patient_fetched", "patient_user_id", "fetched_at"),)


class ReadinessPlan(Base, TimestampMixin):
    __tablename__ = "readiness_plans"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(200))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    __table_args__ = (
        CheckConstraint(
            "category IN ('appointment_reminder','caregiver_task','care_instruction','invitation','sync_failure','system')",
            name="ck_notification_category",
        ),
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    actor_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    actor_role: Mapped[str | None] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_type: Mapped[str | None] = mapped_column(String(60))
    resource_id: Mapped[str | None] = mapped_column(String(64))
    outcome: Mapped[str] = mapped_column(String(10), default="allow", nullable=False)  # allow | deny
    ip_address: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    __table_args__ = (CheckConstraint("outcome IN ('allow','deny')", name="ck_audit_outcome"),)


class SyncEvent(Base):
    __tablename__ = "sync_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    client_uuid: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # synced | failed
    error: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("user_id", "client_uuid", name="uq_sync_user_client_uuid"),)


class CaregiverNote(Base):
    __tablename__ = "caregiver_notes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    caregiver_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FollowUp(Base):
    __tablename__ = "follow_ups"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    clinician_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EscalationEvent(Base):
    __tablename__ = "escalation_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    clinician_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    # Clinician-entered label. FrostCare never classifies urgency itself.
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    action_taken: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
