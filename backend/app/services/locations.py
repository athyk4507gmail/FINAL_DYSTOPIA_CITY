"""Real ward/road boundaries via Overpass API with local JSON cache."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from app.config import settings
from app.services.canonical_locations import get_locations_payload
from app.services.data_sources import DataTier, source_badge

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "locations_cache.json"


def _overpass_query(city_name: str) -> str:
    return f"""
    [out:json][timeout:30];
    area["name"="{city_name}"]["boundary"="administrative"]->.searchArea;
    (
      relation["boundary"="administrative"]["admin_level"~"9|10"](area.searchArea);
      way["highway"~"primary|secondary|trunk"](area.searchArea);
    );
    out geom;
    """


def _parse_overpass_elements(elements: list[dict]) -> tuple[list[dict], list[dict]]:
    wards: list[dict] = []
    roads: list[dict] = []
    for item in elements:
        tags = item.get("tags", {})
        name = tags.get("name")
        geom = item.get("geometry", [])
        if not name or not geom:
            continue
        coords = [[p["lon"], p["lat"]] for p in geom]
        if item.get("type") == "relation":
            bounds = item.get("bounds", {})
            lat = (bounds.get("minlat", 0) + bounds.get("maxlat", 0)) / 2 if bounds else coords[0][1]
            lng = (bounds.get("minlon", 0) + bounds.get("maxlon", 0)) / 2 if bounds else coords[0][0]
            wards.append({
                "name": name,
                "lat": lat,
                "lng": lng,
                "geometry": bounds,
                "coordinates": coords,
            })
        elif item.get("type") == "way":
            roads.append({"name": name, "coordinates": coords})
    return wards, roads


def _load_cache(city_name: str) -> dict[str, Any] | None:
    if not CACHE_PATH.exists():
        return None
    try:
        data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        if data.get("city") == city_name and data.get("wards"):
            return data
    except (json.JSONDecodeError, OSError):
        pass
    return None


def _save_cache(payload: dict[str, Any]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


async def get_city_wards(city_name: str | None = None) -> list[dict]:
    """Pull real administrative boundaries; returns ward list with name + geometry."""
    city = city_name or settings.demo_city_name
    cached = _load_cache(city)
    if cached:
        return cached["wards"]

    query = _overpass_query(city)
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(OVERPASS_URL, data={"data": query})
            resp.raise_for_status()
            elements = resp.json().get("elements", [])
        wards, roads = _parse_overpass_elements(elements)
        if not wards:
            fallback = get_locations_payload(city)
            return fallback["wards"]

        payload = {
            "city": city,
            "wards": wards,
            "roads": roads,
            **source_badge(DataTier.LIVE, "OpenStreetMap Overpass API"),
        }
        _save_cache(payload)
        return wards
    except Exception:
        return get_locations_payload(city)["wards"]


async def get_city_locations(city_name: str | None = None) -> dict[str, Any]:
    """Full locations payload (wards + roads) with cache."""
    city = city_name or settings.demo_city_name
    cached = _load_cache(city)
    if cached:
        return {**cached, "cached": True, **source_badge(DataTier.LIVE, "OpenStreetMap Overpass (cached)")}

    wards = await get_city_wards(city)
    cached = _load_cache(city)
    if cached:
        return {**cached, "cached": True, **source_badge(DataTier.LIVE, "OpenStreetMap Overpass API")}
    return get_locations_payload(city)
