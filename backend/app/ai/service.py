"""Orchestration for the AI Care Explainer."""
from __future__ import annotations

import time
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AIExplanation, CareInstruction, User
from . import safety
from .base import ExplainRequest, ProviderError
from .demo import DemoExplainerProvider
from .live import build_live_provider


def provider_info() -> dict[str, Any]:
    if settings.ai_mode == "demo":
        return {"mode": "demo", "provider": "demo", "model": "rule-based-simplifier-v1"}
    provider = "openai" if settings.ai_provider in ("auto", "", None) else settings.ai_provider
    return {"mode": "live", "provider": provider, "model": settings.ai_model or "(provider default)"}


def get_provider():
    if settings.ai_mode == "demo":
        return DemoExplainerProvider()
    provider = "openai" if settings.ai_provider in ("auto", "", None) else settings.ai_provider
    return build_live_provider(
        provider=provider,
        api_key=settings.ai_api_key or "",
        model=settings.ai_model,
        base_url=settings.ai_base_url,
        timeout=settings.ai_timeout_seconds,
    )


def explain_instruction(
    db: Session,
    *,
    actor: User,
    instruction: CareInstruction,
    language: str,
    provider=None,
) -> AIExplanation:
    """Run the explainer and persist the result, including failures.

    A provider failure is recorded as a failed explanation and raised to the caller;
    we never substitute a demo answer for a live failure, because that would present
    mock output as a real model response.
    """
    active_provider = provider or get_provider()
    started = time.perf_counter()

    try:
        result = active_provider.explain(
            ExplainRequest(
                instruction_title=instruction.title,
                source_text=instruction.body_text,
                language=language,
            )
        )
    except ProviderError as exc:
        elapsed = int((time.perf_counter() - started) * 1000)
        record = AIExplanation(
            instruction_id=instruction.id,
            patient_user_id=instruction.patient_user_id,
            requested_by_user_id=actor.id,
            provider=getattr(active_provider, "name", "unknown"),
            model=getattr(active_provider, "model", None),
            mode=settings.ai_mode,
            language=language,
            status="error",
            output={"error": str(exc)},
            safety_flags=[],
            latency_ms=elapsed,
        )
        db.add(record)
        db.commit()
        raise

    elapsed = int((time.perf_counter() - started) * 1000)
    envelope = safety.apply_envelope(result.output, instruction.body_text, language, result.mode)
    flags = safety.validate_output(instruction.body_text, envelope)
    status = safety.status_for(flags)

    record = AIExplanation(
        instruction_id=instruction.id,
        patient_user_id=instruction.patient_user_id,
        requested_by_user_id=actor.id,
        provider=result.provider,
        model=result.model,
        mode=result.mode,
        language=language,
        status=status,
        output=envelope,
        safety_flags=flags,
        latency_ms=elapsed,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def latest_for_instruction(db: Session, instruction_id: str) -> AIExplanation | None:
    return db.scalar(
        select(AIExplanation)
        .where(AIExplanation.instruction_id == instruction_id)
        .order_by(desc(AIExplanation.created_at))
        .limit(1)
    )
