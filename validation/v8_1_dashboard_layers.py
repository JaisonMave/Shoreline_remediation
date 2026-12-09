"""V8.1 W81-8: data layers for the dashboard's research view (no new predictions).

Three layers, each from existing, already-qualified work:

1. Applicability by 2 km block with the V8.1 audit rules (class-specific PAH station box; mapped in-scope cell needed for
   edge_loss_v1 validated scope). The batch logic is `v7_5_batch_applicability.assess_cell`, unchanged except for the
   V8.1 rules it now calls. Block centroids are the mean cell coordinates. Frozen `results/v7_5_batch/` is not touched.
2. Monitoring priorities per block with `v7_5_priorities.action_of` (display convention; no value of information).
3. Tide stage at Landsat acquisition times (investigation, descriptive): for every scene used by the V7.5 monitoring
   pilot (`results/v7_5_monitoring/scenes_used.csv`), the verified 6-minute water level (MLLW, metres) from the nearest
   NOAA CO-OPS water-level station with data, linearly interpolated to the scene time. It answers one question: did
   the tide stage of the images change over the years, which would bias a water-fraction trend? The NOAA CO-OPS API
   is public (US government data); raw responses are cached in `data/external/coops_tides/`.

Run: python validation/v8_1_dashboard_layers.py            (uses the tide cache; fetches what is missing)
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "validation"))

import v7_5_batch_applicability as B  # noqa: E402
import v7_5_priorities as P  # noqa: E402
from src.shoreline_remediation import applicability as A  # noqa: E402
from src.shoreline_remediation import site_evidence as se  # noqa: E402

OUT = ROOT / "results/v8_1_dashboard"
TIDE_CACHE = ROOT / "data/external/coops_tides"
SCENES = ROOT / "results/v7_5_monitoring/scenes_used.csv"
API = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
STATIONS_API = "https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=waterlevels"
APP = "open_research_platform"           # generic client name (no personal details)
MAX_STATION_KM = 60.0
TIDE_WINDOW_MIN = 60                     # +/- minutes fetched around each scene


def _km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def _get_json(url: str, cache: Path) -> dict:
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = json.loads(r.read().decode("utf-8"))
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(data, sort_keys=True) + "\n", encoding="utf-8")
            return data
        except Exception:  # noqa: BLE001 - network retry
            time.sleep(2 ** attempt)
    raise RuntimeError(f"could not fetch {url}")


def cells_table() -> pd.DataFrame:
    sites = se.load_sites()
    states = {m: A._registry_state(m) for m in B.MODELS}
    cells = pd.DataFrame([B.assess_cell(r, states) for r in sites.to_dict("records")])
    cells["lat"], cells["lon"] = sites["lat"].values, sites["lon"].values
    cells["action"] = [P.action_of(s, a, r) for s, a, r in zip(cells.status, cells.edge_loss_v1,
                                                                 cells.edge_loss_v1_reason)]
    return cells


def block_layer(cells: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (basin, block), g in cells.groupby(["basin", "cell_2km"]):
        row = {"basin": basin, "cell_2km": block, "lat": round(g.lat.mean(), 5), "lon": round(g.lon.mean(), 5),
               "n_cells": len(g)}
        for m in B.MODELS:
            vc = g[m].value_counts()
            for s in A.STATUSES:
                row[f"{m}__{s}"] = int(vc.get(s, 0))
        for a in ("acquire_inputs", "verify_habitat", "recheck_imagery", "outside_model_domain", "none", "other"):
            row[f"action__{a}"] = int((g.action == a).sum())
        rows.append(row)
    return pd.DataFrame(rows).sort_values(["basin", "cell_2km"]).reset_index(drop=True)


def tide_layer(blocks: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    scenes = pd.read_csv(SCENES)
    stations = _get_json(STATIONS_API, TIDE_CACHE / "stations_waterlevels.json")["stations"]
    la = [s for s in stations if s.get("state") in ("LA", "MS")]
    cent = blocks.set_index("cell_2km")[["lat", "lon"]]
    rows = []
    for block, g in scenes.groupby("block"):
        lat, lon = cent.loc[block, "lat"], cent.loc[block, "lon"]
        cands = sorted(((_km(lat, lon, float(s["lat"]), float(s["lng"])), s["id"], s["name"]) for s in la))
        cands = [c for c in cands if c[0] <= MAX_STATION_KM][:4]
        for _, sc in g.iterrows():
            t = pd.Timestamp(sc.datetime).tz_convert("UTC").tz_localize(None)
            level, used = None, None
            for km, sid, name in cands:
                b = (t - pd.Timedelta(minutes=TIDE_WINDOW_MIN)).strftime("%Y%m%d %H:%M")
                e = (t + pd.Timedelta(minutes=TIDE_WINDOW_MIN)).strftime("%Y%m%d %H:%M")
                q = urllib.parse.urlencode({"product": "water_level", "application": APP, "begin_date": b,
                                            "end_date": e, "datum": "MLLW", "station": sid, "time_zone": "gmt",
                                            "units": "metric", "format": "json"})
                data = _get_json(f"{API}?{q}", TIDE_CACHE / sid / f"{t:%Y%m%dT%H%M}.json")
                pts = [(pd.Timestamp(d["t"]), float(d["v"])) for d in data.get("data", []) if d.get("v") not in ("", None)]
                if len(pts) >= 2 and pts[0][0] <= t <= pts[-1][0]:
                    xs = np.array([(p[0] - t).total_seconds() for p in pts])
                    level, used = float(np.interp(0.0, xs, [p[1] for p in pts])), (sid, name, km)
                    break
            rows.append({"block": block, "year": int(sc.year), "scene": sc.scene, "datetime": sc.datetime,
                         "station_id": used[0] if used else "", "station_name": used[1] if used else "",
                         "station_km": round(used[2], 1) if used else None,
                         "water_level_m_mllw": round(level, 3) if level is not None else None})
    per_scene = pd.DataFrame(rows)
    summ = []
    for block, g in per_scene.dropna(subset=["water_level_m_mllw"]).groupby("block"):
        rho, p = stats.spearmanr(g.year, g.water_level_m_mllw)
        slope = np.polyfit(g.year, g.water_level_m_mllw, 1)[0]
        summ.append({"block": block, "station_id": g.station_id.mode().iat[0],
                     "station_name": g.station_name.mode().iat[0], "station_km": g.station_km.median(),
                     "n_scenes": int(len(per_scene[per_scene.block == block])), "n_with_tide": int(len(g)),
                     "median_level_m": round(float(g.water_level_m_mllw.median()), 3),
                     "iqr_level_m": round(float(g.water_level_m_mllw.quantile(.75) - g.water_level_m_mllw.quantile(.25)), 3),
                     "trend_m_per_yr": round(float(slope), 4), "spearman_rho_year": round(float(rho), 3),
                     "spearman_p": float(f"{p:.3g}"),
                     "n_within_band": int((g.water_level_m_mllw.sub(g.water_level_m_mllw.median()).abs() <= 0.15).sum()),
                     "years_with_band_scene": int(g[g.water_level_m_mllw.sub(g.water_level_m_mllw.median()).abs() <= 0.15]
                                                  .year.nunique()),
                     "years_total": int(g.year.nunique())})
    return per_scene, pd.DataFrame(summ)


def main() -> dict:
    cells = cells_table()
    blocks = block_layer(cells)
    OUT.mkdir(parents=True, exist_ok=True)
    blocks.to_csv(OUT / "block_layers.csv", index=False, lineterminator="\n")
    per_scene, tide = tide_layer(blocks)
    per_scene.to_csv(OUT / "scene_tide_stage.csv", index=False, lineterminator="\n")
    tide.to_csv(OUT / "tide_stage_by_block.csv", index=False, lineterminator="\n")
    summary = {
        "source_cells": "data/demo/p5_sites.csv",
        "n_cells": int(len(cells)), "n_blocks": int(len(blocks)),
        "applicability_counts": {m: cells[m].value_counts().to_dict() for m in B.MODELS},
        "action_counts": cells.action.value_counts().to_dict(),
        "rules": "V8.1 audit rules (docs/V8_1_RELEASE_AUDIT.md A1-A4); no prediction is made or stored",
        "order_note": P.ORDER_NOTE,
        "tide": {"source": "NOAA CO-OPS verified 6-minute water level, MLLW, metres (public API)",
                 "n_scenes": int(len(per_scene)), "n_with_tide": int(per_scene.water_level_m_mllw.notna().sum()),
                 "band_rule": "within +/-0.15 m of the block's median scene tide level (investigation only, not frozen)",
                 "interpretation": ("Descriptive. A non-zero trend of scene tide level with year would bias a water-"
                                    "fraction trend; MLLW is a fixed datum, so relative sea-level rise is part of the "
                                    "trend. The V7.5 monitoring indicators remain tide-uncontrolled.")},
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    files = ("block_layers.csv", "scene_tide_stage.csv", "tide_stage_by_block.csv", "summary.json")
    (OUT / "SHA256SUMS.txt").write_text("".join(f"{hashlib.sha256((OUT / f).read_bytes()).hexdigest()}  {f}\n"
                                                for f in files), encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
