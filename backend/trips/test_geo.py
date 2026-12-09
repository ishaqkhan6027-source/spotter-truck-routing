from django.test import SimpleTestCase

from .geo import (
    cumulative_miles,
    haversine_miles,
    offset_perpendicular,
    overlap_fraction,
    point_at_mile,
    resample,
)

NORTH_LINE = [(0.0, 0.0), (0.0, 1.0), (0.0, 2.0)]
EAST_LINE = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)]


class GeoTests(SimpleTestCase):
    def test_haversine_one_degree_at_equator(self):
        self.assertAlmostEqual(haversine_miles((0, 0), (1, 0)), 69.09, delta=0.1)

    def test_point_at_mile_midpoint_and_clamping(self):
        cumulative = cumulative_miles(NORTH_LINE)
        middle = point_at_mile(NORTH_LINE, cumulative, cumulative[-1] / 2)
        self.assertAlmostEqual(middle[1], 1.0, places=3)
        self.assertEqual(point_at_mile(NORTH_LINE, cumulative, -5), (0.0, 0.0))
        self.assertEqual(point_at_mile(NORTH_LINE, cumulative, 9999), (0.0, 2.0))

    def test_resample_spacing(self):
        points = resample(NORTH_LINE, 10.0)
        self.assertAlmostEqual(len(points), 15, delta=2)

    def test_offset_perpendicular_goes_left_of_travel(self):
        cumulative = cumulative_miles(EAST_LINE)
        total = cumulative[-1]
        left = offset_perpendicular(EAST_LINE, cumulative, total / 2, 10)
        right = offset_perpendicular(EAST_LINE, cumulative, total / 2, -10)
        self.assertAlmostEqual(left[0], 1.0, places=2)
        self.assertAlmostEqual(left[1], 10 / 69.0, places=3)
        self.assertAlmostEqual(right[1], -10 / 69.0, places=3)

    def test_overlap_identical_and_disjoint(self):
        far_line = [(0.0, 5.0), (2.0, 5.0)]
        self.assertEqual(overlap_fraction(EAST_LINE, EAST_LINE), 1.0)
        self.assertEqual(overlap_fraction(EAST_LINE, far_line), 0.0)