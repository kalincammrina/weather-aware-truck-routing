from planner.types import RawRoute

DEG_LAT_MI = 69.093  # one degree of latitude with the haversine earth radius


def straight_route(miles: float, mph: float = 50.0, step_deg: float = 0.01, lon: float = -95.0) -> RawRoute:
    """A route due north from (35, lon), ``miles`` long, at a constant speed."""
    n = max(1, round(miles / DEG_LAT_MI / step_deg))
    pts = [(35.0 + miles / DEG_LAT_MI * i / n, lon) for i in range(n + 1)]
    seg_mi = miles / n
    return RawRoute(
        points=pts,
        distance_m=miles * 1609.344,
        duration_s=miles / mph * 3600,
        summary="Test road",
        segment_durations_s=[seg_mi / mph * 3600] * n,
    )
