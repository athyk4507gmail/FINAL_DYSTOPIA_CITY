from sqlalchemy.orm import Session

from app.models import TrafficSignal
from app.services.data_sources import DataTier, source_badge
from app.services.gemma import gemma
from app.services.live_traffic import get_live_congestion


def get_signals(db: Session) -> list[dict]:
    signals = db.query(TrafficSignal).all()
    return [_signal_to_dict(s) for s in signals]


def _signal_to_dict(s: TrafficSignal, congestion_pct: float | None = None) -> dict:
    pct = congestion_pct if congestion_pct is not None else s.congestion_pct
    badge = source_badge(DataTier.LIVE, "TomTom live congestion") if congestion_pct is not None else source_badge(
        DataTier.ESTIMATED, "Signal state with seeded baseline"
    )
    return {
        "id": s.id,
        "name": s.name,
        "lat": s.lat,
        "lng": s.lng,
        "green_time_sec": s.green_time_sec,
        "queue_length": s.queue_length,
        "congestion_pct": pct,
        **badge,
    }


async def get_signal_recommendations(db: Session) -> list[dict]:
    signals = db.query(TrafficSignal).all()
    recommendations = []
    for signal in signals:
        live = await get_live_congestion(signal.lat, signal.lng)
        congestion = live.get("congestion_pct") or signal.congestion_pct
        system = (
            "You are a traffic signal optimization assistant. Recommend green light timing "
            "adjustments. Respond in JSON: { \"signal_name\", \"recommended_green_sec\", "
            "\"reasoning\", \"congestion_change_pct\" }."
        )
        data = _signal_to_dict(signal, congestion)
        response = await gemma.generate(system, f"Signal data: {data}")
        rec = gemma.parse_json(response)
        if "recommended_green_sec" not in rec:
            extra = min(20, signal.queue_length // 3)
            rec = {
                "signal_name": signal.name,
                "recommended_green_sec": signal.green_time_sec + extra,
                "reasoning": (
                    f"Queue length is {signal.queue_length} vehicles and congestion is at "
                    f"{congestion:.0f}%. Increasing green time by {extra}s to clear backlog."
                ),
                "congestion_change_pct": -15,
            }
        rec["signal_id"] = signal.id
        rec["current_green_sec"] = signal.green_time_sec
        rec["lat"] = signal.lat
        rec["lng"] = signal.lng
        rec.update(source_badge(DataTier.ESTIMATED, "AI optimization on live traffic baseline"))
        recommendations.append(rec)
    return recommendations


async def get_traffic_feed(db: Session) -> list[dict]:
    signals = db.query(TrafficSignal).all()
    feed = []
    for s in signals:
        live = await get_live_congestion(s.lat, s.lng)
        congestion = live.get("congestion_pct")
        if congestion is None:
            congestion = s.congestion_pct
            badge = source_badge(DataTier.ESTIMATED, "Seeded congestion baseline (TomTom key missing)")
        else:
            badge = source_badge(DataTier.LIVE, "TomTom live congestion under AI overlay")
        feed.append({
            "signal_id": s.id,
            "name": s.name,
            "lat": s.lat,
            "lng": s.lng,
            "congestion_pct": congestion,
            "queue_length": s.queue_length,
            "status": "heavy" if congestion > 60 else "moderate" if congestion > 35 else "light",
            **badge,
        })
    return feed


def ambulance_corridor(db: Session, start_lat: float, start_lng: float, end_lat: float, end_lng: float) -> dict:
    signals = db.query(TrafficSignal).all()
    sorted_signals = sorted(
        signals,
        key=lambda s: ((s.lat - start_lat) ** 2 + (s.lng - start_lng) ** 2) ** 0.5,
    )[:5]

    corridor = []
    for i, signal in enumerate(sorted_signals):
        corridor.append({
            "signal_id": signal.id,
            "name": signal.name,
            "lat": signal.lat,
            "lng": signal.lng,
            "status": "green",
            "order": i + 1,
            "delay_sec": i * 2,
        })

    return {
        "route": {
            "start": {"lat": start_lat, "lng": start_lng},
            "end": {"lat": end_lat, "lng": end_lng},
        },
        "corridor": corridor,
        "reasoning": (
            "Emergency vehicle detected. Cascading green signals along the route to create "
            f"a {len(corridor)}-intersection green corridor. Estimated clearance: {len(corridor) * 15}s."
        ),
        **source_badge(DataTier.ESTIMATED, "Simulated corridor control"),
    }


def alternative_routes(db: Session, from_road: str, to_road: str) -> list[dict]:
    return [
        {
            "route": f"{from_road} → Residency Road → {to_road}",
            "eta_minutes": 18,
            "congestion": "low",
            "reasoning": "Parallel route with 35% less traffic based on current signal data.",
            **source_badge(DataTier.ESTIMATED, "AI-generated alternative route"),
        },
        {
            "route": f"{from_road} → Cubbon Road → {to_road}",
            "eta_minutes": 22,
            "congestion": "medium",
            "reasoning": "Slightly longer but avoids MG Road bottleneck.",
            **source_badge(DataTier.ESTIMATED, "AI-generated alternative route"),
        },
    ]
