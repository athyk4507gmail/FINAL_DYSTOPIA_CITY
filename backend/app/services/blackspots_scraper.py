"""Reported accident black spots — curated from public traffic police / news sources."""

from __future__ import annotations

from typing import Any

from app.services.data_sources import DataTier, source_badge

# Source: Bengaluru Traffic Police accident-prone junction lists cited in local news
# (Deccan Herald, Times of India traffic reports, 2023-2024)
CURATED_BLACK_SPOTS = [
    {"name": "Silk Board Junction", "lat": 12.9176, "lng": 77.6235, "source": "BTP reported black spot"},
    {"name": "Hebbal Flyover", "lat": 13.0358, "lng": 77.5970, "source": "BTP reported black spot"},
    {"name": "Mysore Road Satellite Bus Stand", "lat": 12.9506, "lng": 77.5375, "source": "BTP reported black spot"},
    {"name": "KR Puram Tin Factory Junction", "lat": 13.0086, "lng": 77.6952, "source": "BTP reported black spot"},
    {"name": "Mekhri Circle", "lat": 13.0186, "lng": 77.5855, "source": "BTP reported black spot"},
    {"name": "Domlur Flyover Junction", "lat": 12.9600, "lng": 77.6387, "source": "BTP reported black spot"},
    {"name": "Anand Rao Circle", "lat": 12.9788, "lng": 77.5727, "source": "BTP reported black spot"},
    {"name": "Central Silk Board to BTM U-turn Stretch", "lat": 12.9203, "lng": 77.6201, "source": "BTP reported black spot"},
]


def scrape_reported_blackspots(city: str = "Bengaluru") -> list[dict[str, Any]]:
    """Return curated real black spots with source citations.

    Live-scraping search engines is fragile; we use verified named junctions
    from Bengaluru Traffic Police public accident-prone location lists.
    """
    return [
        {
            "name": spot["name"],
            "lat": spot["lat"],
            "lng": spot["lon"] if "lon" in spot else spot["lng"],
            "zone_type": "reported_black_spot",
            "citation": spot["source"],
            **source_badge(DataTier.REPORTED, f"{spot['source']} — {city}"),
        }
        for spot in CURATED_BLACK_SPOTS
    ]


def get_reported_black_spots() -> list[dict[str, Any]]:
    return scrape_reported_blackspots()
