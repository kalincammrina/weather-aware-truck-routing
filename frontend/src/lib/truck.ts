import type { LatLngTuple, Route } from "../types";

export type TruckState =
  | { status: "waiting"; at: LatLngTuple }
  | { status: "driving"; at: LatLngTuple; miles: number }
  | { status: "stopped"; at: LatLngTuple; miles: number; kind: "break" | "rest" }
  | { status: "arrived"; at: LatLngTuple };

/** Segment index and position inside it for ``x`` on sorted ``xs``. */
function locate(xs: number[], x: number): { i: number; t: number } {
  if (x <= xs[0]) return { i: 0, t: 0 };
  const last = xs.length - 1;
  if (x >= xs[last]) return { i: last - 1, t: 1 };
  let lo = 0;
  let hi = last;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (xs[mid] <= x) lo = mid;
    else hi = mid;
  }
  const span = xs[lo + 1] - xs[lo];
  return { i: lo, t: span === 0 ? 0 : (x - xs[lo]) / span };
}

/**
 * Where the truck is ``elapsed`` seconds after departure.
 *
 * Elapsed clock time is turned back into driving time by removing the HOS
 * stops already taken; during a stop the truck stays put.
 */
export function truckAt(route: Route, elapsed: number): TruckState {
  const { path, drive_s, miles } = route.track;
  if (elapsed < 0) return { status: "waiting", at: path[0] };
  let stopped = 0;
  for (const stop of route.stops) {
    const start = stop.drive_s + stopped;
    if (elapsed < start) break;
    if (elapsed < start + stop.duration_s) {
      return { status: "stopped", at: [stop.lat, stop.lon], miles: stop.miles, kind: stop.kind };
    }
    stopped += stop.duration_s;
  }
  const driving = elapsed - stopped;
  const total = drive_s[drive_s.length - 1];
  if (driving >= total) return { status: "arrived", at: path[path.length - 1] };
  const { i, t } = locate(drive_s, driving);
  const [a, b] = [path[i], path[i + 1]];
  return {
    status: "driving",
    at: [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t],
    miles: miles[i] + (miles[i + 1] - miles[i]) * t,
  };
}
