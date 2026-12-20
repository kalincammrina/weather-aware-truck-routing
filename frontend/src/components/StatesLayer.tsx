import type { FeatureCollection } from "geojson";
import L from "leaflet";
import { useEffect, useMemo, useState } from "react";
import { GeoJSON, Marker, Pane, useMapEvents } from "react-leaflet";
import { CITIES } from "../lib/cities";
import { useMapStyle } from "../lib/mapStyles";
import { colourStates, flatWorld, stateLabels } from "../lib/states";

const CITY_ICON = L.divIcon({ className: "", iconSize: [0, 0], html: '<div class="city-dot"></div>' });

interface Atlas {
  world: FeatureCollection;
  states: FeatureCollection;
  colours: number[];
}

/**
 * US states like a political map: each state its own soft colour (no two
 * neighbours alike) with its name on top.
 *
 * "solid" is the whole basemap (offline demo, where tiles can't load).
 * "tint" lays the colours lightly over the tile map, which has its own names.
 */
export function StatesLayer({ mode }: { mode: "solid" | "tint" }) {
  const [atlas, setAtlas] = useState<Atlas | null>(null);
  const [zoom, setZoom] = useState(2);
  const ms = useMapStyle();
  useMapEvents({ zoomend: (e) => setZoom(e.target.getZoom()) });

  useEffect(() => {
    let alive = true;
    Promise.all([import("us-atlas/states-10m.json"), import("world-atlas/countries-50m.json"), import("topojson-client")]).then(([mod, wmod, topo]) => {
      const t = mod.default as unknown as Parameters<typeof topo.feature>[0] & { objects: { states: { geometries: never[] } } };
      const w = wmod.default as unknown as Parameters<typeof topo.feature>[0] & { objects: { countries: never } };
      const states = topo.feature(t, t.objects.states as never) as unknown as FeatureCollection;
      const world = flatWorld(topo.feature(w, w.objects.countries) as unknown as FeatureCollection);
      const colours = colourStates(topo.neighbors(t.objects.states.geometries));
      if (alive) setAtlas({ world, states, colours });
    });
    return () => {
      alive = false;
    };
  }, []);

  const labels = useMemo(() => (atlas ? stateLabels(atlas.states) : []), [atlas]);
  if (!atlas) return null;

  const solid = mode === "solid";
  const full = zoom >= 7; // full names once there is room; abbreviations before
  const showLabels = zoom >= 4; // at world zoom, US state labels would only clutter
  return (
    <>
      {solid && (
        <Pane name="world" style={{ zIndex: 190 }}>
          <GeoJSON key={`world-${ms.id}`} data={atlas.world} interactive={false} style={{ color: ms.border, weight: 0.6, fillColor: ms.fills[2], fillOpacity: 1 }} />
        </Pane>
      )}
      <Pane name="states" style={{ zIndex: solid ? 200 : 250 }}>
        <GeoJSON
          key={`${mode}-${ms.id}`}
          data={atlas.states}
          interactive={false}
          style={(f) => {
            const i = atlas.states.features.indexOf(f!);
            return { color: ms.border, weight: ms.borderWeight, fillColor: ms.fills[atlas.colours[i] ?? 0], fillOpacity: solid ? 1 : 0.25 };
          }}
        />
      </Pane>
      {solid && showLabels && (
        <Pane name="state-labels" style={{ zIndex: 360, pointerEvents: "none" }}>
          {labels.map((l) => (
              <Marker
                key={l.abbr}
                position={l.at}
                interactive={false}
                keyboard={false}
                icon={L.divIcon({ className: "", iconSize: [0, 0], html: `<div class="state-label">${full ? l.name : l.abbr}</div>` })}
              />
            ))}
        </Pane>
      )}
      {solid && (
        <Pane name="cities" style={{ zIndex: 370, pointerEvents: "none" }}>
          {CITIES.map((c) => (
            <Marker key={`${c[0]},${c[1]}`} position={c} interactive={false} keyboard={false} icon={CITY_ICON} />
          ))}
        </Pane>
      )}
    </>
  );
}
