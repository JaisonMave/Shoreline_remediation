"""External open-data validation runs V1-V3 (reports/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md).

Read-only checks of the committed artifacts. Nothing here writes to results/ or re-queries a source:
* protocol freeze records still match their protocol documents (LF-normalised SHA-256);
* the TXY derived files match their frozen digests on every platform (.gitattributes checks them out with CRLF);
* the TXY-3.0 scores in txy_results.json are recomputed independently from cell_results.csv and the unchanged
  edge_loss_v1 card;
* the CHEM-3.0 record stays a one-station, non-inferential result;
* the protected-baseline manifest still matches the committed files, allowing for the CRLF bytes it was taken from;
* the chemistry self-test passes.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
TXY = ROOT / "results" / "txy_edge_v3"
CHEM = ROOT / "results" / "external_chem_v3"
TXY_DATA = ROOT / "data" / "external" / "txy_marsh_v2"
LO, HI = -3.1589064743499446, 2.8815380261563366  # edge_loss_v1 card cell-level 90% offsets (TXY-3.0 protocol)
M0_RATE = 0.5712866414618777

FREEZE_DIRS = ["txy_edge_v1", "txy_edge_v2", "txy_edge_v3", "external_chem_v1", "external_chem_v2", "external_chem_v3",
               "external_beach_mangrove_v1", "external_beach_v2_exploratory"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _freeze_records(folder: str) -> list[tuple[str, str]]:
    """(protocol file, LF-normalised SHA-256) pairs from a protocol_freeze.txt, whatever its layout."""
    text = (ROOT / "results" / folder / "protocol_freeze.txt").read_text(encoding="utf-8")
    files = re.findall(r"(docs/[A-Za-z0-9_./-]+\.md)", text)
    digests = re.findall(r"\b([0-9a-f]{64})\b", text)
    return list(zip(files, digests)) if len(files) == len(digests) else [(files[0], digests[-1])] if files else []


@pytest.mark.parametrize("folder", FREEZE_DIRS)
def test_protocol_freeze_records_still_match_their_protocols(folder):
    records = _freeze_records(folder)
    assert records, f"no protocol digest found in {folder}/protocol_freeze.txt"
    for doc, digest in records:
        content = (ROOT / doc).read_bytes().replace(b"\r\n", b"\n")
        assert _sha(content) == digest, f"{doc} changed after its freeze ({folder})"


def test_txy_derived_files_match_their_frozen_digests_byte_for_byte():
    sums = (TXY_DATA / "SHA256SUMS.txt").read_text(encoding="utf-8")
    pairs = re.findall(r"^([0-9A-Fa-f]{64})\s+(\S+)", sums, flags=re.M)
    assert len(pairs) == 11
    for digest, name in pairs:
        assert _sha((TXY_DATA / name).read_bytes()) == digest.lower(), name
    protocol = (ROOT / "docs" / "EXTERNAL_RETREAT_PROTOCOL_V3.md").read_text(encoding="utf-8")
    cohort_digest = re.search(r"eligible_prefeatures\.csv`\s*\(SHA-256 `([0-9a-f]{64})`", protocol).group(1)
    assert _sha((TXY_DATA / "eligible_prefeatures.csv").read_bytes()) == cohort_digest


@pytest.fixture(scope="module")
def txy():
    cells = pd.read_csv(TXY / "cell_results.csv")
    results = json.loads((TXY / "txy_results.json").read_text(encoding="utf-8"))
    card = json.loads((ROOT / "models" / "p5_edge_loss_v1.json").read_text(encoding="utf-8"))
    return cells, results, card


def test_txy_cohort_and_predictions_come_from_the_unchanged_card(txy):
    cells, _, card = txy
    frozen = pd.read_csv(TXY_DATA / "eligible_prefeatures.csv")
    assert len(cells) == 279 and cells.cell_id.is_unique and cells.cell_id.equals(frozen.cell_id)
    X = np.column_stack([np.ones(len(cells)), cells[["water_1km_t0", "water_250m_t0", "log_fetch", "pre_rate"]]])
    np.testing.assert_allclose(cells.M1, X @ np.array(card["coefficients"]), rtol=0, atol=1e-12)
    assert card["interval_offsets"] == [LO, HI]
    np.testing.assert_allclose(cells.M0, M0_RATE, rtol=0, atol=0)
    assert (cells.Zero == 0).all()


def _independent_metrics(obs: np.ndarray, pred: np.ndarray) -> dict:
    err = pred - obs
    return {"mae": np.mean(np.abs(err)), "rmse": np.sqrt(np.mean(err ** 2)), "bias": np.mean(err),
            "r2": 1 - np.sum(err ** 2) / np.sum((obs - obs.mean()) ** 2)}


@pytest.mark.parametrize("year,n_cells", [("2018", 278), ("2016", 279)])
def test_txy_scores_reproduce_independently(txy, year, n_cells):
    cells, results, _ = txy
    sel = cells[cells[f"rate_{year}"].notna()].copy()
    assert len(sel) == n_cells == results[year]["eligible"]
    days = (pd.to_datetime(sel[f"date_{year}"]) - pd.to_datetime(sel.baseline_date)).dt.days
    np.testing.assert_allclose(sel[f"rate_{year}"],
                               (sel.land_fraction_2012 - sel[f"fraction_{year}"]) * 100 / (days / 365.25), atol=1e-12)
    obs = sel[f"rate_{year}"].to_numpy(float)
    saved = results[year]["metrics"]
    assert saved["cell"]["n"] == n_cells
    for model in ("M1", "M0", "Zero"):
        mine = _independent_metrics(obs, sel[model].to_numpy(float))
        for k, v in mine.items():
            assert saved["cell"][model][k] == pytest.approx(v, rel=1e-10, abs=1e-12), (year, model, k)
    rho = pd.Series(np.round(sel.M1.to_numpy(), 12)).rank().corr(pd.Series(np.round(obs, 12)).rank())
    assert saved["cell"]["M1"]["rho"] == pytest.approx(rho, rel=1e-10)
    mae = {m: saved["cell"][m]["mae"] for m in ("M1", "M0", "Zero")}
    assert saved["cell"]["skill_vs_Zero"] == pytest.approx(1 - mae["M1"] / mae["Zero"], rel=1e-12)
    assert saved["cell"]["skill_vs_M0"] == pytest.approx(1 - mae["M1"] / mae["M0"], rel=1e-12)
    cov = np.mean((obs >= sel.M1 + LO) & (obs <= sel.M1 + HI))
    assert saved["cell"]["M1_coverage"] == pytest.approx(cov, abs=1e-15)
    blocks = sel.assign(obs=obs).groupby("block")[["obs", "M1", "M0", "Zero"]].mean()
    assert saved["n_blocks"] == len(blocks) == 53
    for model in ("M1", "M0", "Zero"):
        mine = _independent_metrics(blocks.obs.to_numpy(), blocks[model].to_numpy())
        assert saved["block"][model]["mae"] == pytest.approx(mine["mae"], rel=1e-10)


def test_txy_headline_is_no_skill_against_no_change(txy):
    """The frozen TXY-3.0 result the documentation reports: edge_loss_v1 is worse than Zero on cell MAE at both
    endpoints (90% block-bootstrap skill interval below 0 for 2018), and not distinguishable from the DWH mean."""
    _, results, _ = txy
    for year in ("2018", "2016"):
        m = results[year]["metrics"]
        assert m["cell"]["M1"]["mae"] > m["cell"]["Zero"]["mae"]
        ci = m["cell_bootstrap_90"]["skill_vs_M0"]
        assert ci["lower"] < 0 < ci["upper"]
    assert results["2018"]["metrics"]["cell_bootstrap_90"]["skill_vs_Zero"]["upper"] < 0


def test_chem_v3_is_a_single_station_non_inferential_record():
    rec = json.loads((CHEM / "evthd_results.json").read_text(encoding="utf-8"))
    text = json.dumps(rec)
    scored = pd.read_csv(CHEM / "evthd_scored_station_dates.csv")
    assert len(scored) == 1
    assert "1989-05-07" in text or "1989-05-07" in scored.to_csv()


def test_protected_baseline_manifest_matches_committed_files():
    """The manifest was taken on a Windows checkout, so most text files were hashed with CRLF bytes; accept the raw,
    LF or CRLF form. Files under the git-ignored data/raw/ are absent from a clean checkout and are skipped."""
    files = json.loads((TXY / "protected_baseline_sha256.json").read_text(encoding="utf-8"))["files"]
    checked = 0
    for path, digest in files.items():
        p = ROOT / path.replace("\\", "/")
        if path.replace("\\", "/").startswith("data/raw/"):
            continue
        raw = p.read_bytes()
        lf = raw.replace(b"\r\n", b"\n")
        assert digest in {_sha(raw), _sha(lf), _sha(lf.replace(b"\n", b"\r\n"))}, path
        checked += 1
    assert checked >= 130


def test_chemistry_v3_self_test_passes():
    spec = importlib.util.spec_from_file_location("run_external_chem_v3", ROOT / "scripts" / "run_external_chem_v3.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.self_test()


def test_txy_v3_self_test_passes_when_the_imagery_stack_is_installed():
    for name in ("rasterio", "pyproj", "shapely", "pystac_client", "planetary_computer"):
        pytest.importorskip(name)
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("run_txy_edge_v3", ROOT / "scripts" / "run_txy_edge_v3.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.self_test()
