"""Tests for scripts/v8_3_extra_basins.py (X-LT6 training-only extra Louisiana basins).

All fixtures are SYNTHETIC and labelled as such; no network access, no real imagery, no model is fitted.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from rasterio.transform import from_origin
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import v8_3_extra_basins as EB  # noqa: E402


# ---------------------------------------------------------------- synthetic fixtures
def synthetic_land(n=400, res=16.0):
    """SYNTHETIC 16 m land grid: land (1) on the right half, a large water body (0) on the left, a small pond on land."""
    land = np.ones((n, n), dtype="float32")
    land[:, : n // 2 - 3] = 0.0               # big open water (>= 1 km2); shoreline at col 197, off the 100 m lattice
    land[100:104, 300:304] = 0.0                 # 4x4 px pond (0.004 km2): must NOT count as open water
    T = from_origin(500000.0, 3300000.0, res, res)
    return land, T


# ---------------------------------------------------------------- bbox / domain exclusion
def test_basin_config_never_names_original_basins_or_texas():
    for name, cfg in EB.BASINS.items():
        assert name not in ("terrebonne", "barataria", "breton", "birdfoot")
        assert cfg["unit"] not in ("Terrebonne", "Barataria", "Breton Sound", "Mississippi River Delta")
        if cfg["bbox"]:
            lon0, lat0, lon1, lat1 = cfg["bbox"]
            assert lon0 > -93.8  # nothing west of the Sabine (Texas)


def test_exclusion_buffer_removes_cells_near_original_basins():
    ox, oy = np.array([0.0]), np.array([0.0])                      # SYNTHETIC original cell
    x = np.array([1000.0, 4999.0, 5000.0, 20000.0]); y = np.zeros(4)
    ok = EB.far_from_original(x, y, ox, oy, 5000.0)
    assert ok.tolist() == [False, False, True, True]


def test_polygon_mask_excludes_texas_side():
    la = box(-93.8, 29.0, -88.0, 31.0)                            # SYNTHETIC stand-in for the Louisiana polygon
    inside = EB.inside_polygon([-93.0, -94.2, -93.9], [30.0, 30.0, 29.9], la)
    assert inside.tolist() == [True, False, False]


def test_domain_is_clipped_to_louisiana_and_basin(tmp_path, monkeypatch):
    import geopandas as gpd
    # SYNTHETIC basin polygon spanning the Sabine (-94.2 .. -93.0); LA polygon starts at -93.84
    basin = gpd.GeoDataFrame({"UNIT": ["Calcasieu/Sabine"]}, geometry=[box(-94.2, 29.5, -93.0, 30.2)], crs=4326)
    la = gpd.GeoDataFrame({"NAME": ["Louisiana"]}, geometry=[box(-93.84, 28.9, -88.7, 33.0)], crs=4326)
    (tmp_path).mkdir(exist_ok=True)
    basin.to_file(tmp_path / "cwppra_basins.geojson", driver="GeoJSON")
    la.to_file(tmp_path / "la_state_tigerweb.geojson", driver="GeoJSON")
    monkeypatch.setattr(EB, "RAW", tmp_path)
    dom, _ = EB.load_domain("calcasieu_sabine")
    assert dom.bounds[0] >= -93.84 - 0.01            # the 500 m buffer is the only slack
    assert not EB.inside_polygon([-94.0], [29.8], dom)[0]


# ---------------------------------------------------------------- cell rule filters
def test_rule_2010_filters():
    lf = [0.05, 0.1, 0.5, 0.9, 0.95, 0.5, 0.5, np.nan]
    vf = [1.0, 1.0, 1.0, 1.0, 1.0, 0.89, 0.9, 1.0]
    got = EB.rule_2010(lf, vf)
    assert got.tolist() == [False, True, True, True, False, False, True, False]


def test_open_water_excludes_small_ponds():
    land, T = synthetic_land()
    ow = EB.open_water_mask(land, 16.0, 1.0)
    assert ow[200, 10] and not ow[101, 301]


def test_open_water_excludes_narrow_channels():
    land, T = synthetic_land()
    land[300:303, 220:400] = 0.0                  # SYNTHETIC 3 px (48 m) wide channel running from the lake into the land
    ow = EB.open_water_mask(land, 16.0, 1.0)
    assert not ow[301, 300]                       # channel pixels are not open water (narrower than 200 m)
    assert ow[200, 10]


def test_candidates_are_edge_cells_near_open_water_only():
    land, T = synthetic_land()
    c = EB.candidate_cells(land, T)
    assert len(c) > 0
    assert (c.dist_open_water_m <= EB.PARAMS["near_open_water_m"]).all()
    assert c.lf16.between(*EB.PARAMS["prefilter_lf"]).all()
    # all candidates lie near the straight shoreline at x = 500000 + 200*16 = 503152 m, none around the pond
    x, _ = EB.cell_centre(c.ix.values, c.iy.values)
    assert (np.abs(x - 503152.0) < 250.0).all()
    px = 500000.0 + 300 * 16.0
    assert not ((np.abs(x - px) < 200)).any()


def test_block_sampling_caps_cells_per_block_and_total():
    rng = np.random.default_rng(0)            # SYNTHETIC candidates
    d = pd.DataFrame({"ix": rng.integers(0, 200, 6000), "iy": rng.integers(0, 200, 6000)}).drop_duplicates()
    s = EB.sample_blocks(d, max_cells=500, min_per_block=3, seed=0, max_per_block=12)
    per = s.groupby(["bx", "by"]).size()
    assert per.max() <= 12 and per.min() >= 3
    assert len(s) >= 500 and len(s) < 500 + 12
    assert s.merge(d, on=["ix", "iy"]).shape[0] == len(s)               # only real candidates
    s2 = EB.sample_blocks(d, 500, 3, 0, 12)
    assert s.equals(s2)                                                  # seeded, reproducible


def test_cell_geometry_matches_pbench_conventions():
    ix, iy = 8066, 32604                                                 # real P-BENCH cell id used only as a format example
    assert EB.cell_id(ix, iy) == "8066_32604"
    x, y = EB.cell_centre(ix, iy)
    assert (x, y) == (806650.0, 3260450.0)
    assert str(EB.cell_2km_of(ix, iy)) == "403_1630"
    assert tuple(int(v) for v in EB.block_of(ix, iy)) == (806, 3260)


def test_water_fraction_disk_full_water_and_full_land():
    land, T = synthetic_land()
    x = np.array([500000.0 + 20 * 16, 500000.0 + 380 * 16])
    y = np.array([3300000.0 - 200 * 16] * 2)
    w = EB.water_fraction_disk(land, T, x, y, 250.0)
    assert w[0] == pytest.approx(1.0) and w[1] == pytest.approx(0.0)


# ---------------------------------------------------------------- target + schema parity
def synthetic_tables(n_cells=6, slope_per_year=-0.03):
    """SYNTHETIC epoch tables: land fraction declines linearly by slope_per_year; flight in July each year."""
    tabs = {}
    for y in EB.EPOCHS:
        lf = np.clip(0.6 + slope_per_year * (y - 2010), 0, 1)
        tabs[y] = pd.DataFrame({"cell": [f"{i}_1" for i in range(n_cells)], "year": y, "land_fraction": lf,
                                "valid_fraction": 1.0, "flight_date": f"{y}-07-01", "block": "0_0",
                                "block_land_fraction": 0.5})
    return tabs


def test_t3_definition_matches_x_lt3_on_known_slope():
    tabs = synthetic_tables()
    t3 = EB.t3_from_tables(tabs, pd.Index(tabs[2010].cell))
    assert t3.t3.to_numpy() == pytest.approx(3.0, abs=0.05)             # -100 x slope (-0.03/yr) = +3 m/yr equivalent
    assert t3.in_cohort.all()
    assert (t3.n_valid_epochs == 8).all()


def test_t3_cohort_filters_land_fraction_and_epochs():
    tabs = synthetic_tables(2)
    tabs[2010].loc[0, "land_fraction"] = 0.95                           # outside 0.1..0.9 in 2010
    for y in (2021, 2023, 2025):                                        # cell 1: fewer than 6 valid epochs
        tabs[y].loc[1, "valid_fraction"] = 0.5
    t3 = EB.t3_from_tables(tabs, pd.Index(tabs[2010].cell)).set_index("cell")
    assert not t3.loc["0_1", "in_cohort"] and not t3.loc["1_1", "in_cohort"]


def test_schema_parity_with_pbench_feature_columns():
    """Columns the extra-basin pipeline must provide equal the P-BENCH column sets (names only, read from existing files)."""
    pb_proc = pd.read_csv(EB.PBENCH_PROC, nrows=2).columns.tolist()
    pb_phys = pd.read_csv(ROOT / "data/external/v8_3_physical/cell_physical_features.csv", nrows=2).columns.tolist()
    # process output columns are built by the same merge as v8_3_process_features.main
    PFsrc = (ROOT / "scripts/v8_3_process_features.py").read_text()
    assert 'cells[["cell", "basin", "ix", "iy", "cell_2km", "lat", "lon"]]' in PFsrc
    assert pb_proc[:7] == ["cell", "basin", "ix", "iy", "cell_2km", "lat", "lon"]
    WRAP = (ROOT / "scripts/v8_3_extra_basins.py").read_text()
    assert 'out = cells[["cell", "basin", "ix", "iy", "cell_2km", "lat", "lon"]]' in WRAP
    # physical: wrapper delegates to stage_features (same column construction); required inputs of load_cells must exist
    need = ["cell", "lat", "lon", "basin", "cell_2km", "fetch_mean_m", "water_1km_2010", "water_250m_2010", "pre_rate",
            "status", "ix", "iy", "x", "y"]
    for c in need:
        assert f'"{c}"' in WRAP
    for c in ("fetch_mean16_m", "wave_power_onshore_w_m", "prestorm_gustav2008_min_dist_km", "shore_cos_to_dom_wave_dir"):
        assert c in pb_phys
    sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
    from validation import v8_3_physical_experiments as PX
    assert set(PX.E0) == {"water_1km_2010", "water_250m_2010", "log_fetch", "pre_rate"}
    assert 'feats["log_fetch"] = np.log(feats.fetch_mean_m + 16.0)' in WRAP


def test_no_texas_or_original_basin_inputs_are_read():
    src = (ROOT / "scripts/v8_3_extra_basins.py").read_text().lower()
    for bad in ("txy", "texas_post", "results/p2", "data/external/p2/barataria", "observed_rate", "p5_sites"):
        assert bad not in src
    assert "la_cells_basins.csv" in src


# ---------------------------------------------------------------- built outputs (skipped when a basin has not been built)
OUTDIR = ROOT / "data/external/v8_3_extra_basins"
BUILT = [b for b in EB.BASINS if (OUTDIR / b / "t3_target.csv.gz").exists()]


@pytest.mark.skipif(not BUILT, reason="no extra basin built")
@pytest.mark.parametrize("basin", BUILT)
def test_built_basin_respects_exclusions_and_rules(basin):
    d = OUTDIR / basin
    cells = pd.read_csv(d / "cells.csv")
    assert cells.cell.is_unique and (cells.basin == basin).all()
    assert (cells.segment.fillna("") == "").all() and (cells.max_oiling == "NOO").all()    # unoiled by construction, no SCAT
    # not in the original basins and not in Texas
    ox, oy = EB.original_xy()
    x, y = EB.cell_centre(cells.ix.values, cells.iy.values)
    assert EB.far_from_original(x, y, ox, oy, EB.PARAMS["exclusion_buffer_km"] * 1000).all()
    assert cells.lon.min() > -93.84 - 0.01
    # exact 2010 rule holds for every cell
    land = pd.read_csv(d / "cell_land_by_year.csv.gz")
    l10 = land[land.year == 2010].set_index("cell").loc[cells.cell]
    assert EB.rule_2010(l10.land_fraction, l10.valid_fraction).all()
    # block structure: cells of one 1 km block share block_land_fraction in each epoch
    g = land.groupby(["block", "year"]).block_land_fraction.nunique()
    assert (g <= 1).all()                     # 0 = block without valid data that year (NaN)
    assert set(land.year) == set(EB.EPOCHS)


@pytest.mark.skipif(not BUILT, reason="no extra basin built")
@pytest.mark.parametrize("basin", BUILT)
def test_built_basin_schema_parity_with_pbench(basin):
    d = OUTDIR / basin
    for new, old in (("cell_process_features.csv.gz", ROOT / "data/external/v8_3_process/cell_process_features.csv"),
                     ("cell_physical_features.csv.gz", ROOT / "data/external/v8_3_physical/cell_physical_features.csv")):
        if not (d / new).exists():
            continue
        got, ref = set(pd.read_csv(d / new, nrows=2).columns), set(pd.read_csv(old, nrows=2).columns)
        if new.startswith("cell_process"):
            # hindcast `hind_<storm>` columns depend on which late storms pass within 100 km: new basins may ADD such columns
            assert ref <= got and all(c.startswith("hind_") for c in got - ref), new
        else:
            assert got == ref, new
    e0 = pd.read_csv(d / "cell_e0_features.csv")
    assert {"water_1km_2010", "water_250m_2010", "log_fetch", "pre_rate", "fetch_mean_m"} <= set(e0.columns)
    assert np.allclose(e0.log_fetch, np.log(e0.fetch_mean_m + 16.0))
    t3 = pd.read_csv(d / "t3_target.csv.gz")
    for c in ("t3", "t3_se", "in_cohort", "land_2010", "slope_A", "slope_B", "in_cohort_qc020"):
        assert c in t3.columns
