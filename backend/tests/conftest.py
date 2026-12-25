"""Test configuration: an isolated SQLite database, migrations applied once."""
from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

TMP_DB = Path(tempfile.gettempdir()) / f"frostcare-test-{uuid.uuid4().hex}.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TMP_DB}"
os.environ["TESTING"] = "true"
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["AI_PROVIDER"] = "demo"
os.environ["AI_API_KEY"] = ""
os.environ["WEATHER_PROVIDER"] = "disabled"
os.environ["LOGIN_RATE_LIMIT_MAX_ATTEMPTS"] = "5"

from app import migrate  # noqa: E402
from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

PASSWORD = "TestPassw0rd!"


@pytest.fixture(scope="session", autouse=True)
def _database():
    migrate.upgrade(os.environ["DATABASE_URL"])
    yield
    if TMP_DB.exists():
        TMP_DB.unlink()


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def user_factory():
    """Create a signed-in user with their own client (own cookie jar)."""
    clients: list[TestClient] = []

    def _make(role: str, email: str | None = None, language: str = "en") -> SimpleNamespace:
        email = email or f"{role}-{uuid.uuid4().hex[:10]}@frostcare-demo.app"
        c = TestClient(app)
        clients.append(c)
        response = c.post(
            "/api/auth/register",
            json={
                "email": email,
                "password": PASSWORD,
                "full_name": f"Test {role.title()} {uuid.uuid4().hex[:4]}",
                "role": role,
                "preferred_language": language,
            },
        )
        assert response.status_code == 201, response.text
        payload = response.json()
        return SimpleNamespace(
            client=c,
            headers={"X-CSRF-Token": payload["csrf_token"]},
            user=payload["user"],
            email=email,
            password=PASSWORD,
        )

    yield _make
    for c in clients:
        c.close()


@pytest.fixture()
def patient(user_factory):
    return user_factory("patient")


@pytest.fixture()
def caregiver(user_factory):
    return user_factory("caregiver")


@pytest.fixture()
def clinician(user_factory):
    return user_factory("clinician")


@pytest.fixture()
def assigned_pair(patient, clinician):
    """A clinician assigned to a patient."""
    response = clinician.client.post(
        "/api/clinician/assignments",
        json={"patient_email": patient.email},
        headers=clinician.headers,
    )
    assert response.status_code == 201, response.text
    return patient, clinician
