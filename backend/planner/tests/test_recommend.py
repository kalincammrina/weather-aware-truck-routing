from django.test import SimpleTestCase

from planner.recommend import RouteScore, recommend

NAMES = {"A": "Route A", "B": "Route B", "C": "Route C"}


def score(rid, severe=0.0, high=0.0, avg=0.0, hours=10.0, no_travel=0.0):
    return RouteScore(rid, no_travel, severe, high, avg, hours * 3600)


class RecommendTest(SimpleTestCase):
    def test_fewest_severe_miles_beats_everything_after_it(self):
        rec = recommend([score("A", severe=10, hours=8), score("B", severe=0, high=200, avg=2, hours=14)], NAMES)
        self.assertEqual(rec.route_id, "B")
        self.assertIn("Fewer Severe miles than Route A", rec.reasons[0])

    def test_then_fewest_high_miles(self):
        rec = recommend([score("A", high=50, hours=8), score("B", high=20, avg=1.5, hours=12)], NAMES)
        self.assertEqual(rec.route_id, "B")

    def test_then_lowest_average_risk(self):
        rec = recommend([score("A", avg=0.8, hours=8), score("B", avg=0.4, hours=9)], NAMES)
        self.assertEqual(rec.route_id, "B")
        self.assertIn("Tied on Severe miles, High-risk miles", rec.reasons[0])

    def test_then_shortest_travel_time(self):
        rec = recommend([score("A", hours=9), score("B", hours=8), score("C", hours=10)], NAMES)
        self.assertEqual(rec.route_id, "B")
        self.assertEqual(rec.ranking, ["B", "A", "C"])
        self.assertIn("1 h 00 min faster", rec.reasons[0])

    def test_no_travel_miles_rank_worst(self):
        rec = recommend([score("A", no_travel=5, hours=5), score("B", severe=300, hours=20)], NAMES)
        self.assertEqual(rec.route_id, "B")

    def test_float_noise_does_not_break_a_tie(self):
        rec = recommend([score("A", severe=10.00001, hours=8), score("B", severe=10.0, hours=9)], NAMES)
        self.assertEqual(rec.route_id, "A")

    def test_warning_when_every_route_has_no_travel_weather(self):
        rec = recommend([score("A", no_travel=5), score("B", no_travel=9)], NAMES)
        self.assertEqual(rec.route_id, "A")
        self.assertTrue(rec.warnings)

    def test_warning_when_best_route_still_has_severe_weather(self):
        rec = recommend([score("A", severe=5), score("B", severe=9)], NAMES)
        self.assertIn("Severe", rec.warnings[0])

    def test_no_warning_on_a_clean_route(self):
        self.assertEqual(recommend([score("A"), score("B", hours=11)], NAMES).warnings, [])
