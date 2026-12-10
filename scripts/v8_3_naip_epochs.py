"""X-LT3 data extraction wrapper: extra NAIP epochs, reusing scripts/v8_3_naip_lt_extract.py and
scripts/v8_3_naip_lt_assemble.py logic unchanged (imported). Land fractions, valid fractions, flight dates and tile QC only.

Usage:
  python scripts/v8_3_naip_epochs.py run BASIN YEARS      extract (resumable; shares tile classifiers with the 2023 cache)
  python scripts/v8_3_naip_epochs.py write YEARS          write per-year cell_land_by_year_<Y>[_qc020].csv + tile_qc_log_<Y>.csv
  python scripts/v8_3_naip_epochs.py check2015 BASIN      recomputed 2015 vs data/external/p2/<basin>/cell_land_by_year.csv
  python scripts/v8_3_naip_epochs.py stats YEARS          per-epoch summary (markdown) for SOURCE.md
YEARS is a comma list. Only block-level caches are written to the git-ignored cache; no rates or outcome statistics.
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import v8_3_naip_lt_extract as X  # noqa: E402
import v8_3_naip_lt_assemble as A  # noqa: E402

BASINS = A.BASINS


def years_of(s):
    return [int(y) for y in s.split(",")]


def tile_flags(basin):
    return pd.read_csv(A.CACHE / basin / "tile_classifiers_raw.csv")


def tile_log(basin, year):
    """Tile QC log for one year from the QC files written by the extract script (all of them, newest wins)."""
    parts = []
    for f in sorted((A.CACHE / basin).glob("tile_qc_*.csv")):
        t = pd.read_csv(f)
        parts.append(t[t.year == year])
    t = pd.concat(parts, ignore_index=True).drop_duplicates("id", keep="last") if parts else pd.DataFrame()
    return t


def write(years):
    for b in BASINS:
        d = A.OUT / b
        for y in years:
            t = A.table(b, "010", y)
            if t.empty:
                print(b, y, "NO DATA (blocked/no items)"); continue
            t.to_csv(d / f"cell_land_by_year_{y}.csv", index=False)
            A.table(b, "020", y).to_csv(d / f"cell_land_by_year_{y}_qc020.csv", index=False)
            tile_log(b, y).to_csv(d / f"tile_qc_log_{y}.csv", index=False)
            print(b, y, len(t))


def check2015(basin):
    ref = pd.read_csv(ROOT / f"data/external/p2/{basin}/cell_land_by_year.csv")
    ref = ref[ref.year == 2015].set_index("cell")
    new = A.table(basin, "010", 2015).set_index("cell")
    j = new.join(ref, rsuffix="_p2", how="inner")
    print(basin, "cells", len(new), "matched", len(j),
          "max|dLand|", (j.land_fraction - j.land_fraction_p2).abs().max(),
          "max|dValid|", (j.valid_fraction - j.valid_fraction_p2).abs().max(),
          "dates equal", bool((j.flight_date == j.flight_date_p2).all()))


def stats(years):
    pb = pd.read_csv(A.CACHE / "pbench_cells.csv")
    print("| epoch | basin | flight dates | GSD | tiles used 0.10 | dropped 0.10 | used 0.20 | dropped 0.20 | P-BENCH valid>=0.9 (0.10) | (0.20) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for y in years:
        for b in BASINS:
            t = tile_log(b, y)
            if t.empty:
                print(f"| {y} | {b} | no items | - | - | - | - | - | - | - |"); continue
            gsd = sorted(set(t.href.str.extract(r"_(\d+)cm_")[0].dropna().astype(int)))
            gsd = "/".join(f"{g/100:g} m" for g in gsd)
            cells = list(pb[pb.basin == b].cell)
            v = lambda var: (A.table(b, var, y).set_index("cell").reindex(cells).valid_fraction >= 0.9).mean()  # noqa: E731
            print(f"| {y} | {b} | {t.date.min()}..{t.date.max()} | {gsd} | {int(t.usable_010.sum())} | {int((~t.usable_010).sum())} "
                  f"| {int(t.usable_020.sum())} | {int((~t.usable_020).sum())} | {v('010'):.4f} | {v('020'):.4f} |")


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "run":
        X.main(sys.argv[2], years_of(sys.argv[3]))
    elif c == "write":
        write(years_of(sys.argv[2]))
    elif c == "check2015":
        check2015(sys.argv[2])
    elif c == "stats":
        stats(years_of(sys.argv[2]))
