"""Small geometry helpers for polylines given as (lat, lon) pairs."""
from __future__ import annotations

import bisect
import math
from typing import Sequence

EARTH_RADIUS_MI = 3958.7613
METERS_PER_MILE = 1609.344

LatLon = tuple[float, float]


def haversine_mi(a: LatLon, b: LatLon) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_MI * math.asin(min(1.0, math.sqrt(h)))


def cumulative_miles(points: Sequence[LatLon]) -> list[float]:
    out = [0.0]
    for prev, cur in zip(points, points[1:]):
        out.append(out[-1] + haversine_mi(prev, cur))
    return out


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def interpolate(xs: Sequence[float], ys: Sequence[float], x: float) -> float:
    """Piecewise-linear y(x) for sorted ``xs``; clamps outside the range."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect.bisect_right(xs, x) - 1
    span = xs[i + 1] - xs[i]
    t = 0.0 if span == 0 else (x - xs[i]) / span
    return lerp(ys[i], ys[i + 1], t)


def point_at(points: Sequence[LatLon], cum: Sequence[float], miles: float) -> LatLon:
    """The point ``miles`` along the polyline (linear between vertices)."""
    if miles <= 0:
        return points[0]
    if miles >= cum[-1]:
        return points[-1]
    i = bisect.bisect_right(cum, miles) - 1
    span = cum[i + 1] - cum[i]
    t = 0.0 if span == 0 else (miles - cum[i]) / span
    (la1, lo1), (la2, lo2) = points[i], points[i + 1]
    return (lerp(la1, la2, t), lerp(lo1, lo2, t))


def slice_polyline(
    points: Sequence[LatLon], cum: Sequence[float], start: float, end: float
) -> list[LatLon]:
    """The part of the polyline between two distances, endpoints included."""
    out = [point_at(points, cum, start)]
    lo = bisect.bisect_right(cum, start)
    hi = bisect.bisect_left(cum, end)
    out.extend(points[lo:hi])
    out.append(point_at(points, cum, end))
    return out


def simplify(points: Sequence[LatLon], tolerance_deg: float) -> list[int]:
    """Indices kept by Ramer-Douglas-Peucker (iterative, planar approximation)."""
    n = len(points)
    if n <= 2:
        return list(range(n))
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    tol2 = tolerance_deg * tolerance_deg
    while stack:
        first, last = stack.pop()
        (y1, x1), (y2, x2) = points[first], points[last]
        dx, dy = x2 - x1, y2 - y1
        seg2 = dx * dx + dy * dy
        best, best_i = -1.0, -1
        for i in range(first + 1, last):
            y, x = points[i]
            if seg2 == 0:
                d2 = (x - x1) ** 2 + (y - y1) ** 2
            else:
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / seg2))
                d2 = (x - (x1 + t * dx)) ** 2 + (y - (y1 + t * dy)) ** 2
            if d2 > best:
                best, best_i = d2, i
        if best > tol2:
            keep[best_i] = True
            stack.append((first, best_i))
            stack.append((best_i, last))
    return [i for i, k in enumerate(keep) if k]


def mercator_y(lat: float) -> float:
    lat = max(-85.0, min(85.0, lat))
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def inverse_mercator_y(y: float) -> float:
    return math.degrees(2 * math.atan(math.exp(y)) - math.pi / 2)


def offset_point(a: LatLon, b: LatLon, fraction: float, side: float) -> LatLon:
    """Point at ``fraction`` of the way from a to b, pushed sideways.

    ``side`` is the sideways offset as a fraction of the a-b distance
    (positive is left of the travel direction). Used to build via points
    that force genuinely different alternative routes.
    """
    (la1, lo1), (la2, lo2) = a, b
    kx = math.cos(math.radians((la1 + la2) / 2))  # shrink longitude to ~miles
    mx, my = lerp(lo1, lo2, fraction) * kx, lerp(la1, la2, fraction)
    dx, dy = (lo2 - lo1) * kx, la2 - la1
    return (my + dx * side, (mx - dy * side) / kx)
