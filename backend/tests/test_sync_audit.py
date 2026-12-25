"""Offline sync idempotency, audit logging, clinical records and schema coverage."""
from __future__ import annotations

import uuid

from sqlalchemy import select

from app.db import Base, SessionLocal
from app.models import AuditEvent
from tests.helpers import link_caregiver, symptom


def test_offline_sync_is_idempotent(patient):
    client_uuid = f"draft-{uuid.uuid4()}"
    payload = [{
        "client_uuid": client_uuid,
        "name": "Fatigue",
        "severity": 5,
        "onset_at": "2027-01-05T18:00:00Z",
        "pattern": "continuous",
        "notes": "Recorded while offline",
    }]
    first = patient.client.post("/api/sync/symptoms", json=payload, headers=patient.headers)
    assert first.status_code == 200, first.text
    assert first.json()["results"][0]["status"] == "synced"

    second = patient.client.post("/api/sync/symptoms", json=payload, headers=patient.headers)
    assert second.status_code == 200
    assert second.json()["results"][0]["status"] == "duplicate"

    symptoms = patient.client.get(f"/api/patients/{patient.user['id']}/symptoms").json()
    assert len([s for s in symptoms if s["name"] == "Fatigue"]) == 1

    events = patient.client.get("/api/sync/events").json()
    assert any(event["client_uuid"] == client_uuid and event["status"] == "synced" for event in events)


def test_sync_requires_patient_role(caregiver):
    response = caregiver.client.post(
        "/api/sync/symptoms",
        json=[{"client_uuid": "x" * 10, "name": "Pain", "severity": 2, "onset_at": "2027-01-05T18:00:00Z"}],
        headers=caregiver.headers,
    )
    assert response.status_code == 403


def test_sensitive_actions_are_audited(patient):
    symptom(patient, name="Headache", severity=3)
    with SessionLocal() as db:
        events = db.scalars(
            select(AuditEvent).where(
                AuditEvent.actor_user_id == patient.user["id"], AuditEvent.action == "symptom.create"
            )
        ).all()
    assert events


def test_denied_access_is_audited(user_factory):
    owner = user_factory("patient")
    intruder = user_factory("patient")
    intruder.client.get(f"/api/patients/{owner.user['id']}/symptoms")
    with SessionLocal() as db:
        denied = db.scalars(
            select(AuditEvent).where(
                AuditEvent.actor_user_id == intruder.user["id"], AuditEvent.outcome == "deny"
            )
        ).all()
    assert denied
    assert any(event.action.startswith("access.") for event in denied)


def test_failed_login_is_audited():
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    client.post("/api/auth/login", json={"email": "nobody@frostcare-demo.app", "password": "WrongPassw0rd!"})
    with SessionLocal() as db:
        denied = db.scalars(
            select(AuditEvent).where(AuditEvent.action == "auth.login", AuditEvent.outcome == "deny")
        ).all()
    assert denied


def test_clinician_review_follow_up_and_escalation(assigned_pair):
    patient, clinician = assigned_pair
    entry = symptom(patient, name="Fever", severity=8)

    review = clinician.client.post(
        f"/api/clinician/patients/{patient.user['id']}/symptoms/{entry['id']}/review",
        json={"note": "Discussed with the day unit."},
        headers=clinician.headers,
    )
    assert review.status_code == 200
    assert review.json()["clinician_review_note"] == "Discussed with the day unit."

    follow_up = clinician.client.post(
        f"/api/clinician/patients/{patient.user['id']}/follow-ups",
        json={"summary": "Call the patient on Thursday", "due_at": "2027-01-08T09:00:00Z"},
        headers=clinician.headers,
    )
    assert follow_up.status_code == 201
    closed = clinician.client.patch(
        f"/api/clinician/follow-ups/{follow_up.json()['id']}", json={}, headers=clinician.headers
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"

    escalation = clinician.client.post(
        f"/api/clinician/patients/{patient.user['id']}/escalations",
        json={"label": "Same-day review", "reason": "Patient reported fever", "action_taken": "Day unit informed"},
        headers=clinician.headers,
    )
    assert escalation.status_code == 201

    detail = clinician.client.get(f"/api/clinician/patients/{patient.user['id']}").json()
    assert len(detail["escalations"]) == 1
    assert len(detail["follow_ups"]) == 1

    audit = clinician.client.get(f"/api/clinician/patients/{patient.user['id']}/audit").json()
    actions = {event["action"] for event in audit}
    assert {"symptom.review", "follow_up.create", "escalation.create"} <= actions


def test_caregiver_notes_respect_consent(patient, caregiver):
    link_caregiver(patient, caregiver, scopes=["appointments", "notes"])
    created = caregiver.client.post(
        f"/api/patients/{patient.user['id']}/caregiver-notes",
        json={"body": "She ate a full breakfast today."},
        headers=caregiver.headers,
    )
    assert created.status_code == 201
    notes = patient.client.get(f"/api/patients/{patient.user['id']}/caregiver-notes")
    assert notes.status_code == 200
    assert notes.json()[0]["body"] == "She ate a full breakfast today."


def test_required_tables_exist():
    required = {
        "users", "patient_profiles", "caregiver_relationships", "patient_consents",
        "clinician_assignments", "symptom_entries", "treatment_appointments", "care_tasks",
        "care_instructions", "ai_explanations", "weather_snapshots", "readiness_plans",
        "notifications", "audit_events", "sync_events",
    }
    assert required <= set(Base.metadata.tables)


def test_health_and_disclaimer_are_public(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["ai"]["mode"] == "demo"
    disclaimer = client.get("/api/disclaimer")
    assert disclaimer.status_code == 200
    assert "does not diagnose" in disclaimer.json()["short"]


def test_security_headers_are_set(client):
    response = client.get("/api/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
