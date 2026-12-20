// Political-map styling for US states: soft fills that differ between
// neighbours, plus label text and placement.
import type { Feature, FeatureCollection, MultiPolygon, Polygon, Position } from "geojson";

const MAX_COLOURS = 5; // every map style has five state fills

export const ABBR: Record<string, string> = {
  Alabama: "AL", Alaska: "AK", Arizona: "AZ", Arkansas: "AR", California: "CA", Colorado: "CO", Connecticut: "CT",
  Delaware: "DE", "District of Columbia": "DC", Florida: "FL", Georgia: "GA", Hawaii: "HI", Idaho: "ID", Illinois: "IL",
  Indiana: "IN", Iowa: "IA", Kansas: "KS", Kentucky: "KY", Louisiana: "LA", Maine: "ME", Maryland: "MD",
  Massachusetts: "MA", Michigan: "MI", Minnesota: "MN", Mississippi: "MS", Missouri: "MO", Montana: "MT",
  Nebraska: "NE", Nevada: "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY",
  "North Carolina": "NC", "North Dakota": "ND", Ohio: "OH", Oklahoma: "OK", Oregon: "OR", Pennsylvania: "PA",
  "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD", Tennessee: "TN", Texas: "TX", Utah: "UT",
  Vermont: "VT", Virginia: "VA", Washington: "WA", "West Virginia": "WV", Wisconsin: "WI", Wyoming: "WY",
  "Puerto Rico": "PR", "American Samoa": "AS", Guam: "GU", "Commonwealth of the Northern Mariana Islands": "MP",
  "United States Virgin Islands": "VI",
};

/** States too small for a label at country zoom; they get one when zoomed in. */
export const SMALL = new Set(["CT", "DE", "DC", "MA", "MD", "NH", "NJ", "RI", "VT"]);

/**
 * Colours states so no two neighbours share a fill (DSatur: always colour the
 * state whose neighbours already use the most different colours next).
 */
export function colourStates(input: number[][]): number[] {
  // The atlas lists Oregon as its own neighbour; ignore self-links.
  const neighbours = input.map((list, i) => list.filter((j) => j !== i));
  const n = neighbours.length;
  const colour: number[] = new Array(n).fill(-1);
  for (let step = 0; step < n; step++) {
    let pick = -1;
    let bestSat = -1;
    let bestDeg = -1;
    for (let i = 0; i < n; i++) {
      if (colour[i] >= 0) continue;
      const sat = new Set(neighbours[i].map((j) => colour[j]).filter((c) => c >= 0)).size;
      if (sat > bestSat || (sat === bestSat && neighbours[i].length > bestDeg)) {
        pick = i;
        bestSat = sat;
        bestDeg = neighbours[i].length;
      }
    }
    const used = new Set(neighbours[pick].map((j) => colour[j]));
    let c = 0;
    while (used.has(c)) c++;
    colour[pick] = c;
  }
  if (Math.max(...colour) >= MAX_COLOURS) throw new Error("Not enough state colours");
  return colour;
}

export function ringArea(ring: Position[]): number {
  let a = 0;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) a += (ring[j][0] + ring[i][0]) * (ring[j][1] - ring[i][1]);
  return a / 2;
}

export function ringCentroid(ring: Position[]): [number, number] {
  let x = 0;
  let y = 0;
  let a = 0;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const f = ring[j][0] * ring[i][1] - ring[i][0] * ring[j][1];
    x += (ring[j][0] + ring[i][0]) * f;
    y += (ring[j][1] + ring[i][1]) * f;
    a += f;
  }
  return [y / (3 * a), x / (3 * a)]; // [lat, lon]
}

// Centroids that land awkwardly (curved or split states) get a hand-placed point.
const LABEL_AT: Record<string, [number, number]> = {
  FL: [28.3, -81.6], MI: [43.6, -84.7], LA: [31.0, -92.3], MD: [39.1, -76.9], VA: [37.6, -78.6],
  ID: [43.8, -114.6], KY: [37.5, -85.3], NY: [42.9, -75.5], CA: [36.9, -119.6], MA: [42.3, -72.0],
};

export interface StateLabel {
  name: string;
  abbr: string;
  at: [number, number];
}

export function stateLabels(fc: FeatureCollection): StateLabel[] {
  return fc.features.flatMap((f: Feature) => {
    const name = (f.properties?.name as string) ?? "";
    const abbr = ABBR[name] ?? name;
    if (LABEL_AT[abbr]) return [{ name, abbr, at: LABEL_AT[abbr] }];
    const g = f.geometry as Polygon | MultiPolygon;
    const rings = g.type === "Polygon" ? [g.coordinates[0]] : g.coordinates.map((p) => p[0]);
    const biggest = rings.reduce((a, b) => (Math.abs(ringArea(b)) > Math.abs(ringArea(a)) ? b : a));
    return [{ name, abbr, at: ringCentroid(biggest) }];
  });
}

/**
 * Makes a world outline safe to draw on a flat map: drops Antarctica and
 * "unwraps" rings that cross the 180th meridian (Russia, Fiji), which Leaflet
 * would otherwise draw as stripes across the whole map.
 */
export function flatWorld(fc: FeatureCollection): FeatureCollection {
  const unwrap = (ring: Position[]): Position[] => {
    let shift = 0;
    return ring.map((p, i) => {
      if (i > 0) {
        const d = p[0] - ring[i - 1][0];
        if (d > 180) shift -= 360;
        else if (d < -180) shift += 360;
      }
      return [p[0] + shift, p[1]];
    });
  };
  return {
    ...fc,
    features: fc.features
      .filter((f) => f.properties?.name !== "Antarctica")
      .map((f) => {
        const g = f.geometry as Polygon | MultiPolygon;
        const geometry =
          g.type === "Polygon"
            ? { ...g, coordinates: g.coordinates.map(unwrap) }
            : { ...g, coordinates: g.coordinates.map((poly) => poly.map(unwrap)) };
        return { ...f, geometry };
      }),
  };
}

export interface CountryLabel {
  name: string;
  at: [number, number];
  area: number; // in square degrees, to decide which show first
}

// Long official names read badly on a map.
const SHORT: Record<string, string> = {
  "United States of America": "United States", "Dem. Rep. Congo": "DR Congo", "Central African Rep.": "C. African Rep.",
  "Russian Federation": "Russia",
};

export function countryLabels(fc: FeatureCollection): CountryLabel[] {
  return fc.features.map((f) => {
    const g = f.geometry as Polygon | MultiPolygon;
    const rings = g.type === "Polygon" ? [g.coordinates[0]] : g.coordinates.map((p) => p[0]);
    const biggest = rings.reduce((a, b) => (Math.abs(ringArea(b)) > Math.abs(ringArea(a)) ? b : a));
    const name = (f.properties?.name as string) ?? "";
    return { name: SHORT[name] ?? name, at: ringCentroid(biggest), area: Math.abs(ringArea(biggest)) };
  });
}
