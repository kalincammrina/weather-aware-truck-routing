"""Plain data types shared by the providers and the planner."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .geo import LatLon
from .risk import Weather


class ProviderError(Exception):
    """An upstream API failed or returned something unusable.

    ``public_message`` is safe to show to the user.
    """

    def __init__(self, public_message: str, *, status: int = 502):
        super().__init__(public_message)
        self.public_message = public_message
        self.status = status


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lon: float


@dataclass
class RawRoute:
    """A route as the routing API returned it.

    ``segment_durations_s`` has one entry per polyline segment
    (``len(points) - 1``) when the API provides per-segment timing; otherwise
    it is ``None`` and time is spread evenly by distance.
    """

    points: list[LatLon]
    distance_m: float
    duration_s: float
    summary: str = ""
    segment_durations_s: list[float] | None = None


@dataclass
class WeatherSeries:
    """Hourly forecast for one place. ``times`` are UTC epoch seconds on the hour.

    Precipitation values follow Open-Meteo's convention: the value at time T
    is the amount that fell in the hour ending at T. Wind is instantaneous.
    """

    times: list[int]
    wind_mph: list[float]
    gust_mph: list[float]
    rain_in: list[float]
    snow_in: list[float]
    temp_f: list[float] = field(default_factory=list)

    def at(self, epoch_s: float) -> Weather:
        if not self.times:
            raise ProviderError("The weather forecast came back empty.")
        start, step = self.times[0], 3600

        def idx(t: float) -> int:
            return max(0, min(len(self.times) - 1, int((t - start) // step)))

        # Wind: interpolate between the surrounding hours.
        i0 = idx(epoch_s)
        i1 = min(i0 + 1, len(self.times) - 1)
        frac = 0.0 if i1 == i0 else max(0.0, min(1.0, (epoch_s - self.times[i0]) / step))
        wind = self.wind_mph[i0] + (self.wind_mph[i1] - self.wind_mph[i0]) * frac
        gust = self.gust_mph[i0] + (self.gust_mph[i1] - self.gust_mph[i0]) * frac
        # Rain/snow: the hour the truck is driving through ends at the next
        # full hour, so use the value stamped at floor(t) + 1h.
        ip = idx(math.floor(epoch_s / step) * step + step)
        temp = self.temp_f[i0] if self.temp_f else None
        return Weather(
            wind_mph=round(wind, 1),
            gust_mph=round(gust, 1),
            rain_in_hr=round(self.rain_in[ip], 3),
            snow_in_hr=round(self.snow_in[ip], 3),
            temp_f=None if temp is None else round(temp, 1),
        )
