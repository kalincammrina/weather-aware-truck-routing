"""Weather risk heatmap along the trip corridor, for hours 0-48 after departure.

The grid is regular in Web Mercator (equal steps of longitude and of
Mercator y), the projection the map uses, so the browser can stretch it
over the map as a single image with no distortion. Only cells within the
corridor around the routes are fetched and returned; the rest are left
transparent.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Sequence

from .geo import LatLon, cumulative_miles, inverse_mercator_y, mercator_y, point_at
from .providers.base import WeatherSource
from .risk import assess

MILES_PER_DEG_LAT = 69.05


@dataclass
class Grid:
    west: float
    east: float
    y_south: float
    y_north: float
    cols: int
    rows: int
    cells: list[int]  # flat indices (row * cols + col), row 0 at the north edge

    def center(self, index: int) -> LatLon:
        r, c = divmod(index, self.cols)
        lon = self.west + (c + 0.5) * (self.east - self.west) / self.cols
        y = self.y_north - (r + 0.5) * (self.y_north - self.y_south) / self.rows
        return (inverse_mercator_y(y), lon)

    def bounds(self) -> dict:
        return {
            "south": round(inverse_mercator_y(self.y_south), 5),
            "north": round(inverse_mercator_y(self.y_north), 5),
            "west": round(self.west, 5),
            "east": round(self.east, 5),
        }


def corridor_grid(routes: Sequence[Sequence[LatLon]], max_cells: int, corridor_mi: float = 30.0) -> Grid:
    lats = [p[0] for r in routes for p in r]
    lons = [p[1] for r in routes for p in r]
    pad = max(0.4, 0.08 * max(max(lats) - min(lats), max(lons) - min(lons)))
    west, east = min(lons) - pad, max(lons) + pad
    y_south, y_north = mercator_y(min(lats) - pad), mercator_y(max(lats) + pad)
    width = math.radians(east - west)  # Mercator x in the same units as y
    height = y_north - y_south

    samples = [s for r in routes for s in _resample(r, 5.0)]
    target = max_cells * 3
    while True:
        cols = max(4, round(math.sqrt(target * width / height)))
        rows = max(4, round(target / cols))
        cell_mi = (east - west) / cols * MILES_PER_DEG_LAT * math.cos(math.radians(sum(lats) / len(lats)))
        radius = max(corridor_mi, 1.2 * cell_mi)
        grid = Grid(west, east, y_south, y_north, cols, rows, [])
        near = _Buckets(samples, radius)
        grid.cells = [i for i in range(cols * rows) if near.near(grid.center(i))]
        if len(grid.cells) <= max_cells or target < 40:
            return grid
        target = int(target * 0.8)


def build_heatmap(
    weather: WeatherSource,
    routes: Sequence[Sequence[LatLon]],
    departure: datetime,
    load_lb: float,
    hours: int,
    max_cells: int,
) -> dict:
    grid = corridor_grid(routes, max_cells)
    start = departure.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    start_s = int(start.timestamp())
    end_s = start_s + hours * 3600
    centers = [grid.center(i) for i in grid.cells]
    series = weather.hourly(centers, start_s, end_s)

    frames = hours + 1
    out = {k: [] for k in ("wind_score", "rain_score", "snow_score", "wind_mph", "rain_in", "snow_in")}
    for s in series:  # cell-major: values for cell k are [k*frames:(k+1)*frames]
        for h in range(frames):
            wx = s.at(start_s + h * 3600)
            a = assess(wx, load_lb)
            out["wind_score"].append(round(a.wind_score * 100))
            out["rain_score"].append(round(a.rain_score * 100))
            out["snow_score"].append(round(a.snow_score * 100))
            out["wind_mph"].append(round(wx.wind_mph))
            out["rain_in"].append(round(wx.rain_in_hr * 100))
            out["snow_in"].append(round(wx.snow_in_hr * 100))

    return {
        "bounds": grid.bounds(),
        "cols": grid.cols,
        "rows": grid.rows,
        "cells": grid.cells,
        "start": start.isoformat(),
        "times": [(start + timedelta(hours=h)).isoformat() for h in range(frames)],
        "frames": frames,
        "scale": {"score": 100, "wind_mph": 1, "rain_in": 100, "snow_in": 100},
        **out,
    }


def _resample(points: Sequence[LatLon], step_mi: float) -> list[LatLon]:
    cum = cumulative_miles(points)
    n = max(2, int(cum[-1] / step_mi) + 1)
    return [point_at(points, cum, cum[-1] * i / (n - 1)) for i in range(n)]


class _Buckets:
    """Route samples bucketed by degree cells for fast "is it near" checks."""

    def __init__(self, samples: Sequence[LatLon], radius_mi: float):
        self.r_deg = radius_mi / MILES_PER_DEG_LAT
        self.size = self.r_deg / 0.5  # longitude degrees shrink to ~0.5 lat degrees at 60N
        self.buckets: dict[tuple[int, int], list[LatLon]] = {}
        for q in samples:
            self.buckets.setdefault(self._key(q), []).append(q)

    def _key(self, p: LatLon) -> tuple[int, int]:
        return (math.floor(p[0] / self.size), math.floor(p[1] / self.size))

    def near(self, p: LatLon) -> bool:
        kx = math.cos(math.radians(p[0]))
        r2 = self.r_deg**2
        ki, kj = self._key(p)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for q in self.buckets.get((ki + di, kj + dj), ()):
                    dy = p[0] - q[0]
                    dx = (p[1] - q[1]) * kx
                    if dx * dx + dy * dy <= r2:
                        return True
        return False
