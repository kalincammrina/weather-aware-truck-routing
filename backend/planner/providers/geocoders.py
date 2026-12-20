"""Open-Meteo place search and a geocoder that falls back to the next one."""
from __future__ import annotations

import logging
from typing import Sequence

from ..types import Place, ProviderError
from .base import Geocoder
from .http import HttpClient

log = logging.getLogger(__name__)


class OpenMeteoGeocoder:
    """https://open-meteo.com/en/docs/geocoding-api: free, no key, same provider as the weather.

    It matches place names only, so "Dallas, TX" is searched as "Dallas" and
    the rest is used to prefer the right match.
    """

    def __init__(self, http: HttpClient, base_url: str):
        self.http = http
        self.base_url = base_url.rstrip("/")

    def search(self, query: str, limit: int = 5) -> list[Place]:
        name, _, hint = query.partition(",")
        params = {"name": name.strip(), "count": max(limit, 10), "language": "en", "format": "json"}
        data = self.http.get_json(f"{self.base_url}/v1/search", params, service="The place search")
        return parse_open_meteo_geocoding(data, hint.strip(), limit)


def parse_open_meteo_geocoding(data: dict, hint: str = "", limit: int = 5) -> list[Place]:
    if data.get("error"):
        raise ProviderError("The place search rejected the request.")
    places = []
    for r in data.get("results", []):
        parts = [r.get("name"), r.get("admin1"), r.get("country_code")]
        label = ", ".join(p for p in parts if p)
        places.append((label, Place(label=label, lat=float(r["latitude"]), lon=float(r["longitude"]))))
    if hint:
        # "Dallas, TX" or "Paris, France": matches whose label mentions the hint come first.
        h = hint.lower()
        places.sort(key=lambda lp: h not in lp[0].lower() and not _state_matches(h, lp[0]))
    return [p for _, p in places[:limit]]


US_STATES = {"al": "alabama", "ak": "alaska", "az": "arizona", "ar": "arkansas", "ca": "california", "co": "colorado",
             "ct": "connecticut", "de": "delaware", "fl": "florida", "ga": "georgia", "hi": "hawaii", "id": "idaho",
             "il": "illinois", "in": "indiana", "ia": "iowa", "ks": "kansas", "ky": "kentucky", "la": "louisiana",
             "me": "maine", "md": "maryland", "ma": "massachusetts", "mi": "michigan", "mn": "minnesota",
             "ms": "mississippi", "mo": "missouri", "mt": "montana", "ne": "nebraska", "nv": "nevada",
             "nh": "new hampshire", "nj": "new jersey", "nm": "new mexico", "ny": "new york", "nc": "north carolina",
             "nd": "north dakota", "oh": "ohio", "ok": "oklahoma", "or": "oregon", "pa": "pennsylvania",
             "ri": "rhode island", "sc": "south carolina", "sd": "south dakota", "tn": "tennessee", "tx": "texas",
             "ut": "utah", "vt": "vermont", "va": "virginia", "wa": "washington", "wv": "west virginia",
             "wi": "wisconsin", "wy": "wyoming"}


def _state_matches(hint: str, label: str) -> bool:
    state = US_STATES.get(hint)
    return bool(state) and state in label.lower()


class FallbackGeocoder:
    """Asks each geocoder in turn until one returns results."""

    def __init__(self, geocoders: Sequence[Geocoder]):
        self.geocoders = list(geocoders)

    def search(self, query: str, limit: int = 5) -> list[Place]:
        last_error: ProviderError | None = None
        answered = False
        for g in self.geocoders:
            try:
                found = g.search(query, limit)
            except ProviderError as exc:
                log.warning("%s failed: %s", type(g).__name__, exc.public_message)
                last_error = exc
                continue
            answered = True
            if found:
                return found
        if not answered and last_error:
            raise last_error  # nobody answered: say the search is down, not "not found"
        return []
