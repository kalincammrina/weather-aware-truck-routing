"""Django settings for the weather-aware truck routing API.

Everything that differs between local dev and production comes from
environment variables so the same image runs anywhere.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BASE_DIR.parent


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "*").split(",") if h]
# Render sets this to the service's own hostname.
if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "planner",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# The built React app (frontend/dist) is served by Django in production so the
# whole product is one deployable service.
FRONTEND_DIST = Path(os.environ.get("FRONTEND_DIST", REPO_DIR / "frontend" / "dist"))

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [FRONTEND_DIST],
        "APP_DIRS": False,
        "OPTIONS": {"context_processors": []},
    }
]

# No database is needed: plans live in the cache for a short time only.
DATABASES = {}

CACHES = {
    "default": {
        # File-based so every gunicorn worker sees the same plans and forecasts.
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": os.environ.get("CACHE_DIR", "/tmp/truck-routing-cache"),
        "TIMEOUT": 60 * 30,
        "OPTIONS": {"MAX_ENTRIES": 5000},
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

WHITENOISE_ROOT = FRONTEND_DIST if FRONTEND_DIST.exists() else None
STORAGES = {
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

CORS_ALLOWED_ORIGINS = [o for o in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",") if o]
# When the React app is hosted separately (e.g. a Render static site), allow it.
# FRONTEND_HOST may be a bare hostname, which is what Render's blueprint links provide.
if os.environ.get("FRONTEND_HOST"):
    host = os.environ["FRONTEND_HOST"].rstrip("/")
    CORS_ALLOWED_ORIGINS.append(host if host.startswith("http") else f"https://{host}")
CORS_ALLOW_ALL_ORIGINS = DEBUG and not CORS_ALLOWED_ORIGINS

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": os.environ.get("API_RATE_LIMIT", "120/hour")},
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}

# --- Trip planner settings -------------------------------------------------
PLANNER = {
    # "live" uses OSRM + Photon + Open-Meteo; "mock" uses deterministic
    # synthetic data so the app and tests run with no network access.
    "PROVIDERS": os.environ.get("PROVIDERS", "live"),
    "OSRM_URL": os.environ.get("OSRM_URL", "https://router.project-osrm.org"),
    "GEOCODING_URL": os.environ.get("GEOCODING_URL", "https://geocoding-api.open-meteo.com"),
    "PHOTON_URL": os.environ.get("PHOTON_URL", "https://photon.komoot.io"),
    "OPEN_METEO_URL": os.environ.get("OPEN_METEO_URL", "https://api.open-meteo.com"),
    "HTTP_TIMEOUT_S": float(os.environ.get("HTTP_TIMEOUT_S", "20")),
    "USER_AGENT": os.environ.get("HTTP_USER_AGENT", "weather-aware-truck-routing/1.0"),
    # Trucks are speed-governed; OSRM's car profile is capped to this speed.
    "TRUCK_MAX_SPEED_MPH": float(os.environ.get("TRUCK_MAX_SPEED_MPH", "65")),
    "ROUTE_COUNT": int(os.environ.get("ROUTE_COUNT", "3")),
    "HEATMAP_HOURS": 48,
    "HEATMAP_MAX_CELLS": int(os.environ.get("HEATMAP_MAX_CELLS", "260")),
    "WEATHER_CACHE_S": 60 * 30,
    "PLAN_CACHE_S": 60 * 60,
}


def _immutable(path: str, url: str) -> bool:
    # Vite puts content hashes in everything under /assets/, so browsers may cache them forever.
    return url.startswith("/assets/")


WHITENOISE_IMMUTABLE_FILE_TEST = _immutable
