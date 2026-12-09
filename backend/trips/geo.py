"""Small geometry helpers. Coordinates are (lng, lat) tuples."""
import bisect
import math

EARTH_RADIUS_MILES = 3958.7613
METERS_PER_MILE = 1609.344
MILES_PER_DEGREE_LAT = 69.0


def haversine_miles(a, b):
    lng1, lat1 = map(math.radians, a)
    lng2, lat2 = map(math.radians, b)
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(h))


def cumulative_miles(coords):
    """Distance from the start of the line to each vertex."""
    total = 0.0
    result = [0.0]
    for previous, current in zip(coords, coords[1:]):
        total += haversine_miles(previous, current)
        result.append(total)
    return result


def point_at_mile(coords, cumulative, target):
    """Position `target` miles along the line (clamped to its ends)."""
    if target <= 0:
        return coords[0]
    if target >= cumulative[-1]:
        return coords[-1]
    i = bisect.bisect_right(cumulative, target)
    segment = cumulative[i] - cumulative[i - 1]
    t = (target - cumulative[i - 1]) / segment if segment else 0.0
    a, b = coords[i - 1], coords[i]
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def resample(coords, step_miles, max_points=2000):
    """Evenly spaced points along the line."""
    cumulative = cumulative_miles(coords)
    total = cumulative[-1]
    if total == 0:
        return [coords[0]]
    step = max(step_miles, total / max_points)
    points = [
        point_at_mile(coords, cumulative, i * step) for i in range(int(total // step) + 1)
    ]
    points.append(coords[-1])
    return points


def offset_perpendicular(coords, cumulative, at_mile, offset_miles):
    """A point `offset_miles` to the side of the line at `at_mile`.

    A positive offset goes to the left of the direction of travel,
    a negative one to the right.
    """
    before = point_at_mile(coords, cumulative, at_mile - 1)
    after = point_at_mile(coords, cumulative, at_mile + 1)
    middle = point_at_mile(coords, cumulative, at_mile)
    cos_lat = math.cos(math.radians(middle[1]))

    dx = (after[0] - before[0]) * cos_lat
    dy = after[1] - before[1]
    norm = math.hypot(dx, dy) or 1.0
    east, north = -dy / norm, dx / norm  # unit vector perpendicular to travel

    return (
        middle[0] + east * offset_miles / (MILES_PER_DEGREE_LAT * cos_lat),
        middle[1] + north * offset_miles / MILES_PER_DEGREE_LAT,
    )


def overlap_fraction(candidate, other, samples=40, tolerance_miles=1.5):
    """Share of `candidate` lying within `tolerance_miles` of `other` (0 to 1)."""
    other_points = resample(other, 1.0)
    cumulative = cumulative_miles(candidate)
    total = cumulative[-1]
    if total == 0:
        return 1.0
    hits = 0
    for i in range(samples):
        point = point_at_mile(candidate, cumulative, total * i / (samples - 1))
        if any(haversine_miles(point, q) <= tolerance_miles for q in other_points):
            hits += 1
    return hits / samples