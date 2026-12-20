import { fmtDateTime } from "../lib/format";
import type { TruckState } from "../lib/truck";
import type { HeatMetric, Heatmap } from "../types";

interface Props {
  heat: Heatmap | null;
  loading: boolean;
  error: string | null;
  hour: number;
  onHour: (h: number) => void;
  playing: boolean;
  onPlaying: (p: boolean) => void;
  metric: HeatMetric;
  onMetric: (m: HeatMetric) => void;
  showHeat: boolean;
  onShowHeat: (v: boolean) => void;
  truck: TruckState | null;
  routeName: string | null;
}

const METRICS: { key: HeatMetric; label: string }[] = [
  { key: "risk", label: "Overall" },
  { key: "wind", label: "Wind" },
  { key: "rain", label: "Rain" },
  { key: "snow", label: "Snow" },
];

function truckText(t: TruckState | null, name: string | null) {
  if (!t || !name) return null;
  switch (t.status) {
    case "waiting":
      return `${name}: not departed yet`;
    case "arrived":
      return `${name}: arrived`;
    case "stopped":
      return `${name}: on a ${t.kind === "rest" ? "10 h rest" : "30 min break"} at mile ${Math.round(t.miles)}`;
    default:
      return `${name}: truck at mile ${Math.round(t.miles)}`;
  }
}

const PlayIcon = () => (
  <svg viewBox="0 0 16 16" aria-hidden="true">
    <path d="M4 2.5v11l9-5.5z" fill="currentColor" />
  </svg>
);
const PauseIcon = () => (
  <svg viewBox="0 0 16 16" aria-hidden="true">
    <path d="M4 2h3v12H4zM9 2h3v12H9z" fill="currentColor" />
  </svg>
);

export function TimeControls(p: Props) {
  const maxHour = (p.heat?.frames ?? 49) - 1;
  const time = p.heat ? p.heat.times[p.hour] : null;
  const status = truckText(p.truck, p.routeName);

  return (
    <div className="float time-controls">
      <div className="time-row">
        <button
          className="play"
          onClick={() => p.onPlaying(!p.playing)}
          disabled={!p.heat}
          aria-label={p.playing ? "Pause forecast animation" : "Play forecast animation"}
        >
          {p.playing ? <PauseIcon /> : <PlayIcon />}
        </button>
        <input
          type="range"
          min={0}
          max={maxHour}
          step={1}
          value={p.hour}
          disabled={!p.heat}
          onChange={(e) => {
            p.onPlaying(false);
            p.onHour(Number(e.target.value));
          }}
          aria-label="Forecast hour after departure"
          aria-valuetext={time ? `${p.hour} hours after departure, ${fmtDateTime(time)}` : undefined}
        />
        <div className="time-label">
          <strong>+{p.hour} h</strong>
          <span>{time ? fmtDateTime(time) : p.loading ? "Loading forecast…" : (p.error ?? "Plan a trip to see the forecast")}</span>
        </div>
      </div>
      <div className="time-row">
        <div className="segmented" role="radiogroup" aria-label="Heatmap layer">
          {METRICS.map((m) => (
            <button key={m.key} role="radio" aria-checked={p.metric === m.key} className={p.metric === m.key ? "on" : ""} onClick={() => p.onMetric(m.key)}>
              {m.label}
            </button>
          ))}
        </div>
        <label className="switch">
          <span>Heatmap</span>
          <input type="checkbox" checked={p.showHeat} onChange={(e) => p.onShowHeat(e.target.checked)} />
        </label>
        {status && <span className="truck-text">{status}</span>}
      </div>
    </div>
  );
}
