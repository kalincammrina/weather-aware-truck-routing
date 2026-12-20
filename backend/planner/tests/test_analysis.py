from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from planner import analysis
from planner.risk import Risk, Weather, assess
from planner.types import WeatherSeries

from .helpers import straight_route

DEPART = datetime(2026, 12, 21, 8, 0, tzinfo=timezone.utc)


class CheckpointMilesTest(SimpleTestCase):
    def test_every_interval_plus_destination(self):
        self.assertEqual(analysis.checkpoint_miles(100, 25), [0, 25, 50, 75, 100])
        self.assertEqual(analysis.checkpoint_miles(101, 25), [0, 25, 50, 75, 100, 101])

    def test_no_checkpoint_hugging_the_destination(self):
        self.assertEqual(analysis.checkpoint_miles(100.3, 25), [0, 25, 50, 75, 100.3])

    def test_all_three_intervals(self):
        for interval, count in ((10, 31), (25, 13), (50, 7)):
            with self.subTest(interval=interval):
                self.assertEqual(len(analysis.checkpoint_miles(300, interval)), count)

    def test_coverage_splits_the_route_exactly(self):
        marks = analysis.checkpoint_miles(101, 25)
        spans = analysis.coverage(marks)
        self.assertEqual(spans[0], (0.0, 12.5))
        self.assertEqual(spans[-1], (100.5, 101))
        self.assertAlmostEqual(sum(b - a for a, b in spans), 101)


class ProfileTest(SimpleTestCase):
    def test_route_length_matches(self):
        p = analysis.build_profile(straight_route(100), 65, hos=False)
        self.assertAlmostEqual(p.miles, 100, delta=0.05)

    def test_segments_faster_than_the_truck_are_slowed(self):
        p = analysis.build_profile(straight_route(130, mph=80), max_speed_mph=65, hos=False)
        self.assertAlmostEqual(p.drive_s / 3600, 2.0, delta=0.01)

    def test_slower_segments_are_kept(self):
        p = analysis.build_profile(straight_route(100, mph=50), max_speed_mph=65, hos=False)
        self.assertAlmostEqual(p.drive_s / 3600, 2.0, delta=0.01)

    def test_eta_uses_driving_time_to_each_checkpoint(self):
        p = analysis.build_profile(straight_route(100, mph=50), 65, hos=False)
        cps = analysis.place_checkpoints(p, 25, DEPART)
        self.assertEqual([round(cp.miles) for cp in cps], [0, 25, 50, 75, 100])
        hours = [(cp.eta - DEPART).total_seconds() / 3600 for cp in cps]
        for got, want in zip(hours, [0, 0.5, 1.0, 1.5, 2.0]):
            self.assertAlmostEqual(got, want, delta=0.01)

    def test_eta_includes_hos_stops(self):
        # 600 mi at 50 mph = 12 h driving: a 30 min break at 8 h, a 10 h rest at 11 h.
        p = analysis.build_profile(straight_route(600, mph=50, step_deg=0.05), 65, hos=True)
        cps = analysis.place_checkpoints(p, 50, DEPART)
        by_mile = {round(cp.miles): (cp.eta - DEPART).total_seconds() / 3600 for cp in cps}
        self.assertAlmostEqual(by_mile[350], 7.0, delta=0.02)
        self.assertAlmostEqual(by_mile[450], 9.5, delta=0.02)  # 9 h driving + break
        self.assertAlmostEqual(by_mile[600], 22.5, delta=0.02)  # 12 h + 0.5 + 10

    def test_without_segment_durations_time_is_spread_by_distance(self):
        route = straight_route(100, mph=50)
        route.segment_durations_s = None
        p = analysis.build_profile(route, 65, hos=False)
        self.assertAlmostEqual(p.drive_s_at(50) / 3600, 1.0, delta=0.01)


class WeatherAtEtaTest(SimpleTestCase):
    def setUp(self):
        t0 = int(DEPART.timestamp())
        self.series = WeatherSeries(
            times=[t0, t0 + 3600, t0 + 7200],
            wind_mph=[10, 30, 50],
            gust_mph=[15, 40, 60],
            rain_in=[0.0, 0.2, 0.6],
            snow_in=[0.0, 0.0, 0.0],
        )

    def test_wind_is_interpolated_between_hours(self):
        self.assertEqual(self.series.at(DEPART.timestamp() + 1800).wind_mph, 20)

    def test_precip_uses_the_hour_being_driven_through(self):
        # At 08:30 the truck is in the 08:00-09:00 hour, stamped 09:00.
        self.assertEqual(self.series.at(DEPART.timestamp() + 1800).rain_in_hr, 0.2)
        self.assertEqual(self.series.at(DEPART.timestamp() + 3600).rain_in_hr, 0.6)

    def test_times_past_the_series_clamp_to_the_last_hour(self):
        self.assertEqual(self.series.at(DEPART.timestamp() + 99_999).wind_mph, 50)


class ScoreRouteTest(SimpleTestCase):
    def analyse(self, levels_wind):
        p = analysis.build_profile(straight_route(100), 65, hos=False)
        cps = analysis.place_checkpoints(p, 25, DEPART)
        for cp, wind in zip(cps, levels_wind):
            cp.weather = Weather(wind_mph=wind, rain_in_hr=0, snow_in_hr=0)
            cp.risk = assess(cp.weather, load_lb=20_000)
        return analysis.score_route(p, cps)

    def test_miles_by_level_use_nearest_checkpoint(self):
        # Checkpoints at 0, 25, 50, 75, 100 mi: Low, Severe, Low, High, Low.
        a = self.analyse([5, 50, 5, 40, 5])
        self.assertAlmostEqual(a.miles_by_level[Risk.SEVERE], 25, delta=0.1)
        self.assertAlmostEqual(a.miles_by_level[Risk.HIGH], 25, delta=0.1)
        self.assertAlmostEqual(sum(a.miles_by_level.values()), a.profile.miles, delta=1e-6)
        self.assertAlmostEqual(a.avg_risk, (3 * 25 + 2 * 25) / a.profile.miles, delta=0.01)
        self.assertEqual(a.max_level, Risk.SEVERE)

    def test_risk_segments_merge_neighbours(self):
        a = self.analyse([5, 5, 50, 50, 5])
        segs = analysis.risk_segments(a)
        self.assertEqual([s["level"] for s in segs], [0, 3, 0])
        self.assertAlmostEqual(segs[1]["start"], 37.5, delta=0.1)
        self.assertAlmostEqual(segs[1]["end"], 87.5, delta=0.1)
        self.assertGreaterEqual(len(segs[1]["path"]), 2)

    def test_track_carries_miles_and_driving_time(self):
        p = analysis.build_profile(straight_route(100), 65, hos=False)
        track = analysis.simplified_track(p)
        self.assertEqual(len(track["path"]), 2)  # a straight line simplifies to its ends
        self.assertAlmostEqual(track["miles"][-1], 100, delta=0.05)
        self.assertAlmostEqual(track["drive_s"][-1], 7200, delta=10)
