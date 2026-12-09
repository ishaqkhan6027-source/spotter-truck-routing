"""Route summaries and recommendation. Pure functions, no I/O.

Ranking follows the assessment brief, in order:
  1. fewest Severe miles  2. fewest High miles
  3. lowest average risk  4. shortest travel time
One tier is added in front: miles under No Travel conditions, so a route that
cannot be driven never wins on a technicality.
"""
from .risk import RiskLevel
import math
MILES_DECIMALS = 1        # differences smaller than 0.1 mi are noise, not signal
RISK_DECIMALS = 2
TIME_BUCKET_SECONDS = 60  # travel times within the same minute count as equal

CRITERIA = (
    ("no_travel_miles", "No Travel miles"),
    ("severe_miles", "Severe miles"),
    ("high_miles", "High miles"),
    ("average_risk", "average risk"),
    ("duration_seconds", "travel time"),
)


def format_duration(seconds):
    minutes = max(0, math.floor(seconds / 60 + 0.5))
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


def summarize_route(route):
    """Miles per risk level, distance-weighted average risk (0-4), worst level."""
    miles = {level.label: 0.0 for level in RiskLevel}
    weighted = total = 0.0
    scores = []
    for checkpoint in route.get("checkpoints", []):
        score = checkpoint["risk"]["overall_score"]
        segment = checkpoint["segment_miles"]
        miles[RiskLevel(score).label] += segment
        weighted += score * segment
        total += segment
        scores.append(score)

    if total > 0:
        average = weighted / total
    elif scores:
        average = sum(scores) / len(scores)
    else:
        average = 0.0

    rounded = {label: round(value, MILES_DECIMALS) for label, value in miles.items()}
    return {
        "miles_by_level": rounded,
        "no_travel_miles": rounded["No Travel"],
        "severe_miles": rounded["Severe"],
        "high_miles": rounded["High"],
        "average_risk": round(average, RISK_DECIMALS),
        "worst_level": RiskLevel(max(scores)).label if scores else RiskLevel.LOW.label,
        "duration_seconds": round(route["duration_seconds"]),
        "missing_weather_count": route.get("missing_weather_count", 0),
    }


def _comparable(summary, field):
    if field == "duration_seconds":
        return round(summary[field] / TIME_BUCKET_SECONDS)
    return summary[field]


def _rank_key(summary):
    # the exact duration is the last tie-breaker only
    return tuple(_comparable(summary, field) for field, _ in CRITERIA) + (
        summary["duration_seconds"],
    )


def _first_difference(best, other):
    """The first criterion where the two summaries differ, or None."""
    for field, label in CRITERIA:
        if _comparable(best, field) != _comparable(other, field):
            return field, label
    return None


def _delta_text(best, other):
    difference = _first_difference(best["summary"], other["summary"])
    if difference is None:
        return f"Equivalent to {best['name']}"
    field, label = difference
    best_value, other_value = best["summary"][field], other["summary"][field]
    if field == "average_risk":
        return f"{other_value - best_value:.2f} higher average risk than {best['name']}"
    if field == "duration_seconds":
        slower = format_duration(max(other_value - best_value, TIME_BUCKET_SECONDS))
        return f"{slower} slower than {best['name']}"
    extra = round(other_value - best_value, MILES_DECIMALS)
    return f"{extra:g} more {label} than {best['name']}"


def _reason(best, runner_up):
    if runner_up is None:
        return f"{best['name']} is the only route available."

    name, other = best["name"], runner_up["name"]
    difference = _first_difference(best["summary"], runner_up["summary"])
    if difference is None:
        return (
            f"{name} and {other} are equivalent in weather risk and travel time; "
            f"{name} was listed first."
        )

    field, label = difference
    b, o = best["summary"][field], runner_up["summary"][field]
    if field == "no_travel_miles":
        if b == 0:
            return f"{name} avoids No Travel conditions that affect {other} ({o:g} mi)."
        return f"{name} has less No Travel exposure ({b:g} mi vs {o:g} mi on {other})."
    if field in ("severe_miles", "high_miles"):
        return f"{name} has fewer {label} ({b:g} vs {o:g} on {other})."
    if field == "average_risk":
        return (
            f"{name} has a lower average risk ({b:.2f} vs {o:.2f} on {other}), "
            "with the same Severe and High miles."
        )
    return (
        f"{name} has the same weather risk as {other} and is faster "
        f"({format_duration(b)} vs {format_duration(o)})."
    )


def recommend_routes(routes):
    """Rank routes in place and return the recommendation, or None if empty.

    Adds `summary`, `rank`, `recommended` and `vs_recommended` to every route.
    """
    if not routes:
        return None

    for route in routes:
        route["summary"] = summarize_route(route)

    ordered = sorted(routes, key=lambda route: _rank_key(route["summary"]))
    best = ordered[0]
    for rank, route in enumerate(ordered, start=1):
        route["rank"] = rank
        route["recommended"] = route is best
        route["vs_recommended"] = None if route is best else _delta_text(best, route)

    fastest = min(route["summary"]["duration_seconds"] for route in routes)
    extra_minutes = round((best["summary"]["duration_seconds"] - fastest) / 60)

    reason = _reason(best, ordered[1] if len(ordered) > 1 else None)
    if extra_minutes > 0:
        reason += f" It takes {format_duration(extra_minutes * 60)} longer than the fastest route."

    advisories = []
    if best["summary"]["no_travel_miles"] > 0:
        advisories.append(
            f"Even the safest route has {best['summary']['no_travel_miles']:g} mi of "
            "No Travel conditions. Consider a different departure time."
        )
    if best["summary"]["missing_weather_count"] > 0:
        advisories.append(
            f"Forecast was unavailable at {best['summary']['missing_weather_count']} "
            "checkpoint(s) on this route; those were assumed Low."
        )

    return {
        "route_id": best["id"],
        "route_name": best["name"],
        "reason": reason,
        "extra_minutes_vs_fastest": extra_minutes,
        "advisories": advisories,
    }