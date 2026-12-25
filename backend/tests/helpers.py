"""Helpers shared by tests (kept out of conftest so importing them has no side effects)."""
from __future__ import annotations


def link_caregiver(patient, caregiver, scopes=("appointments", "tasks")) -> str:
    """Invite and accept a caregiver; return the relationship id."""
    invite = patient.client.post(
        f"/api/patients/{patient.user['id']}/caregivers/invite",
        json={"email": caregiver.email, "relationship_label": "Test relation", "scopes": list(scopes)},
        headers=patient.headers,
    )
    assert invite.status_code == 201, invite.text
    relationship_id = invite.json()["id"]
    accept = caregiver.client.post(
        f"/api/caregivers/invitations/{relationship_id}/accept", headers=caregiver.headers
    )
    assert accept.status_code == 200, accept.text
    return relationship_id


def symptom(patient, name="Fatigue", severity=4, onset="2027-01-03T08:00:00Z", pattern="continuous"):
    response = patient.client.post(
        f"/api/patients/{patient.user['id']}/symptoms",
        json={"name": name, "severity": severity, "onset_at": onset, "pattern": pattern},
        headers=patient.headers,
    )
    assert response.status_code == 201, response.text
    return response.json()
