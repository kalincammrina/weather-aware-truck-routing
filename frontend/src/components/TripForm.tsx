import { useState } from "react";
import { searchPlaces } from "../api";
import type { DemoTrip } from "../demo";
import { nextFullHour, toLocalInput } from "../lib/format";
import type { Place, PlanInput } from "../types";
import { PlaceInput } from "./PlaceInput";

interface Props {
  busy: boolean;
  onSubmit: (input: PlanInput) => void;
  onError: (message: string) => void;
  /** Offline demo: recorded trips to pick from; departure is fixed per trip. */
  demoTrips?: DemoTrip[];
}

const LOAD_PRESETS = [20_000, 35_000, 45_000];
const INTERVALS = [10, 25, 50] as const;

export function TripForm({ busy, onSubmit, onError, demoTrips }: Props) {
  // In the demo the form opens on the first recorded trip.
  const first = demoTrips?.[0];
  const [origin, setOrigin] = useState<Place | null>(first?.origin ?? null);
  const [destination, setDestination] = useState<Place | null>(first?.destination ?? null);
  const [originText, setOriginText] = useState(first?.origin.label ?? "");
  const [destText, setDestText] = useState(first?.destination.label ?? "");
  const [departure, setDeparture] = useState(() => toLocalInput(first ? new Date(first.departure) : nextFullHour()));
  const [load, setLoad] = useState("35000");
  const [spacing, setSpacing] = useState<(typeof INTERVALS)[number]>(25);
  const [hos, setHos] = useState(true);

  // Typed text without a picked suggestion: use the best match.
  const resolve = async (place: Place | null, text: string, label: string) => {
    if (place && place.label === text) return place;
    const q = text.trim();
    if (!q) throw new Error(`Enter ${label}.`);
    const [best] = await searchPlaces(q);
    if (!best) throw new Error(`Couldn't find "${q}". Try a city and state.`);
    return best;
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const loadLb = Number(load);
    if (!Number.isFinite(loadLb) || loadLb < 0 || loadLb > 80_000) {
      onError("Load weight must be between 0 and 80,000 lb.");
      return;
    }
    const when = new Date(departure);
    if (Number.isNaN(when.getTime())) {
      onError("Choose a departure date and time.");
      return;
    }
    try {
      const [o, d] = await Promise.all([
        resolve(origin, originText, "an origin"),
        resolve(destination, destText, "a destination"),
      ]);
      setOrigin(o);
      setOriginText(o.label);
      setDestination(d);
      setDestText(d.label);
      onSubmit({ origin: o, destination: d, departure: when.toISOString(), load_lb: loadLb, interval_mi: spacing, hos });
    } catch (err) {
      onError((err as Error).message);
    }
  };

  const pickTrip = (t: DemoTrip) => {
    setOrigin(t.origin);
    setOriginText(t.origin.label);
    setDestination(t.destination);
    setDestText(t.destination.label);
    setDeparture(toLocalInput(new Date(t.departure)));
  };

  const swap = () => {
    setOrigin(destination);
    setDestination(origin);
    setOriginText(destText);
    setDestText(originText);
  };

  return (
    <form className="trip-form" onSubmit={submit}>
      {demoTrips && (
        <div>
          <div className="section-title">Demo trips</div>
          <div className="chips">
            {demoTrips.map((t) => (
              <button
                type="button"
                key={t.id}
                className={origin?.label === t.origin.label && destination?.label === t.destination.label ? "chip on" : "chip"}
                onClick={() => pickTrip(t)}
              >
                {t.origin.label.split(",")[0]} to {t.destination.label.split(",")[0]}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="section-title">Trip</div>
      <div className="places">
        <PlaceInput
          label="Origin"
          placeholder="e.g. Dallas, TX"
          value={origin}
          text={originText}
          onText={setOriginText}
          onSelect={(p) => {
            setOrigin(p);
            setOriginText(p.label);
          }}
        />
        <button type="button" className="swap" onClick={swap} title="Swap origin and destination" aria-label="Swap origin and destination">
          ⇅
        </button>
        <PlaceInput
          label="Destination"
          placeholder="e.g. Chicago, IL"
          value={destination}
          text={destText}
          onText={setDestText}
          onSelect={(p) => {
            setDestination(p);
            setDestText(p.label);
          }}
        />
      </div>

      <div className="grid-2">
        <div className="field">
          <label htmlFor="departure">Departure</label>
          <input
            id="departure"
            type="datetime-local"
            value={departure}
            onChange={(e) => setDeparture(e.target.value)}
            disabled={!!demoTrips}
            title={demoTrips ? "Each demo trip was recorded for one departure time" : undefined}
            required
          />
        </div>
        <div className="field">
          <label htmlFor="load">Load weight (lb)</label>
          <input id="load" type="number" min={0} max={80000} step={500} value={load} onChange={(e) => setLoad(e.target.value)} required />
        </div>
      </div>
      <div className="chips" aria-label="Load presets">
        {LOAD_PRESETS.map((p) => (
          <button type="button" key={p} className={Number(load) === p ? "chip on" : "chip"} onClick={() => setLoad(String(p))}>
            {p.toLocaleString()} lb
          </button>
        ))}
      </div>

      <div className="field">
        <span className="label">Weather checkpoint every</span>
        <div className="segmented" role="radiogroup" aria-label="Weather sampling interval">
          {INTERVALS.map((m) => (
            <button type="button" role="radio" aria-checked={spacing === m} key={m} className={spacing === m ? "on" : ""} onClick={() => setSpacing(m)}>
              {m} mi
            </button>
          ))}
        </div>
      </div>

      <label className="switch">
        <span>
          HOS rest stops
          <span className="hint">30 min after 8 h driving, 10 h after 11 h</span>
        </span>
        <input type="checkbox" checked={hos} onChange={(e) => setHos(e.target.checked)} aria-label="Include HOS rest stops" />
      </label>

      <button type="submit" className="primary" disabled={busy}>
        {busy ? "Planning routes…" : "Find safest route"}
      </button>
    </form>
  );
}
