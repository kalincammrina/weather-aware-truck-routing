import type { FeatureCollection } from "geojson";
import L from "leaflet";
import { useEffect, useMemo, useState } from "react";
import { Marker, Pane, useMapEvents } from "react-leaflet";
import { WORLD_CITIES } from "../lib/places";
import { countryLabels, flatWorld } from "../lib/states";

const label = (cls: string, text: string) => L.divIcon({ className: "", iconSize: [0, 0], html: `<div class="${cls}">${text}</div>` });

/**
 * Country names in spaced capitals and city names, more of them as you zoom in.
 * ``untilZoom`` hands over to a detailed label layer (the hosted map) when set.
 */
export function PlaceLabels({ untilZoom = 99 }: { untilZoom?: number }) {
  const [zoom, setZoom] = useState(2);
  const [countries, setCountries] = useState<ReturnType<typeof countryLabels>>([]);
  useMapEvents({ zoomend: (e) => setZoom(e.target.getZoom()) });

  useEffect(() => {
    let alive = true;
    Promise.all([import("world-atlas/countries-110m.json"), import("topojson-client")]).then(([w, topo]) => {
      const t = w.default as unknown as Parameters<typeof topo.feature>[0] & { objects: { countries: never } };
      const fc = flatWorld(topo.feature(t, t.objects.countries) as unknown as FeatureCollection);
      if (alive) setCountries(countryLabels(fc).filter((c) => c.name));
    });
    return () => {
      alive = false;
    };
  }, []);

  // Bigger countries first: about 25 at world zoom, all from zoom 4.
  const minArea = zoom <= 2 ? 120 : zoom === 3 ? 20 : 0;
  const shownCountries = useMemo(() => countries.filter((c) => c.area >= minArea), [countries, minArea]);
  const shownCities = WORLD_CITIES.filter((c) => (c[3] === 1 ? zoom >= 3 : zoom >= 5));
  if (zoom >= untilZoom) return null;

  return (
    <Pane name="place-names" style={{ zIndex: 430, pointerEvents: "none" }}>
      {zoom < 6 &&
        shownCountries.map((c) => (
          <Marker key={c.name} position={c.at} interactive={false} keyboard={false} icon={label("country-label", c.name)} />
        ))}
      {shownCities.map(([name, lat, lon]) => (
        <Marker key={name} position={[lat, lon]} interactive={false} keyboard={false} icon={label("city-label", name)} />
      ))}
    </Pane>
  );
}
