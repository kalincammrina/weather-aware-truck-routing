from django.test import SimpleTestCase

from planner.risk import RAIN, SNOW, WIND, Risk, Weather, assess, wind_risk

L, M, H, S, N = Risk.LOW, Risk.MODERATE, Risk.HIGH, Risk.SEVERE, Risk.NO_TRAVEL


class BandEdgesTest(SimpleTestCase):
    """Every edge in the brief's table, on both sides."""

    def check(self, bands, cases):
        for value, expected in cases:
            with self.subTest(bands=bands.name, value=value):
                self.assertEqual(bands.classify(value), expected)

    def test_wind(self):
        self.check(WIND, [(0, L), (24.9, L), (25, M), (34.9, M), (35, H), (44.9, H),
                          (45, S), (54.9, S), (55, N), (80, N)])

    def test_rain(self):
        self.check(RAIN, [(0, L), (0.099, L), (0.10, M), (0.249, M), (0.25, H), (0.499, H),
                          (0.50, S), (1.00, S), (1.001, N)])

    def test_snow(self):
        self.check(SNOW, [(0, L), (0.49, L), (0.5, M), (0.99, M), (1.0, H), (1.99, H),
                          (2.0, S), (3.0, S), (3.01, N)])


class LoadRulesTest(SimpleTestCase):
    def test_55_mph_is_no_travel_for_any_load(self):
        self.assertEqual(wind_risk(55, 0)[0], N)

    def test_45_to_54_mph_over_30000_lb_is_no_travel(self):
        self.assertEqual(wind_risk(45, 30_001)[0], N)
        self.assertEqual(wind_risk(54.9, 79_000)[0], N)

    def test_45_to_54_mph_at_or_under_30000_lb_stays_severe(self):
        self.assertEqual(wind_risk(50, 30_000)[0], S)

    def test_35_to_44_mph_over_40000_lb_is_severe(self):
        self.assertEqual(wind_risk(35, 40_001)[0], S)
        self.assertEqual(wind_risk(44.9, 60_000)[0], S)

    def test_35_to_44_mph_at_or_under_40000_lb_stays_high(self):
        self.assertEqual(wind_risk(40, 40_000)[0], H)

    def test_load_does_not_change_lower_winds(self):
        self.assertEqual(wind_risk(30, 80_000)[0], M)

    def test_load_rule_reason_is_explained(self):
        level, reason = wind_risk(40, 45_000)
        self.assertEqual(level, S)
        self.assertIn("40,000 lb", reason)


class AssessTest(SimpleTestCase):
    def test_worst_condition_wins(self):
        a = assess(Weather(wind_mph=10, rain_in_hr=0.3, snow_in_hr=1.5), load_lb=20_000)
        self.assertEqual((a.wind, a.rain, a.snow, a.level), (L, H, H, H))
        self.assertEqual(len(a.reasons), 2)

    def test_load_can_be_the_deciding_factor(self):
        light = assess(Weather(wind_mph=47, rain_in_hr=0, snow_in_hr=0), load_lb=25_000)
        heavy = assess(Weather(wind_mph=47, rain_in_hr=0, snow_in_hr=0), load_lb=35_000)
        self.assertEqual(light.level, S)
        self.assertEqual(heavy.level, N)

    def test_calm_weather_is_low_with_no_reasons(self):
        a = assess(Weather(wind_mph=5, rain_in_hr=0, snow_in_hr=0), load_lb=80_000)
        self.assertEqual(a.level, L)
        self.assertEqual(a.reasons, [])

    def test_scores_stay_inside_their_level(self):
        for wind in range(0, 70, 3):
            for load in (10_000, 35_000, 45_000):
                a = assess(Weather(wind_mph=wind, rain_in_hr=0, snow_in_hr=0), load)
                with self.subTest(wind=wind, load=load):
                    self.assertEqual(int(a.wind_score), a.wind)
                    self.assertEqual(int(a.score), a.level)
