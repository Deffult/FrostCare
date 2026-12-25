"""Weather provider abstraction.

Weather is used only for practical preparation: clothing, travel and timing.
No temperature value is ever treated as a clinical signal.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

import httpx
from sqlalchemy.orm import Session

from ..config import settings
from ..models import WeatherSnapshot
from ..utils import utcnow

# WMO weather interpretation codes, as published by Open-Meteo.
WMO: dict[int, tuple[str, str]] = {
    0: ("Clear sky", "سماء صافية"),
    1: ("Mainly clear", "صافٍ إلى حد كبير"),
    2: ("Partly cloudy", "غائم جزئيًا"),
    3: ("Overcast", "غائم تمامًا"),
    45: ("Fog", "ضباب"),
    48: ("Depositing rime fog", "ضباب متجمد"),
    51: ("Light drizzle", "رذاذ خفيف"),
    53: ("Moderate drizzle", "رذاذ متوسط"),
    55: ("Dense drizzle", "رذاذ كثيف"),
    56: ("Light freezing drizzle", "رذاذ متجمد خفيف"),
    57: ("Dense freezing drizzle", "رذاذ متجمد كثيف"),
    61: ("Slight rain", "مطر خفيف"),
    63: ("Moderate rain", "مطر متوسط"),
    65: ("Heavy rain", "مطر غزير"),
    66: ("Light freezing rain", "مطر متجمد خفيف"),
    67: ("Heavy freezing rain", "مطر متجمد غزير"),
    71: ("Slight snow", "ثلج خفيف"),
    73: ("Moderate snow", "ثلج متوسط"),
    75: ("Heavy snow", "ثلج كثيف"),
    77: ("Snow grains", "حبيبات ثلج"),
    80: ("Slight rain showers", "زخات مطر خفيفة"),
    81: ("Moderate rain showers", "زخات مطر متوسطة"),
    82: ("Violent rain showers", "زخات مطر عنيفة"),
    85: ("Slight snow showers", "زخات ثلج خفيفة"),
    86: ("Heavy snow showers", "زخات ثلج كثيفة"),
    95: ("Thunderstorm", "عاصفة رعدية"),
    96: ("Thunderstorm with slight hail", "عاصفة رعدية مع برد خفيف"),
    99: ("Thunderstorm with heavy hail", "عاصفة رعدية مع برد كثيف"),
}

UNAVAILABLE_NOTICE = (
    "Live weather is not available right now. FrostCare will not estimate conditions; "
    "check a weather service before you travel."
)
UNAVAILABLE_NOTICE_AR = (
    "بيانات الطقس المباشرة غير متاحة الآن. لا يقوم FrostCare بتقدير الحالة الجوية؛ "
    "تحقق من خدمة طقس قبل السفر."
)


@dataclass
class WeatherResult:
    status: str  # ok | unavailable
    provider: str
    current: dict[str, Any] | None = None
    forecast: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    fetched_at: datetime = field(default_factory=utcnow)


class WeatherProvider(Protocol):
    name: str

    def fetch(self, latitude: float, longitude: float) -> WeatherResult:  # pragma: no cover - protocol
        ...


def _condition(code: int | None) -> tuple[str, str]:
    if code is None:
        return ("Unknown", "غير معروف")
    return WMO.get(int(code), ("Unknown", "غير معروف"))


class OpenMeteoProvider:
    """Open-Meteo: no API key, no account, explicit attribution required."""

    name = "open-meteo"

    def __init__(self, timeout: float | None = None) -> None:
        self.timeout = timeout or settings.weather_timeout_seconds

    def fetch(self, latitude: float, longitude: float) -> WeatherResult:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,wind_speed_10m,weather_code",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto",
            "forecast_days": 3,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.get("https://api.open-meteo.com/v1/forecast", params=params)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            return WeatherResult(
                status="unavailable",
                provider=self.name,
                error=f"weather provider error: {exc.__class__.__name__}",
            )

        current_raw = body.get("current") or {}
        code = current_raw.get("weather_code")
        condition_en, condition_ar = _condition(code)
        current = {
            "temperature_c": current_raw.get("temperature_2m"),
            "apparent_c": current_raw.get("apparent_temperature"),
            "humidity_pct": current_raw.get("relative_humidity_2m"),
            "precipitation_mm": current_raw.get("precipitation"),
            "wind_kph": current_raw.get("wind_speed_10m"),
            "code": code,
            "condition_en": condition_en,
            "condition_ar": condition_ar,
            "observed_at": current_raw.get("time"),
        }

        daily = body.get("daily") or {}
        forecast: list[dict[str, Any]] = []
        dates = daily.get("time") or []
        for index, date in enumerate(dates[:3]):
            day_code = (daily.get("weather_code") or [None] * 3)[index]
            day_en, day_ar = _condition(day_code)
            forecast.append(
                {
                    "date": date,
                    "min_c": (daily.get("temperature_2m_min") or [None] * 3)[index],
                    "max_c": (daily.get("temperature_2m_max") or [None] * 3)[index],
                    "precipitation_probability": (daily.get("precipitation_probability_max") or [None] * 3)[index],
                    "code": day_code,
                    "condition_en": day_en,
                    "condition_ar": day_ar,
                }
            )

        if current.get("temperature_c") is None:
            return WeatherResult(
                status="unavailable",
                provider=self.name,
                error="weather provider returned no current conditions",
            )
        return WeatherResult(status="ok", provider=self.name, current=current, forecast=forecast)


class DisabledWeatherProvider:
    name = "disabled"

    def fetch(self, latitude: float, longitude: float) -> WeatherResult:
        return WeatherResult(
            status="unavailable",
            provider=self.name,
            error="weather integration is disabled in this environment",
        )


def get_weather_provider() -> WeatherProvider:
    if settings.weather_provider == "open-meteo":
        return OpenMeteoProvider()
    return DisabledWeatherProvider()


def geocode(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Look up a city name. Returns an empty list when the service is unavailable."""
    if not query.strip():
        return []
    try:
        with httpx.Client(timeout=settings.weather_timeout_seconds) as client:
            response = client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": query.strip(), "count": limit, "language": "en", "format": "json"},
            )
            response.raise_for_status()
            body = response.json()
    except (httpx.HTTPError, ValueError):
        return []
    results = []
    for item in body.get("results") or []:
        results.append(
            {
                "label": ", ".join(
                    part for part in [item.get("name"), item.get("admin1"), item.get("country")] if part
                ),
                "latitude": item.get("latitude"),
                "longitude": item.get("longitude"),
            }
        )
    return results


def store_snapshot(
    db: Session,
    *,
    patient_user_id: str,
    location_label: str,
    latitude: float,
    longitude: float,
    result: WeatherResult,
) -> WeatherSnapshot:
    snapshot = WeatherSnapshot(
        patient_user_id=patient_user_id,
        location_label=location_label,
        latitude=latitude,
        longitude=longitude,
        provider=result.provider,
        status=result.status,
        payload={"current": result.current, "forecast": result.forecast},
        error=result.error,
        fetched_at=result.fetched_at,
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def to_payload(snapshot: WeatherSnapshot, language: str = "en", label_ar: str | None = None) -> dict[str, Any]:
    data = snapshot.payload or {}
    notice = None
    if snapshot.status != "ok":
        notice = UNAVAILABLE_NOTICE_AR if language == "ar" else UNAVAILABLE_NOTICE
    return {
        "status": snapshot.status,
        "location_label": snapshot.location_label,
        "location_label_ar": label_ar,
        "provider": snapshot.provider,
        "fetched_at": snapshot.fetched_at,
        "current": data.get("current"),
        "forecast": data.get("forecast") or [],
        "error": snapshot.error,
        "notice": notice,
    }
