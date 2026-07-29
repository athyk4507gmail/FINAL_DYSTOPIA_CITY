"""Risk score calibration — proximity to real reported black spots."""

from __future__ import annotations

import math


def calculate_risk_score(
    segment_lat: float,
    segment_lon: float,
    blackspots: list[dict],
) -> float:
    """Higher score the closer a segment is to a real reported black spot."""
    if not blackspots:
        return 25.0

    min_distance = min(
        math.dist((segment_lat, segment_lon), (bs["lat"], bs["lng"]))
        for bs in blackspots
    )
    proximity_score = max(0, 100 - (min_distance * 1000))
    return round(min(95, proximity_score), 1)


def behavior_risk_from_proximity(
    segment_lat: float,
    segment_lon: float,
    blackspots: list[dict],
    week_index: int = 0,
) -> tuple[int, int, float, float]:
    """Derive synthetic driving-behavior metrics weighted by black-spot proximity."""
    base_risk = calculate_risk_score(segment_lat, segment_lon, blackspots)
    braking = int(8 + week_index * 6 + base_risk * 0.25)
    swerving = int(4 + week_index * 3 + base_risk * 0.18)
    variance = round(6 + week_index * 2.5 + base_risk * 0.08, 1)
    risk = min(95, base_risk + week_index * 5)
    return braking, swerving, variance, risk
