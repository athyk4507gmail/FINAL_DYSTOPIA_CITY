"""GTFS transit feed downloader and parser for real bus routes."""

from __future__ import annotations

import csv
import io
import zipfile
from typing import Any

import httpx

from app.config import settings
from app.services.data_sources import DataTier, source_badge

_gtfs_cache: dict[str, Any] | None = None


async def download_gtfs_feed(gtfs_url: str | None = None) -> dict[str, Any]:
    """Download and parse a static GTFS feed (routes, stops, stop_times)."""
    global _gtfs_cache
    if _gtfs_cache:
        return _gtfs_cache

    url = gtfs_url or settings.gtfs_feed_url
    if not url:
        return {"routes": [], "stops": [], "stop_times": [], "source": "none"}

    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        content = resp.content

    z = zipfile.ZipFile(io.BytesIO(content))
    routes = list(csv.DictReader(io.TextIOWrapper(z.open("routes.txt"), encoding="utf-8-sig")))
    stops = list(csv.DictReader(io.TextIOWrapper(z.open("stops.txt"), encoding="utf-8-sig")))
    stop_times = list(csv.DictReader(io.TextIOWrapper(z.open("stop_times.txt"), encoding="utf-8-sig")))

    _gtfs_cache = {"routes": routes, "stops": stops, "stop_times": stop_times}
    return _gtfs_cache


def get_gtfs_routes_for_seed() -> list[dict[str, Any]]:
    """Return parsed GTFS routes or canonical fallback for seeding."""
    if _gtfs_cache and _gtfs_cache.get("routes"):
        routes = []
        for r in _gtfs_cache["routes"][:12]:
            route_id = r.get("route_short_name") or r.get("route_id", "?")
            long_name = r.get("route_long_name") or r.get("route_short_name", "Unknown")
            routes.append({
                "route_number": str(route_id),
                "name": long_name,
                "stops": len([s for s in _gtfs_cache.get("stops", []) if s.get("stop_id")]),
                **source_badge(DataTier.REPORTED, "GTFS static feed route data"),
            })
        return routes

    from app.services.canonical_locations import get_canonical_roads
    fallback = [
        ("9", "Shivaji Nagar - Electronic City"),
        ("14", "Hebbal - Jayanagar"),
        ("22", "Whitefield - Majestic"),
        ("45", "Yelahanka - BTM Layout"),
        ("67", "Marathahalli - Kengeri"),
        ("101", "Airport - Silk Board"),
        ("201", "Indiranagar - Banashankari"),
        ("305", "Koramangala - Peenya"),
    ]
    return [
        {
            "route_number": num,
            "name": name,
            "stops": 20,
            **source_badge(DataTier.REPORTED, "Canonical BMTC route anchors (set GTFS_FEED_URL for live feed)"),
        }
        for num, name in fallback
    ]
