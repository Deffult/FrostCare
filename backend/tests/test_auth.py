"""Authentication, session and rate-limiting behaviour."""
from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.main import app

PASSWORD = "TestPassw0rd!"


def test_register_rejects_weak_password(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"weak-{uuid.uuid4().hex[:6]}@frostcare-demo.app",
            "password": "short",
            "full_name": "Weak Password",
            "role": "patient",
        },
    )
    assert response.status_code == 422
    assert "at least" in response.json()["detail"].lower()


def test_register_rejects_duplicate_email(client, patient):
    response = client.post(
        "/api/auth/register",
        json={
            "email": patient.email,
            "password": PASSWORD,
            "full_name": "Copy Cat",
            "role": "caregiver",
        },
    )
    assert response.status_code == 409


def test_login_and_me(client, patient):
    fresh = TestClient(app)
    response = fresh.post("/api/auth/login", json={"email": patient.email, "password": PASSWORD})
    assert response.status_code == 200
    assert response.json()["user"]["email"] == patient.email
    me = fresh.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["role"] == "patient"


def test_login_wrong_password_is_rejected(client, patient):
    fresh = TestClient(app)
    response = fresh.post("/api/auth/login", json={"email": patient.email, "password": "WrongPassw0rd!"})
    assert response.status_code == 401


def test_login_rate_limited_after_repeated_failures(user_factory):
    victim = user_factory("patient")
    fresh = TestClient(app)
    for _ in range(5):
        attempt = fresh.post("/api/auth/login", json={"email": victim.email, "password": "WrongPassw0rd!"})
        assert attempt.status_code == 401
    blocked = fresh.post("/api/auth/login", json={"email": victim.email, "password": "WrongPassw0rd!"})
    assert blocked.status_code == 429


def test_csrf_token_is_required_for_writes(patient):
    response = patient.client.post(
        f"/api/patients/{patient.user['id']}/symptoms",
        json={"name": "Fatigue", "severity": 3, "onset_at": "2027-01-02T09:00:00Z", "pattern": "continuous"},
    )
    assert response.status_code == 403
    assert "csrf" in response.json()["detail"].lower()


def test_logout_invalidates_session(patient):
    response = patient.client.post("/api/auth/logout", headers=patient.headers)
    assert response.status_code == 204
    assert patient.client.get("/api/auth/me").status_code == 401


def test_password_change_requires_current_password(patient):
    response = patient.client.post(
        "/api/auth/password",
        json={"current_password": "not-the-password", "new_password": "AnotherPassw0rd!"},
        headers=patient.headers,
    )
    assert response.status_code == 400
