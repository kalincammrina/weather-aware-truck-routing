// Offline demo mode (VITE_DEMO=1, `npm run build:demo`). The API is replaced
// by trips recorded from the backend's mock providers (scripts/record_demo.py),
// so the page runs with no server. The weather in it is synthetic.
import type { Heatmap, Place, Plan, PlanInput } from "./types";

export const DEMO = import.meta.env.VITE_DEMO === "1";

export interface DemoTrip {
  id: string;
  origin: Place;
  destination: Place;
  departure: string;
}

interface DemoIndex {
  recorded: string;
  loads: number[];
  trips: DemoTrip[];
}

interface DemoFile {
  plans: Record<string, Plan>;
  heatmap: Heatmap;
}

class DemoError extends Error {}

let index: Promise<DemoIndex> | null = null;
const files = new Map<string, Promise<DemoFile>>();

async function getJson<T>(path: string): Promise<T> {
  const resp = await fetch(path);
  if (!resp.ok) throw new DemoError("The demo data didn't load. Reload the page to try again.");
  return resp.json();
}

export const demoIndex = () => (index ??= getJson<DemoIndex>("demo/index.json"));

function file(key: string): Promise<DemoFile> {
  let f = files.get(key);
  if (!f) {
    f = getJson<DemoFile>(`demo/${key}.json`);
    files.set(key, f);
  }
  return f;
}

const same = (a: Place, b: Place) => Math.abs(a.lat - b.lat) < 0.01 && Math.abs(a.lon - b.lon) < 0.01;

export async function demoSearch(q: string): Promise<Place[]> {
  const { trips } = await demoIndex();
  const places = trips.flatMap((t) => [t.origin, t.destination]);
  const unique = places.filter((p, i) => places.findIndex((o) => o.label === p.label) === i);
  return unique.filter((p) => p.label.toLowerCase().includes(q.trim().toLowerCase()));
}

export async function demoPlan(input: PlanInput): Promise<Plan> {
  const { trips, loads } = await demoIndex();
  const trip = trips.find((t) => same(t.origin, input.origin) && same(t.destination, input.destination));
  if (!trip) {
    throw new DemoError(`The demo has these recorded trips: ${trips.map((t) => `${short(t.origin)} to ${short(t.destination)}`).join(", ")}.`);
  }
  if (!loads.includes(input.load_lb)) {
    throw new DemoError(`In the demo, choose a load of ${loads.map((l) => l.toLocaleString()).join(", ")} lb.`);
  }
  const data = await file(`${trip.id}-${input.load_lb}`);
  return data.plans[`${input.interval_mi}-${input.hos ? "hos" : "nohos"}`];
}

export async function demoHeatmap(planId: string): Promise<Heatmap> {
  return (await file(planId)).heatmap;
}

const short = (p: Place) => p.label.split(",")[0];
