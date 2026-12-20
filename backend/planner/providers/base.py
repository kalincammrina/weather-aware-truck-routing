from __future__ import annotations

from typing import Protocol, Sequence

from ..geo import LatLon
from ..types import Place, RawRoute, WeatherSeries


class Geocoder(Protocol):
    def search(self, query: str, limit: int = 5) -> list[Place]: ...


class Router(Protocol):
    def fetch(self, waypoints: Sequence[LatLon], alternatives: bool) -> list[RawRoute]:
        """Routes through ``waypoints`` in order, fastest first."""
        ...


class WeatherSource(Protocol):
    def hourly(
        self, points: Sequence[LatLon], start_s: int, end_s: int
    ) -> list[WeatherSeries]:
        """One hourly series per point covering [start_s, end_s] (UTC epoch)."""
        ...
