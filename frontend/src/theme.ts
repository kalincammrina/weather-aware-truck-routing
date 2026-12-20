// Colour scheme of the app chrome; the risk colours never change.
// Each palette is a block of CSS variables in index.css ([data-palette=...]).
export type Palette = "midnight" | "interstate" | "graphite" | "night" | "plan" | "satellite";
export const PALETTE: Palette = "night"; // dark map look from kalin's reference image
export const PALETTES: { key: Palette; label: string }[] = [
  { key: "midnight", label: "Midnight dispatch" },
  { key: "interstate", label: "Interstate" },
  { key: "graphite", label: "Graphite" },
  { key: "night", label: "Night" },
];

