// Map looks kalin is choosing between. Each sets the chrome palette, the
// state fills, the route gradients and, for some, a landscape layer that
// appears when zoomed in (hosted app only: the demo page can't load tiles).
import { createContext, useContext } from "react";
import type { Palette } from "../theme";

export interface MapStyle {
  id: string;
  label: string;
  tone: "light" | "dark";
  palette: Palette;
  accent: string;
  bg: string;
  fills: string[];
  border: string;
  borderWeight: number;
  label_: string; // state label colour
  city: string;
  routes: [string, string][];
  landscape?: { url: string; attribution: string; minZoom: number };
  /** Full street map with every road and its name, replacing the state layer (hosted app only). */
  roads?: { url: string; attribution: string };
}

const ESRI = "Tiles © Esri";

// Free Esri basemaps: no key, English place names worldwide.
const ESRI_ROOT = "https://server.arcgisonline.com/ArcGIS/rest/services";
const ESRI_STREETS = {
  url: `${ESRI_ROOT}/World_Street_Map/MapServer/tile/{z}/{y}/{x}`,
  attribution: "Tiles &copy; Esri, HERE, Garmin, &copy; OpenStreetMap contributors",
};
/** Plain base plus a separate label layer, for the styled (non-street) looks. */
export const CANVAS = {
  light: { base: `${ESRI_ROOT}/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}`, labels: `${ESRI_ROOT}/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}` },
  dark: { base: `${ESRI_ROOT}/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}`, labels: `${ESRI_ROOT}/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}` },
  attribution: "Tiles &copy; Esri, HERE, Garmin, &copy; OpenStreetMap contributors",
};

export const MAP_STYLES: MapStyle[] = [
  {
    id: "osm", label: "Street map", tone: "light", palette: "graphite", accent: "#2563eb", bg: "#aad3df",
    fills: ["#f2efe9", "#f2efe9", "#f2efe9", "#f2efe9", "#f2efe9"], border: "#b9a8c9", borderWeight: 1, label_: "#6b6457", city: "#57534e",
    routes: [["#2563eb", "#7c3aed"], ["#db2777", "#f97316"], ["#0d9488", "#65a30d"]],
    roads: ESRI_STREETS,
  },
  {
    id: "night", label: "Night glow", tone: "dark", palette: "night", accent: "#c084fc", bg: "#07070b",
    fills: ["#15151d", "#191923", "#131319", "#1b1b26", "#17171f"], border: "#2e2e3d", borderWeight: 0.8, label_: "#5f5f70", city: "#f4f4f5",
    routes: [["#a855f7", "#fb923c"], ["#ec4899", "#facc15"], ["#6366f1", "#22d3ee"]],
  },
  {
    id: "plan", label: "1. Urban plan", tone: "light", palette: "plan", accent: "#c2185b", bg: "#fbf7f9",
    fills: ["#f6e3ec", "#efd6e6", "#e9d9f0", "#f3e7ee", "#e4d3ea"], border: "#d6a8c2", borderWeight: 1, label_: "#9d5b80", city: "#b03a74",
    routes: [["#c2185b", "#e91e63"], ["#7b1fa2", "#ba68c8"], ["#ad1457", "#f48fb1"]],
  },
  {
    id: "bright", label: "2. Bright planner", tone: "light", palette: "graphite", accent: "#8b5cf6", bg: "#eef2f7",
    fills: ["#ffffff", "#f6f7fb", "#eff2f8", "#fafbfd", "#f2f4f9"], border: "#cfd6e4", borderWeight: 1, label_: "#8a94a8", city: "#64748b",
    routes: [["#65a30d", "#a3e635"], ["#7c3aed", "#a78bfa"], ["#c026d3", "#f0abfc"]],
  },
  {
    id: "scifi", label: "3. Sci-fi lines (default)", tone: "dark", palette: "night", accent: "#fde68a", bg: "#13121a",
    fills: ["#1a1922", "#1c1b25", "#18171f", "#1e1d27", "#1b1a23"], border: "#3a3846", borderWeight: 0.6, label_: "#6d6a7c", city: "#e7e5e4",
    routes: [["#fff7ed", "#fde68a"], ["#c4b5fd", "#ede9fe"], ["#a5f3fc", "#e0f2fe"]],
  },
  {
    id: "relief", label: "4. Relief risk map", tone: "light", palette: "graphite", accent: "#ef4444", bg: "#f4f4f2",
    fills: ["#cfe3c4", "#b9d7ad", "#d7e6c8", "#c4ddb8", "#dfe9cf"], border: "#ffffff", borderWeight: 1.5, label_: "#4b5a45", city: "#374151",
    routes: [["#ef4444", "#f97316"], ["#0284c7", "#14b8a6"], ["#9333ea", "#ec4899"]],
    landscape: { url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}", attribution: ESRI, minZoom: 6 },
  },
  {
    id: "weather", label: "5. Weather blobs", tone: "light", palette: "graphite", accent: "#f97316", bg: "#f5f6f8",
    fills: ["#ffffff", "#f7f8fa", "#f2f4f7", "#fbfbfc", "#f4f5f8"], border: "#d9dde3", borderWeight: 1, label_: "#9aa3af", city: "#6b7280",
    routes: [["#1e3a8a", "#3b82f6"], ["#0f766e", "#2dd4bf"], ["#5b21b6", "#a78bfa"]],
  },
  {
    id: "satellite", label: "6. Satellite green", tone: "dark", palette: "satellite", accent: "#d9f99d", bg: "#1b3320",
    fills: ["#29462c", "#2f4f31", "#264229", "#33552f", "#2b4a2e"], border: "#6b8f4e", borderWeight: 0.8, label_: "#c5e1a5", city: "#ecfccb",
    routes: [["#d9f99d", "#84cc16"], ["#ffffff", "#cbd5e1"], ["#fde047", "#f59e0b"]],
    landscape: { url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", attribution: ESRI, minZoom: 6 },
  },
  {
    id: "roads", label: "7. Detailed roads", tone: "light", palette: "graphite", accent: "#2563eb", bg: "#f2efe9",
    fills: ["#f2efe9", "#f2efe9", "#f2efe9", "#f2efe9", "#f2efe9"], border: "#c9c3b8", borderWeight: 1, label_: "#6b6457", city: "#57534e",
    routes: [["#2563eb", "#7c3aed"], ["#db2777", "#f97316"], ["#0d9488", "#65a30d"]],
    roads: ESRI_STREETS,
  },
];

export const MapStyleContext = createContext<MapStyle>(MAP_STYLES[0]);
export const useMapStyle = () => useContext(MapStyleContext);
// Routes D and E get these in every style, so up to five routes stay distinct.
const EXTRA: [string, string][] = [["#ca8a04", "#eab308"], ["#475569", "#94a3b8"]];
export const gradientFor = (style: MapStyle, id: string) => {
  const i = id.charCodeAt(0) - 65;
  return i < style.routes.length ? style.routes[i] : EXTRA[(i - style.routes.length) % EXTRA.length];
};
