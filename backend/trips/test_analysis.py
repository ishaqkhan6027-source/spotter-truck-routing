from datetime import datetime, timedelta, timezone
from functools import partial
from unittest.mock import patch

from django.test import SimpleTestCase

from . import analysis, weather

LINE = [(-100.0, 40.0), (-98.0, 40.0)]  # about 106 miles


def make_route():
    return {"coordinates": LINE, "duration_seconds": 7200}


def uniform_forecast(points, start_date, end_date, wind=10.0, rain=0.0, snow=0.0):
    start = datetime(start_date.year, start_date.month, start_date.day, tzinfo=timezone.utc)
    hours = ((end_date - start_date).days + 1) * 24
    series = {
        "start": start,
        "wind": [wind] * hours,
        "gust": [wind + 5] * hours,
        "rain": [rain] * hours,
        "showers": [0.0] * hours,
        "snow": [snow] * hours,
    }
    return {weather.grid_key(*p): series for p in points}


def departure(hours=2):
    return datetime.now(timezone.utc) + timedelta(hours=hours)


class AnalyzeRoutesTests(SimpleTestCase):
    def run_analysis(self, load=40_000, interval=50, when=None, **forecast_kwargs):
        route = make_route()
        side_effect = partial(uniform_forecast, **forecast_kwargs)
        with patch("trips.analysis.weather.fetch_forecast", side_effect=side_effect) as mocked:
            analysis.analyze_routes([route], when or departure(), interval, load)
        return route, mocked

    def test_clear_weather_is_low_everywhere(self):
        route, _ = self.run_analysis()
        self.assertEqual(len(route["checkpoints"]), 3)
        self.assertTrue(all(c["risk"]["overall"] == "Low" for c in route["checkpoints"]))
        self.assertTrue(all(c["weather_available"] for c in route["checkpoints"]))
        self.assertEqual(route["missing_weather_count"], 0)

    def test_load_rule_raises_wind_risk(self):
        heavy, _ = self.run_analysis(load=45_000, wind=40.0)
        light, _ = self.run_analysis(load=20_000, wind=40.0)
        self.assertEqual(heavy["checkpoints"][0]["risk"]["overall"], "Severe")
        self.assertEqual(light["checkpoints"][0]["risk"]["overall"], "High")

    def test_checkpoint_fields(self):
        when = departure()
        route, _ = self.run_analysis(when=when, wind=30.0, rain=0.3)
        first, last = route["checkpoints"][0], route["checkpoints"][-1]
        self.assertEqual(first["eta"], analysis.iso_utc(when))
        self.assertTrue(first["eta"].endswith("Z"))
        self.assertEqual(first["weather"]["wind_mph"], 30.0)
        self.assertEqual(first["weather"]["rain_in_hr"], 0.3)
        self.assertEqual(first["risk"]["overall"], "High")
        self.assertEqual(last["kind"], "end")

    def test_forecast_window_covers_the_whole_trip(self):
        when = departure()
        _, mocked = self.run_analysis(when=when)
        points, start_date, end_date = mocked.call_args[0]
        self.assertEqual(start_date, (when - timedelta(hours=1)).date())
        self.assertGreaterEqual(end_date, (when + timedelta(hours=3)).date())
        self.assertEqual(len(points), 3)

    def test_missing_forecast_is_flagged_not_hidden(self):
        route = make_route()
        with patch("trips.analysis.weather.fetch_forecast", return_value={}):
            analysis.analyze_routes([route], departure(), 50, 40_000)
        checkpoint = route["checkpoints"][0]
        self.assertFalse(checkpoint["weather_available"])
        self.assertIsNone(checkpoint["weather"])
        self.assertIn("unavailable", checkpoint["risk"]["reasons"][0])
        self.assertEqual(route["missing_weather_count"], 3)

    def test_departure_beyond_forecast_range_skips_the_lookup(self):
        route = make_route()
        with patch("trips.analysis.weather.fetch_forecast") as mocked:
            analysis.analyze_routes([route], departure(hours=24 * 30), 50, 40_000)
        mocked.assert_not_called()
        self.assertEqual(route["missing_weather_count"], 3)