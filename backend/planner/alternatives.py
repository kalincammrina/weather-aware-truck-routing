"""Getting three genuinely different routes.

Routing APIs return "up to N" alternatives and often fewer, especially on
long trips (the OSRM demo regularly returns one or two). The brief needs
three, so when the API comes up short we ask for routes through via points
pushed sideways from the straight line between origin and destination, then
keep only the candidates that are meaningfully different and not absurdly
long.
"""
from __future__ import annotations

import logging
import math
from collections import defaultdict

from .geo import LatLon, cumulative_miles, offset_point, point_at
from .providers.base import Router
from .types import ProviderError, RawRoute

log = logging.getLogger(__name__)

# (fraction along the trip, sideways offset as a fraction of trip length)
VIA_CANDIDATES = [
    (0.5, 0.12),
    (0.5, -0.12),
    (0.5, 0.22),
    (0.5, -0.22),
    (0.35, 0.18),
    (0.65, -0.18),
    (0.35, -0.3),
    (0.65, 0.3),
]
MAX_OVERLAP = 0.8  # share of a route lying on an already-chosen route
MAX_SLOWDOWN = 1.6  # an alternative may take at most 60% longer than the fastest
NEAR_MI = 1.0


def find_routes(router: Router, origin: LatLon, destination: LatLon, count: int = 3) -> list[RawRoute]:
    chosen: list[RawRoute] = []
    for route in router.fetch([origin, destination], alternatives=True):
        _consider(route, chosen, count)

    if not chosen:
        raise ProviderError("No drivable route was found between those places.", status=422)

    for fraction, side in VIA_CANDIDATES:
        if len(chosen) >= count:
            break
        via = offset_point(origin, destination, fraction, side)
        try:
            candidates = router.fetch([origin, via, destination], alternatives=False)
        except ProviderError as exc:  # a via point in the sea or a desert: skip it
            log.info("via candidate %s skipped: %s", via, exc.public_message)
            continue
        for route in candidates[:1]:
            _consider(route, chosen, count)

    chosen.sort(key=lambda r: r.duration_s)
    return chosen


def _consider(route: RawRoute, chosen: list[RawRoute], count: int) -> None:
    if len(chosen) >= count:
        return
    if chosen and route.duration_s > MAX_SLOWDOWN * min(r.duration_s for r in chosen):
        return
    if _has_backtrack(route):
        return
    if any(overlap(route, other) > MAX_OVERLAP for other in chosen):
        return
    chosen.append(route)


def overlap(a: RawRoute, b: RawRoute, step_mi: float = 2.0) -> float:
    """Share of route ``a`` (by distance) lying within ~1 mile of route ``b``."""
    grid = _grid(b.points)
    samples = _resample(a.points, step_mi)
    near = sum(1 for p in samples if _near(p, grid))
    return near / len(samples)


def _has_backtrack(route: RawRoute, step_mi: float = 2.0) -> bool:
    """True when a via point made the route drive out and back on itself.

    A via point that snaps to a dead-end road produces a spur driven twice;
    such a route is not a real alternative.
    """
    samples = _resample(route.points, step_mi)
    cells: dict[tuple[int, int], list[int]] = defaultdict(list)
    for i, p in enumerate(samples):
        cells[_cell(p)].append(i)
    revisits = 0
    for i, p in enumerate(samples):
        for j in _neighbours(cells, p):
            if abs(i - j) > 6 and _close(p, samples[j]):
                revisits += 1
                break
    return revisits / len(samples) > 0.05


CELL_DEG = 0.05


def _cell(p: LatLon) -> tuple[int, int]:
    return (math.floor(p[0] / CELL_DEG), math.floor(p[1] / CELL_DEG))


def _grid(points: list[LatLon]) -> dict[tuple[int, int], list[LatLon]]:
    grid: dict[tuple[int, int], list[LatLon]] = defaultdict(list)
    for p in _resample(points, 0.5):
        grid[_cell(p)].append(p)
    return grid


def _neighbours(cells: dict, p: LatLon):
    ci, cj = _cell(p)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            yield from cells.get((ci + di, cj + dj), ())


def _close(a: LatLon, b: LatLon) -> bool:
    # Equirectangular distance is plenty at a one-mile scale.
    kx = math.cos(math.radians(a[0]))
    dy = (a[0] - b[0]) * 69.05
    dx = (a[1] - b[1]) * 69.17 * kx
    return dx * dx + dy * dy <= NEAR_MI * NEAR_MI


def _near(p: LatLon, grid: dict) -> bool:
    return any(_close(p, q) for q in _neighbours(grid, p))


def _resample(points: list[LatLon], step_mi: float) -> list[LatLon]:
    cum = cumulative_miles(points)
    n = max(2, int(cum[-1] / step_mi) + 1)
    return [point_at(points, cum, cum[-1] * i / (n - 1)) for i in range(n)]
