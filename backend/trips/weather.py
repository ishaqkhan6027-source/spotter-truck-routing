"""Open-Meteo hourly forecast client."""
import logging
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests
from django.core.cache import cache

logger = logging.getLogger(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY_VARIABLES = "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall"
LOCATIONS_PER_REQUEST = 50
MAX_WORKERS = 4
TIMEOUT_SECONDS = 20
CACHE_SECONDS = 30 * 60
COORD_DECIMALS = 2  # about 1 km; routes overlap a lot, so many points share a key


class WeatherError(Exception):
    """Weather lookup failed. Messages are safe to show to clients."""


def grid_key(lng, lat):
    return (round(lat, COORD_DECIMALS), round(lng, COORD_DECIMALS))


def parse_series(item):
    """One Open-Meteo location result to plain lists (units: mph, inches)."""
    hourly = item.get("hourly") or {}
    times = hourly.get("time") or []
    start = None
    if times:
        start = datetime.fromisoformat(times[0]).replace(tzinfo=timezone.utc)
    return {
        "start": start,
        "wind": hourly.get("wind_speed_10m") or [],
        "gust": hourly.get("wind_gusts_10m") or [],
        "rain": hourly.get("rain") or [],
        "showers": hourly.get("showers") or [],
        "snow": hourly.get("snowfall") or [],
    }


def _request_chunk(keys, start_date, end_date):
    params = {
        "latitude": ",".join(f"{lat:.2f}" for lat, _ in keys),
        "longitude": ",".join(f"{lng:.2f}" for _, lng in keys),
        "hourly": HOURLY_VARIABLES,
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",  # also switches snowfall to inches
        "timezone": "GMT",
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
    }
    try:
        response = requests.get(FORECAST_URL, params=params, timeout=TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        logger.warning("Open-Meteo request failed: %s", type(exc).__name__)
        raise WeatherError("Could not reach the weather service.") from None

    try:
        data = response.json()
    except ValueError:
        data = None

    if response.status_code == 429:
        raise WeatherError("Weather service rate limit reached. Try again shortly.")
    if response.status_code >= 400:
        reason = data.get("reason") if isinstance(data, dict) else None
        detail = f": {reason}" if isinstance(reason, str) else f" ({response.status_code})"
        raise WeatherError(f"Weather service error{detail}")
    if data is None:
        raise WeatherError("Weather service returned an invalid response.")

    if isinstance(data, dict):  # a single location comes back as an object
        data = [data]
    if len(data) != len(keys):
        raise WeatherError("Weather service returned an unexpected response.")
    return [parse_series(item) for item in data]


def fetch_forecast(points, start_date, end_date):
    """Hourly forecasts for (lng, lat) points between two UTC dates (inclusive).

    Returns {grid_key: series}. Points that round to the same grid cell share
    one lookup, and results are cached for 30 minutes.
    """
    keys = list(dict.fromkeys(grid_key(lng, lat) for lng, lat in points))
    forecast, missing = {}, []
    for key in keys:
        cached = cache.get(_cache_key(key, start_date, end_date))
        if cached is not None:
            forecast[key] = cached
        else:
            missing.append(key)

    chunks = [
        missing[i : i + LOCATIONS_PER_REQUEST]
        for i in range(0, len(missing), LOCATIONS_PER_REQUEST)
    ]
    if chunks:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            results = pool.map(lambda c: _request_chunk(c, start_date, end_date), chunks)
            for chunk, series_list in zip(chunks, results):
                for key, series in zip(chunk, series_list):
                    forecast[key] = series
                    cache.set(_cache_key(key, start_date, end_date), series, CACHE_SECONDS)
    return forecast


def _cache_key(key, start_date, end_date):
    lat, lng = key
    return f"om:{lat:.2f}:{lng:.2f}:{start_date}:{end_date}"


def sample(forecast, point, when):
    """Weather at a (lng, lat) point for the hour nearest `when`.

    Returns None when there is no usable data (outside the forecast window or
    missing values), so callers can flag it instead of guessing.
    Rain is rain plus showers; snow is snowfall, both in inches per hour.
    """
    series = forecast.get(grid_key(*point))
    if not series or series["start"] is None:
        return None

    index = math.floor((when - series["start"]).total_seconds() / 3600 + 0.5)
    if index < 0 or index >= len(series["wind"]):
        return None

    def value(name):
        values = series[name]
        return values[index] if index < len(values) else None

    wind, gust, rain, showers, snow = (
        value("wind"), value("gust"), value("rain"), value("showers"), value("snow"),
    )
    if wind is None or rain is None or snow is None:
        return None
    return {
        "wind_mph": max(wind, 0.0),
        "gust_mph": max(gust, 0.0) if gust is not None else None,
        "rain_in_hr": max(rain + (showers or 0.0), 0.0),
        "snow_in_hr": max(snow, 0.0),
    }