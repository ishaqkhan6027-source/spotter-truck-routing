from unittest.mock import patch

from django.test import SimpleTestCase

from . import mapbox, routing

ORIGIN, DESTINATION = (-100.0, 40.0), (-90.0, 40.0)


def make_route(lat, duration=36000, lng_start=-100.0, lng_end=-90.0, points=11):
    step = (lng_end - lng_start) / (points - 1)
    return {
        "distance_miles": 500.0,
        "duration_seconds": duration,
        "coordinates": [(lng_start + i * step, lat) for i in range(points)],
    }


class GetRouteOptionsTests(SimpleTestCase):
    def test_three_mapbox_routes_are_sorted_and_named(self):
        routes = [make_route(40, 30000), make_route(42, 28000), make_route(38, 32000)]
        with patch("trips.routing.mapbox.fetch_routes", return_value=routes) as mocked:
            result = routing.get_route_options(ORIGIN, DESTINATION)
        self.assertEqual(mocked.call_count, 1)
        self.assertEqual([r["duration_seconds"] for r in result], [28000, 30000, 32000])
        self.assertEqual([r["name"] for r in result], ["Route A", "Route B", "Route C"])

    def test_detours_fill_missing_routes(self):
        def fake_fetch(origin, destination, via=None, alternatives=True):
            if via is None:
                return [make_route(40)]
            return [make_route(43 if via[1] > 40 else 37, duration=40000)]

        with patch("trips.routing.mapbox.fetch_routes", side_effect=fake_fetch) as mocked:
            result = routing.get_route_options(ORIGIN, DESTINATION)
        self.assertEqual(len(result), 3)
        self.assertEqual(mocked.call_count, 3)
        self.assertEqual({r["source"] for r in result}, {"mapbox", "detour"})

    def test_duplicate_detours_are_rejected(self):
        def fake_fetch(origin, destination, via=None, alternatives=True):
            return [make_route(40, duration=36500)]

        with patch("trips.routing.mapbox.fetch_routes", side_effect=fake_fetch) as mocked:
            result = routing.get_route_options(ORIGIN, DESTINATION)
        self.assertEqual(len(result), 1)
        self.assertEqual(mocked.call_count, 1 + len(routing.DETOUR_ATTEMPTS))

    def test_very_slow_detours_are_rejected(self):
        def fake_fetch(origin, destination, via=None, alternatives=True):
            if via is None:
                return [make_route(40)]
            return [make_route(43, duration=36000 * 3)]

        with patch("trips.routing.mapbox.fetch_routes", side_effect=fake_fetch):
            result = routing.get_route_options(ORIGIN, DESTINATION)
        self.assertEqual(len(result), 1)

    def test_detour_errors_are_ignored(self):
        def fake_fetch(origin, destination, via=None, alternatives=True):
            if via is None:
                return [make_route(40)]
            raise mapbox.MapboxError("boom")

        with patch("trips.routing.mapbox.fetch_routes", side_effect=fake_fetch):
            result = routing.get_route_options(ORIGIN, DESTINATION)
        self.assertEqual(len(result), 1)

    def test_very_short_trip_gets_no_detours(self):
        short = make_route(40, lng_start=-100.0, lng_end=-99.99)
        with patch("trips.routing.mapbox.fetch_routes", return_value=[short]) as mocked:
            result = routing.get_route_options(ORIGIN, DESTINATION)
        self.assertEqual(len(result), 1)
        self.assertEqual(mocked.call_count, 1)


class ResolvePlaceTests(SimpleTestCase):
    def test_text_query_uses_top_geocode_match(self):
        match = [{"label": "Dallas, Texas", "lng": -96.8, "lat": 32.78}]
        with patch("trips.routing.mapbox.geocode", return_value=match):
            place = routing.resolve_place({"query": "Dallas"})
        self.assertEqual(place, {"label": "Dallas, Texas", "lng": -96.8, "lat": 32.78})

    def test_unknown_text_raises(self):
        with patch("trips.routing.mapbox.geocode", return_value=[]):
            with self.assertRaises(mapbox.PlaceNotFound):
                routing.resolve_place({"query": "zzzzzz"})

    def test_coordinates_pass_through(self):
        place = routing.resolve_place({"lng": -96.8, "lat": 32.78, "label": ""})
        self.assertEqual(place["label"], "32.7800, -96.8000")