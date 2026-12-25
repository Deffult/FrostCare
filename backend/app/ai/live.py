"""Live model providers. Each returns the same JSON shape as the demo provider."""
from __future__ import annotations

import json
from typing import Any

import httpx

from .base import ExplainRequest, ProviderError, ProviderResult

SYSTEM_PROMPT = """You are a plain-language medical text simplifier inside a patient support app.

You receive text that a patient's own care team wrote. You have no other source.

Hard rules:
1. Never diagnose, never name a condition the text does not name, never interpret a test result.
2. Never prescribe, never suggest starting or stopping a medicine, never change a dose.
3. Never add an instruction that is not already in the text.
4. Never say or imply that a clinician reviewed or approved your output.
5. Never classify urgency. If the text says to seek urgent help, repeat it as the text's own instruction.
6. Copy medicine names, doses, times, dates and warnings exactly as written. Do not round or reformat.
7. If the text refers to something not included (an attachment, a protocol, "as needed"), list it under unclear_statements instead of guessing.
8. Write in the requested language only.

Return a single JSON object, no prose around it, with exactly these keys:
{
  "summary": "3-6 short sentences in plain language",
  "plain_language_terms": [{"term": "medical term from the text", "explanation": "plain explanation"}],
  "checklist": [{"text": "one action, taken from the text", "source_sentence": "the sentence it came from"}],
  "unclear_statements": [{"text": "the sentence", "reason": "what is missing"}],
  "questions_for_care_team": ["a question the patient could ask"],
  "contact_care_team": true
}"""

USER_TEMPLATE = """Instruction title: {title}
Target language: {language_name}

Text from the care team, between the markers:
<<<SOURCE
{source}
SOURCE>>>

Return only the JSON object."""


def _extract_json(raw: str) -> dict[str, Any]:
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ProviderError("The model did not return JSON.")
    try:
        parsed = json.loads(raw[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ProviderError(f"The model returned malformed JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ProviderError("The model did not return a JSON object.")
    return parsed


def _normalise(output: dict[str, Any]) -> dict[str, Any]:
    """Coerce model output into the shape the rest of the app expects."""
    def as_list(value: Any) -> list[Any]:
        return value if isinstance(value, list) else []

    return {
        "summary": str(output.get("summary", "")),
        "plain_language_terms": [
            {"term": str(t.get("term", "")), "explanation": str(t.get("explanation", ""))}
            for t in as_list(output.get("plain_language_terms"))
            if isinstance(t, dict)
        ],
        "checklist": [
            {
                "text": str(c.get("text", "")),
                "source_sentence": str(c.get("source_sentence", c.get("text", ""))),
            }
            for c in as_list(output.get("checklist"))
            if isinstance(c, dict)
        ],
        "unclear_statements": [
            {"text": str(u.get("text", "")), "reason": str(u.get("reason", ""))}
            for u in as_list(output.get("unclear_statements"))
            if isinstance(u, dict)
        ],
        "questions_for_care_team": [str(q) for q in as_list(output.get("questions_for_care_team"))],
        "contact_care_team": bool(output.get("contact_care_team", True)),
    }


class OpenAICompatibleProvider:
    name = "openai"

    def __init__(self, api_key: str, model: str, base_url: str | None = None, timeout: float = 25.0) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.timeout = timeout

    def explain(self, request: ExplainRequest) -> ProviderResult:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": USER_TEMPLATE.format(
                        title=request.instruction_title,
                        language_name="Arabic" if request.language == "ar" else "English",
                        source=request.source_text,
                    ),
                },
            ],
            "temperature": 0.2,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
        except httpx.HTTPError as exc:
            raise ProviderError(f"Could not reach the AI provider: {exc.__class__.__name__}") from exc
        if response.status_code >= 400:
            raise ProviderError(f"AI provider returned HTTP {response.status_code}.")
        body = response.json()
        try:
            raw = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("AI provider returned an unexpected response shape.") from exc
        return ProviderResult(
            output=_normalise(_extract_json(raw)),
            provider=self.name,
            model=self.model,
            mode="live",
            raw_text=raw,
        )


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str, model: str, timeout: float = 25.0) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def explain(self, request: ExplainRequest) -> ProviderResult:
        payload = {
            "model": self.model,
            "max_tokens": 1500,
            "temperature": 0.2,
            "system": SYSTEM_PROMPT,
            "messages": [
                {
                    "role": "user",
                    "content": USER_TEMPLATE.format(
                        title=request.instruction_title,
                        language_name="Arabic" if request.language == "ar" else "English",
                        source=request.source_text,
                    ),
                }
            ],
        }
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"}
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post("https://api.anthropic.com/v1/messages", json=payload, headers=headers)
        except httpx.HTTPError as exc:
            raise ProviderError(f"Could not reach the AI provider: {exc.__class__.__name__}") from exc
        if response.status_code >= 400:
            raise ProviderError(f"AI provider returned HTTP {response.status_code}.")
        body = response.json()
        try:
            raw = "".join(block.get("text", "") for block in body["content"])
        except (KeyError, TypeError) as exc:
            raise ProviderError("AI provider returned an unexpected response shape.") from exc
        return ProviderResult(
            output=_normalise(_extract_json(raw)),
            provider=self.name,
            model=self.model,
            mode="live",
            raw_text=raw,
        )


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout: float = 25.0) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def explain(self, request: ExplainRequest) -> ProviderResult:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": USER_TEMPLATE.format(
                                title=request.instruction_title,
                                language_name="Arabic" if request.language == "ar" else "English",
                                source=request.source_text,
                            )
                        }
                    ],
                }
            ],
            "generationConfig": {"temperature": 0.2},
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, json=payload, params={"key": self.api_key})
        except httpx.HTTPError as exc:
            raise ProviderError(f"Could not reach the AI provider: {exc.__class__.__name__}") from exc
        if response.status_code >= 400:
            raise ProviderError(f"AI provider returned HTTP {response.status_code}.")
        body = response.json()
        try:
            raw = body["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("AI provider returned an unexpected response shape.") from exc
        return ProviderResult(
            output=_normalise(_extract_json(raw)),
            provider=self.name,
            model=self.model,
            mode="live",
            raw_text=raw,
        )


DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-20241022",
    "gemini": "gemini-2.0-flash",
}


def build_live_provider(provider: str, api_key: str, model: str | None, base_url: str | None, timeout: float):
    model = model or DEFAULT_MODELS.get(provider, "")
    if provider == "anthropic":
        return AnthropicProvider(api_key=api_key, model=model, timeout=timeout)
    if provider == "gemini":
        return GeminiProvider(api_key=api_key, model=model, timeout=timeout)
    return OpenAICompatibleProvider(api_key=api_key, model=model, base_url=base_url, timeout=timeout)
