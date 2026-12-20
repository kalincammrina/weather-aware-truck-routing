# Loom walkthrough script (about 7 minutes)

**0:00 Intro (30 s).** "This is a weather-aware truck routing app in React and
Django. It picks the safest of three routes using the forecast at the time the
truck reaches each checkpoint."

**0:30 Plan a trip (1 min).** Type an origin and destination (show the
suggestions), set departure, choose a load (say 42,000 lb), pick 25 mi, leave
HOS on, click *Find safest route*.

**1:30 Recommendation and routes (1 min).** Read the green box: which route and
why ("fewer Severe miles than Route A", "tied on…"). Point at the route cards:
distance, driving time, HOS stops, arrival, the coloured risk bar and the
Severe/High/No Travel miles. Click another card to compare.

**2:30 Map and checkpoints (1 min).** The selected route is coloured by risk;
other routes are grey and clickable. Open a checkpoint popup: ETA, wind, gusts,
rain, snow, and the reasons. Click a row in the checkpoint table to fly to it.
Show the break and rest markers.

**3:30 Heatmap (1 min).** Drag the slider from +0 to +48 h, press play. Switch
between Overall risk, Wind, Rain and Snow. Hover for values. Point out the 🚚
moving along the selected route, and stopping during rests.

**4:30 Load and spacing (45 s).** Change the load from 25,000 to 45,000 lb and
re-plan: any checkpoint with 45–54 mph wind turns from Severe to No Travel, and the
recommendation can change. Switch 10/25/50 mi and show the checkpoint count.

**5:15 Code tour (1.5 min).** `risk.py` (the table and load rules),
`analysis.py` (checkpoints, ETAs, nearest-checkpoint miles), `timeline.py`
(HOS), `alternatives.py` (via points for three distinct routes),
`recommend.py` (tie-break order), `heatmap.py` (Mercator grid). On the
frontend, `heatmapImage.ts` caches each hour as a tiny image so the slider is
instant. Run the tests.

**6:45 Trade-offs (30 s).** Car routing with truck timing, simplified HOS,
public API limits, and how each provider can be swapped.
