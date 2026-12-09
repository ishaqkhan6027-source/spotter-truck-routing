from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from .checkpoints import build_checkpoints
from .geo import cumulative_miles

DEPARTURE = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
LINE = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)]  # about 138 miles
TOTAL = cumulative_miles(LINE)[-1]
DURATION = 13_800


class BuildCheckpointsTests(SimpleTestCase):
    def build(self, coords=LINE, interval=50):
        return build_checkpoints(coords, DURATION, DEPARTURE, interval)

    def test_start_and_end(self):
        checkpoints = self.build()
        first, last = checkpoints[0], checkpoints[-1]
        self.assertEqual(first["kind"], "start")
        self.assertEqual(first["mile"], 0.0)
        self.assertEqual(first["eta"], DEPARTURE)
        self.assertEqual(last["kind"], "end")
        self.assertAlmostEqual(last["mile"], TOTAL, places=6)
        self.assertEqual(last["eta"], DEPARTURE + timedelta(seconds=DURATION))
        self.assertAlmostEqual(last["lng"], 2.0, places=6)

    def test_50_mile_spacing(self):
        checkpoints = self.build(interval=50)
        self.assertEqual([round(c["mile"]) for c in checkpoints[:3]], [0, 50, 100])
        self.assertEqual(len(checkpoints), 4)

    def test_25_mile_spacing(self):
        self.assertEqual(len(self.build(interval=25)), 7)

    def test_10_mile_spacing(self):
        checkpoints = self.build(interval=10)
        gaps = [b["mile"] - a["mile"] for a, b in zip(checkpoints, checkpoints[1:])]
        self.assertTrue(all(0 < gap <= 10 + 1e-9 for gap in gaps))

    def test_mark_close_to_the_end_is_skipped(self):
        # about 51 miles: the 50-mile mark would sit right next to the destination
        checkpoints = self.build(coords=[(0.0, 0.0), (0.74, 0.0)], interval=50)
        self.assertEqual([c["kind"] for c in checkpoints], ["start", "end"])

    def test_eta_is_proportional_to_distance(self):
        middle = self.build(interval=50)[1]
        expected = DURATION * 50 / TOTAL
        self.assertAlmostEqual((middle["eta"] - DEPARTURE).total_seconds(), expected, delta=1)

    def test_segment_miles_add_up_to_route_length(self):
        checkpoints = self.build(interval=25)
        self.assertAlmostEqual(sum(c["segment_miles"] for c in checkpoints), TOTAL, places=6)
        self.assertAlmostEqual(checkpoints[0]["segment_miles"], 12.5, places=6)

    def test_invalid_interval(self):
        with self.assertRaises(ValueError):
            self.build(interval=0)