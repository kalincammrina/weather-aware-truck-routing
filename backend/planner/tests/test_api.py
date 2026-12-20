from datetime import datetime, timedelta, timezone

from django.conf import settings
from django.test import SimpleTestCase, override_settings

from planner.providers import get_providers

PLANNER = {**settings.PLANNER, "PROVIDERS": "mock"}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}


def body(**over):
    dep = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
    data = {
        "origin": {"label": "Dallas, TX", "lat": 32.7767, "lon": -96.797},
        "destination": {"label": "Chicago, IL", "lat": 41.8781, "lon": -87.6298},
        "departure": dep.isoformat(),
        "load_lb": 42000,
        "interval_mi": 25,
    }
    data.update(over)
    return data


@override_settings(PLANNER=PLANNER, CACHES=CACHES)
class PlanApiTest(SimpleTestCase):
    def setUp(self):
        get_providers.cache_clear()

    def tearDown(self):
        get_providers.cache_clear()

    def post(self, data):
        return self.client.post("/api/plan", data, content_type="application/json")

    def test_plan_returns_three_routes_and_a_recommendation(self):
        resp = self.post(body())
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertGreaterEqual(len(data["routes"]), 3)
        rec = data["recommendation"]
        self.assertIn(rec["route_id"], {r["id"] for r in data["routes"]})
        self.assertEqual([r["recommended"] for r in data["routes"]].count(True), 1)
        for route in data["routes"]:
            cps = route["checkpoints"]
            self.assertEqual(cps[0]["miles"], 0)
            self.assertAlmostEqual(cps[-1]["miles"], route["distance_mi"], delta=0.1)
            self.assertTrue(all(b["miles"] - a["miles"] <= 25.01 for a, b in zip(cps, cps[1:])))
            etas = [cp["eta"] for cp in cps]
            self.assertEqual(etas, sorted(etas))
            self.assertAlmostEqual(sum(route["miles_by_level"].values()), route["distance_mi"], delta=0.5)

    def test_interval_changes_checkpoint_count(self):
        counts = {}
        for interval in (10, 25, 50):
            data = self.post(body(interval_mi=interval)).json()
            counts[interval] = len(data["routes"][0]["checkpoints"])
        self.assertGreater(counts[10], counts[25])
        self.assertGreater(counts[25], counts[50])

    def test_heatmap_for_a_plan(self):
        plan_id = self.post(body()).json()["plan_id"]
        resp = self.client.get(f"/api/plan/{plan_id}/heatmap")
        self.assertEqual(resp.status_code, 200)
        heat = resp.json()
        self.assertEqual(heat["frames"], 49)
        n = len(heat["cells"])
        self.assertGreater(n, 0)
        self.assertLessEqual(n, settings.PLANNER["HEATMAP_MAX_CELLS"])
        for key in ("wind_score", "rain_score", "snow_score", "wind_mph", "rain_in", "snow_in"):
            self.assertEqual(len(heat[key]), n * 49)

    def test_unknown_plan_heatmap_is_404(self):
        self.assertEqual(self.client.get("/api/plan/nope/heatmap").status_code, 404)

    def test_validation_errors(self):
        past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        cases = [
            body(departure=past),
            body(load_lb=-5),
            body(load_lb=200_000),
            body(interval_mi=30),
            body(destination=body()["origin"]),
        ]
        for data in cases:
            with self.subTest(data=data):
                self.assertEqual(self.post(data).status_code, 400)

    def test_geocode(self):
        resp = self.client.get("/api/geocode", {"q": "memph"})
        self.assertEqual(resp.json()["results"][0]["label"], "Memphis, TN, US")
        self.assertEqual(self.client.get("/api/geocode", {"q": "m"}).json()["results"], [])
