"""External data sources: routing, geocoding and weather.

``get_providers()`` returns the live implementations (OSRM, Photon,
Open-Meteo) or deterministic mock ones, depending on ``PLANNER["PROVIDERS"]``.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from django.conf import settings

from .base import Geocoder, Router, WeatherSource


@dataclass(frozen=True)
class Providers:
    geocoder: Geocoder
    router: Router
    weather: WeatherSource


@lru_cache(maxsize=1)
def get_providers() -> Providers:
    cfg = settings.PLANNER
    if cfg["PROVIDERS"] == "mock":
        from .mock import MockGeocoder, MockRouter, MockWeather

        return Providers(MockGeocoder(), MockRouter(), MockWeather())

    from .geocoders import FallbackGeocoder, OpenMeteoGeocoder
    from .http import HttpClient
    from .open_meteo import OpenMeteoWeather
    from .osrm import OsrmRouter
    from .photon import PhotonGeocoder

    http = HttpClient(user_agent=cfg["USER_AGENT"], timeout_s=cfg["HTTP_TIMEOUT_S"])
    return Providers(
        geocoder=FallbackGeocoder(
            [OpenMeteoGeocoder(http, cfg["GEOCODING_URL"]), PhotonGeocoder(http, cfg["PHOTON_URL"])]
        ),
        router=OsrmRouter(http, cfg["OSRM_URL"]),
        weather=OpenMeteoWeather(http, cfg["OPEN_METEO_URL"]),
    )
