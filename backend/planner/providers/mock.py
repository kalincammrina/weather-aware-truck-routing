"""Deterministic offline providers (``PROVIDERS=mock``).

They let the whole app, the UI and the test suite run with no network. The
weather is an analytic field with a few storms drifting east over time, so
the risk logic, the recommendation and the heatmap slider all have
something interesting to show.
"""
from __future__ import annotations

import math
import re
from typing import Sequence

from ..geo import LatLon, cumulative_miles, haversine_mi, lerp
from ..types import Place, ProviderError, RawRoute, WeatherSeries

CITIES: dict[str, LatLon] = {
    "Atlanta, GA, US": (33.749, -84.388),
    "Chicago, IL, US": (41.8781, -87.6298),
    "Dallas, TX, US": (32.7767, -96.797),
    "Denver, CO, US": (39.7392, -104.9903),
    "Houston, TX, US": (29.7604, -95.3698),
    "Kansas City, MO, US": (39.0997, -94.5786),
    "Los Angeles, CA, US": (34.0522, -118.2437),
    "Memphis, TN, US": (35.1495, -90.049),
    "Minneapolis, MN, US": (44.9778, -93.265),
    "Nashville, TN, US": (36.1627, -86.7816),
    "New York, NY, US": (40.7128, -74.006),
    "Oklahoma City, OK, US": (35.4676, -97.5164),
    "Omaha, NE, US": (41.2565, -95.9345),
    "Phoenix, AZ, US": (33.4484, -112.074),
    "Salt Lake City, UT, US": (40.7608, -111.891),
    "St. Louis, MO, US": (38.627, -90.1994),
}

COORDS = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")


class MockGeocoder:
    def search(self, query: str, limit: int = 5) -> list[Place]:
        m = COORDS.match(query)
        if m:
            return [Place(f"{m[1]}, {m[2]}", float(m[1]), float(m[2]))]
        q = query.strip().lower()
        hits = [Place(name, *ll) for name, ll in CITIES.items() if q in name.lower()]
        return hits[:limit]


class MockRouter:
    """Smooth curved roads through the waypoints at varying speeds."""

    def fetch(self, waypoints: Sequence[LatLon], alternatives: bool) -> list[RawRoute]:
        if haversine_mi(waypoints[0], waypoints[-1]) < 1:
            raise ProviderError("Origin and destination are the same place.", status=422)
        bends = [0.04, -0.09] if alternatives else [0.02]
        return [self._route(waypoints, b) for b in bends]

    @staticmethod
    def _route(waypoints: Sequence[LatLon], bend: float) -> RawRoute:
        points: list[LatLon] = []
        for a, b in zip(waypoints, waypoints[1:]):
            n = max(8, int(haversine_mi(a, b) / 2))
            kx = math.cos(math.radians((a[0] + b[0]) / 2))
            dx, dy = (b[1] - a[1]) * kx, b[0] - a[0]
            for i in range(n + (1 if b == waypoints[-1] else 0)):
                t = i / n
                side = bend * math.sin(math.pi * t)
                lat = lerp(a[0], b[0], t) + dx * side
                lon = lerp(a[1], b[1], t) - dy * side / kx
                points.append((lat, lon))
        cum = cumulative_miles(points)
        total = cum[-1]
        durations = []
        for i in range(len(points) - 1):
            mid = (cum[i] + cum[i + 1]) / 2
            # Slow near cities, a little over the truck cap on open highway.
            mph = 35 if mid < 12 or total - mid < 12 else 62 + 8 * math.sin(mid / 37)
            durations.append((cum[i + 1] - cum[i]) / mph * 3600)
        return RawRoute(
            points=points,
            distance_m=total * 1609.344,
            duration_s=sum(durations),
            summary=f"Mock highway {abs(int(bend * 100))}",
            segment_durations_s=durations,
        )


# (lat0, lon0, lon drift in deg/hour, radius deg, peak wind mph, peak rain in/hr, peak snow in/hr)
STORMS = [
    (36.5, -101.0, 0.35, 2.4, 52.0, 0.9, 0.0),
    (43.5, -96.0, 0.25, 2.0, 40.0, 0.0, 2.6),
    (33.0, -92.0, 0.45, 1.6, 30.0, 1.15, 0.0),
]
CYCLE_H = 96  # storms loop so the demo always has weather in the next days


class MockWeather:
    def hourly(self, points: Sequence[LatLon], start_s: int, end_s: int) -> list[WeatherSeries]:
        start = start_s - start_s % 3600
        times = list(range(start, end_s + 3600, 3600))
        return [self._series(p, times) for p in points]

    @staticmethod
    def _series(p: LatLon, times: list[int]) -> WeatherSeries:
        wind, gust, rain, snow, temp = [], [], [], [], []
        for t in times:
            hour = (t / 3600) % CYCLE_H
            w, r, s = 8.0 + 4 * math.sin(p[1] / 3 + hour / 7), 0.0, 0.0
            for lat0, lon0, drift, radius, pw, pr, ps in STORMS:
                lon_c = lon0 + drift * (hour - CYCLE_H / 2)
                d2 = ((p[0] - lat0) ** 2 + ((p[1] - lon_c) * 0.8) ** 2) / radius**2
                k = math.exp(-d2)
                w += pw * k
                r += pr * k
                s += ps * k
            wind.append(round(w, 1))
            gust.append(round(w * 1.35, 1))
            rain.append(round(r, 3))
            snow.append(round(s, 3))
            temp.append(round(60 - (p[0] - 30) * 1.8, 1))
        return WeatherSeries(times, wind, gust, rain, snow, temp)
