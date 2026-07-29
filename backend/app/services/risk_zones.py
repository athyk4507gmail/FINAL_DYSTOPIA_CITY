from sqlalchemy.orm import Session

from app.models import RoadSegment
from app.services.blackspots_scraper import get_reported_black_spots
from app.services.data_sources import DataTier, source_badge
from app.services.gemma import gemma
from app.services.risk_model import calculate_risk_score


def get_risk_segments(db: Session, week: int = 4) -> list[dict]:
    blackspots = get_reported_black_spots()
    segments = (
        db.query(RoadSegment)
        .filter(RoadSegment.week_index == week)
        .order_by(RoadSegment.risk_score.desc())
        .all()
    )
    results = []
    for s in segments:
        seg = _segment_to_dict(s)
        if s.coordinates:
            mid = s.coordinates[len(s.coordinates) // 2]
            seg_lat, seg_lng = mid[1], mid[0]
            proximity = calculate_risk_score(seg_lat, seg_lng, blackspots)
            seg["proximity_risk"] = proximity
        results.append(seg)
    return results


def _segment_to_dict(s: RoadSegment) -> dict:
    return {
        "id": s.id,
        "name": s.name,
        "coordinates": s.coordinates,
        "hard_braking_events": s.hard_braking_events,
        "swerving_events": s.swerving_events,
        "speed_variance": s.speed_variance,
        "risk_score": s.risk_score,
        "accident_count": s.accident_count,
        "week_index": s.week_index,
        "zone_type": "ai_predicted",
        **source_badge(
            DataTier.ESTIMATED,
            "Synthetic behavior risk, calibrated higher near reported black spots",
        ),
    }


def get_timeline(db: Session) -> list[dict]:
    weeks = db.query(RoadSegment.week_index).distinct().order_by(RoadSegment.week_index).all()
    timeline = []
    for (week,) in weeks:
        segments = db.query(RoadSegment).filter(RoadSegment.week_index == week).all()
        high_risk = [s for s in segments if s.risk_score > 60]
        timeline.append({
            "week": week,
            "label": f"Week {week + 1}",
            "avg_risk": round(sum(s.risk_score for s in segments) / len(segments), 1) if segments else 0,
            "high_risk_count": len(high_risk),
            "accidents": sum(s.accident_count for s in segments),
            "segments": [_segment_to_dict(s) for s in segments],
        })
    return timeline


async def explain_zone(db: Session, segment_id: int) -> dict:
    segment = db.query(RoadSegment).filter(RoadSegment.id == segment_id).first()
    if not segment:
        return {"error": "Segment not found"}

    blackspots = get_reported_black_spots()
    prev_week = (
        db.query(RoadSegment)
        .filter(RoadSegment.name == segment.name, RoadSegment.week_index == max(0, segment.week_index - 1))
        .first()
    )
    braking_change = 0
    if prev_week and prev_week.hard_braking_events:
        braking_change = round(
            (segment.hard_braking_events - prev_week.hard_braking_events) / prev_week.hard_braking_events * 100
        )

    proximity_risk = 0
    if segment.coordinates:
        mid = segment.coordinates[len(segment.coordinates) // 2]
        proximity_risk = calculate_risk_score(mid[1], mid[0], blackspots)

    system = (
        "You are a traffic safety analyst. Explain why a road segment is flagged as accident-prone "
        "based on driving behavior data. Respond in JSON: { \"explanation\", \"risk_level\", \"recommendation\" }."
    )
    data = _segment_to_dict(segment)
    data["braking_change_pct"] = braking_change
    data["proximity_risk_to_black_spot"] = proximity_risk
    data["nearby_black_spots"] = [b["name"] for b in blackspots[:3]]
    prompt = f"Road segment data: {data}"
    response = await gemma.generate(system, prompt)
    result = gemma.parse_json(response)
    if "explanation" not in result:
        result = {
            "explanation": (
                f"{segment.name} shows a {braking_change}% change in hard-braking events over 2 weeks, "
                f"with proximity risk {proximity_risk}/100 to reported black spots. "
                f"Risk score: {segment.risk_score}/100."
            ),
            "risk_level": "high" if segment.risk_score > 70 else "medium" if segment.risk_score > 45 else "low",
            "recommendation": "Deploy speed calming measures and increase patrol frequency near black spots.",
        }
    result["segment"] = _segment_to_dict(segment)
    return result
