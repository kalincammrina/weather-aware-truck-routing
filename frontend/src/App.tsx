import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, describeFieldErrors, fetchHeatmap, planTrip } from "./api";
import { CheckpointTable } from "./components/CheckpointTable";
import { type HoverInfo, MapView } from "./components/MapView";
import { Recommendation, RouteCards } from "./components/RouteCards";
import { TimeControls } from "./components/TimeControls";
import { TripForm } from "./components/TripForm";
import { MapLegend } from "./components/MapLegend";
import { DEMO, type DemoTrip, demoIndex } from "./demo";
import { cellWeather } from "./lib/heatmapImage";
import { levelColor, levelLabel } from "./lib/risk";
import { truckAt } from "./lib/truck";
import { MAP_STYLES, MapStyleContext } from "./lib/mapStyles";
import type { HeatMetric, Heatmap, Plan, PlanInput } from "./types";

const HOURS = 48;
const short = (label: string) => label.split(",")[0];

export default function App() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [planning, setPlanning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [focus, setFocus] = useState<{ index: number; nonce: number } | null>(null);

  const [heat, setHeat] = useState<Heatmap | null>(null);
  const [heatLoading, setHeatLoading] = useState(false);
  const [heatError, setHeatError] = useState<string | null>(null);
  const [hour, setHour] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [metric, setMetric] = useState<HeatMetric>("risk");
  const [showHeat, setShowHeat] = useState(true);
  const [hover, setHover] = useState<HoverInfo | null>(null);
  const [tab, setTab] = useState<"routes" | "checkpoints">("routes");
  // The trip form folds into a one-line summary once there is a plan.
  const [formOpen, setFormOpen] = useState(true);
  const [styleId, setStyleId] = useState("scifi"); // kalin's pick
  const ms = MAP_STYLES.find((m) => m.id === styleId) ?? MAP_STYLES[0];

  const [demoTrips, setDemoTrips] = useState<DemoTrip[] | undefined>(undefined);
  useEffect(() => {
    if (DEMO) demoIndex().then((d) => setDemoTrips(d.trips), (e) => setError(e.message));
  }, []);

  const planCtrl = useRef<AbortController | null>(null);
  const heatCtrl = useRef<AbortController | null>(null);

  // The heatmap loads after the routes so the map is useful straight away.
  const loadHeatmap = useCallback((planId: string) => {
    heatCtrl.current?.abort();
    const ctrl = new AbortController();
    heatCtrl.current = ctrl;
    setHeat(null);
    setHeatError(null);
    setHeatLoading(true);
    fetchHeatmap(planId, ctrl.signal)
      .then(setHeat)
      .catch((err) => err.name !== "AbortError" && setHeatError(err.message))
      .finally(() => !ctrl.signal.aborted && setHeatLoading(false));
  }, []);

  const onSubmit = useCallback(async (input: PlanInput) => {
    planCtrl.current?.abort();
    const ctrl = new AbortController();
    planCtrl.current = ctrl;
    setPlanning(true);
    setError(null);
    setPlaying(false);
    try {
      const result = await planTrip(input, ctrl.signal);
      setPlan(result);
      setSelectedId(result.recommendation.route_id);
      setFocus(null);
      setHour(0);
      setFormOpen(false);
      loadHeatmap(result.plan_id);
    } catch (err) {
      if ((err as Error).name === "AbortError") return;
      const e = err as ApiError;
      setError(describeFieldErrors(e.fields) ?? e.message);
    } finally {
      if (planCtrl.current === ctrl) setPlanning(false);
    }
  }, [loadHeatmap]);

  const maxHour = heat ? heat.frames - 1 : HOURS;
  useEffect(() => {
    if (!playing) return;
    const id = window.setInterval(() => setHour((h) => (h >= maxHour ? 0 : h + 1)), 350);
    return () => window.clearInterval(id);
  }, [playing, maxHour]);

  const selected = plan?.routes.find((r) => r.id === selectedId) ?? null;

  // Slider hour 0 is the start of the departure hour (the forecast's hourly grid).
  const truck = useMemo(() => {
    if (!plan || !selected) return null;
    const departure = new Date(plan.request.departure).getTime();
    const hourStart = Math.floor(departure / 3_600_000) * 3_600_000;
    return truckAt(selected, (hourStart + hour * 3_600_000 - departure) / 1000);
  }, [plan, selected, hour]);

  const hoverWeather = heat && hover ? cellWeather(heat, hover.pos, hour) : null;

  return (
    <MapStyleContext.Provider value={ms}>
    <div
      className="app"
      data-palette={ms.palette}
      data-tone={ms.tone}
      data-map={ms.id}
      style={{ "--accent": ms.accent, "--map-bg": ms.bg, "--state-label": ms.label_, "--city": ms.city, "--route": ms.routes[0][0], "--route-end": ms.routes[0][1] } as React.CSSProperties}
    >
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 16 16">
              <path d="M2 12.5c3-1 4-9 12-9" fill="none" stroke="var(--btn-ink)" strokeWidth="2" strokeLinecap="round" />
              <circle cx="2.5" cy="12.5" r="1.8" fill="var(--btn-ink)" />
              <circle cx="13.5" cy="3.5" r="1.8" fill="var(--btn-ink)" />
            </svg>
          </div>
          <h1>
            Weather-Aware Truck Routing
            <small>Safest route by forecast at each checkpoint's ETA</small>
          </h1>
        </div>
        <label className="style-pick">
          Map style
          <select value={styleId} onChange={(e) => setStyleId(e.target.value)}>
            {MAP_STYLES.map((m) => (
              <option key={m.id} value={m.id}>
                {m.label}
              </option>
            ))}
          </select>
        </label>
      </header>

      <div className="body">
        <aside className="sidebar">
          {DEMO && (
            <p className="demo-note">
              Three recorded trips with synthetic storms, not a real forecast. The map shows state borders only.
            </p>
          )}
          {plan && !formOpen && (
            <div className="trip-summary">
              <div>
                <strong>
                  {short(plan.request.origin.label)} to {short(plan.request.destination.label)}
                </strong>
                <span>
                  {plan.request.load_lb.toLocaleString()} lb · every {plan.request.interval_mi} mi · HOS {plan.request.hos ? "on" : "off"}
                </span>
              </div>
              <button type="button" className="chip" onClick={() => setFormOpen(true)}>
                Edit trip
              </button>
            </div>
          )}
          {(!DEMO || demoTrips) && (
            <div hidden={!!plan && !formOpen}>
              <TripForm busy={planning} onSubmit={onSubmit} onError={setError} demoTrips={demoTrips} />
            </div>
          )}
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {plan ? (
            <>
              <Recommendation plan={plan} />
              <div className="tabs" role="tablist">
                <button role="tab" aria-selected={tab === "routes"} className={tab === "routes" ? "on" : ""} onClick={() => setTab("routes")}>
                  Routes ({plan.routes.length})
                </button>
                <button role="tab" aria-selected={tab === "checkpoints"} className={tab === "checkpoints" ? "on" : ""} onClick={() => setTab("checkpoints")}>
                  Checkpoints {selected ? `(${selected.name})` : ""}
                </button>
              </div>
              {tab === "routes" ? (
                <RouteCards
                  plan={plan}
                  selected={selectedId ?? ""}
                  onSelect={(id) => {
                    setSelectedId(id);
                    setFocus(null);
                  }}
                />
              ) : (
                selected && (
                  <CheckpointTable route={selected} focused={focus?.index ?? null} onFocus={(index) => setFocus({ index, nonce: Date.now() })} />
                )
              )}
            </>
          ) : (
            <div className="empty">
              How it works:
              <ol>
                <li>Three route options come from the routing service.</li>
                <li>Weather is read at each checkpoint for the time the truck gets there.</li>
                <li>Routes are ranked by Severe, then High-risk miles, then average risk, then time.</li>
              </ol>
            </div>
          )}
          <footer className="footer">
            {DEMO
              ? "The live version gets routes from OSRM, places from Photon and weather from Open-Meteo. State borders: US Census Bureau via us-atlas."
              : "Routes: OSRM. Places: Photon. Weather: Open-Meteo. Map tiles © Esri, map data © OpenStreetMap contributors."}
          </footer>
        </aside>

        <main className="map-area">
          <MapView
            plan={plan}
            selectedId={selectedId}
            onSelect={setSelectedId}
            focus={focus}
            heat={heat}
            hour={hour}
            metric={metric}
            showHeat={showHeat}
            truck={truck}
            onHover={setHover}
            basemap={DEMO ? "outline" : "tiles"}
          />
          {DEMO && (ms.roads || ms.landscape) && (
            <div className="float map-note">{ms.roads ? "The real street map, with roads, towns, terrain and names when you zoom in," : "The terrain and satellite view"} appears in the hosted app. This demo page can't load map images.</div>
          )}
          {planning && <div className="float map-overlay">Planning routes and reading forecasts…</div>}
          {hoverWeather && (
            <div className="float hover-card">
              <strong style={{ color: levelColor(Math.floor(hoverWeather.score)) }}>{levelLabel(Math.floor(hoverWeather.score))}</strong>
              <span>Wind {Math.round(hoverWeather.wind_mph)} mph</span>
              <span>Rain {hoverWeather.rain_in_hr.toFixed(2)} in/hr</span>
              <span>Snow {hoverWeather.snow_in_hr.toFixed(2)} in/hr</span>
            </div>
          )}
          <MapLegend />
          <TimeControls
            heat={heat}
            loading={heatLoading}
            error={heatError}
            hour={hour}
            onHour={setHour}
            playing={playing}
            onPlaying={setPlaying}
            metric={metric}
            onMetric={setMetric}
            showHeat={showHeat}
            onShowHeat={setShowHeat}
            truck={truck}
            routeName={selected?.name ?? null}
          />
        </main>
      </div>
    </div>
    </MapStyleContext.Provider>
  );
}
