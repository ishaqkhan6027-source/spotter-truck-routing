from unittest.mock import patch

from rest_framework.test import APISimpleTestCase

from . import mapbox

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

    def test_returns_rounded_routes(self):
        with patch("trips.views.routing.get_route_options", return_value=[dict(ROUTE)]):
            response = self.post({"origin": DALLAS, "destination": DENVER})
        self.assertEqual(response.status_code, 200)
        route = response.json()["routes"][0]
        self.assertEqual(route["distance_miles"], 100.0)
        self.assertEqual(route["duration_seconds"], 6000)
        self.assertEqual(route["coordinates"], [[-100.12346, 40.0], [-99.0, 40.0]])

    def test_missing_fields_are_400(self):
        self.assertEqual(self.post({"origin": DALLAS}).status_code, 400)

    def test_same_place_is_400(self):
        with patch("trips.views.routing.get_route_options") as mocked:
            response = self.post({"origin": DALLAS, "destination": DALLAS})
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
                    response = self.post({"origin": DALLAS, "destination": DENVER})
                self.assertEqual(response.status_code, status)