"""The trip planner: routes -> checkpoints -> weather -> risk -> recommendation."""
from __future__ import annotations

import hashlib
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from django.conf import settings
from django.core.cache import cache

from . import analysis
from .alternatives import find_routes
from .geo import LatLon, interpolate, point_at
from .heatmap import build_heatmap
from .providers import get_providers
from .recommend import from_miles, recommend
from .risk import Risk, assess
from .timeline import elapsed_s
from .types import ProviderError, RawRoute

log = logging.getLogger(__name__)

ROUTE_IDS = ["A", "B", "C", "D", "E"]
MAX_FORECAST_DAYS = 15  # Open-Meteo forecasts reach 16 days


@dataclass(frozen=True)
class TripRequest:
    origin: LatLon
    destination: LatLon
    origin_label: str
    destination_label: str
    departure: datetime  # timezone-aware
    load_lb: float
    interval_mi: int
    hos: bool = True


def plan_trip(req: TripRequest) -> dict:
    cfg = settings.PLANNER
    providers = get_providers()
    raw_routes = _cached_routes(req.origin, req.destination, cfg["ROUTE_COUNT"])

    profiles = [analysis.build_profile(r, cfg["TRUCK_MAX_SPEED_MPH"], req.hos) for r in raw_routes]
    checkpoints = [analysis.place_checkpoints(p, req.interval_mi, req.departure) for p in profiles]

    last_eta = max(cp.eta for cps in checkpoints for cp in cps)
    if last_eta > datetime.now(timezone.utc) + timedelta(days=MAX_FORECAST_DAYS):
        raise ProviderError(
            "This trip ends beyond the weather forecast range. Choose an earlier departure.",
            status=422,
        )

    # One weather call for every checkpoint of every route; the source
    # de-duplicates places the routes share (the first and last miles).
    flat = [cp for cps in checkpoints for cp in cps]
    start_s = int(req.departure.timestamp()) // 3600 * 3600
    end_s = int(last_eta.timestamp()) // 3600 * 3600 + 2 * 3600
    series = providers.weather.hourly([cp.point for cp in flat], start_s, end_s)
    for cp, s in zip(flat, series):
        cp.weather = s.at(cp.eta.timestamp())
        cp.risk = assess(cp.weather, req.load_lb)

    analyses = [analysis.score_route(p, cps) for p, cps in zip(profiles, checkpoints)]
    ids = ROUTE_IDS[: len(analyses)]
    names = {rid: f"Route {rid}" for rid in ids}
    scores = [
        from_miles(rid, a.miles_by_level, a.avg_risk, _total_s(a.profile))
        for rid, a in zip(ids, analyses)
    ]
    rec = recommend(scores, names)

    fastest = min(ids, key=lambda rid: _total_s(analyses[ids.index(rid)].profile))
    routes = [
        _route_json(rid, names[rid], raw, a, req, recommended=rid == rec.route_id, fastest=rid == fastest)
        for rid, raw, a in zip(ids, raw_routes, analyses)
    ]

    plan_id = uuid.uuid4().hex
    cache.set(
        f"plan:{plan_id}",
        {
            "routes": [r["track"]["path"] for r in routes],
            "departure": req.departure.isoformat(),
            "load_lb": req.load_lb,
        },
        cfg["PLAN_CACHE_S"],
    )

    return {
        "plan_id": plan_id,
        "request": {
            "origin": {"label": req.origin_label, "lat": req.origin[0], "lon": req.origin[1]},
            "destination": {"label": req.destination_label, "lat": req.destination[0], "lon": req.destination[1]},
            "departure": req.departure.isoformat(),
            "load_lb": req.load_lb,
            "interval_mi": req.interval_mi,
            "hos": req.hos,
        },
        "routes": routes,
        "recommendation": {
            "route_id": rec.route_id,
            "ranking": rec.ranking,
            "reasons": rec.reasons,
            "warnings": rec.warnings,
        },
        "levels": [{"level": int(l), "key": l.key, "label": l.label} for l in Risk],
    }


def plan_heatmap(plan_id: str) -> dict:
    plan = cache.get(f"plan:{plan_id}")
    if plan is None:
        raise ProviderError("This plan has expired. Please plan the trip again.", status=404)
    key = f"heat:{plan_id}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    cfg = settings.PLANNER
    result = build_heatmap(
        get_providers().weather,
        [[tuple(p) for p in r] for r in plan["routes"]],
        datetime.fromisoformat(plan["departure"]),
        plan["load_lb"],
        cfg["HEATMAP_HOURS"],
        cfg["HEATMAP_MAX_CELLS"],
    )
    cache.set(key, result, cfg["PLAN_CACHE_S"])
    return result


def geocode(query: str, limit: int = 5) -> list[dict]:
    key = "geo:" + hashlib.sha1(f"{query.lower()}|{limit}".encode()).hexdigest()
    hit = cache.get(key)
    if hit is None:
        hit = [p.__dict__ for p in get_providers().geocoder.search(query, limit)]
        cache.set(key, hit, 60 * 60 * 24)
    return hit


def _cached_routes(origin: LatLon, destination: LatLon, count: int) -> list[RawRoute]:
    # Rounded to ~100 m so re-planning the same trip (new load, new time)
    # does not hit the routing API again.
    key = "routes:{:.3f},{:.3f}:{:.3f},{:.3f}:{}".format(*origin, *destination, count)
    routes = cache.get(key)
    if routes is None:
        routes = find_routes(get_providers().router, origin, destination, count)
        cache.set(key, routes, 60 * 60 * 6)
    return routes


def _total_s(profile: analysis.Profile) -> float:
    return profile.drive_s + sum(s.duration_s for s in profile.stops)


def _route_json(
    rid: str, name: str, raw: RawRoute, a: analysis.RouteAnalysis, req: TripRequest, *, recommended: bool, fastest: bool
) -> dict:
    p = a.profile
    total_s = _total_s(p)
    stops = []
    for s in p.stops:
        miles = interpolate(p.cum_drive_s, p.cum_mi, s.drive_s)
        at = point_at(p.points, p.cum_mi, miles)
        start = req.departure + timedelta(seconds=elapsed_s(s.drive_s, p.stops))
        stops.append(
            {
                "kind": s.kind,
                "lat": round(at[0], 5),
                "lon": round(at[1], 5),
                "miles": round(miles, 1),
                "drive_s": round(s.drive_s),
                "duration_s": s.duration_s,
                "start": start.isoformat(),
            }
        )
    return {
        "id": rid,
        "name": name,
        "via": raw.summary,
        "recommended": recommended,
        "fastest": fastest,
        "distance_mi": round(p.miles, 1),
        "drive_s": round(p.drive_s),
        "stop_s": round(total_s - p.drive_s),
        "total_s": round(total_s),
        "departure": req.departure.isoformat(),
        "arrival": (req.departure + timedelta(seconds=total_s)).isoformat(),
        "miles_by_level": {level.key: round(m, 1) for level, m in a.miles_by_level.items()},
        "avg_risk": round(a.avg_risk, 3),
        "max_level": int(a.max_level),
        "stops": stops,
        "track": analysis.simplified_track(p),
        "segments": analysis.risk_segments(a),
        "checkpoints": [_checkpoint_json(cp) for cp in a.checkpoints],
    }


def _checkpoint_json(cp: analysis.Checkpoint) -> dict:
    w, r = cp.weather, cp.risk
    return {
        "index": cp.index,
        "miles": round(cp.miles, 1),
        "lat": round(cp.point[0], 5),
        "lon": round(cp.point[1], 5),
        "eta": cp.eta.isoformat(),
        "covers": [round(cp.covers[0], 2), round(cp.covers[1], 2)],
        "weather": {
            "wind_mph": w.wind_mph,
            "gust_mph": w.gust_mph,
            "rain_in_hr": w.rain_in_hr,
            "snow_in_hr": w.snow_in_hr,
            "temp_f": w.temp_f,
        },
        "risk": {
            "level": int(r.level),
            "label": r.level.label,
            "wind": int(r.wind),
            "rain": int(r.rain),
            "snow": int(r.snow),
            "reasons": r.reasons,
        },
    }
