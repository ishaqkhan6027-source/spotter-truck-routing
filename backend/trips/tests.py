from django.test import TestCase

# Create your tests here.
from django.test import SimpleTestCase

from .risk import (
    RiskLevel as R,
    assess_weather,
    classify_rain,
    classify_snow,
    classify_wind,
)


class ThresholdTests(SimpleTestCase):
    def test_wind_thresholds(self):
        cases = [
            (0, R.LOW), (24.9, R.LOW),
            (25, R.MODERATE), (34.9, R.MODERATE),
            (35, R.HIGH), (44.9, R.HIGH),
            (45, R.SEVERE), (54.9, R.SEVERE),
            (55, R.NO_TRAVEL), (80, R.NO_TRAVEL),
        ]
        for value, expected in cases:
            with self.subTest(wind=value):
                self.assertEqual(classify_wind(value), expected)

    def test_rain_thresholds(self):
        cases = [
            (0, R.LOW), (0.09, R.LOW),
            (0.10, R.MODERATE), (0.24, R.MODERATE),
            (0.25, R.HIGH), (0.49, R.HIGH),
            (0.50, R.SEVERE), (1.00, R.SEVERE),
            (1.01, R.NO_TRAVEL),
        ]
        for value, expected in cases:
            with self.subTest(rain=value):
                self.assertEqual(classify_rain(value), expected)

    def test_snow_thresholds(self):
        cases = [
            (0, R.LOW), (0.4, R.LOW),
            (0.5, R.MODERATE), (0.9, R.MODERATE),
            (1.0, R.HIGH), (1.9, R.HIGH),
            (2.0, R.SEVERE), (3.0, R.SEVERE),
            (3.01, R.NO_TRAVEL),
        ]
        for value, expected in cases:
            with self.subTest(snow=value):
                self.assertEqual(classify_snow(value), expected)


class LoadRuleTests(SimpleTestCase):
    def test_wind_55_is_no_travel_for_any_load(self):
        self.assertEqual(classify_wind(55, load_lb=0), R.NO_TRAVEL)
        self.assertEqual(classify_wind(60, load_lb=5_000), R.NO_TRAVEL)

    def test_wind_45_54_heavy_load_is_no_travel(self):
        self.assertEqual(classify_wind(50, load_lb=30_000), R.SEVERE)
        self.assertEqual(classify_wind(50, load_lb=30_001), R.NO_TRAVEL)
        self.assertEqual(classify_wind(45, load_lb=45_000), R.NO_TRAVEL)

    def test_wind_35_44_very_heavy_load_is_severe(self):
        self.assertEqual(classify_wind(40, load_lb=40_000), R.HIGH)
        self.assertEqual(classify_wind(40, load_lb=40_001), R.SEVERE)
        self.assertEqual(classify_wind(35, load_lb=60_000), R.SEVERE)

    def test_load_rules_do_not_apply_below_35_mph(self):
        self.assertEqual(classify_wind(30, load_lb=80_000), R.MODERATE)

    def test_load_does_not_affect_rain_or_snow(self):
        self.assertEqual(classify_rain(0.3), R.HIGH)
        self.assertEqual(classify_snow(1.5), R.HIGH)


class AssessmentTests(SimpleTestCase):
    def test_overall_is_worst_factor(self):
        result = assess_weather(30, 0.3, 0, load_lb=10_000)
        self.assertEqual(result.wind, R.MODERATE)
        self.assertEqual(result.rain, R.HIGH)
        self.assertEqual(result.overall, R.HIGH)

    def test_clear_weather_is_low(self):
        self.assertEqual(assess_weather(5, 0, 0, 20_000).overall, R.LOW)

    def test_load_escalation_is_explained(self):
        result = assess_weather(40, 0, 0, load_lb=45_000)
        self.assertEqual(result.overall, R.SEVERE)
        self.assertTrue(any("Load" in r for r in result.reasons))

    def test_negative_values_rejected(self):
        with self.assertRaises(ValueError):
            assess_weather(-1, 0, 0, 10_000)