"""Symptom journal, treatment calendar, tasks and readiness."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tests.helpers import link_caregiver, symptom


def test_symptom_lifecycle(patient):
    created = symptom(patient, name="Nausea", severity=4)
    assert created["severity"] == 4

    listing = patient.client.get(f"/api/patients/{patient.user['id']}/symptoms")
    assert listing.status_code == 200
    assert [s["name"] for s in listing.json()] == ["Nausea"]

    updated = patient.client.patch(
        f"/api/patients/{patient.user['id']}/symptoms/{created['id']}",
        json={"severity": 7, "notes": "Worse in the evening"},
        headers=patient.headers,
    )
    assert updated.status_code == 200
    assert updated.json()["severity"] == 7

    deleted = patient.client.delete(
        f"/api/patients/{patient.user['id']}/symptoms/{created['id']}", headers=patient.headers
    )
    assert deleted.status_code == 204
    assert patient.client.get(f"/api/patients/{patient.user['id']}/symptoms").json() == []


def test_symptom_severity_bounds(patient):
    response = patient.client.post(
        f"/api/patients/{patient.user['id']}/symptoms",
        json={"name": "Pain", "severity": 11, "onset_at": "2027-01-03T08:00:00Z"},
        headers=patient.headers,
    )
    assert response.status_code == 422


def test_patient_cannot_edit_another_patients_symptom(user_factory):
    owner = user_factory("patient")
    other = user_factory("patient")
    entry = symptom(owner)
    response = other.client.patch(
        f"/api/patients/{owner.user['id']}/symptoms/{entry['id']}",
        json={"severity": 1},
        headers=other.headers,
    )
    assert response.status_code == 403


def test_appointment_lifecycle_and_validation(patient):
    bad = patient.client.post(
        f"/api/patients/{patient.user['id']}/appointments",
        json={"title": "Infusion", "starts_at": "2027-02-01T09:00:00Z", "ends_at": "2027-02-01T08:00:00Z"},
        headers=patient.headers,
    )
    assert bad.status_code == 422

    created = patient.client.post(
        f"/api/patients/{patient.user['id']}/appointments",
        json={"title": "Infusion", "starts_at": "2027-02-01T09:00:00Z", "location": "Day unit"},
        headers=patient.headers,
    )
    assert created.status_code == 201, created.text
    appointment_id = created.json()["id"]

    edited = patient.client.patch(
        f"/api/patients/{patient.user['id']}/appointments/{appointment_id}",
        json={"location": "Clinic room 2"},
        headers=patient.headers,
    )
    assert edited.status_code == 200
    assert edited.json()["location"] == "Clinic room 2"

    cancelled = patient.client.post(
        f"/api/patients/{patient.user['id']}/appointments/{appointment_id}/cancel",
        json={"reason": "Transport unavailable"},
        headers=patient.headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["cancellation_reason"] == "Transport unavailable"


def test_clinician_can_add_appointment_for_assigned_patient(assigned_pair):
    patient, clinician = assigned_pair
    response = clinician.client.post(
        f"/api/patients/{patient.user['id']}/appointments",
        json={"title": "Review", "starts_at": "2027-03-01T10:00:00Z"},
        headers=clinician.headers,
    )
    assert response.status_code == 201, response.text
    assert patient.client.get(f"/api/patients/{patient.user['id']}/appointments").json()[0]["title"] == "Review"


def test_due_appointment_creates_one_reminder(patient):
    soon = datetime.now(timezone.utc) + timedelta(minutes=30)
    created = patient.client.post(
        f"/api/patients/{patient.user['id']}/appointments",
        json={
            "title": "Blood test",
            "starts_at": soon.isoformat(),
            "reminder_minutes_before": 120,
        },
        headers=patient.headers,
    )
    assert created.status_code == 201, created.text

    patient.client.get(f"/api/patients/{patient.user['id']}/dashboard")
    patient.client.get(f"/api/patients/{patient.user['id']}/dashboard")

    feed = patient.client.get("/api/notifications").json()
    reminders = [n for n in feed if n["category"] == "appointment_reminder"]
    assert len(reminders) == 1


def test_task_shared_with_caregiver(patient, caregiver):
    link_caregiver(patient, caregiver, scopes=["tasks"])
    created = patient.client.post(
        f"/api/patients/{patient.user['id']}/tasks",
        json={"title": "Collect prescription", "assigned_to_user_id": caregiver.user["id"]},
        headers=patient.headers,
    )
    assert created.status_code == 201, created.text
    task_id = created.json()["id"]

    caregiver_feed = caregiver.client.get("/api/notifications").json()
    assert any(n["category"] == "caregiver_task" for n in caregiver_feed)

    done = caregiver.client.patch(
        f"/api/patients/{patient.user['id']}/tasks/{task_id}",
        json={"status": "done"},
        headers=caregiver.headers,
    )
    assert done.status_code == 200
    assert done.json()["status"] == "done"

    refused = caregiver.client.patch(
        f"/api/patients/{patient.user['id']}/tasks/{task_id}",
        json={"title": "Renamed by caregiver"},
        headers=caregiver.headers,
    )
    assert refused.status_code == 403


def test_readiness_checklist(patient):
    plan = patient.client.get(f"/api/patients/{patient.user['id']}/readiness")
    assert plan.status_code == 200
    assert plan.json()["total"] >= 6

    items = plan.json()["items"]
    items[0]["done"] = True
    updated = patient.client.put(
        f"/api/patients/{patient.user['id']}/readiness",
        json={"items": [{"key": i["key"], "label": i["label_en"], "done": i["done"]} for i in items]},
        headers=patient.headers,
    )
    assert updated.status_code == 200
    assert updated.json()["completed"] >= 1

    unknown = patient.client.put(
        f"/api/patients/{patient.user['id']}/readiness",
        json={"items": [{"key": "made-up", "label": "Nope", "done": True}]},
        headers=patient.headers,
    )
    assert unknown.status_code == 422


def test_weather_requires_a_location_then_reports_unavailable(patient):
    early = patient.client.post(f"/api/patients/{patient.user['id']}/weather/refresh", headers=patient.headers)
    assert early.status_code == 400

    patient.client.patch(
        f"/api/patients/{patient.user['id']}/profile",
        json={"city": "Cairo", "latitude": 30.04, "longitude": 31.24},
        headers=patient.headers,
    )
    refreshed = patient.client.post(f"/api/patients/{patient.user['id']}/weather/refresh", headers=patient.headers)
    assert refreshed.status_code == 200
    payload = refreshed.json()
    # The test environment disables the weather provider on purpose.
    assert payload["status"] == "unavailable"
    assert payload["notice"]
    assert payload["current"] is None
