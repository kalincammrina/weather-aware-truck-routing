import { feature, neighbors } from "topojson-client";
import atlas from "us-atlas/states-10m.json";
import { describe, expect, it } from "vitest";
import type { FeatureCollection } from "geojson";
import { ABBR, colourStates, stateLabels } from "./states";

const topo = atlas as never as Parameters<typeof feature>[0] & { objects: { states: { geometries: never[] } } };
const geoms = topo.objects.states.geometries;

describe("state map styling", () => {
  it("never gives two neighbouring states the same colour", () => {
    const nb = neighbors(geoms);
    const colours = colourStates(nb);
    nb.forEach((list, i) => list.filter((j) => j !== i).forEach((j) => expect(colours[i]).not.toBe(colours[j])));
    expect(Math.max(...colours)).toBeLessThan(5);
  });

  it("labels every state inside a sensible box", () => {
    const labels = stateLabels(feature(topo, topo.objects.states as never) as unknown as FeatureCollection);
    const texas = labels.find((l) => l.abbr === "TX")!;
    expect(texas.at[0]).toBeGreaterThan(29);
    expect(texas.at[0]).toBeLessThan(34);
    expect(labels.every((l) => l.abbr in Object.fromEntries(Object.values(ABBR).map((a) => [a, 1])))).toBe(true);
  });
});

import world from "world-atlas/countries-50m.json";
import { flatWorld } from "./states";

describe("world outline", () => {
  it("has no ring that jumps across the map", () => {
    const w = world as never as Parameters<typeof feature>[0] & { objects: { countries: never } };
    const fc = flatWorld(feature(w, w.objects.countries) as unknown as FeatureCollection);
    expect(fc.features.some((f) => f.properties?.name === "Antarctica")).toBe(false);
    for (const f of fc.features) {
      const g = f.geometry as { type: string; coordinates: number[][][] | number[][][][] };
      const rings = (g.type === "Polygon" ? g.coordinates : (g.coordinates as number[][][][]).flat()) as number[][][];
      for (const ring of rings) for (let i = 1; i < ring.length; i++) expect(Math.abs(ring[i][0] - ring[i - 1][0])).toBeLessThan(180);
    }
  });
});
