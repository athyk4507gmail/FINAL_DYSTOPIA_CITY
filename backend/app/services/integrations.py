from __future__ import annotations

from app.services.data_sources import DataTier, source_badge
from app.services.live_traffic import get_live_congestion
from app.services.locations import get_city_locations
from app.services.weather import get_live_weather


async def get_weather(lat: float, lng: float) -> dict:
    """Current + forecast-style payload for integrations router."""
    live = await get_live_weather(lat, lng)
    if live.get("temp_c") is None:
        return {
            "lat": lat,
            "lng": lng,
            "current": None,
            "forecast_48h": [],
            "cached": live.get("cached", False),
            **source_badge(DataTier.ESTIMATED, live.get("source_detail", "Weather unavailable")),
        }
    return {
        "lat": lat,
        "lng": lng,
        "current": {
            "temperature_c": live["temp_c"],
            "humidity_pct": live["humidity"],
            "rain_probability": min(1.0, live.get("rain_next_hour_mm", 0) / 10),
            "summary": live.get("condition"),
            "timestamp": None,
        },
        "forecast_48h": [],
        "cached": live.get("cached", False),
        "source_type": live.get("source_type"),
        "source_label": live.get("source_label"),
        "source_detail": live.get("source_detail"),
    }


get_city_locations = get_city_locations


async def get_live_traffic(lat: float, lng: float) -> dict:
    data = await get_live_congestion(lat, lng)
    return {
        "lat": lat,
        "lng": lng,
        "current_speed_kmh": data.get("current_speed"),
        "free_flow_speed_kmh": data.get("free_flow_speed"),
        "congestion_pct": data.get("congestion_pct"),
        "source_type": data.get("source_type"),
        "source_label": data.get("source_label"),
        "source_detail": data.get("source_detail"),
    }
