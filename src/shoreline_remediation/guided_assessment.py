"""V8.2 WP02: guided-assessment progress for the Remediation Advisor (no Streamlit; reads, never recomputes).

Seven steps, from the current run request (`req`, built by site_view's run-request functions), the last run record
(`rec`) and the DecisionReport of that run (`report`):

  1 Location  2 Habitat  3 Oil and oiling  4 Intervention screening  5 Recovery  6 Report  7 Monitoring

Each step has a state (done / attention / pending / not_applicable) and, for inputs, a provenance key from
ui_status.STATUS:

- observed: from a site record (SCAT, ESI);
- hypothetical: entered or chosen by the user;
- insufficient: missing or not given.

A missing essential input is shown as attention and never filled in. Counts come from advisor_view, which reads the
pipeline's own categories.
"""
from __future__ import annotations

from dataclasses import dataclass

from src.shoreline_remediation import advisor_view as AV
from src.shoreline_remediation import ui_evidence as E

DONE, ATTENTION, PENDING, NA = "done", "attention", "pending", "not_applicable"
STATES = (DONE, ATTENTION, PENDING, NA)
STEP_NAMES = ("Location", "Habitat", "Oil and oiling", "Intervention screening", "Recovery", "Report", "Monitoring")
OILING_NOT_GIVEN_TEXT = ("Oiling class not given: the pipeline assumes no oil, the PAH row is outside the validated scope, "
                         "and nothing is filled in for you.")


@dataclass(frozen=True)
class Step:
    name: str
    state: str
    detail: str
    provenance: str | None = None      # ui_status.STATUS key for an input step, else None


def _crumb(req: dict | None) -> dict:
    return dict((req or {}).get("crumb") or {})


def input_steps(req: dict | None, report=None) -> list:
    """Steps 1–3 from the current request (and, for oiling, the report's oiling basis when a run exists)."""
    c = _crumb(req)
    if not req:
        return [Step(n, PENDING, "Not chosen yet.") for n in STEP_NAMES[:3]]
    from_record = bool(c.get("cell"))
    place = c.get("place") or "not stated"
    loc = Step("Location", DONE, place + (" (mapped cell record)" if from_record else " (no site record)"),
               "observed" if from_record else "hypothetical")
    hab = Step("Habitat", DONE, c.get("shoreline") or (req.get("habitat_label") or "not stated"),
               "observed" if from_record else "hypothetical")
    oil, oiling = str(c.get("oil") or ""), str(c.get("oiling") or "")
    basis = str((E.field(report, "characterisation", {}) or {}).get("oiling_basis") or "") if report is not None else ""
    if "not an input" in oiling and "not an input" in oil:
        oo = Step("Oil and oiling", NA, "Not inputs for this habitat (the evidence is from one documented spill).", None)
    elif basis.startswith("oiling NOT GIVEN"):
        oo = Step("Oil and oiling", ATTENTION, f"{oil}. {OILING_NOT_GIVEN_TEXT}", "insufficient")
    elif "(record)" in oiling:
        oo = Step("Oil and oiling", DONE, f"{oil} (your choice). {oiling} from the SCAT survey record.", "observed")
    elif oiling:
        oo = Step("Oil and oiling", DONE, f"{oil}. {oiling} by you.", "hypothetical")
    else:
        oo = Step("Oil and oiling", ATTENTION, "Oiling not stated.", "insufficient")
    return [loc, hab, oo]


def output_steps(report, stale: bool) -> list:
    """Steps 4–7 from the last run's report. `stale` = the inputs changed since that run."""
    if report is None:
        return [Step(n, PENDING, "Run the assessment.") for n in STEP_NAMES[3:]]
    natural, eligible, excluded = AV.option_groups(report)
    n_elig = sum(len(items) for _, _, items in eligible)
    n_excl = len(excluded[2]) if excluded else 0
    state = ATTENTION if stale else DONE
    note = " The inputs changed since this run: run again to update." if stale else ""
    screening = Step("Intervention screening", state,
                     f"{n_elig} option(s) not ruled out, {n_excl} excluded; natural recovery is the reference. "
                     "Eligible is not effective." + note)
    tier = str(E.field(report, "scope_tier", "") or "not stated")
    recovery = Step("Recovery", state, f"Per-endpoint trajectories with their own status below (scope tier: {tier})." + note)
    report_step = Step("Report", state, "Download the assessment record (HTML, JSON, CSV) under the results." + note)
    codes = [n for _, _, items in eligible for n, _ in items] + [n for n, _ in (excluded[2] if excluded else [])]
    n_mon = len(AV.monitoring_items(natural, report, codes, AV.esi_code(report)) or [])
    monitoring = Step("Monitoring", state, f"{n_mon} monitoring consideration(s) for research follow-up; not operational "
                                           "requirements." + note)
    return [screening, recovery, report_step, monitoring]


def progress(req: dict | None, rec: dict | None, report=None) -> list:
    """All seven steps. `report` belongs to `rec`; it is used only when `rec` is the run of the same habitat as `req`."""
    same = bool(rec) and bool(req) and rec.get("habitat") == req.get("habitat")
    rep = report if same else None
    stale = same and rec.get("spec") != req.get("spec")
    return input_steps(req, rep if not stale else None) + output_steps(rep, stale)


def summary(steps: list) -> str:
    done = sum(s.state in (DONE, NA) for s in steps)
    att = sum(s.state == ATTENTION for s in steps)
    return f"{done} of {len(steps)} steps complete" + (f"; {att} need attention" if att else "")
