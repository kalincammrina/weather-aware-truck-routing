"""Photon geocoder (https://photon.komoot.io), built on OpenStreetMap data.

Photon is used rather than Nominatim because its usage policy allows
search-as-you-type, which the place inputs rely on.
"""
from __future__ import annotations

from ..types import Place
from .http import HttpClient



class PhotonGeocoder:
    def __init__(self, http: HttpClient, base_url: str):
        self.http = http
        self.base_url = base_url.rstrip("/")

    def search(self, query: str, limit: int = 5) -> list[Place]:
        params = {
            "q": query,
            "limit": limit,
            "lang": "en",
        }
        data = self.http.get_json(f"{self.base_url}/api/", params, service="The place search")
        return parse_photon(data)


def parse_photon(data: dict) -> list[Place]:
    places: list[Place] = []
    seen: set[str] = set()
    for feature in data.get("features", []):
        props = feature.get("properties", {})
        lon, lat = feature["geometry"]["coordinates"][:2]
        parts = [
            props.get("name"),
            props.get("city") if props.get("city") != props.get("name") else None,
            props.get("state"),
            props.get("countrycode", "").upper() or props.get("country"),
        ]
        label = ", ".join(p for p in parts if p)
        if not label or label in seen:
            continue
        seen.add(label)
        places.append(Place(label=label, lat=float(lat), lon=float(lon)))
    return places
