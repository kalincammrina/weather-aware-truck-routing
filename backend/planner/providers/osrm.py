"""OSRM routing (https://project-osrm.org). The public demo server needs no key."""
from __future__ import annotations

from typing import Sequence

from ..geo import LatLon
from ..types import ProviderError, RawRoute
from .http import HttpClient


class OsrmRouter:
    def __init__(self, http: HttpClient, base_url: str, profile: str = "driving"):
        self.http = http
        self.base_url = base_url.rstrip("/")
        self.profile = profile

    def fetch(self, waypoints: Sequence[LatLon], alternatives: bool) -> list[RawRoute]:
        coords = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in waypoints)
        params = {
            "alternatives": "3" if alternatives else "false",
            "overview": "full",
            "geometries": "geojson",
            "annotations": "duration",
            # steps are only requested so OSRM fills in each leg's road summary.
            "steps": "true",
        }
        url = f"{self.base_url}/route/v1/{self.profile}/{coords}"
        data = self.http.get_json(url, params, service="The routing service")
        return parse_osrm(data)


def parse_osrm(data: dict) -> list[RawRoute]:
    if data.get("code") != "Ok":
        code = data.get("code", "Error")
        if code in ("NoRoute", "NoSegment"):
            raise ProviderError(
                "No drivable route was found between those places.", status=422
            )
        raise ProviderError(f"The routing service returned an error ({code}).")

    routes: list[RawRoute] = []
    for r in data.get("routes", []):
        # GeoJSON is [lon, lat]; everything inside the app is (lat, lon).
        points = [(c[1], c[0]) for c in r["geometry"]["coordinates"]]
        legs = r.get("legs", [])
        seg_durations: list[float] = []
        for leg in legs:
            seg_durations.extend(leg.get("annotation", {}).get("duration", []))
        # The overview drops the duplicated point where legs meet, so per-segment
        # durations only line up when the counts match. Otherwise we fall back
        # to spreading the total duration by distance.
        aligned = len(seg_durations) == len(points) - 1
        summary = " · ".join(
            dict.fromkeys(s for leg in legs for s in leg.get("summary", "").split(", ") if s)
        )
        routes.append(
            RawRoute(
                points=points,
                distance_m=float(r["distance"]),
                duration_s=float(r["duration"]),
                summary=summary,
                segment_durations_s=seg_durations if aligned else None,
            )
        )
    if not routes:
        raise ProviderError("No drivable route was found between those places.", status=422)
    return routes
