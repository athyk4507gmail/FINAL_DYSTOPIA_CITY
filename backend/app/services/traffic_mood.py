from datetime import datetime

from sqlalchemy.orm import Session

from app.config import settings
from app.models import TrafficEvent
from app.services.data_sources import DataTier, source_badge
from app.services.events_scraper import fetch_all_event_signals
from app.services.gemma import gemma
from app.services.weather import get_live_weather

_predict_cache: dict = {"timestamp": None, "data": []}

TRAFFIC_MOOD_PROMPT = """You are a traffic forecasting assistant. Given the following list of upcoming
local events, news, and social signals, predict which roads will experience
traffic surges, how many hours in advance the surge will begin, and the
expected severity (low/medium/high). Explain your reasoning briefly.
Respond in JSON: { "predictions": [ { "road", "severity", "hours_before_surge", "reasoning" } ] }."""


async def get_cached_predictions(db: Session) -> list[dict]:
    global _predict_cache
    if _predict_cache.get("data"):
        return _predict_cache["data"]
    return await predict_surges(db)


async def get_events(db: Session) -> list[dict]:
    db_events = [_event_to_dict(e) for e in db.query(TrafficEvent).order_by(TrafficEvent.event_time).all()]
    try:
        scraped = await fetch_all_event_signals(settings.demo_city_name)
        seen_titles = {e["title"] for e in db_events}
        for i, item in enumerate(scraped):
            if item["title"] not in seen_titles:
                item["id"] = -(i + 1)
                db_events.append(item)
    except Exception:
        pass
    return db_events


def _event_to_dict(e: TrafficEvent) -> dict:
    return {
        "id": e.id,
        "title": e.title,
        "event_type": e.event_type,
        "location": e.location,
        "lat": e.lat,
        "lng": e.lng,
        "event_time": e.event_time.isoformat(),
        "crowd_size": e.crowd_size,
        "affected_roads": e.affected_roads,
        "predicted_severity": e.predicted_severity,
        "hours_before_surge": e.hours_before_surge,
        "reasoning": e.reasoning,
        **source_badge(DataTier.REPORTED, "Real event/news listing anchor"),
    }


async def predict_surges(db: Session) -> list[dict]:
    events = await get_events(db)
    weather = await get_live_weather(12.9716, 77.5946)
    rain_signal = ""
    if weather.get("condition") in ("Rain", "Drizzle", "Thunderstorm"):
        rain_signal = f" Live weather: {weather['condition']}, rain {weather.get('rain_next_hour_mm', 0)}mm/h."
    elif weather.get("rain_next_hour_mm", 0) > 2:
        rain_signal = f" Rain forecast: {weather['rain_next_hour_mm']}mm in next hour."

    prompt = f"Signals: {events}.{rain_signal}"
    response = await gemma.generate(TRAFFIC_MOOD_PROMPT, prompt)
    result = gemma.parse_json(response)
    predictions = result.get("predictions", [])

    db_events = db.query(TrafficEvent).all()
    for event in db_events:
        for pred in predictions:
            if pred.get("road") in (event.affected_roads or []):
                event.predicted_severity = pred.get("severity", event.predicted_severity)
                event.hours_before_surge = pred.get("hours_before_surge", event.hours_before_surge)
                event.reasoning = pred.get("reasoning", "")
    db.commit()

    global _predict_cache
    if predictions:
        for pred in predictions:
            pred.update(source_badge(DataTier.ESTIMATED, "AI forecast from live event + weather signals"))
        _predict_cache = {
            "timestamp": datetime.now(),
            "data": predictions
        }
        return predictions

    fallback_preds = [
        {
            "road": (e.get("affected_roads") or [e.get("location", "Unknown")])[0] if isinstance(e, dict) else (e.affected_roads[0] if e.affected_roads else e.location),
            "severity": e.get("predicted_severity") if isinstance(e, dict) else e.predicted_severity,
            "hours_before_surge": e.get("hours_before_surge") if isinstance(e, dict) else e.hours_before_surge,
            "reasoning": (
                f"{e.get('title') if isinstance(e, dict) else e.title} — "
                f"{'rain surge risk' if rain_signal else 'expected traffic impact'}."
            ),
            "event_id": e.get("id") if isinstance(e, dict) else e.id,
            "lat": e.get("lat") if isinstance(e, dict) else e.lat,
            "lng": e.get("lng") if isinstance(e, dict) else e.lng,
            **source_badge(DataTier.ESTIMATED, "AI forecast from reported event + weather signals"),
        }
        for e in events[:8]
    ]
    _predict_cache = {
        "timestamp": datetime.now(),
        "data": fallback_preds
    }
    return fallback_preds


async def trigger_event(db: Session, event_id: int) -> dict:
    event = db.query(TrafficEvent).filter(TrafficEvent.id == event_id).first()
    if not event:
        return {"error": "Event not found"}
    predictions = await predict_surges(db)
    event_preds = [p for p in predictions if p.get("event_id") == event_id or p.get("road") in event.affected_roads]
    return {
        "event": _event_to_dict(event),
        "predictions": event_preds,
        "simulation": {
            "status": "active",
            "cars_building": True,
            "affected_roads": event.affected_roads,
            "severity": event.predicted_severity,
            "started_at": datetime.utcnow().isoformat(),
        },
    }
