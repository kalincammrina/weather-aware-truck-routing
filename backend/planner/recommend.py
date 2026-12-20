"""Choosing the recommended route.

The brief's order of preference is applied as a strict tie-breaking order:

1. fewest Severe miles
2. fewest High miles
3. lowest average risk
4. shortest travel time

No Travel is worse than Severe, so No Travel miles are compared before
everything else: a route that crosses No Travel weather is never preferred
over one that doesn't. Miles are compared at 0.1 mile and average risk at
0.01 so floating-point noise can't decide a tie.
"""
from __future__ import annotations

from dataclasses import dataclass

from .risk import Risk


@dataclass(frozen=True)
class RouteScore:
    route_id: str
    no_travel_mi: float
    severe_mi: float
    high_mi: float
    avg_risk: float
    total_s: float

    def key(self) -> tuple:
        return (
            round(self.no_travel_mi, 1),
            round(self.severe_mi, 1),
            round(self.high_mi, 1),
            round(self.avg_risk, 2),
            self.total_s,
        )


def from_miles(route_id: str, miles_by_level: dict[Risk, float], avg_risk: float, total_s: float) -> RouteScore:
    return RouteScore(
        route_id=route_id,
        no_travel_mi=miles_by_level.get(Risk.NO_TRAVEL, 0.0),
        severe_mi=miles_by_level.get(Risk.SEVERE, 0.0),
        high_mi=miles_by_level.get(Risk.HIGH, 0.0),
        avg_risk=avg_risk,
        total_s=total_s,
    )


@dataclass
class Recommendation:
    route_id: str
    ranking: list[str]
    reasons: list[str]
    warnings: list[str]


CRITERIA = [
    ("no_travel_mi", "No Travel miles"),
    ("severe_mi", "Severe miles"),
    ("high_mi", "High-risk miles"),
    ("avg_risk", "average risk"),
    ("total_s", "travel time"),
]


def recommend(scores: list[RouteScore], names: dict[str, str]) -> Recommendation:
    ranked = sorted(scores, key=RouteScore.key)
    best = ranked[0]
    reasons = _reasons(best, ranked[1:], names)
    warnings = []
    if best.no_travel_mi > 0:
        warnings.append(
            "Every route crosses No Travel weather. Consider delaying departure "
            "or reducing the load."
        )
    elif best.severe_mi > 0:
        warnings.append("Even the recommended route has Severe weather. Drive with extra care.")
    return Recommendation(best.route_id, [s.route_id for s in ranked], reasons, warnings)


def _reasons(best: RouteScore, others: list[RouteScore], names: dict[str, str]) -> list[str]:
    """Explain, per runner-up, which criterion decided it."""
    reasons = []
    for other in others:
        bk, ok = best.key(), other.key()
        for i, (attr, label) in enumerate(CRITERIA):
            if bk[i] == ok[i]:
                continue
            b, o = getattr(best, attr), getattr(other, attr)
            if attr == "total_s":
                diff = round((o - b) / 60)
                text = f"Same weather risk as {names[other.route_id]}, but {_minutes(diff)} faster."
            elif attr == "avg_risk":
                text = (
                    f"Lower average risk than {names[other.route_id]} "
                    f"({b:.2f} vs {o:.2f} on a 0-4 scale)."
                )
            else:
                text = f"Fewer {label} than {names[other.route_id]} ({b:.0f} vs {o:.0f} mi)."
            # Criteria before this one were tied; mention them, except a
            # shared zero for No Travel, which goes without saying.
            tied = [l for a, l in CRITERIA[:i] if not (a == "no_travel_mi" and bk[0] == 0)]
            if tied and attr != "total_s":
                text += f" Tied on {', '.join(tied)}."
            reasons.append(text)
            break
        else:
            reasons.append(f"Identical to {names[other.route_id]} on every measure.")
    return reasons


def _minutes(m: int) -> str:
    if m < 60:
        return f"{m} min"
    h, mm = divmod(m, 60)
    return f"{h} h {mm:02d} min"
