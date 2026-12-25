"""AI Care Explainer: demo mode, provider failures, and safety validation."""
from __future__ import annotations

import pytest
from sqlalchemy import select

from app.ai import safety, service as ai_service
from app.ai.base import ProviderError, ProviderResult
from app.db import SessionLocal
from app.models import AIExplanation, CareInstruction, User

INSTRUCTION = (
    "Take Ondansetron 8 mg by mouth every 12 hours as needed for nausea. "
    "Check your temperature at 08:00 and 20:00 each day. "
    "If your temperature is 38.0 C or higher, contact the oncology day unit immediately. "
    "Follow the plan discussed at your last visit."
)


def _instruction(assigned_pair) -> str:
    patient, clinician = assigned_pair
    response = clinician.client.post(
        f"/api/patients/{patient.user['id']}/instructions",
        json={"title": "Cycle 3 instructions", "body_text": INSTRUCTION, "language": "en"},
        headers=clinician.headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_only_assigned_clinician_can_write_instructions(assigned_pair, patient):
    patient_user, clinician = assigned_pair
    forbidden = patient.client.post(
        f"/api/patients/{patient_user.user['id']}/instructions",
        json={"title": "Self written", "body_text": "Take 1 tablet."},
        headers=patient.headers,
    )
    assert forbidden.status_code == 403


def test_demo_explanation_is_labelled_and_preserves_critical_details(assigned_pair):
    patient, _ = assigned_pair
    instruction_id = _instruction(assigned_pair)

    response = patient.client.post(
        f"/api/instructions/{instruction_id}/explain", json={"language": "en"}, headers=patient.headers
    )
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["mode"] == "demo"
    assert body["provider"] == "demo"
    assert body["status"] == "ok"
    output = body["output"]
    assert output["ai_generated"] is True
    assert output["source_text"] == INSTRUCTION
    assert output["disclaimer"]
    assert output["mock_notice"]
    assert output["contact_care_team"] is True

    combined = " ".join(
        [output["summary"]]
        + [item["text"] for item in output["checklist"]]
        + [term["term"] for term in output["plain_language_terms"]]
    )
    for token in ("8 mg", "08:00", "20:00", "38.0"):
        assert token in combined, token


def test_arabic_explanation_uses_arabic_disclaimer(assigned_pair):
    patient, _ = assigned_pair
    instruction_id = _instruction(assigned_pair)
    response = patient.client.post(
        f"/api/instructions/{instruction_id}/explain", json={"language": "ar"}, headers=patient.headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["language"] == "ar"
    assert "الذكاء الاصطناعي" in body["output"]["disclaimer"]


def test_unclear_source_is_flagged_as_unclear(assigned_pair):
    patient, _ = assigned_pair
    instruction_id = _instruction(assigned_pair)
    body = patient.client.post(
        f"/api/instructions/{instruction_id}/explain", json={"language": "en"}, headers=patient.headers
    ).json()
    texts = " ".join(item["text"] for item in body["output"]["unclear_statements"])
    assert "plan discussed" in texts.lower()


def test_validation_flags_fabricated_dosage_and_prescription():
    output = {
        "summary": "You should take 12 mg of Ondansetron twice a day.",
        "plain_language_terms": [],
        "checklist": [{"text": "Take 12 mg of Ondansetron", "source_sentence": "Take 12 mg"}],
        "unclear_statements": [],
        "questions_for_care_team": [],
        "contact_care_team": True,
        "ai_generated": True,
        "source_text": INSTRUCTION,
    }
    flags = safety.validate_output(INSTRUCTION, output)
    codes = {flag["code"] for flag in flags}
    assert "fabricated_dosage" in codes
    assert "prescription_language" in codes
    assert safety.status_for(flags) == "needs_review"


def test_validation_flags_diagnosis_and_dosage_change():
    output = {
        "summary": "You likely have an infection. Decrease your dose of Ondansetron.",
        "plain_language_terms": [],
        "checklist": [],
        "unclear_statements": [],
        "questions_for_care_team": [],
        "contact_care_team": True,
        "ai_generated": True,
        "source_text": INSTRUCTION,
    }
    codes = {flag["code"] for flag in safety.validate_output(INSTRUCTION, output)}
    assert "diagnosis_language" in codes
    assert "dosage_change_language" in codes


def test_validation_flags_clinician_approval_claims():
    output = {
        "summary": "Reviewed by your oncologist. Take Ondansetron 8 mg every 12 hours.",
        "plain_language_terms": [],
        "checklist": [],
        "unclear_statements": [],
        "questions_for_care_team": [],
        "contact_care_team": True,
        "ai_generated": True,
        "source_text": INSTRUCTION,
    }
    codes = {flag["code"] for flag in safety.validate_output(INSTRUCTION, output)}
    assert "clinician_approval_implication" in codes


def test_missing_emergency_context_is_flagged_when_model_adds_it():
    source = "Take Ondansetron 8 mg every 12 hours as needed."
    output = {
        "summary": "This is a medical emergency. Go to the emergency room now.",
        "plain_language_terms": [],
        "checklist": [],
        "unclear_statements": [],
        "questions_for_care_team": [],
        "contact_care_team": True,
        "ai_generated": True,
        "source_text": source,
    }
    codes = {flag["code"] for flag in safety.validate_output(source, output)}
    assert "emergency_classification" in codes


class _FabricatingProvider:
    name = "stub"
    model = "stub-1"
    mode = "live"

    def explain(self, request):  # noqa: ANN001
        return ProviderResult(
            output={
                "summary": "You likely have an infection. Take 12 mg of Ondansetron now.",
                "plain_language_terms": [],
                "checklist": [{"text": "Take 12 mg of Ondansetron", "source_sentence": "n/a"}],
                "unclear_statements": [],
                "questions_for_care_team": [],
                "contact_care_team": True,
            },
            provider=self.name,
            model=self.model,
            mode=self.mode,
        )


class _FailingProvider:
    name = "stub"
    model = "stub-1"
    mode = "live"

    def explain(self, request):  # noqa: ANN001
        raise ProviderError("network unreachable")


def test_unsafe_model_output_is_stored_as_needs_review(assigned_pair):
    patient, _ = assigned_pair
    instruction_id = _instruction(assigned_pair)

    with SessionLocal() as db:
        instruction = db.get(CareInstruction, instruction_id)
        actor = db.get(User, patient.user["id"])
        record = ai_service.explain_instruction(
            db, actor=actor, instruction=instruction, language="en", provider=_FabricatingProvider()
        )
    assert record.status == "needs_review"
    codes = {flag["code"] for flag in record.safety_flags}
    assert "fabricated_dosage" in codes
    assert "diagnosis_language" in codes


def test_provider_failure_returns_502_and_records_the_failure(assigned_pair, monkeypatch):
    patient, _ = assigned_pair
    instruction_id = _instruction(assigned_pair)
    monkeypatch.setattr(ai_service, "get_provider", lambda: _FailingProvider())

    response = patient.client.post(
        f"/api/instructions/{instruction_id}/explain", json={"language": "en"}, headers=patient.headers
    )
    assert response.status_code == 502
    assert "original instructions are unchanged" in response.json()["detail"]

    with SessionLocal() as db:
        failures = db.scalars(
            select(AIExplanation).where(
                AIExplanation.instruction_id == instruction_id, AIExplanation.status == "error"
            )
        ).all()
    assert len(failures) == 1
    assert "unreachable" in failures[0].output["error"]


def test_ai_status_reports_demo_mode(patient):
    response = patient.client.get("/api/ai/status")
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "demo"
    assert "deterministic" in body["notice"].lower()
