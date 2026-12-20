import { describe, expect, it } from "vitest";
import type { Route } from "../types";
import { truckAt } from "./truck";

const H = 3600;

// 100 mi due north, 10 h of driving, a 30 min break after 8 h.
const route = {
  track: { path: [[35, -95], [36, -95], [37, -95]], miles: [0, 50, 100], drive_s: [0, 5 * H, 10 * H] },
  stops: [{ kind: "break", lat: 36.6, lon: -95, miles: 80, drive_s: 8 * H, duration_s: 0.5 * H, start: "" }],
} as unknown as Route;

describe("truckAt", () => {
  it("waits at the origin before departure", () => {
    expect(truckAt(route, -10)).toEqual({ status: "waiting", at: [35, -95] });
  });

  it("interpolates along the track while driving", () => {
    const t = truckAt(route, 2.5 * H);
    expect(t.status).toBe("driving");
    expect(t.at[0]).toBeCloseTo(35.5);
    if (t.status === "driving") expect(t.miles).toBeCloseTo(25);
  });

  it("stays put during a stop", () => {
    expect(truckAt(route, 8.2 * H)).toMatchObject({ status: "stopped", kind: "break", at: [36.6, -95] });
  });

  it("subtracts stops already taken", () => {
    const t = truckAt(route, 9.5 * H); // 9 h driving
    expect(t.status).toBe("driving");
    if (t.status === "driving") expect(t.miles).toBeCloseTo(90);
  });

  it("arrives after all driving and stops", () => {
    expect(truckAt(route, 10.5 * H).status).toBe("arrived");
  });
});
