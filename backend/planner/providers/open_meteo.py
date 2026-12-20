"""Open-Meteo hourly forecasts (https://open-meteo.com). Free, no key.

Many points are fetched per request (comma-separated coordinates). Points
are snapped to a 0.05 degree grid, which is finer than the forecast models'
native resolution, so nearby checkpoints share one cached lookup.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Sequence

from django.conf import settings
from django.core.cache import cache

from ..geo import LatLon
from ..types import ProviderError, WeatherSeries
from .http import HttpClient

SNAP_DEG = 0.05
CHUNK = 100
HOURLY = "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall,temperature_2m"


def snap(p: LatLon) -> LatLon:
    return (round(round(p[0] / SNAP_DEG) * SNAP_DEG, 4), round(round(p[1] / SNAP_DEG) * SNAP_DEG, 4))


def _hour_iso(epoch_s: int) -> str:
    return datetime.fromtimestamp(epoch_s, tz=timezone.utc).strftime("%Y-%m-%dT%H:00")


class OpenMeteoWeather:
    def __init__(self, http: HttpClient, base_url: str):
        self.http = http
        self.base_url = base_url.rstrip("/")

    def hourly(self, points: Sequence[LatLon], start_s: int, end_s: int) -> list[WeatherSeries]:
        snapped = [snap(p) for p in points]
        unique = list(dict.fromkeys(snapped))
        ttl = settings.PLANNER["WEATHER_CACHE_S"]

        def key(p: LatLon) -> str:
            return f"wx:{p[0]}:{p[1]}:{start_s}:{end_s}"

        found = cache.get_many([key(p) for p in unique])
        missing = [p for p in unique if key(p) not in found]
        chunks = [missing[i : i + CHUNK] for i in range(0, len(missing), CHUNK)]
        with ThreadPoolExecutor(max_workers=3) as pool:
            for chunk, series in zip(chunks, pool.map(lambda c: self._fetch(c, start_s, end_s), chunks)):
                fresh = {key(p): s for p, s in zip(chunk, series)}
                cache.set_many(fresh, ttl)
                found.update(fresh)
        return [found[key(p)] for p in snapped]

    def _fetch(self, chunk: list[LatLon], start_s: int, end_s: int) -> list[WeatherSeries]:
        params = {
            "latitude": ",".join(f"{p[0]:.4f}" for p in chunk),
            "longitude": ",".join(f"{p[1]:.4f}" for p in chunk),
            "hourly": HOURLY,
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "temperature_unit": "fahrenheit",
            "timezone": "GMT",
            "timeformat": "unixtime",
            "start_hour": _hour_iso(start_s),
            "end_hour": _hour_iso(end_s),
        }
        data = self.http.get_json(f"{self.base_url}/v1/forecast", params, service="The weather service")
        return parse_open_meteo(data, expected=len(chunk))


def parse_open_meteo(data, expected: int) -> list[WeatherSeries]:
    if isinstance(data, dict) and data.get("error"):
        raise ProviderError(f"The weather service rejected the request: {data.get('reason', 'unknown error')}")
    # One location returns an object, several return a list.
    items = data if isinstance(data, list) else [data]
    if len(items) != expected:
        raise ProviderError("The weather service returned an unexpected number of places.")

    def col(hourly: dict, name: str) -> list[float]:
        return [0.0 if v is None else float(v) for v in hourly.get(name, [])]

    out: list[WeatherSeries] = []
    for item in items:
        h = item.get("hourly", {})
        rain = [a + b for a, b in zip(col(h, "rain"), col(h, "showers") or [0.0] * len(h.get("time", [])))]
        out.append(
            WeatherSeries(
                times=[int(t) for t in h.get("time", [])],
                wind_mph=col(h, "wind_speed_10m"),
                gust_mph=col(h, "wind_gusts_10m"),
                rain_in=rain,
                snow_in=col(h, "snowfall"),
                temp_f=col(h, "temperature_2m"),
            )
        )
    return out
