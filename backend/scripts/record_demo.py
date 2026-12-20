"""Record demo trips from the mock providers for the static demo build.

    PROVIDERS=mock python scripts/record_demo.py ../frontend/demo-data/demo

Writes one JSON file per trip and load preset, holding every plan (each
sampling interval, HOS on and off) and the corridor heatmap, plus an
index.json the frontend reads. The weather is the mock providers' synthetic
storms, not a real forecast.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["PROVIDERS"] = "mock"

import django  # noqa: E402

django.setup()

from planner import service  # noqa: E402
from planner.providers.mock import CITIES  # noqa: E402

# (origin, destination, hours after now) — departures chosen so the storms cross the routes.
TRIPS = [
    ("Dallas, TX, US", "Chicago, IL, US", 42),
    ("Oklahoma City, OK, US", "Minneapolis, MN, US", 54),
    ("Denver, CO, US", "Nashville, TN, US", 63),
]
LOADS = [20_000, 35_000, 45_000]
INTERVALS = [10, 25, 50]


def slug(name: str) -> str:
    return name.split(",")[0].lower().replace(" ", "-").replace(".", "")


def main(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    base = (datetime.now(timezone.utc) + timedelta(hours=6)).replace(minute=0, second=0, microsecond=0)
    index = {"recorded": datetime.now(timezone.utc).isoformat(), "loads": LOADS, "trips": []}
    for origin, dest, offset in TRIPS:
        trip_id = f"{slug(origin)}-{slug(dest)}"
        departure = base + timedelta(hours=offset)
        index["trips"].append(
            {
                "id": trip_id,
                "origin": {"label": origin, "lat": CITIES[origin][0], "lon": CITIES[origin][1]},
                "destination": {"label": dest, "lat": CITIES[dest][0], "lon": CITIES[dest][1]},
                "departure": departure.isoformat(),
            }
        )
        for load in LOADS:
            plans, heatmap = {}, None
            for interval in INTERVALS:
                for hos in (True, False):
                    req = service.TripRequest(CITIES[origin], CITIES[dest], origin, dest, departure, load, interval, hos)
                    plan = service.plan_trip(req)
                    if heatmap is None:
                        heatmap = service.plan_heatmap(plan["plan_id"])
                    plan["plan_id"] = f"{trip_id}-{load}"
                    plans[f"{interval}-{'hos' if hos else 'nohos'}"] = plan
            path = out_dir / f"{trip_id}-{load}.json"
            path.write_text(json.dumps({"plans": plans, "heatmap": heatmap}, separators=(",", ":")))
            print(f"{path.name}: {path.stat().st_size / 1e3:.0f} KB")
    (out_dir / "index.json").write_text(json.dumps(index, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "../frontend/demo-data/demo"))
