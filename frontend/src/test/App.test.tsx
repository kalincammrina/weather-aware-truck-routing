// @vitest-environment jsdom
/**
 * End-to-end smoke test of the UI in jsdom with the API mocked by fixtures
 * recorded from the backend's mock mode. It catches runtime errors in the
 * map, route list, checkpoint table and heatmap slider wiring.
 */
import L from "leaflet";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import App from "../App";
import heatFixture from "./heatmap.fixture.json";
import planFixture from "./plan.fixture.json";

beforeAll(() => {
  // jsdom has no canvas; Leaflet's canvas renderer and the heatmap only need no-ops.
  const ctx = new Proxy({}, { get: (_t, prop) => (prop === "createImageData" ? (w: number, h: number) => ({ data: new Uint8ClampedArray(w * h * 4) }) : () => undefined) });
  HTMLCanvasElement.prototype.getContext = vi.fn(() => ctx) as never;
  HTMLCanvasElement.prototype.toDataURL = vi.fn(() => "data:image/png;base64,AAAA");
  // Unmounting the whole map between tests can leave one queued canvas redraw
  // after Leaflet has dropped its context; the app never unmounts the map.
  const canvasProto = L.Canvas.prototype as unknown as { _redraw: () => void; _ctx?: unknown };
  const redraw = canvasProto._redraw;
  canvasProto._redraw = function (this: typeof canvasProto) {
    if (this._ctx) redraw.call(this);
  };
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function mockApi() {
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    const body = url.startsWith("/api/geocode")
      ? { results: [{ label: url.includes("Chicago") ? "Chicago, IL, US" : "Dallas, TX, US", lat: 32.8, lon: -96.8 }] }
      : url.endsWith("/heatmap")
        ? heatFixture
        : planFixture;
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("App", () => {
  it("plans a trip and shows routes, checkpoints and the forecast slider", async () => {
    const fetchMock = mockApi();
    const errors = vi.spyOn(console, "error");
    render(<App />);

    fireEvent.change(screen.getByLabelText("Origin"), { target: { value: "Dallas" } });
    fireEvent.change(screen.getByLabelText("Destination"), { target: { value: "Chicago" } });
    fireEvent.click(screen.getByRole("button", { name: "Find safest route" }));

    await screen.findByText(/Take Route B/);
    expect(screen.getAllByRole("option", { name: /Route [ABC]/ })).toHaveLength(3);
    expect(screen.getByText(/Weather-Aware Truck Routing/)).toBeTruthy();
    expect(screen.getByText("Legend")).toBeTruthy();

    const planCall = fetchMock.mock.calls.find(([u]) => u === "/api/plan");
    const sent = JSON.parse(planCall![1]!.body as string);
    expect(sent).toMatchObject({ load_lb: 35000, interval_mi: 25, hos: true });
    expect(sent.origin.label).toBe("Dallas, TX, US");

    // Selecting another route swaps the checkpoint table.
    fireEvent.click(screen.getByRole("option", { name: /Route C/ }));
    fireEvent.click(screen.getByRole("tab", { name: /Checkpoints/ }));
    expect(screen.getByText(/checkpoints on Route C/)).toBeTruthy();

    // The heatmap loads after the plan and enables the slider.
    const slider = screen.getByLabelText("Forecast hour after departure") as HTMLInputElement;
    await waitFor(() => expect(slider.disabled).toBe(false));
    act(() => {
      fireEvent.change(slider, { target: { value: "30" } });
    });
    expect(screen.getByText("+30 h")).toBeTruthy();
    fireEvent.click(screen.getByRole("radio", { name: "Snow" }));

    // The form folds into a summary after planning and opens again on Edit.
    expect(screen.getByText(/42,000 lb · every 50 mi/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Edit trip" }));
    expect(screen.queryByRole("button", { name: "Edit trip" })).toBeNull();

    // Clicking a checkpoint row focuses it.
    const rows = screen.getAllByRole("row");
    fireEvent.click(rows[2]);
    expect(rows[2].className).toContain("focused");

    expect(errors).not.toHaveBeenCalled();
  });

  it("shows the server's error message", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) =>
        url.startsWith("/api/geocode")
          ? new Response(JSON.stringify({ results: [{ label: "X", lat: 1, lon: 1 }] }))
          : new Response(JSON.stringify({ error: "No drivable route was found between those places." }), { status: 422 }),
      ),
    );
    render(<App />);
    fireEvent.change(screen.getByLabelText("Origin"), { target: { value: "Honolulu" } });
    fireEvent.change(screen.getByLabelText("Destination"), { target: { value: "Chicago" } });
    fireEvent.click(screen.getByRole("button", { name: "Find safest route" }));
    expect((await screen.findByRole("alert")).textContent).toContain("No drivable route");
  });
});
