# Weather-Aware Truck Routing

A React + Django app that helps a truck driver pick the safest route. Enter an
origin, a destination, a departure time and the load weight; the app builds
three route options, reads the forecast at every checkpoint **for the time the
truck will actually be there**, classifies the risk with the assessment's
rules, and recommends a route. A corridor heatmap with a 0–48 hour slider shows
how the weather moves across the trip.

- **Live app:** _add link after deploying_
- **Walkthrough (Loom):** _add link_

## Quick start

Requirements: Python 3.12+ and Node 20+.

```bash
# Backend (http://127.0.0.1:8000)
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver            # live APIs
PROVIDERS=mock python manage.py runserver   # offline demo data, no network needed

# Frontend (http://localhost:5173, proxies /api to Django)
cd frontend
npm install
npm run dev
```

No API keys are needed. Routing, geocoding and weather use free public services:

| Need | Service | Why |
| --- | --- | --- |
| Routes | [OSRM](https://project-osrm.org) public server | Free, no key, per-segment durations for accurate ETAs |
| Place search | [Open-Meteo geocoding](https://open-meteo.com/en/docs/geocoding-api), falling back to [Photon](https://photon.komoot.io) | Free, no key; search-as-you-type is allowed |
| Weather | [Open-Meteo](https://open-meteo.com) | Free, no key, hourly wind, rain and snowfall for many points in one request |

`PROVIDERS=mock` swaps all three for deterministic local fakes (curved roads,
storms that drift east over time). The test suite and the offline demo use it.

### Offline demo build

`npm run build:demo` makes a static copy of the UI that runs with no server:
trips recorded from the mock providers (`backend/scripts/record_demo.py`)
stand in for the API, and state outlines stand in for map tiles.

```bash
cd backend && PROVIDERS=mock python scripts/record_demo.py ../frontend/demo-data/demo
cd ../frontend && npm run build:demo     # output in dist-demo/
```

### Tests

```bash
cd backend && python manage.py test planner      # 68 tests: rules, sampling, ETAs, ranking, parsers, API
cd frontend && npm test                          # truck position, heatmap lookups, UI and demo smoke tests
cd frontend && npm run typecheck && npm run lint
```

## How it works

```
React (Vite, Leaflet)                      Django REST API
┌──────────────────────────┐  POST /api/plan        ┌───────────────────────────────────────────┐
│ Trip form ───────────────┼───────────────────────▶│ alternatives.py  3 distinct routes (OSRM) │
│ Route cards, checkpoints │                        │ analysis.py      checkpoints, ETAs, miles │
│ Map: routes, risk, stops │◀───────────────────────┤ timeline.py      HOS breaks and rests     │
│                          │  GET /api/plan/:id/    │ risk.py          the brief's risk rules   │
│ Heatmap + 0-48 h slider ◀┼──── heatmap ───────────┤ recommend.py     ranking + reasons        │
└──────────────────────────┘                        │ heatmap.py       corridor grid, 49 hours  │
                                                    │ providers/       OSRM, Photon, Open-Meteo │
                                                    └───────────────────────────────────────────┘
```

### 1. Three routes

OSRM is asked for alternatives, but
it often returns only one or two on long trips. When it comes up short, the backend asks for routes through **via
points pushed sideways** from the straight line between origin and destination
(12% and 22% of the trip length to each side, then off-centre variants). A
candidate is kept only if:

- less than 80% of it lies within a mile of a route already chosen,
- it takes at most 60% longer than the fastest route, and
- it doesn't drive out and back on itself (a via point snapped to a dead end).

If no candidate passes, the app shows fewer routes rather than fake variety.

### 2. Checkpoints every 10, 25 or 50 miles

The driver picks the spacing. Along each route:

1. The polyline gets cumulative miles (haversine) and cumulative driving
   seconds from OSRM's per-segment durations.
2. OSRM uses a car profile, so any segment faster than the truck's governed
   speed (`TRUCK_MAX_SPEED_MPH`, default 65) is slowed down to it.
3. Checkpoints go at mile 0, every N miles, and at the destination (a
   checkpoint closer than half a mile to the destination is dropped).
4. **ETA** = departure + driving time to that mile + any hours-of-service stops
   taken before it. With HOS on (the default), a 30-minute break is added
   after 8 hours of driving and a 10-hour rest after 11 hours. On long trips
   this moves later checkpoints by many hours, which changes the forecast that
   applies there.

### 3. Weather at the ETA

All checkpoints of all three routes go to Open-Meteo in batched requests
(points snapped to a 0.05° grid, de-duplicated and cached for 30 minutes).
Each checkpoint reads the forecast at its own ETA:

- **Wind** is interpolated between the two surrounding hours.
- **Rain and snow** use the hour the truck is driving through. Open-Meteo
  stamps precipitation at the end of the hour it fell in, so an 08:20 ETA uses
  the 09:00 value (the 08:00–09:00 total, in inches per hour).
- Rain includes showers. Sustained 10 m wind drives the risk; gusts are shown
  for context.

### 4. Risk rules

Straight from the brief, in `backend/planner/risk.py`:

| Condition | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind (mph) | < 25 | 25–34 | 35–44 | 45–54 | ≥ 55 |
| Rain (in/hr) | < 0.10 | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | > 1.00 |
| Snow (in/hr) | < 0.5 | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | > 3.0 |

- Band edges are lower-inclusive (25 mph is Moderate, 0.25 in/hr is High).
  No Travel follows the table's own wording: wind ≥ 55, rain > 1.00, snow > 3.0.
- Load rules: ≥ 55 mph is No Travel for any load; 45–54 mph with more than
  30,000 lb is No Travel; 35–44 mph with more than 40,000 lb is Severe.
- A checkpoint's level is the worst of wind, rain and snow. Its popup lists
  every condition that raised it, including when the load was the reason.

### 5. Risk miles and the recommendation

Each checkpoint stands for the stretch of road **closer to it than to any
other checkpoint** (half the gap on each side). Those stretches add up to the
route length exactly, which gives miles at each level and a mile-weighted
average risk (Low = 0 … No Travel = 4).

Routes are ranked by the brief's order, as strict tie-breakers:

1. fewest **No Travel** miles (added first because No Travel is worse than Severe),
2. fewest **Severe** miles,
3. fewest **High** miles,
4. lowest **average risk**,
5. shortest **total travel time** (driving plus stops).

Miles are compared to 0.1 mi and average risk to 0.01 so rounding noise can't
decide a tie. The UI says which criterion decided each comparison, and warns
when even the best route has Severe or No Travel weather.

### 6. Corridor heatmap and the 0–48 hour slider

- The backend lays a grid over the routes' bounding box that is **regular in
  Web Mercator**, the map's projection, so the browser can stretch it over the
  map as one image with no distortion.
- Only cells within ~30 miles of a route are kept (at most 260), so the
  forecast calls stay small. Each cell gets 49 hourly frames from the start of
  the departure hour, scored with the same `risk.assess()` and the trip's load.
- Scores are continuous (`level + position inside the band`) so the colours
  blend smoothly, but the integer part is always the discrete level, so a
  colour never contradicts the legend.
- **Smoothness:** the browser draws each frame as a tiny PNG (one pixel per
  cell) on an offscreen canvas, caches it, and pre-renders the neighbouring
  hours while idle. Moving the slider only swaps an image source: no
  re-render of the map, no network. The heatmap request runs after the routes
  appear, so the map is usable straight away.
- The map opens on the whole world with a street map (free Esri tiles, English
  labels; roads,
  towns, terrain and names as you zoom in); a style menu offers other looks.
- Layers: overall risk, wind, rain or snow. Hovering shows the cell's values.
  The 🚚 marker shows where the selected route's truck is at the slider's hour,
  including during HOS stops.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/geocode?q=dallas` | Place suggestions |
| `POST` | `/api/plan` | Routes, checkpoints, risk and recommendation |
| `GET` | `/api/plan/<plan_id>/heatmap` | 49-hour corridor grid for a plan |
| `GET` | `/api/health` | Liveness and provider mode |

`POST /api/plan` body:

```json
{
  "origin": {"label": "Dallas, TX", "lat": 32.7767, "lon": -96.797},
  "destination": {"label": "Chicago, IL", "lat": 41.8781, "lon": -87.6298},
  "departure": "2026-12-21T08:00:00-06:00",
  "load_lb": 42000,
  "interval_mi": 25,
  "hos": true
}
```

Validation: departure from now to 7 days ahead, load 0–80,000 lb, interval
10, 25 or 50, origin and destination different. Upstream failures come back as
a readable `{"error": "..."}` with a 4xx/5xx status.

## Design choices and limits

- **No database.** Plans live in a file-based cache for an hour so every
  gunicorn worker can serve the heatmap for a plan another worker created.
- **Two ways to host.** On Render the React app is a static site and the API a
  web service (CORS limited to the site's host). The Dockerfile instead serves
  both from Django with WhiteNoise as one service.
- **Rules in one place.** The UI never re-implements risk rules; it only
  colours what the API returns.
- **Car routing, truck timing.** OSRM's public server has no truck profile, so
  routes may use roads with truck restrictions. Timing is adjusted (speed cap,
  HOS) but road legality isn't. A self-hosted OSRM or a truck-routing API
  could replace `providers/osrm.py` without touching the rest.
- **HOS is simplified.** 30-minute break and 10-hour rest only; no 14-hour
  window, no 70-hour cycle, no fuel stops.
- **Public service limits.** The OSRM demo and Photon are shared community
  servers, and Open-Meteo's free tier is for non-commercial use with a daily
  call budget. Results are cached, and every base URL is configurable
  (`OSRM_URL`, `GEOCODING_URL`, `PHOTON_URL`, `OPEN_METEO_URL`).
- **Forecast range.** Departures up to 7 days out; trips must end within the
  forecast's ~15 days.

## Deploying to Render

`render.yaml` is a Render Blueprint with two free services:

| Service | Type | What it runs |
| --- | --- | --- |
| `truck-routing-api` | Web service (Python) | Django + gunicorn from `backend/` |
| `truck-routing-web` | Static site | The Vite build of `frontend/`, with SPA rewrites and long-lived caching for `/assets/*` |

The static site loads instantly even while the free API service wakes from
sleep (Render spins free web services down after about 15 idle minutes; the
first request afterwards takes up to a minute).

Steps:

1. Push this repository to GitHub.
2. In the Render dashboard choose **New > Blueprint**, connect the repository
   and click **Apply**. Render creates both services from `render.yaml`.
3. Open the `truck-routing-web` URL. That's the hosted app.

The blueprint sets these (if your Render service names differ, change the two
public URLs in `render.yaml` to match):

| Variable | Service | Value |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | API | generated by Render |
| `DJANGO_DEBUG` | API | `0` |
| `PROVIDERS` | API | `live` (`mock` for offline demo data) |
| `PYTHON_VERSION` | API | `3.13.1` |
| `FRONTEND_HOST` | API | the static site's public URL, allowed for CORS |
| `RENDER_EXTERNAL_HOSTNAME` | API | set by Render, added to `ALLOWED_HOSTS` |
| `VITE_API_URL` | Static site | the API's public URL, baked into the build |

Optional API variables: `TRUCK_MAX_SPEED_MPH` (65), `ROUTE_COUNT` (3), `HEATMAP_MAX_CELLS` (260),
`API_RATE_LIMIT` (`120/hour` per IP), `OSRM_URL`, `GEOCODING_URL`, `PHOTON_URL`,
`OPEN_METEO_URL`, `HTTP_TIMEOUT_S` (20). After changing `VITE_API_URL`, rebuild the
static site so the new URL is baked in.

**Single-service alternative.** The `Dockerfile` builds the React app and serves
it from Django (WhiteNoise) next to the API, for any Docker host, including a
Render Docker web service. Set `DJANGO_SECRET_KEY` and `DJANGO_DEBUG=0`; no
CORS or `VITE_API_URL` is needed because both share one origin.

## Project layout

```
backend/
  config/            Django settings and URLs
  planner/
    risk.py          risk thresholds and load rules
    analysis.py      checkpoints, ETAs, risk miles, coloured segments
    timeline.py      HOS stops
    alternatives.py  three distinct routes
    recommend.py     ranking and explanations
    heatmap.py       Mercator corridor grid, 49 hourly frames
    service.py       orchestration and caching
    providers/       OSRM, Photon, Open-Meteo, and mock versions
    tests/
frontend/src/
  App.tsx            state and layout
  components/        form, place search, route cards, checkpoint table, map, slider
  lib/               heatmap frames, truck position, formatting, colours
```
