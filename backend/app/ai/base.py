"""Provider contract for the AI Care Explainer."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


class ProviderError(RuntimeError):
    """Raised when a live provider cannot be reached or returns unusable output."""


@dataclass
class ExplainRequest:
    instruction_title: str
    source_text: str
    language: str = "en"


@dataclass
class ProviderResult:
    output: dict[str, Any]
    provider: str
    model: str | None
    mode: str  # "live" | "demo"
    raw_text: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)


class ExplainerProvider(Protocol):
    name: str

    def explain(self, request: ExplainRequest) -> ProviderResult:  # pragma: no cover - protocol
        ...
