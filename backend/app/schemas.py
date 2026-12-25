"""Pydantic request/response models."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .utils import UtcDatetime

Role = Literal["patient", "caregiver", "clinician"]
Language = Literal["en", "ar"]
ConsentScope = Literal["appointments", "symptoms", "tasks", "care_instructions", "notes"]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ----------------------------- auth ----------------------------------------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    full_name: str = Field(min_length=2, max_length=160)
    role: Role
    preferred_language: Language = "en"


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(ORMModel):
    id: str
    email: str
    full_name: str
    name_ar: str | None = None
    role: str
    preferred_language: str
    created_at: UtcDatetime


class AuthOut(BaseModel):
    user: UserOut
    csrf_token: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str


class UpdateMeIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    preferred_language: Language | None = None


# ----------------------------- patient profile ------------------------------
class PatientProfileIn(BaseModel):
    date_of_birth: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    treatment_context: str | None = Field(default=None, max_length=160)
    treatment_phase: str | None = Field(default=None, max_length=80)
    city: str | None = Field(default=None, max_length=120)
    city_ar: str | None = Field(default=None, max_length=120)
    timezone: str | None = Field(default=None, max_length=64)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    emergency_contact_name: str | None = Field(default=None, max_length=160)
    emergency_contact_phone: str | None = Field(default=None, max_length=40)


class PatientProfileOut(ORMModel):
    id: str
    user_id: str
    date_of_birth: str | None
    treatment_context: str | None
    treatment_phase: str | None
    city: str | None
    city_ar: str | None = None
    timezone: str
    latitude: float | None
    longitude: float | None
    emergency_contact_name: str | None
    emergency_contact_phone: str | None


# ----------------------------- symptoms -------------------------------------
class SymptomIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    name_ar: str | None = Field(default=None, max_length=120)
    severity: int = Field(ge=0, le=10)
    onset_at: UtcDatetime
    pattern: Literal["continuous", "intermittent"] = "intermittent"
    notes: str | None = Field(default=None, max_length=2000)
    client_uuid: str | None = Field(default=None, max_length=64)

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Symptom name is required.")
        return v


class SymptomPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    name_ar: str | None = Field(default=None, max_length=120)
    severity: int | None = Field(default=None, ge=0, le=10)
    onset_at: UtcDatetime | None = None
    pattern: Literal["continuous", "intermittent"] | None = None
    notes: str | None = Field(default=None, max_length=2000)


class SymptomOut(ORMModel):
    id: str
    patient_user_id: str
    name: str
    name_ar: str | None = None
    severity: int
    onset_at: UtcDatetime
    pattern: str
    notes: str | None
    source: str
    clinician_reviewed_at: UtcDatetime | None
    clinician_review_note: str | None
    created_at: UtcDatetime
    updated_at: UtcDatetime


# ----------------------------- appointments ---------------------------------
class ChecklistItem(BaseModel):
    key: str = Field(min_length=1, max_length=60)
    label: str = Field(min_length=1, max_length=160)
    done: bool = False


class AppointmentIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    title_ar: str | None = Field(default=None, max_length=160)
    appointment_type: str = Field(default="treatment", max_length=60)
    location: str | None = Field(default=None, max_length=200)
    location_ar: str | None = Field(default=None, max_length=200)
    starts_at: UtcDatetime
    ends_at: UtcDatetime | None = None
    notes: str | None = Field(default=None, max_length=2000)
    preparation_checklist: list[ChecklistItem] = Field(default_factory=list)
    reminder_minutes_before: int = Field(default=1440, ge=0, le=20160)


class AppointmentPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    title_ar: str | None = Field(default=None, max_length=160)
    appointment_type: str | None = Field(default=None, max_length=60)
    location: str | None = Field(default=None, max_length=200)
    location_ar: str | None = Field(default=None, max_length=200)
    starts_at: UtcDatetime | None = None
    ends_at: UtcDatetime | None = None
    notes: str | None = Field(default=None, max_length=2000)
    preparation_checklist: list[ChecklistItem] | None = None
    reminder_minutes_before: int | None = Field(default=None, ge=0, le=20160)
    status: Literal["scheduled", "completed"] | None = None


class CancelIn(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class AppointmentOut(ORMModel):
    id: str
    patient_user_id: str
    title: str
    title_ar: str | None = None
    appointment_type: str
    location: str | None
    location_ar: str | None = None
    starts_at: UtcDatetime
    ends_at: UtcDatetime | None
    status: str
    notes: str | None
    preparation_checklist: list[dict[str, Any]]
    reminder_minutes_before: int
    cancelled_at: UtcDatetime | None
    cancellation_reason: str | None
    created_at: UtcDatetime


# ----------------------------- tasks ----------------------------------------
class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    title_ar: str | None = Field(default=None, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    due_at: UtcDatetime | None = None
    assigned_to_user_id: str | None = None


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    title_ar: str | None = Field(default=None, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    due_at: UtcDatetime | None = None
    status: Literal["pending", "done", "cancelled"] | None = None
    assigned_to_user_id: str | None = None


class TaskOut(ORMModel):
    id: str
    patient_user_id: str
    created_by_user_id: str
    assigned_to_user_id: str | None
    title: str
    title_ar: str | None = None
    description: str | None
    due_at: UtcDatetime | None
    status: str
    completed_at: UtcDatetime | None
    created_at: UtcDatetime


# ----------------------------- care instructions ----------------------------
class InstructionIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    title_ar: str | None = Field(default=None, max_length=160)
    body_text: str = Field(min_length=1, max_length=8000)
    body_text_ar: str | None = Field(default=None, max_length=8000)
    language: Language = "en"


class InstructionOut(ORMModel):
    id: str
    patient_user_id: str
    author_user_id: str
    title: str
    title_ar: str | None = None
    body_text: str
    body_text_ar: str | None = None
    language: str
    created_at: UtcDatetime
    updated_at: UtcDatetime


# ----------------------------- AI explainer ---------------------------------
class ExplainIn(BaseModel):
    language: Language = "en"


class ExplanationOut(ORMModel):
    id: str
    instruction_id: str
    patient_user_id: str
    provider: str
    model: str | None
    mode: str
    language: str
    status: str
    output: dict[str, Any]
    safety_flags: list[dict[str, Any]]
    latency_ms: int | None
    created_at: UtcDatetime


# ----------------------------- readiness ------------------------------------
class ReadinessPatch(BaseModel):
    items: list[ChecklistItem]


class ReadinessOut(BaseModel):
    patient_user_id: str
    items: list[dict[str, Any]]
    completed: int
    total: int
    updated_at: UtcDatetime | None = None


# ----------------------------- weather --------------------------------------
class WeatherOut(BaseModel):
    status: Literal["ok", "unavailable"]
    location_label: str
    location_label_ar: str | None = None
    provider: str
    fetched_at: UtcDatetime | None
    current: dict[str, Any] | None = None
    forecast: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None
    notice: str | None = None


# ----------------------------- caregivers -----------------------------------
class InviteIn(BaseModel):
    email: EmailStr
    relationship_label: str | None = Field(default=None, max_length=80)
    scopes: list[ConsentScope] = Field(default_factory=lambda: ["appointments", "tasks"])


class ConsentOut(ORMModel):
    scope: str
    granted: bool


class RelationshipOut(BaseModel):
    id: str
    caregiver_user_id: str
    caregiver_name: str
    caregiver_email: str
    patient_user_id: str
    patient_name: str
    status: str
    relationship_label: str | None
    invited_at: UtcDatetime
    accepted_at: UtcDatetime | None
    consents: list[ConsentOut]


class ConsentPatch(BaseModel):
    scope: ConsentScope
    granted: bool


class CaregiverNoteIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class CaregiverNoteOut(ORMModel):
    id: str
    patient_user_id: str
    caregiver_user_id: str
    body: str
    created_at: UtcDatetime


# ----------------------------- clinician ------------------------------------
class AssignmentIn(BaseModel):
    patient_email: EmailStr


class ReviewIn(BaseModel):
    note: str | None = Field(default=None, max_length=2000)


class FollowUpIn(BaseModel):
    summary: str = Field(min_length=1, max_length=2000)
    due_at: UtcDatetime | None = None


class FollowUpOut(ORMModel):
    id: str
    patient_user_id: str
    clinician_user_id: str
    summary: str
    due_at: UtcDatetime | None
    status: str
    created_at: UtcDatetime


class EscalationIn(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    reason: str = Field(min_length=1, max_length=2000)
    action_taken: str | None = Field(default=None, max_length=2000)


class EscalationOut(ORMModel):
    id: str
    patient_user_id: str
    clinician_user_id: str
    label: str
    reason: str
    action_taken: str | None
    created_at: UtcDatetime


class PatientSummaryOut(BaseModel):
    patient_user_id: str
    full_name: str
    email: str
    treatment_context: str | None
    city: str | None
    upcoming_appointments: int
    symptoms_last_7_days: int
    last_symptom_at: UtcDatetime | None


class ClinicianPatientDetail(BaseModel):
    patient: PatientProfileOut | None
    user: UserOut
    appointments: list[AppointmentOut]
    symptoms: list[SymptomOut]
    instructions: list[InstructionOut]
    follow_ups: list[FollowUpOut]
    escalations: list[EscalationOut]


# ----------------------------- notifications --------------------------------
class NotificationOut(ORMModel):
    id: str
    category: str
    title: str
    body: str | None
    link: str | None
    read_at: UtcDatetime | None
    created_at: UtcDatetime


class UnreadCount(BaseModel):
    unread: int


# ----------------------------- sync -----------------------------------------
class SyncSymptomIn(BaseModel):
    client_uuid: str = Field(min_length=8, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    severity: int = Field(ge=0, le=10)
    onset_at: UtcDatetime
    pattern: Literal["continuous", "intermittent"] = "intermittent"
    notes: str | None = Field(default=None, max_length=2000)


class SyncItemResult(BaseModel):
    client_uuid: str
    status: Literal["synced", "failed", "duplicate"]
    symptom_id: str | None = None
    error: str | None = None


class SyncOut(BaseModel):
    results: list[SyncItemResult]


# ----------------------------- audit ----------------------------------------
class AuditOut(ORMModel):
    id: str
    actor_user_id: str | None
    actor_role: str | None
    action: str
    resource_type: str | None
    resource_id: str | None
    outcome: str
    ip_address: str | None
    details: dict[str, Any]
    created_at: UtcDatetime


# ----------------------------- dashboard ------------------------------------
class DashboardOut(BaseModel):
    greeting_name: str
    greeting_name_ar: str | None = None
    upcoming_appointments: list[AppointmentOut]
    recent_symptoms: list[SymptomOut]
    readiness: ReadinessOut
    pending_tasks: list[TaskOut]
    instructions: list[InstructionOut]
    notifications: list[NotificationOut]
    unread_notifications: int
    weather: WeatherOut | None = None
