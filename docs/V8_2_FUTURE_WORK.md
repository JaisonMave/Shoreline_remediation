# V8.2 Future work

Ordered by what unblocks the most scientific value; a display convention, not a commitment. Items needing owner action
are in `docs/V8_2_OWNER_ACTION_GUIDE.md`.

## Science
1. **HQ-1.1 evaluation** once two human reviewers and an adjudicator have labelled the frozen 92-chip sample.
2. **Treatment effects**: multi-site treated-vs-untreated data are the only route past the M3/M4/M5 gates; until then no
   treatment-effect estimate or ranking is supported.
3. **Edge-loss transfer**: the Texas post-2018 hold-out, if the owner authorises spending it.
4. **Tide-controlled monitoring** (from WP11): the C1 band control is usable; next steps are gauge representativeness
   (nearer gauges or modelled tides at the blocks), a validated water threshold for these marshes, and independent
   shoreline observations to test whether any satellite indicator tracks edge position. Spatial-block bootstrap would
   give honest intervals.
5. **Environmental features**: E1 (channel proximity, within-basin, 1999–2009 window) is drafted (not yet pre-registered);
   expected null. Most other candidates were rejected for leakage or redundancy (`docs/V8_2_ENVIRONMENTAL_FEATURES.md`).
6. **PAH independent validation**: needs non-DWH marsh PAH series (trustee data request R3).

## Software
1. Site profile: elevation/slope, inundation, connectivity and sensitivity are "Unavailable" everywhere; wire verified
   datasets (e.g. CoNED topobathy) with resolution and date, keeping missingness explicit.
2. Treatment review app restore function (download exists, re-upload does not).
3. Multi-site workspace: persistent server-side groups only if a hosted deployment with storage is approved.
4. Assessment record: optional PDF if a PDF library is accepted into `requirements.txt` (HTML prints to PDF today).
5. Accessibility: a manual screen-reader pass (automated contrast and keyboard checks only so far).
6. Hosted deployment trial and load test beyond 4 concurrent sessions, after licence and distribution decisions.
