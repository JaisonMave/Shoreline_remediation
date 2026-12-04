"""Scenario Studio: the "Any shoreline point" mode of the Map & Studio page. Presentation only.

The page is the click-anywhere quick scenario (ui_scenario_quick): one hypothetical point, habitat-level Evidence Assessment
screening beside hypothetical trajectories, up to three treatment options, assumption ranges, three outcomes side by side and
HTML/JSON/CSV downloads. The multi-point workspace editor UI was removed; the scenario_studio package (workspace contract,
editor operations, analysis, report and the command-line replay) is unchanged and still replays any downloaded workspace.

This module keeps the page header and the display text shared with ui_scenario_quick. Nothing is calculated here, and the
Evidence Assessment pathway is reached only through its own page button.
"""
from __future__ import annotations

import streamlit as st

from src.shoreline_remediation import ui_components as C
from src.shoreline_remediation.scenario_studio import equations as EQ

STATUS_LABELS = {"calculated": "Calculated", "missing_inputs": "Missing inputs", "endpoint_not_implemented": "Endpoint not implemented",
                 "unknown_scenario": "Unknown scenario", "calculation_error": "Calculation error",
                 "domain_error": "Outside the equation's domain"}
PARAM_TEXT = {
    "initial_cumulative_retreat": ("Initial shoreline offset (m)",
                                   "Cumulative landward retreat of this point's own reference line on the start date. "
                                   "Usually 0: the trajectory is measured from where the shoreline is on that date."),
    "retreat_rate": ("Reference retreat rate (m/yr)",
                     "Constant rate of the user-defined no-intervention reference. Positive = landward retreat; "
                     "negative = assumed seaward advance."),
    "rate_change": ("Assumed rate change during the intervention (m/yr)",
                    "Signed change to the reference rate while the intervention is in effect. Negative = slower retreat. "
                    "This is your assumption, not a measured treatment effect. 0 draws identical arms."),
    "background_rate": ("Long-run retreat rate (m/yr)",
                        "Retreat rate the reference settles to once the extra early retreat has faded. Positive = landward."),
    "excess_rate": ("Extra retreat rate at the start (m/yr)",
                    "Additional retreat rate on the start date (for example faster erosion just after oiling). It halves "
                    "every half-life; 0 gives a constant rate."),
    "excess_half_life": ("Half-life of the extra retreat (years)", "Time for the extra retreat rate to halve. Above 0."),
    "target_cover": ("Target vegetation cover (%)", "Cover the reference recovers towards; above the initial cover."),
    "recovery_rate": ("Recovery rate (per year)",
                      "Logistic rate of the reference: larger is faster. 0 means no recovery."),
    "recovery_rate_change": ("Assumed recovery-rate change during the intervention (per year)",
                             "Signed change to the recovery rate while the intervention acts. Positive = faster recovery. "
                             "This is your assumption, not a measured effect."),
    "initial_cover": ("Initial vegetation cover (%)", "Total vegetation cover on the start date, 0-100 % of ground area."),
    "peak_change": ("Assumed peak change (percentage points)",
                    "Signed change at the peak date in percentage points: 40 % + 10 points = 50 % (not 44 %). It rises from "
                    "the effect start, falls back to 0 at the effect end, and is your assumption, not a measured effect."),
    "initial_concentration": ("Initial concentration ({unit})",
                              "Concentration of the stated analyte, matrix, depth and mass basis on the start date."),
    "background": ("Background concentration ({unit})",
                   "The level the reference approaches. 0 <= background <= initial concentration."),
    "half_life": ("Half-life of the excess above background (years)",
                  "Time for the excess to halve under the reference. Must be greater than 0: choose 'No decay' in the "
                  "scenario settings instead of entering 0."),
    "reduction_fraction": ("Assumed reduction of the excess (fraction 0-1)",
                           "Fraction of the excess above background removed instantly on the event date: 0 = none, 1 = down "
                           "to background. Your assumption, not a demonstrated treatment effect."),
}


def _axis_title(s, unit: str) -> str:
    if s.endpoint == EQ.COVER_ENDPOINT:
        return "Total vegetation cover (%)"
    if s.endpoint == EQ.CONC_ENDPOINT:
        md = s.metadata or {}
        return f"Concentration ({unit}, {md.get('mass_basis') or '?'})"          # analyte and depth are in the heading
    return "Cumulative retreat (m)"


DESCRIPTION = ("Click any shoreline point, or type its coordinates, to explore a hypothetical scenario there: editable starter "
               "assumptions, up to three treatment options against a no-intervention reference, and three outcomes side "
               "by side. Evidence is optional.")
HYPOTHETICAL_NOTE = ("Every number on this page is a hypothetical calculation that holds only if your stated assumptions hold. "
                     "It is not an observation, a forecast, a validated prediction or a treatment recommendation.")


def render_studio(on_navigate) -> None:
    C.section_header("Scenario Studio", kicker="Hypothetical scenarios", anchor="studio", description=DESCRIPTION)
    st.info(HYPOTHETICAL_NOTE, icon=":material/science:", title="Hypothetical scenario workspace")
    with st.container(horizontal=True, vertical_alignment="center"):
        st.button("Open Evidence Assessment", key="ss_nav_assessment", on_click=on_navigate, args=("site",),
                  icon=":material/fact_check:", help="Evidence-led screening and scoped recommendations (a separate workflow)")
        st.caption("Evidence Assessment is a separate workflow with its own screening and scope. Nothing here changes it.")
    from src.shoreline_remediation import ui_scenario_quick
    ui_scenario_quick.render_quick(on_navigate)
