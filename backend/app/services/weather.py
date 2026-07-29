"""Live weather via OpenWeatherMap current conditions API (15-minute cache)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import settings
from app.services.data_sources import DataTier, source_badge

OPENWEATHER_CURRENT_URL = "https://api.openweathermap.org/data/2.5/weather"

_weather_cache: dict[str, tuple[datetime, dict[str, Any]]] = {}


def _cache_key(lat: float, lon: float) -> str:
    return f"{lat:.4f},{lon:.4f}"


def _is_fresh(ts: datetime, minutes: int = 15) -> bool:
    return datetime.now(timezone.utc) - ts < timedelta(minutes=minutes)


async def get_live_weather(lat: float, lon: float) -> dict[str, Any]:
    """Fetch current weather for a ward coordinate. Cached 15 minutes."""
    now = datetime.now(timezone.utc)
    key = _cache_key(lat, lon)
    cached = _weather_cache.get(key)
    if cached and _is_fresh(cached[0]):
        payload = dict(cached[1])
        payload["cached"] = True
        return payload

    if not settings.openweather_api_key:
        return {
            "temp_c": None,
            "humidity": None,
            "rain_next_hour_mm": 0,
            "condition": None,
            "cached": False,
            **source_badge(DataTier.ESTIMATED, "OPENWEATHER_API_KEY not set"),
        }

    params = {
        "lat": lat,
        "lon": lon,
        "appid": settings.openweather_api_key,
        "units": "metric",
    }
    async with httpx.AsyncClient(timeout=5) as client:
        resp = await client.get(OPENWEATHER_CURRENT_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    payload = {
        "temp_c": data["main"]["temp"],
        "humidity": data["main"]["humidity"],
        "rain_next_hour_mm": data.get("rain", {}).get("1h", 0),
        "condition": data["weather"][0]["main"],
        "cached": False,
        **source_badge(DataTier.LIVE, "OpenWeatherMap current conditions"),
    }
    _weather_cache[key] = (now, payload)
    return payload
