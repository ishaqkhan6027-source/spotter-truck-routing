"""Attaches checkpoints, ETAs, weather and risk to routes."""
from datetime import datetime, timedelta, timezone

from . import weather
from .checkpoints import build_checkpoints
from .risk import assess_weather

MAX_FORECAST_DAYS_AHEAD = 14  # Open-Meteo serves up to 16 days; stay inside it
WINDOW_PADDING = timedelta(hours=1)  # weather is read from the nearest hour


def iso_utc(moment):
    moment = moment.astimezone(timezone.utc).replace(microsecond=0)
    return moment.isoformat().replace("+00:00", "Z")


def _load_forecast(points, first_eta, last_eta):
    start_date = (first_eta - WINDOW_PADDING).date()
    latest = datetime.now(timezone.utc).date() + timedelta(days=MAX_FORECAST_DAYS_AHEAD)
    end_date = min((last_eta + WINDOW_PADDING).date(), latest)
    if start_date > end_date:
        return {}
    return weather.fetch_forecast(points, start_date, end_date)


def _assess_checkpoint(checkpoint, forecast, load_lb):
    point = (checkpoint["lng"], checkpoint["lat"])
    sample = weather.sample(forecast, point, checkpoint["eta"])
    available = sample is not None

    values = sample or {"wind_mph": 0.0, "gust_mph": None, "rain_in_hr": 0.0, "snow_in_hr": 0.0}
    risk = assess_weather(
        values["wind_mph"], values["rain_in_hr"], values["snow_in_hr"], load_lb
    ).to_dict()
    if not available:
        risk["reasons"] = ["Forecast unavailable for this time; assumed Low"]

    gust = values["gust_mph"]
    return {
        "index": checkpoint["index"],
        "kind": checkpoint["kind"],
        "mile": round(checkpoint["mile"], 1),
        "lng": round(checkpoint["lng"], 5),
        "lat": round(checkpoint["lat"], 5),
        "eta": iso_utc(checkpoint["eta"]),
        "segment_miles": round(checkpoint["segment_miles"], 2),
        "weather_available": available,
        "weather": {
            "wind_mph": round(values["wind_mph"], 1),
            "gust_mph": round(gust, 1) if gust is not None else None,
            "rain_in_hr": round(values["rain_in_hr"], 3),
            "snow_in_hr": round(values["snow_in_hr"], 3),
        }
        if available
        else None,
        "risk": risk,
    }


def analyze_routes(routes, departure, interval_miles, load_lb):
    """Adds `checkpoints` and `missing_weather_count` to every route (in place)."""
    departure = departure.astimezone(timezone.utc)

    built = [
        (
            route,
            build_checkpoints(
                route["coordinates"], route["duration_seconds"], departure, interval_miles
            ),
        )
        for route in routes
    ]

    points = [(cp["lng"], cp["lat"]) for _, cps in built for cp in cps]
    etas = [cp["eta"] for _, cps in built for cp in cps]
    forecast = _load_forecast(points, min(etas), max(etas))

    for route, checkpoints in built:
        route["checkpoints"] = [_assess_checkpoint(cp, forecast, load_lb) for cp in checkpoints]
        route["missing_weather_count"] = sum(
            1 for cp in route["checkpoints"] if not cp["weather_available"]
        )
    return routes