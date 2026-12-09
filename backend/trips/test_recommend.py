from django.test import SimpleTestCase

from .recommend import format_duration, recommend_routes, summarize_route


def make_route(name, duration, levels, missing=0):
    """`levels` is a list of (risk score 0-4, segment miles)."""
    return {
        "id": name.lower().replace(" ", "-"),
        "name": name,
        "duration_seconds": duration,
        "checkpoints": [
            {"risk": {"overall_score": score}, "segment_miles": miles}
            for score, miles in levels
        ],
        "missing_weather_count": missing,
    }


def winner(*routes):
    recommendation = recommend_routes(list(routes))
    return recommendation["route_name"]


class SummaryTests(SimpleTestCase):
    def test_miles_by_level_and_weighted_average(self):
        route = make_route("A", 3600, [(0, 10), (2, 10), (3, 5), (4, 5)])
        summary = summarize_route(route)
        self.assertEqual(
            summary["miles_by_level"],
            {"Low": 10.0, "Moderate": 0.0, "High": 10.0, "Severe": 5.0, "No Travel": 5.0},
        )
        self.assertEqual(summary["average_risk"], 1.83)  # 55 / 30
        self.assertEqual(summary["worst_level"], "No Travel")

    def test_average_is_weighted_by_miles_not_checkpoints(self):
        route = make_route("A", 3600, [(4, 1), (0, 99)])
        self.assertEqual(summarize_route(route)["average_risk"], 0.04)

    def test_route_without_checkpoints(self):
        summary = summarize_route({"duration_seconds": 100})
        self.assertEqual(summary["average_risk"], 0.0)
        self.assertEqual(summary["worst_level"], "Low")


class RankingTests(SimpleTestCase):
    def test_fewest_severe_miles_beats_everything_else(self):
        a = make_route("Route A", 3600, [(3, 10)])    # fast, 10 Severe miles
        b = make_route("Route B", 7200, [(2, 100)])   # slow, 100 High miles
        self.assertEqual(winner(a, b), "Route B")

    def test_high_miles_decide_when_severe_ties(self):
        a = make_route("Route A", 3600, [(2, 50), (0, 50)])
        b = make_route("Route B", 7200, [(2, 10), (0, 90)])
        self.assertEqual(winner(a, b), "Route B")

    def test_average_risk_decides_when_severe_and_high_tie(self):
        a = make_route("Route A", 3600, [(1, 100)])   # all Moderate
        b = make_route("Route B", 7200, [(0, 100)])   # all Low
        self.assertEqual(winner(a, b), "Route B")

    def test_travel_time_decides_when_risk_is_identical(self):
        a = make_route("Route A", 7200, [(1, 100)])
        b = make_route("Route B", 3600, [(1, 100)])
        self.assertEqual(winner(a, b), "Route B")

    def test_no_travel_conditions_rank_last(self):
        blocked = make_route("Route A", 3600, [(4, 10), (0, 90)])    # 0 Severe miles
        risky = make_route("Route B", 3600, [(3, 40), (0, 60)])      # 40 Severe miles
        self.assertEqual(winner(blocked, risky), "Route B")

    def test_sub_tenth_mile_differences_are_ignored(self):
        a = make_route("Route A", 3600, [(3, 10.04), (0, 89.96)])
        b = make_route("Route B", 7200, [(3, 10.01), (0, 89.99)])
        self.assertEqual(winner(a, b), "Route A")  # tie on risk, A is faster

    def test_travel_times_within_a_minute_are_ties(self):
        a = make_route("Route A", 3620, [(0, 100)])
        b = make_route("Route B", 3600, [(0, 100)])
        recommend_routes([a, b])
        self.assertEqual(a["vs_recommended"], "Equivalent to Route B")


class OutputTests(SimpleTestCase):
    def test_ranks_and_comparison_text(self):
        a = make_route("Route A", 3600, [(3, 20)])
        b = make_route("Route B", 3700, [(2, 20)])
        c = make_route("Route C", 4000, [(0, 20)])
        recommendation = recommend_routes([a, b, c])
        self.assertEqual((c["rank"], b["rank"], a["rank"]), (1, 2, 3))
        self.assertTrue(c["recommended"])
        self.assertFalse(a["recommended"])
        self.assertIsNone(c["vs_recommended"])
        self.assertEqual(a["vs_recommended"], "20 more Severe miles than Route C")
        self.assertEqual(b["vs_recommended"], "20 more High miles than Route C")
        self.assertIn("Route C", recommendation["reason"])

    def test_reason_names_the_deciding_criterion(self):
        a = make_route("Route A", 3600, [(3, 20)])
        b = make_route("Route B", 3600, [(0, 20)])
        reason = recommend_routes([a, b])["reason"]
        self.assertIn("fewer Severe miles", reason)
        self.assertIn("0 vs 20", reason)

    def test_extra_time_versus_fastest_is_reported(self):
        a = make_route("Route A", 3600, [(3, 10)])
        b = make_route("Route B", 7200, [(0, 10)])
        recommendation = recommend_routes([a, b])
        self.assertEqual(recommendation["route_name"], "Route B")
        self.assertEqual(recommendation["extra_minutes_vs_fastest"], 60)
        self.assertIn("1h 00m longer than the fastest route", recommendation["reason"])

    def test_identical_routes_pick_the_fastest(self):
        a = make_route("Route A", 7200, [(0, 100)])
        b = make_route("Route B", 3600, [(0, 100)])
        recommendation = recommend_routes([a, b])
        self.assertEqual(recommendation["route_name"], "Route B")
        self.assertIn("same weather risk", recommendation["reason"])

    def test_single_route(self):
        recommendation = recommend_routes([make_route("Route A", 3600, [(0, 10)])])
        self.assertIn("only route", recommendation["reason"])

    def test_advisory_when_every_route_has_no_travel(self):
        a = make_route("Route A", 3600, [(4, 10)])
        b = make_route("Route B", 3600, [(4, 20)])
        recommendation = recommend_routes([a, b])
        self.assertEqual(recommendation["route_name"], "Route A")
        self.assertIn("No Travel", recommendation["advisories"][0])

    def test_advisory_for_missing_weather(self):
        a = make_route("Route A", 3600, [(0, 10)], missing=2)
        recommendation = recommend_routes([a])
        self.assertIn("2 checkpoint", recommendation["advisories"][0])

    def test_no_routes(self):
        self.assertIsNone(recommend_routes([]))

    def test_format_duration(self):
        self.assertEqual(format_duration(45 * 60), "45m")
        self.assertEqual(format_duration(13 * 3600 + 5 * 60), "13h 05m")