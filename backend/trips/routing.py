"""Builds the set of route options for a trip."""
from . import mapbox
from .geo import cumulative_miles, offset_perpendicular, overlap_fraction

ROUTE_COUNT = 3
DUPLICATE_OVERLAP = 0.9           # a route this similar to another is dropped
MAX_DETOUR_DURATION_RATIO = 1.75  # reject detours much slower than the fastest
MIN_DETOUR_TRIP_MILES = 3
# (fraction of the way along the fastest route, side: +1 left / -1 right)
DETOUR_ATTEMPTS = ((0.5, 1), (0.5, -1), (0.4, 1), (0.6, -1))


def resolve_place(place):
    """Turn {"query": ...} or {"lng", "lat", "label"} into a located place."""
    if "query" in place:
        matches = mapbox.geocode(place["query"], limit=1)
        if not matches:
            raise mapbox.PlaceNotFound(f"No match found for '{place['query']}'.")
        match = matches[0]
        return {"label": match["label"], "lng": match["lng"], "lat": match["lat"]}
    label = place.get("label") or f"{place['lat']:.4f}, {place['lng']:.4f}"
    return {"label": label, "lng": place["lng"], "lat": place["lat"]}


def _is_duplicate(candidate, existing):
    return any(
        overlap_fraction(candidate["coordinates"], route["coordinates"])
        >= DUPLICATE_OVERLAP
        for route in existing
    )


def _add_detours(routes, origin, destination, count):
    fastest = min(routes, key=lambda r: r["duration_seconds"])
    coords = fastest["coordinates"]
    cumulative = cumulative_miles(coords)
    total = cumulative[-1]
    if total < MIN_DETOUR_TRIP_MILES:
        return routes

    offset = min(max(total * 0.15, 2.0), 80.0)
    for fraction, side in DETOUR_ATTEMPTS:
        if len(routes) >= count:
            break
        via = offset_perpendicular(coords, cumulative, total * fraction, side * offset)
        try:
            candidates = mapbox.fetch_routes(
                origin, destination, via=via, alternatives=False
            )
        except mapbox.MapboxError:
            continue
        if not candidates:
            continue
        candidate = candidates[0]
        too_slow = (
            candidate["duration_seconds"]
            > fastest["duration_seconds"] * MAX_DETOUR_DURATION_RATIO
        )
        if too_slow or _is_duplicate(candidate, routes):
            continue
        candidate["source"] = "detour"
        routes.append(candidate)
    return routes


def get_route_options(origin, destination, count=ROUTE_COUNT):
    """Up to `count` distinct routes, fastest first. Points are (lng, lat)."""
    routes = mapbox.fetch_routes(origin, destination)[:count]
    for route in routes:
        route["source"] = "mapbox"

    if len(routes) < count:
        routes = _add_detours(routes, origin, destination, count)

    routes.sort(key=lambda r: r["duration_seconds"])
    for index, route in enumerate(routes):
        route["id"] = f"route-{index + 1}"
        route["name"] = f"Route {chr(ord('A') + index)}"
    return routes


def serialize_route(route):
    data = {
        "id": route["id"],
        "name": route["name"],
        "source": route["source"],
        "distance_miles": round(route["distance_miles"], 1),
        "duration_seconds": round(route["duration_seconds"]),
        "coordinates": [[round(lng, 5), round(lat, 5)] for lng, lat in route["coordinates"]],
    }
    if "checkpoints" in route:
        data["checkpoints"] = route["checkpoints"]
        data["missing_weather_count"] = route.get("missing_weather_count", 0)
    for key in ("summary", "rank", "recommended", "vs_recommended"):
        if key in route:
            data[key] = route[key]
    return data