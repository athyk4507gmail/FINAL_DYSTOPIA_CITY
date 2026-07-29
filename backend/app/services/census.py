"""Ward population from data.gov.in census API with canonical fallback."""

from __future__ import annotations

from typing import Any

import httpx

from app.config import settings
from app.services.canonical_locations import get_canonical_wards
from app.services.data_sources import DataTier, source_badge

_census_cache: list[dict[str, Any]] | None = None


async def get_ward_population(state: str = "Karnataka", city: str | None = None) -> list[dict[str, Any]]:
    """Fetch census ward population from data.gov.in or fall back to canonical JSON."""
    global _census_cache
    if _census_cache:
        return _census_cache

    city_name = city or settings.demo_city_name
    api_key = settings.data_gov_in_api_key
    resource_id = settings.data_gov_in_resource_id

    if api_key and resource_id:
        url = f"https://api.data.gov.in/resource/{resource_id}"
        params = {"api-key": api_key, "format": "json", "limit": 100}
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                records = resp.json().get("records", [])
            if records:
                _census_cache = records
                return records
        except Exception:
            pass

    canonical = get_canonical_wards()
    _census_cache = [
        {
            "ward_name": w["name"],
            "population": w.get("population", 50000),
            "lat": w["lat"],
            "lng": w["lng"],
            **source_badge(
                DataTier.REPORTED,
                "Census 2011 ward anchors from bengaluru_canonical.json (set DATA_GOV_IN_API_KEY for live API)",
            ),
        }
        for w in canonical
    ]
    return _census_cache


def get_population_by_ward_name() -> dict[str, int]:
    """Sync lookup map for seeding."""
    canonical = get_canonical_wards()
    return {w["name"]: int(w.get("population", 50000)) for w in canonical}
