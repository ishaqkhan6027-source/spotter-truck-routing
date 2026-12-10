from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from rest_framework.test import APISimpleTestCase

from . import mapbox, weather

DALLAS = {"lng": -96.8, "lat": 32.78, "label": "Dallas"}
DENVER = {"lng": -104.99, "lat": 39.74, "label": "Denver"}
ROUTE = {
    "id": "route-1",
    "name": "Route A",
    "source": "mapbox",
    "distance_miles": 100.04,
    "duration_seconds": 6000.4,
    "coordinates": [(-100.123456, 40.0), (-99.0, 40.0)],
}


def future(hours=2):
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


def make_body(**overrides):
    body = {
        "origin": DALLAS,
        "destination": DENVER,
        "departure_time": future(),
        "load_weight_lb": 45_000,
    }
    body.update(overrides)
    return body


CHECKPOINT = {
    "index": 0,
    "kind": "start",
    "segment_miles": 10.0,
    "risk": {"overall": "Low", "overall_score": 0},
}


def attach_checkpoints(routes, *args, **kwargs):
    for route in routes:
        route["checkpoints"] = [dict(CHECKPOINT)]
        route["missing_weather_count"] = 0
    return routes


class GeocodeViewTests(APISimpleTestCase):
    def test_short_query_returns_nothing_without_calling_mapbox(self):
        with patch("trips.views.mapbox.geocode") as mocked:
            response = self.client.get("/api/geocode/?q=ab")
        self.assertEqual(response.json(), {"results": []})
        mocked.assert_not_called()

    def test_mapbox_failure_is_502(self):
        with patch("trips.views.mapbox.geocode", side_effect=mapbox.MapboxError("down")):
            response = self.client.get("/api/geocode/?q=dallas")
        self.assertEqual(response.status_code, 502)


class RoutesViewTests(APISimpleTestCase):
    def post(self, body):
        return self.client.post("/api/routes/", body, format="json")

    def post_ok(self, body):
        with patch("trips.views.routing.get_route_options", return_value=[dict(ROUTE)]):
            with patch("trips.views.analysis.analyze_routes", side_effect=attach_checkpoints) as mocked:
                response = self.post(body)
        return response, mocked

    def test_returns_rounded_routes_with_checkpoints(self):
        response, _ = self.post_ok(make_body())
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        route = payload["routes"][0]
        self.assertEqual(route["distance_miles"], 100.0)
        self.assertEqual(route["duration_seconds"], 6000)
        self.assertEqual(route["coordinates"], [[-100.12346, 40.0], [-99.0, 40.0]])
        self.assertEqual(route["checkpoints"], [CHECKPOINT])
        self.assertTrue(route["recommended"])
        self.assertEqual(route["rank"], 1)
        self.assertEqual(route["summary"]["severe_miles"], 0.0)
        self.assertEqual(payload["recommendation"]["route_id"], "route-1")
        self.assertEqual(payload["load_weight_lb"], 45_000)
        self.assertEqual(payload["interval_miles"], 25)
        self.assertTrue(payload["departure_time"].endswith("Z"))
        self.assertEqual(payload["corridor"]["spacing_miles"], 3.0)
        self.assertEqual(payload["corridor"]["points"][0], [-100.1235, 40.0])

    def test_arguments_reach_the_analysis(self):
        _, mocked = self.post_ok(make_body(interval_miles=50, load_weight_lb=12_000))
        routes, departure, interval, load = mocked.call_args[0]
        self.assertEqual(interval, 50)
        self.assertEqual(load, 12_000)
        self.assertIsNotNone(departure.tzinfo)

    def test_missing_fields_are_400(self):
        self.assertEqual(self.post({"origin": DALLAS}).status_code, 400)
        body = make_body()
        del body["departure_time"]
        self.assertEqual(self.post(body).status_code, 400)

    def test_invalid_values_are_400(self):
        cases = {
            "past departure": make_body(departure_time=future(-5)),
            "departure too far ahead": make_body(departure_time=future(24 * 10)),
            "bad interval": make_body(interval_miles=15),
            "negative load": make_body(load_weight_lb=-1),
            "huge load": make_body(load_weight_lb=500_000),
        }
        for name, body in cases.items():
            with self.subTest(case=name):
                self.assertEqual(self.post(body).status_code, 400)

    def test_same_place_is_400(self):
        with patch("trips.views.routing.get_route_options") as mocked:
            response = self.post(make_body(destination=DALLAS))
        self.assertEqual(response.status_code, 400)
        mocked.assert_not_called()

    def test_error_mapping(self):
        cases = [
            (mapbox.NoRouteError("none"), 422),
            (mapbox.MapboxError("down"), 502),
        ]
        for error, status in cases:
            with self.subTest(error=type(error).__name__):
                with patch("trips.views.routing.get_route_options", side_effect=error):
                    response = self.post(make_body())
                self.assertEqual(response.status_code, status)

    def test_weather_failure_is_502(self):
        with patch("trips.views.routing.get_route_options", return_value=[dict(ROUTE)]):
            with patch(
                "trips.views.analysis.analyze_routes",
                side_effect=weather.WeatherError("weather down"),
            ):
                response = self.post(make_body())
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "weather down")

class HeatmapViewTests(APISimpleTestCase):
    def post(self, body):
        return self.client.post("/api/heatmap/", body, format="json")

    def test_returns_the_heatmap(self):
        payload = {"start": "2026-12-09T14:00:00Z", "hours": 49, "points": []}
        with patch("trips.views.heatmap.build_heatmap", return_value=payload) as mocked:
            response = self.post({"points": [[-96.8, 32.78]], "load_weight_lb": 45_000})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), payload)
        points, load = mocked.call_args[0]
        self.assertEqual(points, [(-96.8, 32.78)])
        self.assertEqual(load, 45_000)

    def test_invalid_requests_are_400(self):
        cases = {
            "no points": {"points": [], "load_weight_lb": 1000},
            "too many points": {"points": [[-96.8, 32.78]] * 251, "load_weight_lb": 1000},
            "coordinates out of range": {"points": [[-300, 32.78]], "load_weight_lb": 1000},
            "point with three values": {"points": [[1, 2, 3]], "load_weight_lb": 1000},
            "negative load": {"points": [[-96.8, 32.78]], "load_weight_lb": -5},
            "missing load": {"points": [[-96.8, 32.78]]},
        }
        for name, body in cases.items():
            with self.subTest(case=name):
                self.assertEqual(self.post(body).status_code, 400)

    def test_weather_failure_is_502(self):
        with patch(
            "trips.views.heatmap.build_heatmap", side_effect=weather.WeatherError("weather down")
        ):
            response = self.post({"points": [[-96.8, 32.78]], "load_weight_lb": 1000})
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "weather down")