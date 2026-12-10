from datetime import date, datetime, timezone
from functools import partial
from unittest.mock import patch

from django.test import SimpleTestCase

from .heatmap import (
    FORECAST_HOURS,
    MAX_CORRIDOR_POINTS,
    MIN_SPACING_MILES,
    MISSING,
    build_heatmap,
    corridor_points,
    risk_score,
)
from .risk import assess_weather
from .test_analysis import uniform_forecast

NOW = datetime(2026, 12, 9, 14, 35, tzinfo=timezone.utc)
SHORT = {"coordinates": [(-100.0, 40.0), (-98.0, 40.0)]}  # about 106 miles
NORTH = {"coordinates": [(-100.0, 41.0), (-98.0, 41.0)]}  # 69 miles further north
LONG = {"coordinates": [(-120.0, 40.0), (-75.0, 40.0)]}   # about 2,300 miles
POINTS = [(-100.0, 40.0), (-99.0, 40.0)]


class CorridorPointsTests(SimpleTestCase):
    def test_short_route_uses_minimum_spacing_and_keeps_both_ends(self):
        points, spacing = corridor_points([SHORT])
        self.assertEqual(spacing, MIN_SPACING_MILES)
        self.assertEqual(points[0], SHORT["coordinates"][0])
        self.assertEqual(points[-1], SHORT["coordinates"][-1])
        self.assertGreater(len(points), 30)

    def test_long_route_spacing_grows_to_stay_within_budget(self):
        points, spacing = corridor_points([LONG])
        self.assertGreater(spacing, MIN_SPACING_MILES)
        self.assertLessEqual(len(points), MAX_CORRIDOR_POINTS + 5)

    def test_shared_roads_are_not_duplicated(self):
        single, _ = corridor_points([SHORT])
        doubled, _ = corridor_points([SHORT, SHORT])
        self.assertEqual(len(doubled), len(single))

    def test_separate_routes_keep_all_their_points(self):
        first, _ = corridor_points([SHORT])
        second, _ = corridor_points([NORTH])
        both, _ = corridor_points([SHORT, NORTH])
        self.assertEqual(len(both), len(first) + len(second))

class RiskScoreTests(SimpleTestCase):
    def test_matches_the_checkpoint_risk_assessment(self):
        for wind in (0, 20, 30, 40, 50, 60):
            for rain in (0, 0.15, 0.3, 0.7, 1.2):
                for snow in (0, 0.7, 1.5, 2.5, 3.5):
                    for load in (10_000, 35_000, 45_000):
                        with self.subTest(wind=wind, rain=rain, snow=snow, load=load):
                            sample = {"wind_mph": wind, "rain_in_hr": rain, "snow_in_hr": snow}
                            expected = int(assess_weather(wind, rain, snow, load).overall)
                            self.assertEqual(risk_score(sample, load), expected)


class BuildHeatmapTests(SimpleTestCase):
    def run_heatmap(self, load=45_000, **forecast_kwargs):
        side_effect = partial(uniform_forecast, **forecast_kwargs)
        with patch("trips.heatmap.weather.fetch_forecast", side_effect=side_effect) as mocked:
            result = build_heatmap(POINTS, load, now=NOW)
        return result, mocked

    def test_shape_and_start_hour(self):
        result, _ = self.run_heatmap()
        self.assertEqual(result["start"], "2026-12-09T14:00:00Z")
        self.assertEqual(result["hours"], FORECAST_HOURS + 1)
        self.assertEqual(len(result["points"]), 2)
        for cell in result["points"]:
            self.assertEqual(len(cell["scores"]), FORECAST_HOURS + 1)
        self.assertEqual(result["points"][0]["lng"], -100.0)

    def test_forecast_window_covers_all_48_hours(self):
        _, mocked = self.run_heatmap()
        self.assertEqual(mocked.call_args[0][1], date(2026, 12, 9))
        self.assertEqual(mocked.call_args[0][2], date(2026, 12, 11))

    def test_calm_weather_is_low_everywhere(self):
        result, _ = self.run_heatmap(wind=10.0)
        self.assertTrue(all(score == 0 for cell in result["points"] for score in cell["scores"]))

    def test_load_weight_changes_the_scores(self):
        heavy, _ = self.run_heatmap(load=45_000, wind=40.0)
        light, _ = self.run_heatmap(load=20_000, wind=40.0)
        self.assertEqual(set(heavy["points"][0]["scores"]), {3})  # Severe
        self.assertEqual(set(light["points"][0]["scores"]), {2})  # High

    def test_rain_and_snow_are_scored(self):
        rainy, _ = self.run_heatmap(rain=0.3)
        snowy, _ = self.run_heatmap(snow=3.5)
        self.assertEqual(set(rainy["points"][0]["scores"]), {2})
        self.assertEqual(set(snowy["points"][0]["scores"]), {4})

    def test_missing_forecast_is_marked_not_hidden(self):
        with patch("trips.heatmap.weather.fetch_forecast", return_value={}):
            result = build_heatmap(POINTS, 45_000, now=NOW)
        self.assertEqual(set(result["points"][0]["scores"]), {MISSING})