"""Synthetic demo data.

Every account and record here is invented for demonstration. No real patient data
is used. Seeding is idempotent: it does nothing if the demo patient already exists.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import SessionLocal
from .models import (
    AuditEvent,
    CareInstruction,
    CareTask,
    CaregiverNote,
    CaregiverRelationship,
    ClinicianAssignment,
    Notification,
    PatientConsent,
    PatientProfile,
    ReadinessPlan,
    SymptomEntry,
    TreatmentAppointment,
    User,
)
from .security import hash_password
from .services.readiness import DEFAULT_ITEMS

DEMO_PASSWORD = "FrostCare-Demo-2027"
CAIRO = timezone(timedelta(hours=2))

PATIENT_EMAIL = "patient@demo.frostcare.app"
CAREGIVER_EMAIL = "caregiver@demo.frostcare.app"
CLINICIAN_EMAIL = "clinician@demo.frostcare.app"

INSTRUCTION_EN = """Chemotherapy cycle 3 - instructions from your oncology team.

1. Take Ondansetron 8 mg by mouth every 12 hours as needed for nausea, starting after your infusion.
2. Take Dexamethasone 4 mg by mouth once daily for 3 days after treatment.
3. Check your temperature at 08:00 and 20:00 each day and write it in your symptom journal.
4. If your temperature is 38.0 C or higher, contact the oncology day unit immediately on 0100 000 0000.
5. Avoid crowded places and anyone with a cold or flu while your white cell count is low.
6. Drink at least 2 litres of water each day.
7. Bring your treatment card and this instruction sheet to every appointment.

Follow the plan discussed at your last visit."""

INSTRUCTION_AR = """تعليمات الجلسة الثالثة من العلاج الكيميائي.

1. تناول أوندانسيترون 8 مجم عن طريق الفم كل 12 ساعة عند الحاجة للغثيان.
2. تناول ديكساميثازون 4 مجم عن طريق الفم مرة واحدة يوميًا لمدة 3 أيام بعد العلاج.
3. قِس درجة الحرارة الساعة 08:00 والساعة 20:00 كل يوم وسجّلها.
4. إذا كانت درجة الحرارة 38.0 أو أعلى، اتصل بوحدة الأورام في نفس اليوم.
5. تجنب الأماكن المزدحمة والأشخاص المصابين بالبرد أو الإنفلونزا.
6. اشرب 2 لتر ماء على الأقل يوميًا.
7. أحضر بطاقة العلاج وهذه التعليمات إلى كل موعد."""


def _dt(days: int, hour: int, minute: int = 0) -> datetime:
    base = datetime.now(CAIRO).replace(hour=hour, minute=minute, second=0, microsecond=0)
    return (base + timedelta(days=days)).astimezone(timezone.utc)


def _create_users(db: Session) -> tuple[User, User, User]:
    password_hash = hash_password(DEMO_PASSWORD)
    patient = User(email=PATIENT_EMAIL, password_hash=password_hash, full_name="Amina Haddad",
                   name_ar="أمينة حداد", role="patient", preferred_language="en")
    caregiver = User(email=CAREGIVER_EMAIL, password_hash=password_hash, full_name="Youssef Haddad",
                     name_ar="يوسف حداد", role="caregiver", preferred_language="ar")
    clinician = User(email=CLINICIAN_EMAIL, password_hash=password_hash, full_name="Dr. Laila Mansour",
                     name_ar="د. ليلى منصور", role="clinician", preferred_language="en")
    db.add_all([patient, caregiver, clinician])
    db.flush()
    return patient, caregiver, clinician


def _seed_patient_records(db: Session, patient: User, caregiver: User, clinician: User) -> None:
    db.add(
        PatientProfile(
            user_id=patient.id, date_of_birth="1971-04-12",
            treatment_context="Breast cancer - adjuvant chemotherapy",
            treatment_phase="Cycle 3 of 6", city="Giza, Egypt", city_ar="الجيزة، مصر",
            timezone="Africa/Cairo", latitude=30.0131, longitude=31.2089,
            emergency_contact_name="Youssef Haddad", emergency_contact_phone="+20 100 000 0000",
        )
    )

    db.add_all([
        TreatmentAppointment(
            patient_user_id=patient.id, created_by_user_id=clinician.id,
            title="Chemotherapy infusion - cycle 3", title_ar="جلسة العلاج الكيميائي - الجولة 3",
            appointment_type="treatment", location="Oncology Day Unit, 2nd floor",
            location_ar="وحدة الأورام النهارية، الدور الثاني", starts_at=_dt(2, 9), ends_at=_dt(2, 13),
            reminder_minutes_before=1440,
            preparation_checklist=[
                {"key": "card", "label": "Treatment card", "done": False},
                {"key": "bloods", "label": "Latest blood test results", "done": True},
                {"key": "companion", "label": "Arrange someone to travel home with you", "done": False},
            ],
        ),
        TreatmentAppointment(
            patient_user_id=patient.id, created_by_user_id=clinician.id,
            title="Blood count check", title_ar="تحليل صورة الدم", appointment_type="test",
            location="Laboratory, ground floor", location_ar="المعمل، الدور الأرضي", starts_at=_dt(5, 8, 30), reminder_minutes_before=720,
        ),
        TreatmentAppointment(
            patient_user_id=patient.id, created_by_user_id=clinician.id,
            title="Oncology review", title_ar="مراجعة الأورام", appointment_type="review",
            location="Clinic room 4", location_ar="عيادة رقم 4", starts_at=_dt(-10, 11), status="completed",
        ),
        TreatmentAppointment(
            patient_user_id=patient.id, created_by_user_id=clinician.id,
            title="Chemotherapy infusion - cycle 2", title_ar="جلسة العلاج الكيميائي - الجولة 2",
            appointment_type="treatment", location="Oncology Day Unit, 2nd floor",
            location_ar="وحدة الأورام النهارية، الدور الثاني", starts_at=_dt(-21, 9), status="completed",
        ),
    ])

    symptoms = [
        ("Fatigue", 6, -1, 18, "continuous", "Worse in the afternoon, better after a short rest."),
        ("Nausea", 4, -2, 10, "intermittent", "Started the evening after the infusion."),
        ("Loss of appetite", 3, -3, 13, "continuous", "Managed small meals through the day."),
        ("Tingling in hands", 2, -5, 20, "intermittent", "Fingertips only, both hands."),
        ("Headache", 5, -7, 16, "intermittent", "Went away after lying down in a dark room."),
    ]
    arabic_names = {
        "Fatigue": "إرهاق",
        "Nausea": "غثيان",
        "Loss of appetite": "فقدان الشهية",
        "Tingling in hands": "تنميل في اليدين",
        "Headache": "صداع",
    }
    for name, severity, days, hour, pattern, notes in symptoms:
        db.add(SymptomEntry(patient_user_id=patient.id, name=name, name_ar=arabic_names.get(name),
                            severity=severity, onset_at=_dt(days, hour), pattern=pattern, notes=notes))

    instruction_en = CareInstruction(
        patient_user_id=patient.id, author_user_id=clinician.id,
        title="Chemotherapy cycle 3 instructions", body_text=INSTRUCTION_EN, language="en",
        title_ar="تعليمات الجلسة الثالثة", body_text_ar=INSTRUCTION_AR,
    )
    db.add(instruction_en)
    db.flush()

    db.add_all([
        CareTask(patient_user_id=patient.id, created_by_user_id=patient.id,
                 assigned_to_user_id=caregiver.id, title="Collect the anti-nausea prescription",
                 title_ar="استلام وصفة مضاد الغثيان",
                 description="Pharmacy on the ground floor closes at 18:00.", due_at=_dt(1, 17)),
        CareTask(patient_user_id=patient.id, created_by_user_id=patient.id,
                 title="Pack a hospital bag for Thursday", title_ar="تجهيز حقيبة المستشفى للخميس",
                 due_at=_dt(2, 7)),
        CareTask(patient_user_id=patient.id, created_by_user_id=patient.id,
                 assigned_to_user_id=caregiver.id, title="Book a taxi for the infusion",
                 title_ar="حجز سيارة أجرة لجلسة العلاج",
                 status="done", completed_at=_dt(-1, 12)),
    ])

    items = [{**item, "done": index < 3, "done_at": None} for index, item in enumerate(DEFAULT_ITEMS)]
    db.add(ReadinessPlan(patient_user_id=patient.id, items=items))

    relationship = CaregiverRelationship(
        caregiver_user_id=caregiver.id, patient_user_id=patient.id, status="active",
        relationship_label="Son", accepted_at=_dt(-40, 10),
    )
    db.add(relationship)
    db.flush()
    for scope in ("appointments", "symptoms", "tasks", "care_instructions", "notes"):
        db.add(PatientConsent(relationship_id=relationship.id, scope=scope, granted=True, granted_at=_dt(-40, 10)))

    db.add(ClinicianAssignment(clinician_user_id=clinician.id, patient_user_id=patient.id, active=True))
    db.add(CaregiverNote(patient_user_id=patient.id, caregiver_user_id=caregiver.id,
                         body="Mum slept better last night. She asked to keep Friday morning free."))

    for action, actor, resource, detail in (
        ("clinician.assign", clinician, "clinician_assignment", {"patient_id": patient.id}),
        ("instruction.create", clinician, "care_instruction", {"patient_id": patient.id, "language": "en"}),
        ("instruction.create", clinician, "care_instruction", {"patient_id": patient.id, "language": "ar"}),
        ("caregiver.invite", patient, "caregiver_relationship", {"patient_id": patient.id}),
        ("caregiver.accept", caregiver, "caregiver_relationship", {"patient_id": patient.id}),
    ):
        db.add(AuditEvent(actor_user_id=actor.id, actor_role=actor.role, action=action,
                          resource_type=resource, resource_id=patient.id, outcome="allow", details=detail))

    db.add_all([
        Notification(user_id=patient.id, category="care_instruction",
                     title="New care instructions: Chemotherapy cycle 3 instructions",
                     body="Open the instructions to read them or ask for a simpler explanation.",
                     link="instruction:seed"),
        Notification(user_id=caregiver.id, category="caregiver_task",
                     title="New task: Collect the anti-nausea prescription",
                     body="Pharmacy on the ground floor closes at 18:00.", link="task:seed"),
        Notification(user_id=clinician.id, category="system",
                     title="Amina Haddad recorded 5 symptom entries this week",
                     body="Open the patient overview to review them.", link=f"patient:{patient.id}"),
    ])


def ensure_demo_data() -> bool:
    db = SessionLocal()
    try:
        if db.scalar(select(User).where(User.email == PATIENT_EMAIL)) is not None:
            return False
        patient, caregiver, clinician = _create_users(db)
        _seed_patient_records(db, patient, caregiver, clinician)
        _seed_roster(db, clinician)
        db.commit()
        return True
    finally:
        db.close()


if __name__ == "__main__":  # pragma: no cover
    print("demo data created" if ensure_demo_data() else "demo data already present")


def _seed_roster(db: Session, clinician: User) -> None:
    """A second assigned patient and one unassigned patient.

    The unassigned patient exists so the list shows a real roster and record-level
    authorization is visible: she never appears in this clinician's list.
    """
    password_hash = hash_password(DEMO_PASSWORD)
    assigned = User(email="karim@demo.frostcare.app", password_hash=password_hash,
                    full_name="Karim Fouad", name_ar="كريم فؤاد", role="patient", preferred_language="ar")
    unassigned = User(email="salma@demo.frostcare.app", password_hash=password_hash,
                      full_name="Salma Nabil", name_ar="سلمى نبيل", role="patient", preferred_language="ar")
    db.add_all([assigned, unassigned])
    db.flush()
    db.add_all([
        PatientProfile(user_id=assigned.id, treatment_context="Colorectal cancer - radiotherapy",
                       treatment_phase="Week 2 of 5", city="Giza, Egypt", city_ar="الجيزة، مصر",
                       timezone="Africa/Cairo", latitude=30.0131, longitude=31.2089),
        PatientProfile(user_id=unassigned.id, treatment_context="Lymphoma - follow-up",
                       treatment_phase="Surveillance", city="Cairo, Egypt", city_ar="القاهرة، مصر",
                       timezone="Africa/Cairo"),
    ])
    db.add(TreatmentAppointment(
        patient_user_id=assigned.id, created_by_user_id=clinician.id,
        title="Radiotherapy session", title_ar="جلسة إشعاع", appointment_type="treatment",
        location="Radiotherapy unit", location_ar="وحدة العلاج الإشعاعي", starts_at=_dt(1, 10),
    ))
    db.add_all([
        SymptomEntry(patient_user_id=assigned.id, name="Skin irritation", name_ar="تهيّج الجلد",
                     severity=4, onset_at=_dt(-2, 19), pattern="intermittent",
                     notes="Redness at the treatment site."),
        SymptomEntry(patient_user_id=assigned.id, name="Fatigue", name_ar="إرهاق",
                     severity=5, onset_at=_dt(-4, 15), pattern="continuous"),
    ])
    db.add(CareInstruction(
        patient_user_id=assigned.id, author_user_id=clinician.id,
        title="Radiotherapy skin care",
        body_text=("Wash the treated area with lukewarm water and a mild soap. "
                   "Apply the prescribed cream twice daily. Avoid direct sun on the area. "
                   "Report any blistering to the radiotherapy unit."),
        language="en",
        title_ar="العناية بالجلد أثناء الإشعاع",
        body_text_ar=("اغسل المنطقة المعالجة بماء فاتر وصابون لطيف. "
                      "ضع الكريم الموصوف مرتين يوميًا. تجنب أشعة الشمس المباشرة على المنطقة. "
                      "أبلغ وحدة الإشعاع عن أي تقرحات."),
    ))
    db.add(ClinicianAssignment(clinician_user_id=clinician.id, patient_user_id=assigned.id, active=True))
    db.add(AuditEvent(actor_user_id=clinician.id, actor_role="clinician", action="clinician.assign",
                      resource_type="clinician_assignment", resource_id=assigned.id,
                      outcome="allow", details={"patient_id": assigned.id}))
