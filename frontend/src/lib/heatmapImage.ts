import type { HeatMetric, Heatmap } from "../types";
import { heatRgba } from "./risk";

/**
 * Score (0-4.99) at one hour for the chosen metric. ``pos`` is the cell's
 * position in ``h.cells`` (values are stored in that order), not its grid index.
 */
export function cellScore(h: Heatmap, pos: number, hour: number, metric: HeatMetric): number {
  const k = pos * h.frames + hour;
  const s = h.scale.score;
  switch (metric) {
    case "wind":
      return h.wind_score[k] / s;
    case "rain":
      return h.rain_score[k] / s;
    case "snow":
      return h.snow_score[k] / s;
    default:
      return Math.max(h.wind_score[k], h.rain_score[k], h.snow_score[k]) / s;
  }
}

/** Raw weather in a cell at one hour, for the hover read-out. */
export function cellWeather(h: Heatmap, pos: number, hour: number) {
  const k = pos * h.frames + hour;
  return {
    wind_mph: h.wind_mph[k] / h.scale.wind_mph,
    rain_in_hr: h.rain_in[k] / h.scale.rain_in,
    snow_in_hr: h.snow_in[k] / h.scale.snow_in,
    score: cellScore(h, pos, hour, "risk"),
  };
}

/**
 * Renders frames to tiny PNG data URLs (one pixel per grid cell), cached per
 * metric and hour. The browser stretches the image over the corridor with
 * bilinear smoothing, so moving the slider only swaps an <img> source: no
 * map redraw, no network.
 */
export class FrameCache {
  private cache = new Map<string, string>();
  private canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  private image: ImageData;
  private heat: Heatmap;

  constructor(heat: Heatmap) {
    this.heat = heat;
    this.canvas = document.createElement("canvas");
    this.canvas.width = heat.cols;
    this.canvas.height = heat.rows;
    this.ctx = this.canvas.getContext("2d")!;
    this.image = this.ctx.createImageData(heat.cols, heat.rows);
  }

  frame(hour: number, metric: HeatMetric): string {
    const key = `${metric}:${hour}`;
    let url = this.cache.get(key);
    if (!url) {
      url = this.render(hour, metric);
      this.cache.set(key, url);
    }
    return url;
  }

  /** Render the frames next to ``hour`` while the browser is idle. */
  warm(hour: number, metric: HeatMetric) {
    const idle = window.requestIdleCallback ?? ((cb: () => void) => setTimeout(cb, 16));
    for (const h of [hour + 1, hour + 2, hour - 1, hour + 3]) {
      if (h >= 0 && h < this.heat.frames) idle(() => this.frame(h, metric));
    }
  }

  private render(hour: number, metric: HeatMetric): string {
    const data = this.image.data;
    data.fill(0);
    const cells = this.heat.cells;
    for (let pos = 0; pos < cells.length; pos++) {
      const [r, g, b, a] = heatRgba(cellScore(this.heat, pos, hour, metric));
      const o = cells[pos] * 4;
      data[o] = r;
      data[o + 1] = g;
      data[o + 2] = b;
      data[o + 3] = a;
    }
    this.ctx.putImageData(this.image, 0, 0);
    return this.canvas.toDataURL("image/png");
  }
}

/**
 * Position in ``h.cells`` of the cell under a map point, or -1 when the point
 * is outside the corridor. Rows are evenly spaced in Mercator y.
 */
export function cellAt(h: Heatmap, positions: Map<number, number>, lat: number, lon: number): number {
  const merc = (d: number) => Math.log(Math.tan(Math.PI / 4 + (d * Math.PI) / 360));
  const { south, north, west, east } = h.bounds;
  const col = Math.floor(((lon - west) / (east - west)) * h.cols);
  const row = Math.floor(((merc(north) - merc(lat)) / (merc(north) - merc(south))) * h.rows);
  if (col < 0 || col >= h.cols || row < 0 || row >= h.rows) return -1;
  return positions.get(row * h.cols + col) ?? -1;
}

/** Grid index -> position in ``h.cells``. */
export function cellPositions(h: Heatmap): Map<number, number> {
  return new Map(h.cells.map((cell, pos) => [cell, pos]));
}
