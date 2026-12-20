// @vitest-environment jsdom
/// <reference types="node" />
/** The offline demo build: recorded trips served from demo-data/ instead of the API. */
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import L from "leaflet";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";

const DATA = join(__dirname, "../../demo-data");

beforeAll(() => {
  const ctx = new Proxy({}, { get: (_t, prop) => (prop === "createImageData" ? (w: number, h: number) => ({ data: new Uint8ClampedArray(w * h * 4) }) : () => undefined) });
  HTMLCanvasElement.prototype.getContext = vi.fn(() => ctx) as never;
  HTMLCanvasElement.prototype.toDataURL = vi.fn(() => "data:image/png;base64,AAAA");
  const proto = L.Canvas.prototype as unknown as { _redraw: () => void; _ctx?: unknown };
  const redraw = proto._redraw;
  proto._redraw = function (this: typeof proto) {
    if (this._ctx) redraw.call(this);
  };
  vi.stubEnv("VITE_DEMO", "1");
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) => new Response(readFileSync(join(DATA, path), "utf8"), { status: 200 })),
  );
});

afterAll(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe.skipIf(!existsSync(join(DATA, "demo/index.json")))("demo build", () => {
  it("plans recorded trips without a server", async () => {
    vi.resetModules();
    const { default: App } = await import("../App");
    render(<App />);
    const chip = await screen.findByRole("button", { name: "Dallas to Chicago" });
    expect((screen.getByLabelText("Origin") as HTMLInputElement).value).toBe("Dallas, TX, US");
    expect((screen.getByLabelText("Departure") as HTMLInputElement).disabled).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Denver to Nashville" }));
    fireEvent.click(screen.getByRole("button", { name: "45,000 lb" }));
    fireEvent.click(screen.getByRole("radio", { name: "10 mi" }));
    fireEvent.click(screen.getByRole("button", { name: "Find safest route" }));
    await screen.findByText(/^Take Route/);
    expect(screen.getByText(/with 45,000 lb, weather every 10 mi/)).toBeTruthy();

    const slider = screen.getByLabelText("Forecast hour after departure") as HTMLInputElement;
    await waitFor(() => expect(slider.disabled).toBe(false));

    // A load that wasn't recorded gets a clear message.
    fireEvent.click(screen.getByRole("button", { name: "Edit trip" }));
    fireEvent.click(chip);
    fireEvent.change(screen.getByLabelText("Load weight (lb)"), { target: { value: "30000" } });
    fireEvent.click(screen.getByRole("button", { name: "Find safest route" }));
    expect((await screen.findByRole("alert")).textContent).toContain("choose a load of 20,000, 35,000, 45,000 lb");
  });
});
