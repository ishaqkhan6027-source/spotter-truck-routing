from unittest.mock import MagicMock, patch

import requests
from django.test import SimpleTestCase, override_settings

from . import mapbox

DIRECTIONS = {
    "code": "Ok",
    "routes": [
        {
            "distance": 160934.4,  # 100 miles
            "duration": 6000,
            "geometry": {"coordinates": [[-100.0, 40.0], [-99.0, 40.0]]},
        }
    ],
}


def fake_response(status=200, body=None):
    response = MagicMock(status_code=status)
    response.json.return_value = body or {}
    return response


@override_settings(MAPBOX_TOKEN="secret-token")
class FetchRoutesTests(SimpleTestCase):
    def test_parses_routes_and_requests_alternatives(self):
        with patch("trips.mapbox._get", return_value=DIRECTIONS) as mocked:
            routes = mapbox.fetch_routes((-100.0, 40.0), (-99.0, 40.0))
        url, params = mocked.call_args[0]
        self.assertEqual(params["alternatives"], "true")
        self.assertEqual(url.count(";"), 1)
        self.assertAlmostEqual(routes[0]["distance_miles"], 100.0, places=3)
        self.assertEqual(routes[0]["coordinates"][0], (-100.0, 40.0))

    def test_via_point_disables_alternatives(self):
        with patch("trips.mapbox._get", return_value=DIRECTIONS) as mocked:
            mapbox.fetch_routes((-100.0, 40.0), (-99.0, 40.0), via=(-99.5, 41.0))
        url, params = mocked.call_args[0]
        self.assertEqual(url.count(";"), 2)
        self.assertEqual(params["alternatives"], "false")

    def test_no_route(self):
        with patch("trips.mapbox._get", return_value={"code": "NoRoute"}):
            with self.assertRaises(mapbox.NoRouteError):
                mapbox.fetch_routes((0, 0), (1, 1))


@override_settings(MAPBOX_TOKEN="secret-token")
class GeocodeAndTransportTests(SimpleTestCase):
    def test_geocode_parses_features(self):
        body = {
            "features": [
                {
                    "properties": {"name": "Dallas", "full_address": "Dallas, Texas, United States"},
                    "geometry": {"coordinates": [-96.8, 32.78]},
                },
                {"properties": {}, "geometry": {}},  # malformed, skipped
            ]
        }
        with patch("trips.mapbox._get", return_value=body):
            results = mapbox.geocode("Dallas")
        self.assertEqual(
            results,
            [{"label": "Dallas, Texas, United States", "lng": -96.8, "lat": 32.78}],
        )

    def test_network_error_does_not_leak_token(self):
        error = requests.ConnectionError("failed: https://x.com/?access_token=secret-token")
        with patch("trips.mapbox.requests.get", side_effect=error):
            with self.assertRaises(mapbox.MapboxError) as ctx:
                mapbox.geocode("Dallas")
        self.assertNotIn("secret-token", str(ctx.exception))

    def test_bad_token(self):
        with patch("trips.mapbox.requests.get", return_value=fake_response(401)):
            with self.assertRaises(mapbox.MapboxError):
                mapbox.geocode("Dallas")

    def test_no_route_status_422(self):
        response = fake_response(422, {"code": "NoRoute"})
        with patch("trips.mapbox.requests.get", return_value=response):
            with self.assertRaises(mapbox.NoRouteError):
                mapbox.fetch_routes((0, 0), (1, 1))

    @override_settings(MAPBOX_TOKEN="")
    def test_missing_token(self):
        with self.assertRaises(mapbox.MapboxError):
            mapbox.geocode("Dallas")

    def test_searches_worldwide_by_default(self):
        with patch("trips.mapbox._get", return_value={"features": []}) as mocked:
            mapbox.geocode("Lahore")
        self.assertNotIn("country", mocked.call_args[0][1])

    @override_settings(GEOCODE_COUNTRIES="us,ca")
    def test_can_be_limited_to_countries(self):
        with patch("trips.mapbox._get", return_value={"features": []}) as mocked:
            mapbox.geocode("Dallas")
        self.assertEqual(mocked.call_args[0][1]["country"], "us,ca")