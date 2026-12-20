import { LEVELS } from "../lib/risk";

/** Compact legend in the map's bottom-right corner. */
export function MapLegend() {
  return (
    <div className="float map-legend" aria-label="Legend">
      <div className="legend-title">Legend</div>
      <div className="legend-sub">Routes</div>
      <div className="legend-gradient" />
      <div className="legend-ends">
        <span>Origin</span>
        <span>Destination</span>
      </div>
      <div className="legend-sub">Weather risk</div>
      {LEVELS.map((l) => (
        <div className="legend-row" key={l.key}>
          <i className="glow-dot" style={{ background: l.color, boxShadow: `0 0 6px 2px ${l.color}` }} />
          {l.label}
        </div>
      ))}
    </div>
  );
}
