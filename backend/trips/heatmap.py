"""48-hour weather risk heatmap along the trip corridor."""
from datetime import datetime, timedelta, timezone

from . import weather
from .analysis import iso_utc
from .geo import cumulative_miles, haversine_miles, resample
from .risk import classify_rain, classify_snow, classify_wind

FORECAST_HOURS = 48        # the slider runs from now (hour 0) to now + 48 hours
MAX_CORRIDOR_POINTS = 180  # bounds weather lookups, and so API usage
MIN_SPACING_MILES = 3.0
OVERLAP_FRACTION = 0.5     # a point this close (x spacing) to an earlier route's point is skipped
MISSING = -1               # score for hours with no forecast data


def corridor_points(routes):
    """Evenly spaced (lng, lat) points along every route.

    Spacing grows with total route length so the point count stays under the
    budget. Where routes share a road, points are not duplicated.
    Returns (points, spacing_miles).
    """
    total = sum(cumulative_miles(route["coordinates"])[-1] for route in routes)
    spacing = max(MIN_SPACING_MILES, total / MAX_CORRIDOR_POINTS)
    min_gap = spacing * OVERLAP_FRACTION

    accepted = []
    for route in routes:
        # compare only against earlier routes, so each route keeps its own
        # evenly spaced points and both of its ends
        own = [
            candidate
            for candidate in resample(route["coordinates"], spacing)
            if all(haversine_miles(candidate, other) >= min_gap for other in accepted)
        ]
        accepted.extend(own)
    return accepted, spacing


def risk_score(sample, load_lb):
    """0-4 risk for one weather sample: the same rules as checkpoint risk."""
    return int(
        max(
            classify_wind(sample["wind_mph"], load_lb),
            classify_rain(sample["rain_in_hr"]),
            classify_snow(sample["snow_in_hr"]),
        )
    )


def build_heatmap(points, load_lb, now=None):
    """Risk score for every point and every hour from now to now + 48 h.

    `scores[h]` is 0-4 (Low to No Travel) for the hour `start + h`, or MISSING.
    """
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    start = now.replace(minute=0, second=0, microsecond=0)
    hours = [start + timedelta(hours=h) for h in range(FORECAST_HOURS + 1)]

    forecast = weather.fetch_forecast(points, start.date(), hours[-1].date())

    cells = []
    for point in points:
        scores = []
        for when in hours:
            sample = weather.sample(forecast, point, when)
            scores.append(MISSING if sample is None else risk_score(sample, load_lb))
        cells.append({"lng": round(point[0], 4), "lat": round(point[1], 4), "scores": scores})

    return {"start": iso_utc(start), "hours": len(hours), "points": cells}