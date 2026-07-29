from datetime import date, datetime, timedelta
import random

from sqlalchemy.orm import Session

from app.models import (
    BusRoute,
    RoadSegment,
    TrafficEvent,
    TrafficSignal,
    Ward,
    WaterComplaint,
)
from app.services.blackspots_scraper import get_reported_black_spots
from app.services.canonical_locations import get_canonical_roads, get_canonical_wards, get_household_size
from app.services.census import get_population_by_ward_name
from app.services.risk_model import behavior_risk_from_proximity
from app.services.transit import get_gtfs_routes_for_seed

CANONICAL_WARDS = get_canonical_wards()
ROAD_NAMES = [road["name"] for road in get_canonical_roads()]
POPULATION_MAP = get_population_by_ward_name()
BLACK_SPOTS = get_reported_black_spots()
HOUSEHOLD_SIZE = get_household_size()  # Karnataka avg ~4.1 (Census 2011)


def _ward_polygon(lat: float, lng: float, size: float = 0.008) -> list:
    return [
        [lng - size, lat - size], [lng + size, lat - size],
        [lng + size, lat + size], [lng - size, lat + size],
        [lng - size, lat - size],
    ]


def _estimate_water_metrics(population: int, temp_c: float = 32.0) -> dict:
    """Formula-derived estimates from real population + temperature."""
    houses = max(1, int(population / HOUSEHOLD_SIZE))
    daily_litres = population * 0.45  # ~135 L/capita/month → ~0.45 L/capita/day municipal supply estimate
    temp_factor = 1.0 + max(0, (temp_c - 30) * 0.04)
    complaints = int(population / 8000 + max(0, temp_c - 32) * 1.5)
    leakage = int(complaints * 0.35)
    days_since = int(2 + (population / 50000) + max(0, temp_c - 33))
    return {
        "houses": houses,
        "tank_capacity_litres": round(daily_litres * 5 * temp_factor, 1),
        "available_water_litres": round(daily_litres * 3 * temp_factor * random.uniform(0.6, 1.0), 1),
        "avg_daily_consumption": round(daily_litres * temp_factor, 1),
        "complaints": complaints,
        "leakage_reports": leakage,
        "temperature_c": temp_c,
        "days_since": min(days_since, 10),
    }


def _seed_complaints(db: Session) -> None:
    complaint_types = ["no-supply", "low-pressure", "leakage", "contamination"]
    wards = db.query(Ward).limit(12).all()
    if not wards:
        return

    for i, ward in enumerate(wards * 2):
        ctype = complaint_types[i % len(complaint_types)]
        days_ago = random.randint(0, 14)
        db.add(WaterComplaint(
            ward_id=ward.id,
            type=ctype,
            description=f"Reported {ctype.replace('-', ' ')} issue in {ward.name}",
            status="open" if i % 3 else "resolved",
            created_at=datetime.now() - timedelta(days=days_ago, hours=random.randint(0, 12)),
        ))


def seed_database(db: Session) -> None:
    if db.query(Ward).count() > 0:
        if db.query(WaterComplaint).count() < 10:
            _seed_complaints(db)
            db.commit()
        return

    today = date.today()

    for ward_data in CANONICAL_WARDS:
        name = ward_data["name"]
        lat = ward_data["lat"]
        lng = ward_data["lng"]
        population = POPULATION_MAP.get(name, ward_data.get("population", 50000))
        metrics = _estimate_water_metrics(population)
        ward = Ward(
            name=name,
            population=population,
            houses=metrics["houses"],
            tank_capacity_litres=metrics["tank_capacity_litres"],
            available_water_litres=metrics["available_water_litres"],
            last_supply_date=today - timedelta(days=metrics["days_since"]),
            avg_daily_consumption=metrics["avg_daily_consumption"],
            complaints=metrics["complaints"],
            leakage_reports=metrics["leakage_reports"],
            temperature_c=metrics["temperature_c"],
            growth_rate_pct=round(1.5 + population / 100000, 2),
            lat=lat,
            lng=lng,
            polygon=_ward_polygon(lat, lng),
        )
        db.add(ward)

    db.flush()

    gtfs_routes = get_gtfs_routes_for_seed()
    for route in gtfs_routes:
        for slot in ["6AM", "8AM", "12PM", "6PM"]:
            delay = random.uniform(2, 18) if random.random() > 0.3 else random.uniform(0, 5)
            score = max(20, min(98, 100 - delay * 4 + random.uniform(-5, 5)))
            db.add(BusRoute(
                route_number=route["route_number"],
                name=route["name"],
                stops=route.get("stops", 20),
                avg_delay_minutes=round(delay, 1),
                trust_score=round(score, 1),
                time_slot=slot,
                citizen_reports_on_time=random.randint(20, 150),
                citizen_reports_late=random.randint(5, 80),
            ))

    for week in range(5):
        for j, road in enumerate(ROAD_NAMES):
            base_lat = 12.97 + (j % 5) * 0.01
            base_lng = 77.59 + (j // 5) * 0.02
            coords = [
                [base_lng, base_lat],
                [base_lng + 0.015, base_lat + 0.005],
            ]
            braking, swerving, variance, risk = behavior_risk_from_proximity(
                base_lat, base_lng, BLACK_SPOTS, week_index=week
            )
            accidents = 1 if week >= 3 and risk > 60 else 0
            db.add(RoadSegment(
                name=road,
                coordinates=coords,
                hard_braking_events=braking,
                swerving_events=swerving,
                speed_variance=variance,
                risk_score=risk,
                accident_count=accidents,
                week_index=week,
            ))

    signal_positions = [
        ("MG Road Junction", 12.975, 77.606),
        ("Brigade Circle", 12.972, 77.608),
        ("Cubbon Park Gate", 12.976, 77.593),
        ("Trinity Circle", 12.973, 77.617),
        ("Silk Board", 12.917, 77.623),
        ("Hebbal Flyover", 13.035, 77.597),
        ("Marathahalli Bridge", 12.959, 77.701),
        ("Electronic City Toll", 12.845, 77.665),
    ]
    for name, lat, lng in signal_positions:
        db.add(TrafficSignal(
            name=name,
            lat=lat,
            lng=lng,
            green_time_sec=random.randint(25, 55),
            queue_length=random.randint(5, 60),
            congestion_pct=random.uniform(15, 75),
        ))

    events = [
        ("IPL Match - Chinnaswamy Stadium", "sports", "MG Road", 12.978, 77.599, 19, 45000),
        ("Wedding Procession - Koramangala", "wedding", "Koramangala", 12.935, 77.624, 18, 800),
        ("School Annual Day - Indiranagar", "school", "100 Feet Road", 12.978, 77.641, 16, 2000),
        ("Farmers Protest - Town Hall", "protest", "KG Road", 12.977, 77.587, 17, 5000),
        ("Diwali Shopping Rush", "festival", "Commercial Street", 12.983, 77.608, 20, 30000),
        ("Heavy Rain Forecast", "weather", "Outer Ring Road", 12.950, 77.650, 14, 0),
    ]
    for title, etype, loc, lat, lng, hour, crowd in events:
        event_time = datetime.now().replace(hour=hour, minute=0, second=0)
        db.add(TrafficEvent(
            title=title,
            event_type=etype,
            location=loc,
            lat=lat,
            lng=lng,
            event_time=event_time,
            crowd_size=crowd,
            affected_roads=random.sample(ROAD_NAMES, k=min(3, len(ROAD_NAMES))),
            predicted_severity=random.choice(["low", "medium", "high"]),
            hours_before_surge=round(random.uniform(1, 4), 1),
        ))

    db.add(WaterComplaint(
        ward_id=1, type="low_pressure", description="No water for 3 days",
        status="open",
    ))

    _seed_complaints(db)
    db.commit()
