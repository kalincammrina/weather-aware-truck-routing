"""Turns driving time into clock time, with optional HOS rest stops.

A truck's arrival time at a checkpoint depends on more than speed: a
property-carrying driver must take a 30-minute break after 8 hours of
driving and a 10-hour rest after 11 hours of driving (FMCSA hours of
service). Long trips therefore reach later checkpoints many hours later than
a car would, which changes the forecast hour that applies there.

The model here is deliberately simple and documented in the README: it
counts driving time only, places stops exactly when a limit is reached, and
does not model the 14-hour on-duty window or the 70-hour/8-day cycle.
"""
from __future__ import annotations

from dataclasses import dataclass

BREAK_AFTER_S = 8 * 3600
BREAK_S = 30 * 60
REST_AFTER_S = 11 * 3600
REST_S = 10 * 3600


@dataclass(frozen=True)
class Stop:
    kind: str  # "break" (30 min) or "rest" (10 h)
    drive_s: float  # cumulative driving seconds when the stop starts
    duration_s: float


def plan_stops(total_drive_s: float, hos: bool = True) -> list[Stop]:
    """Stops needed for ``total_drive_s`` of driving (none at the very end)."""
    if not hos:
        return []
    stops: list[Stop] = []
    last_break = last_rest = 0.0
    while True:
        break_at = last_break + BREAK_AFTER_S
        rest_at = last_rest + REST_AFTER_S
        if rest_at <= break_at:
            at, stop = rest_at, Stop("rest", rest_at, REST_S)
        else:
            at, stop = break_at, Stop("break", break_at, BREAK_S)
        if at >= total_drive_s:
            return stops
        stops.append(stop)
        last_break = at
        if stop.kind == "rest":
            last_rest = at


def elapsed_s(drive_s: float, stops: list[Stop]) -> float:
    """Clock seconds since departure when ``drive_s`` of driving is done.

    A point reached exactly when a stop begins is reached before the stop.
    """
    return drive_s + sum(s.duration_s for s in stops if s.drive_s < drive_s)
