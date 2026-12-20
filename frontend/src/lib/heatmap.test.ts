import { describe, expect, it } from "vitest";
import type { Heatmap } from "../types";
import { cellAt, cellPositions, cellScore, cellWeather } from "./heatmapImage";
import { heatRgba } from "./risk";

const heat: Heatmap = {
  bounds: { south: 30, north: 40, west: -100, east: -90 },
  cols: 2,
  rows: 2,
  cells: [1, 2], // only the north-east and south-west cells are in the corridor
  start: "",
  times: ["a", "b"],
  frames: 2,
  scale: { score: 100, wind_mph: 1, rain_in: 100, snow_in: 100 },
  wind_score: [120, 310, 0, 0],
  rain_score: [50, 400, 260, 0],
  snow_score: [0, 0, 0, 90],
  wind_mph: [30, 50, 5, 5],
  rain_in: [5, 120, 30, 0],
  snow_in: [0, 0, 0, 45],
};

describe("heatmap lookups", () => {
  it("reads values by corridor position and hour", () => {
    expect(cellScore(heat, 0, 1, "wind")).toBe(3.1);
    expect(cellScore(heat, 0, 1, "risk")).toBe(4);
    expect(cellScore(heat, 1, 1, "snow")).toBe(0.9);
    expect(cellWeather(heat, 0, 1)).toEqual({ wind_mph: 50, rain_in_hr: 1.2, snow_in_hr: 0, score: 4 });
  });

  it("maps a map point to its corridor cell, or -1 outside it", () => {
    const pos = cellPositions(heat);
    expect(cellAt(heat, pos, 39, -91)).toBe(0); // north-east = grid index 1
    expect(cellAt(heat, pos, 31, -99)).toBe(1); // south-west = grid index 2
    expect(cellAt(heat, pos, 39, -99)).toBe(-1); // north-west, not in corridor
    expect(cellAt(heat, pos, 45, -95)).toBe(-1); // outside the grid
  });
});

describe("heatRgba", () => {
  it("keeps the colour of the level given by the integer part", () => {
    expect(heatRgba(3.0).slice(0, 3)).toEqual([220, 38, 38]);
    expect(heatRgba(4.5).slice(0, 3)).toEqual([126, 34, 206]);
  });

  it("makes low risk nearly transparent", () => {
    expect(heatRgba(0)[3]).toBeLessThan(20);
    expect(heatRgba(2)[3]).toBeGreaterThan(100);
  });
});
