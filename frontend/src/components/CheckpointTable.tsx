import { fmtTime } from "../lib/format";
import { levelColor } from "../lib/risk";
import type { Route } from "../types";

interface Props {
  route: Route;
  focused: number | null;
  onFocus: (index: number) => void;
}

export function CheckpointTable({ route, focused, onFocus }: Props) {
  return (
    <div className="checkpoints">
      <p className="meta">
        {route.checkpoints.length} checkpoints on {route.name}. Click one to find it on the map.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Mile</th>
              <th>ETA</th>
              <th title="Sustained wind, mph">Wind</th>
              <th title="Rain, in/hr">Rain</th>
              <th title="Snow, in/hr">Snow</th>
              <th>Risk</th>
            </tr>
          </thead>
          <tbody>
            {route.checkpoints.map((cp) => (
              <tr
                key={cp.index}
                className={cp.index === focused ? "focused" : ""}
                onClick={() => onFocus(cp.index)}
                tabIndex={0}
                onKeyDown={(e) => e.key === "Enter" && onFocus(cp.index)}
                title={cp.risk.reasons.join("; ") || "No weather concerns"}
              >
                <td>{Math.round(cp.miles)}</td>
                <td>{fmtTime(cp.eta)}</td>
                <td>{Math.round(cp.weather.wind_mph)}</td>
                <td>{cp.weather.rain_in_hr.toFixed(2)}</td>
                <td>{cp.weather.snow_in_hr.toFixed(2)}</td>
                <td>
                  <span className="pill" style={{ background: levelColor(cp.risk.level) }}>
                    {cp.risk.label}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
