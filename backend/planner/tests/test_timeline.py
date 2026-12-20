from django.test import SimpleTestCase

from planner.timeline import BREAK_S, REST_S, elapsed_s, plan_stops

H = 3600


class StopsTest(SimpleTestCase):
    def test_short_trip_has_no_stops(self):
        self.assertEqual(plan_stops(7 * H), [])

    def test_break_after_8h_and_rest_after_11h(self):
        stops = plan_stops(12 * H)
        self.assertEqual([(s.kind, s.drive_s / H) for s in stops], [("break", 8), ("rest", 11)])

    def test_clocks_reset_after_a_rest(self):
        stops = plan_stops(30 * H)
        self.assertEqual(
            [(s.kind, s.drive_s / H) for s in stops],
            [("break", 8), ("rest", 11), ("break", 19), ("rest", 22)],
        )

    def test_no_stop_when_trip_ends_exactly_at_a_limit(self):
        self.assertEqual(plan_stops(8 * H), [])

    def test_hos_off(self):
        self.assertEqual(plan_stops(30 * H, hos=False), [])


class ElapsedTest(SimpleTestCase):
    def test_elapsed_adds_stops_already_taken(self):
        stops = plan_stops(20 * H)
        self.assertEqual(elapsed_s(4 * H, stops), 4 * H)
        self.assertEqual(elapsed_s(8 * H, stops), 8 * H)  # arrives, then breaks
        self.assertEqual(elapsed_s(9 * H, stops), 9 * H + BREAK_S)
        self.assertEqual(elapsed_s(12 * H, stops), 12 * H + BREAK_S + REST_S)
