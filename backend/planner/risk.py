"""Weather risk classification.

Pure functions only: no I/O, no Django. This is the single source of truth
for the risk rules in the assessment brief, and both the route checkpoints
and the corridor heatmap use it.

Thresholds (from the brief)::

    Condition  Low        Moderate    High       Severe      No Travel
    Wind       <25 mph    25-34       35-44      45-54       >=55 mph
    Rain       <0.10 in/h 0.10-0.25   0.25-0.50  0.50-1.00   >1.00
    Snow       <0.5 in/h  0.5-1.0     1.0-2.0    2.0-3.0     >3.0

Band edges are lower-inclusive (25 mph is Moderate, 0.25 in/h is High), and
the No Travel edges follow the table's own wording: wind is ">=55" while
rain and snow are strictly greater than 1.00 and 3.0.

Load rules::

    wind >= 55 mph                    -> No Travel for any load
    45-54 mph and load > 30,000 lb    -> No Travel
    35-44 mph and load > 40,000 lb    -> Severe
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return {
            Risk.LOW: "Low",
            Risk.MODERATE: "Moderate",
            Risk.HIGH: "High",
            Risk.SEVERE: "Severe",
            Risk.NO_TRAVEL: "No Travel",
        }[self]

    @property
    def key(self) -> str:
        return self.name.lower()


@dataclass(frozen=True)
class Bands:
    """Lower edges of Moderate, High, Severe and No Travel for one condition."""

    name: str
    unit: str
    edges: tuple[float, float, float, float]
    no_travel_inclusive: bool  # True: value >= edge is No Travel; False: value > edge

    def classify(self, value: float) -> Risk:
        moderate, high, severe, no_travel = self.edges
        if value > no_travel or (self.no_travel_inclusive and value == no_travel):
            return Risk.NO_TRAVEL
        if value >= severe:
            return Risk.SEVERE
        if value >= high:
            return Risk.HIGH
        if value >= moderate:
            return Risk.MODERATE
        return Risk.LOW

    def position_in_band(self, value: float, level: Risk) -> float:
        """0..1 position of ``value`` inside its band, for heatmap shading."""
        lows = (0.0, *self.edges)
        if level == Risk.NO_TRAVEL:
            return 1.0
        lo, hi = lows[level], lows[level + 1]
        return max(0.0, min(1.0, (value - lo) / (hi - lo)))


WIND = Bands("wind", "mph", (25, 35, 45, 55), no_travel_inclusive=True)
RAIN = Bands("rain", "in/hr", (0.10, 0.25, 0.50, 1.00), no_travel_inclusive=False)
SNOW = Bands("snow", "in/hr", (0.5, 1.0, 2.0, 3.0), no_travel_inclusive=False)

LOAD_NO_TRAVEL_LB = 30_000  # with 45-54 mph wind
LOAD_SEVERE_LB = 40_000  # with 35-44 mph wind


@dataclass(frozen=True)
class Weather:
    """Weather at one place and time, in the units the rules use."""

    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float
    gust_mph: float | None = None
    temp_f: float | None = None


@dataclass
class Assessment:
    level: Risk
    wind: Risk
    rain: Risk
    snow: Risk
    reasons: list[str] = field(default_factory=list)
    # Continuous 0..4.99 values used to shade the heatmap smoothly; the
    # integer part always equals the discrete level.
    wind_score: float = 0.0
    rain_score: float = 0.0
    snow_score: float = 0.0

    @property
    def score(self) -> float:
        return max(self.wind_score, self.rain_score, self.snow_score)


def wind_risk(wind_mph: float, load_lb: float) -> tuple[Risk, str | None]:
    """Wind level after applying the load rules, plus why it was raised."""
    base = WIND.classify(wind_mph)
    if base == Risk.SEVERE and load_lb > LOAD_NO_TRAVEL_LB:
        return Risk.NO_TRAVEL, (
            f"{wind_mph:.0f} mph wind with a load over {LOAD_NO_TRAVEL_LB:,} lb"
        )
    if base == Risk.HIGH and load_lb > LOAD_SEVERE_LB:
        return Risk.SEVERE, (
            f"{wind_mph:.0f} mph wind with a load over {LOAD_SEVERE_LB:,} lb"
        )
    return base, None


def _score(bands: Bands, value: float, level: Risk, base: Risk) -> float:
    # When a load rule raises the level, the shade starts at the bottom of the
    # raised band so the heatmap colour still matches the discrete level.
    frac = bands.position_in_band(value, base) if level == base else 0.0
    return round(level + 0.99 * frac, 3)


def assess(weather: Weather, load_lb: float) -> Assessment:
    wind, load_reason = wind_risk(weather.wind_mph, load_lb)
    rain = RAIN.classify(weather.rain_in_hr)
    snow = SNOW.classify(weather.snow_in_hr)
    level = max(wind, rain, snow)

    reasons: list[str] = []
    if wind > Risk.LOW:
        reasons.append(load_reason or f"{weather.wind_mph:.0f} mph wind ({wind.label})")
    if rain > Risk.LOW:
        reasons.append(f"{weather.rain_in_hr:.2f} in/hr rain ({rain.label})")
    if snow > Risk.LOW:
        reasons.append(f"{weather.snow_in_hr:.2f} in/hr snow ({snow.label})")

    return Assessment(
        level=level,
        wind=wind,
        rain=rain,
        snow=snow,
        reasons=reasons,
        wind_score=_score(WIND, weather.wind_mph, wind, WIND.classify(weather.wind_mph)),
        rain_score=_score(RAIN, weather.rain_in_hr, rain, rain),
        snow_score=_score(SNOW, weather.snow_in_hr, snow, snow),
    )
