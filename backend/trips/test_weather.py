from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase

from . import weather

START = datetime(2026, 12, 10, tzinfo=timezone.utc)
POINT = (-96.8, 32.78)
DAYS = (date(2026, 12, 10), date(2026, 12, 11))


def item(wind=10.0, rain=0.0, showers=0.0, snow=0.0, hours=48):
    times = [(START + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(hours)]
    return {
        "hourly": {
            "time": times,
            "wind_speed_10m": [wind] * hours,
            "wind_gusts_10m": [wind + 5] * hours,
            "rain": [rain] * hours,
            "showers": [showers] * hours,
            "snowfall": [snow] * hours,
        }
    }


def reply(body, status=200):
    response = MagicMock(status_code=status)
    response.json.return_value = body
    return response


class FetchForecastTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_single_location(self):
        with patch("trips.weather.requests.get", return_value=reply(item(wind=12))) as mocked:
            forecast = weather.fetch_forecast([POINT], *DAYS)
        series = forecast[weather.grid_key(*POINT)]
        self.assertEqual(series["wind"][0], 12)
        self.assertEqual(series["start"], START)
        params = mocked.call_args.kwargs["params"]
        self.assertEqual(params["wind_speed_unit"], "mph")
        self.assertEqual(params["precipitation_unit"], "inch")
        self.assertEqual(params["start_date"], "2026-12-10")

    def test_multiple_locations_come_back_in_order(self):
        points = [(-96.8, 32.78), (-104.99, 39.74)]
        with patch("trips.weather.requests.get", return_value=reply([item(wind=1), item(wind=2)])):
            forecast = weather.fetch_forecast(points, *DAYS)
        self.assertEqual(forecast[weather.grid_key(*points[0])]["wind"][0], 1)
        self.assertEqual(forecast[weather.grid_key(*points[1])]["wind"][0], 2)

    def test_nearby_points_share_one_lookup(self):
        points = [(-96.801, 32.781), (-96.799, 32.779)]
        with patch("trips.weather.requests.get", return_value=reply(item())) as mocked:
            weather.fetch_forecast(points, *DAYS)
        self.assertEqual(mocked.call_args.kwargs["params"]["latitude"], "32.78")

    def test_many_locations_are_split_into_chunks(self):
        def fake_get(url, params=None, timeout=None):
            return reply([item() for _ in params["latitude"].split(",")])

        points = [(-100.0 + i * 0.1, 30.0) for i in range(120)]
        with patch("trips.weather.requests.get", side_effect=fake_get) as mocked:
            forecast = weather.fetch_forecast(points, *DAYS)
        self.assertEqual(mocked.call_count, 3)
        self.assertEqual(len(forecast), 120)

    def test_results_are_cached(self):
        with patch("trips.weather.requests.get", return_value=reply(item())) as mocked:
            weather.fetch_forecast([POINT], *DAYS)
            weather.fetch_forecast([POINT], *DAYS)
        self.assertEqual(mocked.call_count, 1)


class SampleTests(SimpleTestCase):
    def forecast(self, series):
        return {weather.grid_key(*POINT): series}

    def test_uses_nearest_hour(self):
        series = weather.parse_series(item())
        series["wind"][3] = 33.0
        forecast = self.forecast(series)
        near = weather.sample(forecast, POINT, START + timedelta(hours=3, minutes=20))
        later = weather.sample(forecast, POINT, START + timedelta(hours=3, minutes=40))
        self.assertEqual(near["wind_mph"], 33.0)
        self.assertEqual(later["wind_mph"], 10.0)

    def test_rain_includes_showers(self):
        forecast = self.forecast(weather.parse_series(item(rain=0.1, showers=0.05)))
        self.assertAlmostEqual(weather.sample(forecast, POINT, START)["rain_in_hr"], 0.15)

    def test_missing_data_returns_none(self):
        series = weather.parse_series(item())
        series["wind"][0] = None
        forecast = self.forecast(series)
        self.assertIsNone(weather.sample(forecast, POINT, START))
        self.assertIsNone(weather.sample(forecast, POINT, START + timedelta(hours=100)))
        self.assertIsNone(weather.sample(forecast, POINT, START - timedelta(hours=5)))
        self.assertIsNone(weather.sample({}, POINT, START))


class ErrorTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def fetch_with(self, **patch_kwargs):
        with patch("trips.weather.requests.get", **patch_kwargs):
            return weather.fetch_forecast([POINT], *DAYS)

    def test_rate_limit(self):
        with self.assertRaises(weather.WeatherError):
            self.fetch_with(return_value=reply({}, status=429))

    def test_api_error_reason_is_passed_on(self):
        body = {"error": True, "reason": "start_date is out of range"}
        with self.assertRaises(weather.WeatherError) as ctx:
            self.fetch_with(return_value=reply(body, status=400))
        self.assertIn("out of range", str(ctx.exception))

    def test_network_error(self):
        with self.assertRaises(weather.WeatherError):
            self.fetch_with(side_effect=requests.ConnectionError("boom"))

    def test_unexpected_number_of_results(self):
        with self.assertRaises(weather.WeatherError):
            self.fetch_with(return_value=reply([item(), item()]))