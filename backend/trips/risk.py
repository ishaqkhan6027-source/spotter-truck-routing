"""Weather risk classification for truck routing.

Pure functions, no I/O. Units: wind in mph, rain and snow in inches/hour,
load in pounds.
"""
from dataclasses import dataclass
from enum import IntEnum


class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return self.name.replace("_", " ").title()


# Lower bound of MODERATE, HIGH, SEVERE and NO_TRAVEL, in that order.
WIND_BOUNDS = (25, 35, 45, 55)
RAIN_BOUNDS = (0.10, 0.25, 0.50, 1.00)
SNOW_BOUNDS = (0.5, 1.0, 2.0, 3.0)

# Load rules (pounds)
HEAVY_LOAD_NO_TRAVEL_LB = 30_000   # with wind 45-54 mph
HEAVY_LOAD_SEVERE_LB = 40_000      # with wind 35-44 mph


def _classify(value: float, bounds: tuple, strict_top: bool) -> RiskLevel:
    """Highest level whose lower bound the value reaches.

    Each bound is inclusive (value >= bound), except the NO_TRAVEL bound of
    rain and snow, which the spec writes as '>' (strict_top=True).
    """
    level = RiskLevel.LOW
    for index, bound in enumerate(bounds, start=1):
        is_top = index == len(bounds)
        crossed = value > bound if (is_top and strict_top) else value >= bound
        if crossed:
            level = RiskLevel(index)
    return level


def classify_wind(wind_mph: float, load_lb: float = 0) -> RiskLevel:
    """Wind level, escalated by the load rules."""
    level = _classify(wind_mph, WIND_BOUNDS, strict_top=False)

    if 45 <= wind_mph < 55 and load_lb > HEAVY_LOAD_NO_TRAVEL_LB:
        return RiskLevel.NO_TRAVEL
    if 35 <= wind_mph < 45 and load_lb > HEAVY_LOAD_SEVERE_LB:
        return max(level, RiskLevel.SEVERE)
    return level


def classify_rain(rain_in_hr: float) -> RiskLevel:
    return _classify(rain_in_hr, RAIN_BOUNDS, strict_top=True)


def classify_snow(snow_in_hr: float) -> RiskLevel:
    return _classify(snow_in_hr, SNOW_BOUNDS, strict_top=True)


@dataclass(frozen=True)
class RiskAssessment:
    overall: RiskLevel
    wind: RiskLevel
    rain: RiskLevel
    snow: RiskLevel
    reasons: tuple

    def to_dict(self) -> dict:
        return {
            "overall": self.overall.label,
            "overall_score": int(self.overall),
            "wind": self.wind.label,
            "rain": self.rain.label,
            "snow": self.snow.label,
            "reasons": list(self.reasons),
        }


def assess_weather(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_lb: float,
) -> RiskAssessment:
    """Risk at one checkpoint: the worst of wind, rain and snow."""
    if min(wind_mph, rain_in_hr, snow_in_hr, load_lb) < 0:
        raise ValueError("Weather values and load weight must be non-negative")

    base_wind = _classify(wind_mph, WIND_BOUNDS, strict_top=False)
    wind = classify_wind(wind_mph, load_lb)
    rain = classify_rain(rain_in_hr)
    snow = classify_snow(snow_in_hr)
    overall = max(wind, rain, snow)

    reasons = []
    if wind > RiskLevel.LOW:
        reasons.append(f"Wind {wind_mph:g} mph: {wind.label}")
    if wind > base_wind:
        reasons.append(f"Load of {load_lb:,.0f} lb raised wind risk to {wind.label}")
    if rain > RiskLevel.LOW:
        reasons.append(f"Rain {rain_in_hr:g} in/hr: {rain.label}")
    if snow > RiskLevel.LOW:
        reasons.append(f"Snow {snow_in_hr:g} in/hr: {snow.label}")

    return RiskAssessment(overall, wind, rain, snow, tuple(reasons))