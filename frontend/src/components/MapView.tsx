import L from "leaflet";
import { useEffect, useMemo, useRef, useState } from "react";
import { CircleMarker, ImageOverlay, MapContainer, Marker, Pane, Polyline, Popup, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";
import { cellAt, cellPositions, FrameCache } from "../lib/heatmapImage";
import { fmtDateTime, fmtDuration, fmtTime } from "../lib/format";
import { CANVAS, gradientFor, useMapStyle } from "../lib/mapStyles";
import { levelColor, mix } from "../lib/risk";
import type { TruckState } from "../lib/truck";
import type { Checkpoint, HeatMetric, Heatmap, Plan } from "../types";
import { PlaceLabels } from "./PlaceLabels";
import { StatesLayer } from "./StatesLayer";

export interface HoverInfo {
  pos: number;
  lat: number;
  lon: number;
}

interface Props {
  plan: Plan | null;
  selectedId: string | null;
  onSelect: (id: string) => void;
  focus: { index: number; nonce: number } | null;
  heat: Heatmap | null;
  hour: number;
  metric: HeatMetric;
  showHeat: boolean;
  truck: TruckState | null;
  onHover: (info: HoverInfo | null) => void;
  /** "outline" draws state borders instead of map tiles (offline demo). */
  basemap?: "tiles" | "outline";
}

const WORLD_CENTER: L.LatLngTuple = [25, 0];
// Keep the view on one copy of the world so nothing wraps or tears when panning.
const WORLD_BOUNDS: L.LatLngBoundsExpression = [
  [-75, -200],
  [85, 200],
];

const icon = (html: string) => L.divIcon({ className: "", html, iconSize: [0, 0] });
const START_ICON = icon('<div class="hub"></div>');
const END_ICON = icon('<div class="pin end"></div>');
const EMPTY_ICON = icon("");
const TRUCK_ICON = icon('<div class="truck-dot"></div>');
const STOP_ICONS = { break: icon('<div class="stop-mark"></div>'), rest: icon('<div class="stop-mark rest"></div>') };

/**
 * A route line that glows and shades from its start colour to its end colour,
 * drawn as short pieces (Leaflet has no gradient strokes).
 */
function Glow({ path, colors, strength, onClick, children }: { path: [number, number][]; colors: [string, string]; strength: number; onClick?: () => void; children?: React.ReactNode }) {
  const pieces = useMemo(() => {
    const n = Math.min(32, path.length - 1);
    return Array.from({ length: n }, (_, k) => {
      const a = Math.floor((k * (path.length - 1)) / n);
      const b = Math.floor(((k + 1) * (path.length - 1)) / n);
      return { line: path.slice(a, b + 1), color: mix(colors[0], colors[1], (k + 0.5) / n) };
    });
  }, [path, colors]);
  return (
    <>
      {pieces.map((p, k) => (
        <Polyline key={`h${k}`} positions={p.line} pathOptions={{ color: p.color, weight: 18, opacity: 0.07 * strength, lineCap: "butt" }} interactive={false} />
      ))}
      {pieces.map((p, k) => (
        <Polyline key={`m${k}`} positions={p.line} pathOptions={{ color: p.color, weight: 8, opacity: 0.2 * strength, lineCap: "butt" }} interactive={false} />
      ))}
      {pieces.map((p, k) => (
        <Polyline key={`c${k}`} positions={p.line} pathOptions={{ color: p.color, weight: strength === 1 ? 3.5 : 2.5, opacity: 0.35 + 0.65 * strength }} interactive={false} />
      ))}
      {/* invisible wide line so the whole route is easy to click */}
      {onClick && (
        <Polyline positions={path} pathOptions={{ color: "#000", weight: 16, opacity: 0 }} eventHandlers={{ click: onClick }}>
          {children}
        </Polyline>
      )}
    </>
  );
}

/** Terrain or satellite imagery that fades in once zoomed in close. */
function Landscape({ url, attribution, minZoom }: { url: string; attribution: string; minZoom: number }) {
  const [zoom, setZoom] = useState(4);
  useMapEvents({ zoomend: (e) => setZoom(e.target.getZoom()) });
  if (zoom < minZoom) return null;
  return (
    <Pane name="landscape" style={{ zIndex: 300 }}>
      <TileLayer url={url} attribution={attribution} maxZoom={18} />
    </Pane>
  );
}

/** The hosted map's detailed base and labels (towns, roads), shown once zoomed in. */
function DetailTiles({ base, labels, attribution, fromZoom }: { base: string; labels: string; attribution: string; fromZoom: number }) {
  const [zoom, setZoom] = useState(2);
  useMapEvents({ zoomend: (e) => setZoom(e.target.getZoom()) });
  if (zoom < fromZoom) return null;
  return (
    <>
      <Pane name="detail-base" style={{ zIndex: 210 }}>
        <TileLayer url={base} attribution={attribution} maxZoom={16} noWrap />
      </Pane>
      <Pane name="detail-labels" style={{ zIndex: 420, pointerEvents: "none" }}>
        <TileLayer url={labels} maxZoom={16} noWrap />
      </Pane>
    </>
  );
}

function FitToPlan({ plan }: { plan: Plan | null }) {
  const map = useMap();
  useEffect(() => {
    if (!plan) return;
    const bounds = L.latLngBounds(plan.routes.flatMap((r) => r.track.path));
    map.fitBounds(bounds, { padding: [40, 40] });
  }, [plan, map]);
  return null;
}

function HoverWatcher({ heat, positions, onHover }: { heat: Heatmap | null; positions: Map<number, number> | null; onHover: Props["onHover"] }) {
  useMapEvents({
    mousemove(e) {
      if (!heat || !positions) return;
      const pos = cellAt(heat, positions, e.latlng.lat, e.latlng.lng);
      onHover(pos < 0 ? null : { pos, lat: e.latlng.lat, lon: e.latlng.lng });
    },
    mouseout() {
      onHover(null);
    },
  });
  return null;
}

function CheckpointPopup({ cp }: { cp: Checkpoint }) {
  const w = cp.weather;
  return (
    <div className="cp-popup">
      <strong>
        Mile {Math.round(cp.miles)} · <span style={{ color: levelColor(cp.risk.level) }}>{cp.risk.label}</span>
      </strong>
      <div>ETA {fmtDateTime(cp.eta)}</div>
      <div>
        Wind {Math.round(w.wind_mph)} mph{w.gust_mph != null && ` (gusts ${Math.round(w.gust_mph)})`}
      </div>
      <div>
        Rain {w.rain_in_hr.toFixed(2)} in/hr · Snow {w.snow_in_hr.toFixed(2)} in/hr
      </div>
      {w.temp_f != null && <div>{Math.round(w.temp_f)}°F</div>}
      {cp.risk.reasons.length > 0 && (
        <ul>
          {cp.risk.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

function FocusCheckpoint({ plan, selectedId, focus, markers }: { plan: Plan | null; selectedId: string | null; focus: Props["focus"]; markers: React.RefObject<Map<number, L.CircleMarker>> }) {
  const map = useMap();
  useEffect(() => {
    if (!focus || !plan) return;
    const route = plan.routes.find((r) => r.id === selectedId);
    const cp = route?.checkpoints[focus.index];
    if (!cp) return;
    const zoom = Math.max(map.getZoom(), 8);
    // flyTo needs a laid-out map; fall back to a jump when it has no size yet.
    if (map.getSize().x > 0) map.flyTo([cp.lat, cp.lon], zoom, { duration: 0.6 });
    else map.setView([cp.lat, cp.lon], zoom);
    const marker = markers.current?.get(focus.index);
    if (marker) setTimeout(() => marker.openPopup(), 650);
  }, [focus, plan, selectedId, map, markers]);
  return null;
}

export function MapView({ plan, selectedId, onSelect, focus, heat, hour, metric, showHeat, truck, onHover, basemap = "tiles" }: Props) {
  const markers = useRef(new Map<number, L.CircleMarker>());
  const frames = useMemo(() => (heat ? new FrameCache(heat) : null), [heat]);
  const positions = useMemo(() => (heat ? cellPositions(heat) : null), [heat]);
  const frameUrl = frames ? frames.frame(hour, metric) : null;
  useEffect(() => frames?.warm(hour, metric), [frames, hour, metric]);

  const ms = useMapStyle();
  const selected = plan?.routes.find((r) => r.id === selectedId) ?? null;
  const others = plan?.routes.filter((r) => r.id !== selectedId) ?? [];

  return (
    <MapContainer center={WORLD_CENTER} zoom={2} minZoom={2} maxZoom={18} maxBounds={WORLD_BOUNDS} maxBoundsViscosity={1} preferCanvas className={`map ${basemap}`} zoomControl>
      {ms.roads && basemap === "tiles" ? (
        <TileLayer key={ms.id} url={ms.roads.url} attribution={ms.roads.attribution} maxZoom={19} noWrap />
      ) : (
        <>
          {/* Same vector night map as the demo, so the lights and glow match;
              the hosted map's real detail fades in once zoomed in. */}
          <StatesLayer mode="solid" />
          <PlaceLabels untilZoom={basemap === "tiles" ? 6 : 99} />
          {basemap === "tiles" && <DetailTiles base={CANVAS[ms.tone].base} labels={CANVAS[ms.tone].labels} attribution={CANVAS.attribution} fromZoom={6} />}
        </>
      )}
      {ms.landscape && <Landscape {...ms.landscape} />}
      <Pane name="heat" style={{ zIndex: 350 }}>
        {heat && frameUrl && showHeat && (
          <ImageOverlay
            url={frameUrl}
            bounds={[
              [heat.bounds.south, heat.bounds.west],
              [heat.bounds.north, heat.bounds.east],
            ]}
            className="heat-overlay"
            opacity={1}
          />
        )}
      </Pane>
      <FitToPlan plan={plan} />
      <HoverWatcher heat={showHeat ? heat : null} positions={positions} onHover={onHover} />
      <FocusCheckpoint plan={plan} selectedId={selectedId} focus={focus} markers={markers} />

      {others.map((r) => (
        <Glow key={`other-${r.id}`} path={r.track.path} colors={gradientFor(ms, r.id)} strength={0.45} onClick={() => onSelect(r.id)}>
          <Tooltip sticky>
            {r.name}: {fmtDuration(r.total_s)}, click to compare
          </Tooltip>
        </Glow>
      ))}

      {selected && (
        <>
          <Glow path={selected.track.path} colors={gradientFor(ms, selected.id)} strength={1} />
          <Marker position={selected.track.path[Math.floor(selected.track.path.length / 2)]} interactive={false} keyboard={false} icon={EMPTY_ICON}>
            <Tooltip permanent direction="top" offset={[0, -10]} className="callout">
              <span>Travel time</span>
              <b>{fmtDuration(selected.total_s)}</b>
            </Tooltip>
          </Marker>
          {selected.checkpoints
            .filter((cp) => cp.risk.level >= 2)
            .map((cp) => (
              <CircleMarker
                key={`${selected.id}-halo-${cp.index}`}
                center={[cp.lat, cp.lon]}
                radius={cp.risk.level >= 3 ? 22 : 16}
                interactive={false}
                pathOptions={{ color: levelColor(cp.risk.level), weight: 1, opacity: 0.35, fillColor: levelColor(cp.risk.level), fillOpacity: 0.1 }}
              />
            ))}
          {selected.checkpoints.map((cp) => (
            <CircleMarker
              key={`${selected.id}-cp-${cp.index}`}
              center={[cp.lat, cp.lon]}
              radius={focus?.index === cp.index ? 7 : 4.5}
              pathOptions={{ color: levelColor(cp.risk.level), weight: 6, opacity: 0.35, fillColor: levelColor(cp.risk.level), fillOpacity: 1 }}
              ref={(m) => {
                if (m) markers.current.set(cp.index, m);
                else markers.current.delete(cp.index);
              }}
            >
              <Tooltip direction="top" offset={[0, -6]}>
                Mile {Math.round(cp.miles)} · {fmtTime(cp.eta)} · {cp.risk.label}
              </Tooltip>
              <Popup>
                <CheckpointPopup cp={cp} />
              </Popup>
            </CircleMarker>
          ))}
          {selected.stops.map((s, i) => (
            <Marker key={`${selected.id}-stop-${i}`} position={[s.lat, s.lon]} icon={STOP_ICONS[s.kind]}>
              <Tooltip direction="top" offset={[0, -8]}>
                {s.kind === "rest" ? "10-hour rest" : "30-minute break"} at mile {Math.round(s.miles)}, from {fmtDateTime(s.start)}
              </Tooltip>
            </Marker>
          ))}
        </>
      )}

      {plan && (
        <>
          <Marker position={[plan.request.origin.lat, plan.request.origin.lon]} icon={START_ICON}>
            <Tooltip permanent direction="right" offset={[14, 0]} className="chip-label">
              {plan.request.origin.label.split(",")[0]}
            </Tooltip>
          </Marker>
          <Marker position={[plan.request.destination.lat, plan.request.destination.lon]} icon={END_ICON}>
            <Tooltip permanent direction="right" offset={[10, 0]} className="chip-label">
              {plan.request.destination.label.split(",")[0]}
            </Tooltip>
          </Marker>
        </>
      )}
      {truck && <Marker position={truck.at} icon={TRUCK_ICON} interactive={false} zIndexOffset={1000} />}
    </MapContainer>
  );
}
