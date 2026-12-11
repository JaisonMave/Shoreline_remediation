"""V8.3 X-PM4 raw downloads (NOAA CO-OPS hourly water level MSL, 6-min wind -> cached monthly CSV), 2010-2025.

Gauges are those already in the repository (data/external/coops_tides, V8.2 tide cache) plus Pilots Station East (the second
wind station of v8_3_physical_features).  Raw responses go to the git-ignored data/raw/v8_3_pm4_cache/.  Resumable; n_jobs=1.
Usage: python scripts/v8_3_pm4_download.py
"""
from __future__ import annotations

import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/raw/v8_3_pm4_cache"
WL_STATIONS = ["8761724", "8762075", "8764314", "8761305", "8764227", "8760721", "8760922"]
WIND_STATIONS = ["8761724", "8760922"]
YEARS = range(2010, 2026)
API = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"


def get(url_params: dict, path: Path) -> None:
    if path.exists():
        return
    for k in range(4):
        try:
            r = requests.get(API, params=url_params, timeout=90)
            r.raise_for_status()
            path.write_text(r.text)
            time.sleep(0.25)
            return
        except Exception as e:  # noqa: BLE001
            print("retry", path.name, repr(e)[:100], flush=True)
            time.sleep(4 * (k + 1))
    print("FAILED", path.name, flush=True)


def main() -> None:
    import pandas as pd
    (CACHE / "wl").mkdir(parents=True, exist_ok=True)
    (CACHE / "wind").mkdir(parents=True, exist_ok=True)
    for st in WL_STATIONS:
        for y in YEARS:
            get(dict(product="hourly_height", station=st, begin_date=f"{y}0101", end_date=f"{y}1231", datum="MSL", units="metric",
                     time_zone="gmt", format="csv"), CACHE / "wl" / f"{st}_{y}.csv")
        print("wl done", st, flush=True)
    for st in WIND_STATIONS:
        for y in YEARS:
            for m in range(1, 13):
                last = (pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0)).day
                get(dict(product="wind", station=st, begin_date=f"{y}{m:02d}01", end_date=f"{y}{m:02d}{last}", time_zone="gmt",
                         units="metric", format="csv"), CACHE / "wind" / f"{st}_{y}{m:02d}.csv")
        print("wind done", st, flush=True)


if __name__ == "__main__":
    main()
