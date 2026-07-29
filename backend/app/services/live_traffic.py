"""Live traffic congestion via TomTom Flow Segment API."""

from __future__ import annotations

from typing import Any

import httpx

from app.config import settings
from app.services.data_sources import DataTier, source_badge

TOMTOM_FLOW_URL = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"


async def get_live_congestion(lat: float, lon: float) -> dict[str, Any]:
    if not settings.tomtom_api_key:
        return {
            "current_speed": None,
            "free_flow_speed": None,
            "congestion_ratio": None,
            "congestion_pct": None,
            **source_badge(DataTier.ESTIMATED, "TOMTOM_API_KEY not set"),
        }

    params = {"point": f"{lat},{lon}", "key": settings.tomtom_api_key}
    async with httpx.AsyncClient(timeout=5) as client:
        resp = await client.get(TOMTOM_FLOW_URL, params=params)
        resp.raise_for_status()
        data = resp.json()["flowSegmentData"]

    current = data["currentSpeed"]
    free_flow = data["freeFlowSpeed"]
    ratio = 1 - (current / max(free_flow, 1))
    return {
        "current_speed": current,
        "free_flow_speed": free_flow,
        "congestion_ratio": round(ratio, 3),
        "congestion_pct": round(ratio * 100, 1),
        "lat": lat,
        "lng": lon,
        **source_badge(DataTier.LIVE, "TomTom Traffic Flow API"),
    }
