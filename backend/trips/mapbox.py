"""Mapbox geocoding and directions client."""
import logging

import requests
from django.conf import settings

from .geo import METERS_PER_MILE

logger = logging.getLogger(__name__)

GEOCODE_URL = "https://api.mapbox.com/search/geocode/v6/forward"
DIRECTIONS_URL = "https://api.mapbox.com/directions/v5/mapbox/driving/{waypoints}"
TIMEOUT_SECONDS = 20


class MapboxError(Exception):
    """Any failure talking to Mapbox. Messages are safe to show to clients."""


class PlaceNotFound(MapboxError):
    pass


class NoRouteError(MapboxError):
    pass


def _get(url, params):
    token = settings.MAPBOX_TOKEN
    if not token:
        raise MapboxError("MAPBOX_TOKEN is not configured on the server.")

    try:
        response = requests.get(
            url, params={**params, "access_token": token}, timeout=TIMEOUT_SECONDS
        )
    except requests.RequestException as exc:
        # Never log or re-raise exc itself: its text contains the request URL,
        # and the URL contains the access token.
        logger.warning("Mapbox request failed: %s", type(exc).__name__)
        raise MapboxError("Could not reach Mapbox.") from None

    if response.status_code in (401, 403):
        raise MapboxError("Mapbox rejected the access token.")
    if response.status_code == 429:
        raise MapboxError("Mapbox rate limit reached. Try again shortly.")

    try:
        data = response.json()
    except ValueError:
        data = {}

    if data.get("code") in ("NoRoute", "NoSegment"):
        raise NoRouteError("No drivable route found between these locations.")
    if response.status_code >= 400:
        raise MapboxError(f"Mapbox returned an error ({response.status_code}).")
    return data


def geocode(query, limit=5):
    """Place name to a list of {label, lng, lat}.

    Searches worldwide unless GEOCODE_COUNTRIES (comma-separated ISO codes,
    e.g. "us" or "us,ca") limits it.
    """
    params = {"q": query, "limit": limit, "language": "en"}
    if settings.GEOCODE_COUNTRIES:
        params["country"] = settings.GEOCODE_COUNTRIES
    data = _get(GEOCODE_URL, params)
    results = []
    for feature in data.get("features", []):
        props = feature.get("properties", {})
        try:
            lng, lat = feature["geometry"]["coordinates"]
        except (KeyError, TypeError, ValueError):
            continue
        label = props.get("full_address") or ", ".join(
            part for part in (props.get("name"), props.get("place_formatted")) if part
        )
        results.append({"label": label, "lng": lng, "lat": lat})
    return results
 
def fetch_routes(origin, destination, via=None, alternatives=True):
    """Driving routes between two (lng, lat) points, optionally through `via`.

    Alternatives are only requested for plain two-point trips.
    """
    points = [origin] + ([via] if via else []) + [destination]
    waypoints = ";".join(f"{lng:.6f},{lat:.6f}" for lng, lat in points)
    params = {
        "geometries": "geojson",
        "overview": "full",
        "alternatives": "true" if (alternatives and not via) else "false",
    }
    data = _get(DIRECTIONS_URL.format(waypoints=waypoints), params)
    if data.get("code") != "Ok":
        raise NoRouteError("No drivable route found between these locations.")

    return [
        {
            "distance_miles": route["distance"] / METERS_PER_MILE,
            "duration_seconds": route["duration"],
            "coordinates": [(c[0], c[1]) for c in route["geometry"]["coordinates"]],
        }
        for route in data.get("routes", [])
    ]