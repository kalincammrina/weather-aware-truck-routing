// Display-only helpers for risk levels. The rules themselves live in the
// backend (planner/risk.py); the UI never re-implements them.
import type { LevelKey } from "../types";

export const LEVELS: { level: number; key: LevelKey; label: string; color: string }[] = [
  { level: 0, key: "low", label: "Low", color: "#16a34a" },
  { level: 1, key: "moderate", label: "Moderate", color: "#eab308" },
  { level: 2, key: "high", label: "High", color: "#f97316" },
  { level: 3, key: "severe", label: "Severe", color: "#dc2626" },
  { level: 4, key: "no_travel", label: "No Travel", color: "#7e22ce" },
];

export const levelColor = (level: number) => LEVELS[Math.max(0, Math.min(4, level))].color;
export const levelLabel = (level: number) => LEVELS[Math.max(0, Math.min(4, level))].label;

const RGB = LEVELS.map(({ color }) => [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16)));
const ALPHA = [0.05, 0.42, 0.52, 0.62, 0.72];

/**
 * RGBA for a continuous heat score (0 to 4.99). The integer part is the risk
 * level, so colours always match the legend; the fraction shades toward the
 * next level so the map reads smoothly instead of in hard blocks.
 */
export function heatRgba(score: number): [number, number, number, number] {
  const s = Math.max(0, Math.min(4.99, score));
  const level = Math.floor(s);
  const frac = s - level;
  const base = RGB[level];
  const next = RGB[Math.min(4, level + 1)];
  const t = level === 4 ? 0 : frac * 0.35;
  const alpha = level === 0 ? ALPHA[0] + frac * 0.3 : ALPHA[level] + frac * 0.08;
  return [
    Math.round(base[0] + (next[0] - base[0]) * t),
    Math.round(base[1] + (next[1] - base[1]) * t),
    Math.round(base[2] + (next[2] - base[2]) * t),
    Math.round(alpha * 255),
  ];
}

/** Colour ``t`` (0..1) of the way from hex a to hex b. */
export function mix(a: string, b: string, t: number): string {
  const p = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const [x, y] = [p(a), p(b)];
  return `#${x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("")}`;
}
