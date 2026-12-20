"""Per-route analysis: checkpoints, ETAs, weather risk and risk miles.

How sampling works
------------------
1. The route polyline gets cumulative miles (haversine) and cumulative
   *driving* seconds. Driving seconds come from the routing API's
   per-segment durations, with any segment faster than the truck's governed
   speed slowed down to that speed.
2. Checkpoints are placed at mile 0, every ``interval`` miles (10, 25 or 50),
   and at the destination.
3. Each checkpoint's ETA is departure + driving time to that mile + any HOS
   stops taken before it (see ``timeline``).
4. The forecast is read for that place *at that ETA*, not at departure.
5. Each checkpoint stands for the stretch of road closer to it than to any
   other checkpoint (half the gap on each side). Those stretches add up to
   the route length exactly, which gives "miles at each risk level".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .geo import LatLon, cumulative_miles, interpolate, point_at, simplify, slice_polyline
from .risk import Assessment, Risk, Weather
from .timeline import Stop, elapsed_s, plan_stops
from .types import RawRoute

MIN_LAST_GAP_MI = 0.5  # skip a checkpoint that would sit right next to the destination


@dataclass
class Profile:
    points: list[LatLon]
    cum_mi: list[float]
    cum_drive_s: list[float]
    stops: list[Stop]

    @property
    def miles(self) -> float:
        return self.cum_mi[-1]

    @property
    def drive_s(self) -> float:
        return self.cum_drive_s[-1]

    def drive_s_at(self, miles: float) -> float:
        return interpolate(self.cum_mi, self.cum_drive_s, miles)

    def elapsed_s_at(self, miles: float) -> float:
        return elapsed_s(self.drive_s_at(miles), self.stops)


def build_profile(route: RawRoute, max_speed_mph: float, hos: bool) -> Profile:
    points = route.points
    cum = cumulative_miles(points)
    seg_mi = [b - a for a, b in zip(cum, cum[1:])]
    if route.segment_durations_s is not None:
        seg_s = list(route.segment_durations_s)
    else:
        total = cum[-1] or 1.0
        seg_s = [route.duration_s * m / total for m in seg_mi]

    min_s_per_mi = 3600.0 / max_speed_mph
    cum_s = [0.0]
    for miles, secs in zip(seg_mi, seg_s):
        cum_s.append(cum_s[-1] + max(secs, miles * min_s_per_mi))
    return Profile(points, cum, cum_s, plan_stops(cum_s[-1], hos))


def checkpoint_miles(total_mi: float, interval_mi: float) -> list[float]:
    marks = [0.0]
    m = interval_mi
    while m < total_mi - MIN_LAST_GAP_MI:
        marks.append(m)
        m += interval_mi
    if total_mi > 0:
        marks.append(total_mi)
    return marks


def coverage(marks: list[float]) -> list[tuple[float, float]]:
    """The stretch of road each checkpoint represents (nearest checkpoint)."""
    spans = []
    for i, m in enumerate(marks):
        start = 0.0 if i == 0 else (marks[i - 1] + m) / 2
        end = marks[-1] if i == len(marks) - 1 else (m + marks[i + 1]) / 2
        spans.append((start, end))
    return spans


@dataclass
class Checkpoint:
    index: int
    miles: float
    point: LatLon
    eta: datetime
    covers: tuple[float, float]
    weather: Weather | None = None
    risk: Assessment | None = None


@dataclass
class RouteAnalysis:
    profile: Profile
    checkpoints: list[Checkpoint]
    miles_by_level: dict[Risk, float] = field(default_factory=dict)
    avg_risk: float = 0.0
    max_level: Risk = Risk.LOW


def place_checkpoints(profile: Profile, interval_mi: float, departure: datetime) -> list[Checkpoint]:
    marks = checkpoint_miles(profile.miles, interval_mi)
    return [
        Checkpoint(
            index=i,
            miles=m,
            point=point_at(profile.points, profile.cum_mi, m),
            eta=departure + timedelta(seconds=profile.elapsed_s_at(m)),
            covers=span,
        )
        for i, (m, span) in enumerate(zip(marks, coverage(marks)))
    ]


def score_route(profile: Profile, checkpoints: list[Checkpoint]) -> RouteAnalysis:
    """Miles at each level and the mile-weighted average risk.

    Every checkpoint must already carry its ``risk``.
    """
    miles = {level: 0.0 for level in Risk}
    for cp in checkpoints:
        miles[cp.risk.level] += cp.covers[1] - cp.covers[0]
    total = profile.miles or 1.0
    avg = sum(level * m for level, m in miles.items()) / total
    worst = max((cp.risk.level for cp in checkpoints), default=Risk.LOW)
    return RouteAnalysis(profile, checkpoints, miles, avg, worst)


def risk_segments(analysis: RouteAnalysis, tolerance_deg: float = 0.0008) -> list[dict]:
    """Polyline pieces coloured by risk, merging neighbours with the same level."""
    pieces: list[dict] = []
    p = analysis.profile
    for cp in analysis.checkpoints:
        start, end = cp.covers
        if end - start <= 0:
            continue
        level = int(cp.risk.level)
        if pieces and pieces[-1]["level"] == level:
            pieces[-1]["end"] = end
        else:
            pieces.append({"level": level, "start": start, "end": end})
    for piece in pieces:
        line = slice_polyline(p.points, p.cum_mi, piece["start"], piece["end"])
        keep = simplify(line, tolerance_deg)
        piece["path"] = [[round(line[i][0], 5), round(line[i][1], 5)] for i in keep]
        piece["start"] = round(piece["start"], 2)
        piece["end"] = round(piece["end"], 2)
    return pieces


def simplified_track(profile: Profile, tolerance_deg: float = 0.0008) -> dict:
    """Simplified geometry with miles and driving seconds for each kept vertex.

    Together with the stop list, the UI uses it to draw the route and to
    place the truck at any slider time without asking the server again.
    """
    keep = simplify(profile.points, tolerance_deg)
    return {
        "path": [[round(profile.points[i][0], 5), round(profile.points[i][1], 5)] for i in keep],
        "miles": [round(profile.cum_mi[i], 2) for i in keep],
        "drive_s": [round(profile.cum_drive_s[i]) for i in keep],
    }
