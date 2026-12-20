from django.test import SimpleTestCase

from planner.alternatives import find_routes, overlap
from planner.types import ProviderError, RawRoute

from .helpers import straight_route


def line(lon, miles=200, mph=50):
    return straight_route(miles, mph=mph, step_deg=0.02, lon=lon)


class FakeRouter:
    """Returns ``main`` for the direct request, then ``vias`` one per via request."""

    def __init__(self, main, vias):
        self.main, self.vias, self.calls = main, list(vias), []

    def fetch(self, waypoints, alternatives):
        self.calls.append((len(waypoints), alternatives))
        if alternatives:
            return list(self.main)
        item = self.vias.pop(0) if self.vias else ProviderError("no road")
        if isinstance(item, Exception):
            raise item
        return [item]


class FindRoutesTest(SimpleTestCase):
    def test_uses_api_alternatives_when_there_are_enough(self):
        router = FakeRouter([line(-95), line(-94), line(-93)], [])
        self.assertEqual(len(find_routes(router, (35, -95), (38, -95), 3)), 3)
        self.assertEqual(router.calls, [(2, True)])

    def test_fills_up_with_via_routes(self):
        router = FakeRouter([line(-95)], [line(-94), line(-93)])
        routes = find_routes(router, (35, -95), (38, -95), 3)
        self.assertEqual(len(routes), 3)
        self.assertEqual(router.calls, [(2, True), (3, False), (3, False)])

    def test_skips_duplicates_slow_detours_and_failed_vias(self):
        router = FakeRouter(
            [line(-95)],
            [line(-95), line(-94, mph=25), ProviderError("sea"), line(-94), line(-93)],
        )
        routes = find_routes(router, (35, -95), (38, -95), 3)
        self.assertEqual(len(routes), 3)
        self.assertEqual(sorted(round(r.points[0][1]) for r in routes), [-95, -94, -93])

    def test_returns_fewer_rather_than_bad_routes(self):
        router = FakeRouter([line(-95)], [line(-95)] * 8)
        self.assertEqual(len(find_routes(router, (35, -95), (38, -95), 3)), 1)

    def test_sorted_fastest_first(self):
        router = FakeRouter([line(-95, mph=45), line(-94, mph=55), line(-93, mph=50)], [])
        speeds = [r.distance_m / r.duration_s for r in find_routes(router, (35, -95), (38, -95), 3)]
        self.assertEqual(speeds, sorted(speeds, reverse=True))


class OverlapTest(SimpleTestCase):
    def test_identical_routes_overlap_fully(self):
        self.assertEqual(overlap(line(-95), line(-95)), 1.0)

    def test_parallel_routes_far_apart_do_not_overlap(self):
        self.assertEqual(overlap(line(-95), line(-94)), 0.0)

    def test_partly_shared_route(self):
        a = line(-95, miles=200)
        b = RawRoute(points=a.points[: len(a.points) // 2] + [(p[0], p[1] + 1) for p in a.points[len(a.points) // 2 :]],
                     distance_m=0, duration_s=1)
        self.assertAlmostEqual(overlap(a, b), 0.5, delta=0.05)
