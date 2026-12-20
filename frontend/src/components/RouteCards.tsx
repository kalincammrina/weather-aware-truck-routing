import { fmtDateTime, fmtDuration, fmtMiles, fmtTime } from "../lib/format";
import { gradientFor, useMapStyle } from "../lib/mapStyles";
import { LEVELS } from "../lib/risk";
import type { Plan, Route } from "../types";

const swatch = (c: [string, string]) => ({ "--route": c[0], "--route-end": c[1] }) as React.CSSProperties;

export function Recommendation({ plan }: { plan: Plan }) {
  const ms = useMapStyle();
  const rec = plan.recommendation;
  const route = plan.routes.find((r) => r.id === rec.route_id)!;
  const req = plan.request;
  return (
    <section className="recommendation" aria-live="polite">
      <div className="kicker">Recommended</div>
      <h2>
        <i className="route-swatch" style={swatch(gradientFor(ms, route.id))} aria-hidden="true" /> Take {route.name}
      </h2>
      <p className="departs">
        Leaving {fmtDateTime(req.departure)} with {req.load_lb.toLocaleString()} lb, weather every {req.interval_mi} mi
      </p>
      <ul>
        {rec.reasons.map((r) => (
          <li key={r}>{r}</li>
        ))}
      </ul>
      {rec.warnings.map((w) => (
        <p className="warning" key={w}>
          {w}
        </p>
      ))}
    </section>
  );
}

function RiskBar({ route }: { route: Route }) {
  const total = route.distance_mi || 1;
  return (
    <div className="risk-bar" role="img" aria-label={LEVELS.map((l) => `${l.label} ${route.miles_by_level[l.key]} mi`).join(", ")}>
      {LEVELS.map((l) => {
        const mi = route.miles_by_level[l.key];
        return mi > 0 ? <span key={l.key} style={{ width: `${(mi / total) * 100}%`, background: l.color }} title={`${l.label}: ${fmtMiles(mi)}`} /> : null;
      })}
    </div>
  );
}

const HOT = ["no_travel", "severe", "high"] as const;

export function RouteCards({ plan, selected, onSelect }: { plan: Plan; selected: string; onSelect: (id: string) => void }) {
  const ms = useMapStyle();
  const order = plan.recommendation.ranking;
  const routes = [...plan.routes].sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
  return (
    <div className="route-cards" role="listbox" aria-label="Route options">
      {routes.map((r) => {
        const hot = HOT.filter((k) => r.miles_by_level[k] > 0);
        return (
          <button
            key={r.id}
            role="option"
            aria-selected={r.id === selected}
            className={`route-card ${r.id === selected ? "selected" : ""}`}
            style={swatch(gradientFor(ms, r.id))}
            onClick={() => onSelect(r.id)}
          >
            <div className="route-card-head">
              <i className="route-swatch" aria-hidden="true" />
              <strong>{r.name}</strong>
              {r.recommended && <span className="badge good">Recommended</span>}
              {r.fastest && <span className="badge">Fastest</span>}
              {r.via && (
                <span className="via" title={r.via}>
                  via {r.via}
                </span>
              )}
            </div>
            <div className="metrics">
              <div>
                <b>{fmtDuration(r.total_s)}</b>
                <span>{r.stop_s > 0 ? `incl. ${fmtDuration(r.stop_s)} stops` : "total time"}</span>
              </div>
              <div>
                <b>{fmtMiles(r.distance_mi)}</b>
                <span>distance</span>
              </div>
              <div>
                <b>{fmtTime(r.arrival)}</b>
                <span>arrival</span>
              </div>
            </div>
            <RiskBar route={r} />
            <div className="risk-miles">
              {hot.length === 0 ? (
                <span>No high-risk weather on this route</span>
              ) : (
                hot.map((k) => {
                  const level = LEVELS.find((l) => l.key === k)!;
                  return (
                    <span key={k} className="hot">
                      <i className="dot" style={{ background: level.color }} />
                      {level.label} {fmtMiles(r.miles_by_level[k])}
                    </span>
                  );
                })
              )}
              <span title="Mile-weighted average on a 0 (Low) to 4 (No Travel) scale">Avg risk {r.avg_risk.toFixed(2)}</span>
            </div>
          </button>
        );
      })}
    </div>
  );
}
