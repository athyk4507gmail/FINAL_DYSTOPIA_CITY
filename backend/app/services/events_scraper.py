"""Web scrapers for local events and traffic news alerts."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import quote

import feedparser
import httpx
from bs4 import BeautifulSoup

from app.config import settings
from app.services.data_sources import DataTier, source_badge

EVENTBRITE_BASE = "https://www.eventbrite.com/d/india--{city}/events/"
USER_AGENT = "Mozilla/5.0 (CityPulseAI/1.0; municipal demo)"


async def scrape_local_events(city: str | None = None) -> list[dict[str, Any]]:
    """Scrape public Eventbrite city listing for upcoming events."""
    city_slug = (city or settings.demo_city_name).lower().replace(" ", "-")
    url = EVENTBRITE_BASE.format(city=city_slug)
    headers = {"User-Agent": USER_AGENT}

    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

        events: list[dict[str, Any]] = []
        for card in soup.select("[data-testid='event-card'], .event-card, article"):
            title_el = card.select_one("h3, h2, [data-testid='event-title']")
            date_el = card.select_one("[data-testid='event-date'], time, .eds-event-card-content__sub-title")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            if len(title) < 3:
                continue
            events.append({
                "title": title,
                "date": date_el.get_text(strip=True) if date_el else None,
                "event_type": "event",
                "location": city or settings.demo_city_name,
                "lat": 12.9716,
                "lng": 77.5946,
                "event_time": datetime.now().isoformat(),
                "crowd_size": 3000,
                "affected_roads": [],
                "predicted_severity": "medium",
                "hours_before_surge": 2.0,
                **source_badge(DataTier.REPORTED, "Eventbrite public city listing"),
            })
            if len(events) >= 10:
                break
        return events
    except Exception:
        return []


async def scrape_local_news_traffic_alerts(city: str | None = None) -> list[dict[str, Any]]:
    """Scrape Google News RSS for traffic/roadwork/protest keywords."""
    city_name = city or settings.demo_city_name
    query = quote(f"{city_name} traffic OR roadwork OR protest")
    feed_url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"

    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
            resp = await client.get(feed_url, headers={"User-Agent": USER_AGENT})
            resp.raise_for_status()
            feed = feedparser.parse(resp.text)

        alerts = []
        for entry in feed.entries[:20]:
            title = getattr(entry, "title", "")
            if not title:
                continue
            haystack = title.lower()
            etype = "traffic"
            if "protest" in haystack:
                etype = "protest"
            elif "roadwork" in haystack or "construction" in haystack:
                etype = "roadwork"
            elif "rain" in haystack or "flood" in haystack:
                etype = "weather"

            alerts.append({
                "title": title,
                "published": getattr(entry, "published", ""),
                "link": getattr(entry, "link", ""),
                "event_type": etype,
                "location": city_name,
                "lat": 12.9716,
                "lng": 77.5946,
                "event_time": getattr(entry, "published", datetime.now().isoformat()),
                "crowd_size": 0 if etype in ("roadwork", "weather") else 1500,
                "affected_roads": [],
                "predicted_severity": "high" if etype == "protest" else "medium",
                "hours_before_surge": 3.0,
                **source_badge(DataTier.REPORTED, "Google News RSS traffic alerts"),
            })
        return alerts
    except Exception:
        return []


async def fetch_all_event_signals(city: str | None = None) -> list[dict[str, Any]]:
    """Combined events + news alerts for Traffic Mood predictor."""
    events = await scrape_local_events(city)
    alerts = await scrape_local_news_traffic_alerts(city)
    combined = events + alerts
    if combined:
        return combined[:25]

    from app.services.events_feed import fetch_reported_events
    return await fetch_reported_events(limit=8)
