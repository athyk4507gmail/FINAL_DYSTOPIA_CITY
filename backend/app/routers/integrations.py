from fastapi import APIRouter

from app.config import settings
from app.services import integrations
from app.services.events_scraper import fetch_all_event_signals

router = APIRouter(prefix="/api/integrations", tags=["integrations"])


@router.get("/weather")
async def weather(lat: float, lng: float):
    return await integrations.get_weather(lat, lng)


@router.get("/locations")
async def locations(city: str | None = None):
    return await integrations.get_city_locations(city)


@router.get("/traffic")
async def traffic(lat: float, lng: float):
    return await integrations.get_live_traffic(lat, lng)


@router.get("/events")
async def events(city: str | None = None):
    return await fetch_all_event_signals(city or settings.demo_city_name)
