"""Startup bootstrap: prefetch live locations, GTFS, census into cache."""

from __future__ import annotations

import logging

from app.config import settings
from app.services.census import get_ward_population
from app.services.locations import get_city_locations
from app.services.transit import download_gtfs_feed

logger = logging.getLogger(__name__)


async def bootstrap_live_data() -> None:
    """Prefetch and cache live data sources once at startup."""
    city = settings.demo_city_name

    try:
        loc = await get_city_locations(city)
        logger.info("Locations bootstrap: %d wards, %d roads", len(loc.get("wards", [])), len(loc.get("roads", [])))
    except Exception as exc:
        logger.warning("Locations bootstrap failed: %s", exc)

    try:
        await get_ward_population(city=city)
        logger.info("Census bootstrap complete")
    except Exception as exc:
        logger.warning("Census bootstrap failed: %s", exc)

    if settings.gtfs_feed_url:
        try:
            gtfs = await download_gtfs_feed()
            logger.info("GTFS bootstrap: %d routes", len(gtfs.get("routes", [])))
        except Exception as exc:
            logger.warning("GTFS bootstrap failed: %s", exc)
