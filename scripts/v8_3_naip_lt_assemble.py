"""Assemble X-LT1 NAIP extraction outputs from the block cache; coverage table and 2010/2015 identity checks.
Reports land fractions / valid fractions / counts only. No rates or model results.

Usage: python scripts/v8_3_naip_lt_assemble.py coverage YEAR [YEAR ...]   -> coverage table (primary 0.10 QC)
       python scripts/v8_3_naip_lt_assemble.py write YEAR                  -> data/external/v8_3_naip_lt/<basin>/ files
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/raw/v8_3_naip_lt_cache"
OUT = ROOT / "data/external/v8_3_naip_lt"
BASINS = ("terrebonne", "barataria", "breton")


def blocks_df(basin, variant, year):
    d = CACHE / basin / f"blocks_{variant}"
    fs = sorted(d.glob(f"*_{year}.csv"))
    return pd.concat([pd.read_csv(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


def table(basin, variant, year):
    """Primary-variant table; for variant 020 blocks missing from the 020 cache are identical to the 010 ones."""
    p = blocks_df(basin, "010", year)
    if variant == "010":
        return p
    q = blocks_df(basin, "020", year)
    return pd.concat([p[~p.block.isin(set(q.block))], q], ignore_index=True)


def coverage(years):
    pb = pd.read_csv(CACHE / "pbench_cells.csv")
    rows = []
    for y in years:
        for b in BASINS:
            cells = set(pb[pb.basin == b].cell)
            t = table(b, "010", y).set_index("cell")
            t10 = table(b, "010", 2010).set_index("cell")
            n = len(cells)
            vy = (t.reindex(list(cells)).valid_fraction >= 0.9)
            v10 = (t10.reindex(list(cells)).valid_fraction >= 0.9)
            rows.append({"year": y, "basin": b, "pbench_cells": n, "valid_Y": int(vy.sum()), "frac_valid_Y": vy.mean(),
                         "valid_2010_and_Y": int((vy & v10).sum()), "frac_valid_2010_and_Y": (vy & v10).mean()})
    return pd.DataFrame(rows)


def write(year):
    for b in BASINS:
        d = OUT / b; d.mkdir(parents=True, exist_ok=True)
        t = table(b, "010", year); t.to_csv(d / f"cell_land_by_year_{year}.csv", index=False)
        t2 = table(b, "020", year); t2.to_csv(d / f"cell_land_by_year_{year}_qc020.csv", index=False)
        for y in (2010, 2015):
            table(b, "010", y).to_csv(d / f"cell_land_by_year_{y}_recomputed.csv", index=False)
        for f in CACHE.joinpath(b).glob("tile_qc_*.csv"):
            if f.stem.endswith(str(year)):
                pd.read_csv(f).to_csv(d / f"tile_qc_log_{year}.csv", index=False)
        print(b, len(t), len(t2))


if __name__ == "__main__":
    if sys.argv[1] == "coverage":
        print(coverage([int(y) for y in sys.argv[2:]]).round(4).to_string())
    else:
        write(int(sys.argv[2]))
