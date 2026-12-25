"""Role authorization, record isolation, caregiver consent and clinician assignment."""
from __future__ import annotations

from tests.helpers import link_caregiver


def _symptom(patient, name="Fatigue", severity=4):
    response = patient.client.post(
        f"/api/patients/{patient.user['id']}/symptoms",
        json={"name": name, "severity": severity, "onset_at": "2027-01-03T08:00:00Z", "pattern": "continuous"},
        headers=patient.headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_patient_cannot_read_another_patients_record(user_factory):
    first = user_factory("patient")
    second = user_factory("patient")
    response = second.client.get(f"/api/patients/{first.user['id']}/symptoms")
    assert response.status_code == 403


def test_patient_cannot_open_another_patients_dashboard(user_factory):
    first = user_factory("patient")
    second = user_factory("patient")
    assert second.client.get(f"/api/patients/{first.user['id']}/dashboard").status_code == 403


def test_clinician_without_assignment_is_denied(patient, clinician):
    assert clinician.client.get(f"/api/clinician/patients/{patient.user['id']}").status_code == 403
    assert clinician.client.get(f"/api/patients/{patient.user['id']}/symptoms").status_code == 403


def test_clinician_with_assignment_can_read(assigned_pair):
    patient, clinician = assigned_pair
    _symptom(patient)
    response = clinician.client.get(f"/api/clinician/patients/{patient.user['id']}")
    assert response.status_code == 200
    assert response.json()["user"]["id"] == patient.user["id"]
    assert len(response.json()["symptoms"]) == 1


def test_clinician_cannot_open_unassigned_patient_after_unassignment(assigned_pair):
    patient, clinician = assigned_pair
    assert clinician.client.delete(
        f"/api/clinician/assignments/{patient.user['id']}", headers=clinician.headers
    ).status_code == 204
    assert clinician.client.get(f"/api/clinician/patients/{patient.user['id']}").status_code == 403


def test_caregiver_without_relationship_is_denied(patient, caregiver):
    assert caregiver.client.get(f"/api/patients/{patient.user['id']}/appointments").status_code == 403


def test_caregiver_consent_is_scoped(patient, caregiver):
    _symptom(patient)
    link_caregiver(patient, caregiver, scopes=["appointments"])

    appointments = caregiver.client.get(f"/api/patients/{patient.user['id']}/appointments")
    assert appointments.status_code == 200

    # Symptoms were not granted, so the same caregiver cannot read them.
    symptoms = caregiver.client.get(f"/api/patients/{patient.user['id']}/symptoms")
    assert symptoms.status_code == 403


def test_caregiver_cannot_write_clinical_entries(patient, caregiver):
    link_caregiver(patient, caregiver, scopes=["appointments", "symptoms", "tasks"])
    response = caregiver.client.post(
        f"/api/patients/{patient.user['id']}/symptoms",
        json={"name": "Nausea", "severity": 3, "onset_at": "2027-01-03T08:00:00Z"},
        headers=caregiver.headers,
    )
    assert response.status_code == 403


def test_caregiver_cannot_edit_appointments(patient, caregiver):
    link_caregiver(patient, caregiver, scopes=["appointments"])
    created = patient.client.post(
        f"/api/patients/{patient.user['id']}/appointments",
        json={"title": "Infusion", "starts_at": "2027-02-01T09:00:00Z"},
        headers=patient.headers,
    )
    assert created.status_code == 201, created.text
    appointment_id = created.json()["id"]
    response = caregiver.client.patch(
        f"/api/patients/{patient.user['id']}/appointments/{appointment_id}",
        json={"title": "Changed"},
        headers=caregiver.headers,
    )
    assert response.status_code == 403


def test_revoking_consent_blocks_access_immediately(patient, caregiver):
    link_caregiver(patient, caregiver, scopes=["appointments"])
    assert caregiver.client.get(f"/api/patients/{patient.user['id']}/appointments").status_code == 200

    revoke = patient.client.patch(
        f"/api/patients/{patient.user['id']}/caregivers",
        json={},
        headers=patient.headers,
    )
    # The dedicated consent endpoint is used instead of the list endpoint.
    assert revoke.status_code in (404, 405)

    relationships = patient.client.get(f"/api/patients/{patient.user['id']}/caregivers")
    relationship_id = relationships.json()[0]["id"]
    consent = patient.client.patch(
        f"/api/caregivers/{relationship_id}/consent",
        json={"scope": "appointments", "granted": False},
        headers=patient.headers,
    )
    assert consent.status_code == 200, consent.text
    assert caregiver.client.get(f"/api/patients/{patient.user['id']}/appointments").status_code == 403


def test_revoked_relationship_blocks_everything(patient, caregiver):
    relationship_id = link_caregiver(patient, caregiver, scopes=["appointments", "tasks"])
    assert patient.client.post(
        f"/api/caregivers/{relationship_id}/revoke", headers=patient.headers
    ).status_code == 200
    assert caregiver.client.get(f"/api/patients/{patient.user['id']}/appointments").status_code == 403
    assert caregiver.client.get("/api/caregivers/patients").json() == []
