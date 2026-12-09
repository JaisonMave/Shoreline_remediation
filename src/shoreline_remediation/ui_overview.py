"""Overview page (V6.2 Session 5, Task A): a short, map-first orientation for stakeholders. Presentation only.

Everything shown is a plain-language restatement of facts held elsewhere (model registry states, Session 3 regional benchmarks,
Session 4 treatment feasibility). No metric, score or forecast is computed here and there are no controls other than the three
entry buttons, which open the three other areas through `on_navigate` (ui_nav.go).
"""
from __future__ import annotations

from typing import Callable

import streamlit as st

from . import ui_components as C
from . import ui_status as ST

HEADLINE = "Explore shoreline change, plan a response, and see how strong the evidence is."
LEAD = ("This platform shows what could happen to a shoreline after an oil spill, and says plainly how much of it is "
        "measured, validated, or only a research estimate. A location can support a what-if calculation without "
        "supporting a validated forecast.")

# (title, text). Plain statements that restate the registry, the Session 3 regional benchmark and the Session 4 treatment record.
FINDINGS = (
    ("Retreat forecasts are validated in one setting only",
     "Marsh-edge retreat forecasts are validated for Louisiana salt marsh affected by the Deepwater Horizon spill. "
     "Elsewhere they are research estimates, and in Texas assuming no change did better than the model on data already opened."),
    ("Contaminant decline is validated for one dataset",
     "Soil PAH decline is validated for Deepwater Horizon stations only. Vegetation recovery is experimental."),
    ("Treatment benefits are not yet supported",
     "There are not enough independent field studies to estimate what any treatment achieves, so no treatment-effect "
     "estimate is shown. Screening notes which options to avoid; it is not a ranking."),
    ("Each place is checked before a forecast is shown",
     "Mapped points are checked for being the habitat a model represents. That habitat check is separate from, and says "
     "nothing about, how accurate a forecast is."),
)

# (outcome, what it is, [status keys]). Statuses restate the registry: edge_loss_v1 and pah_decline_v1 validated within scope only.
OUTCOMES = (
    ("Shoreline retreat", "How fast the marsh edge moves back, in metres per year.", ("validated", "experimental")),
    ("Vegetation recovery", "How much plant cover returns compared with an unoiled reference.", ("experimental",)),
    ("Contaminant decline", "How quickly oil compounds in soil decline over the years.", ("validated", "experimental")),
)
OUTCOME_NOTE = {"Shoreline retreat": "Validated in Louisiana salt marsh (Deepwater Horizon scope); experimental or extrapolated elsewhere.",
                "Vegetation recovery": "Experimental everywhere.",
                "Contaminant decline": "Validated for Deepwater Horizon soil PAH within scope; experimental elsewhere."}

# (card key, destination page id, title, text, button label)
ENTRY_CARDS = (
    ("explore", "landing", "Explore Shorelines",
     "One map of Louisiana marsh, Texas, Grand Bay and other study locations. Click any shoreline to calculate a what-if scenario.",
     "Open the map"),
    ("advisor", "site", "Remediation Advisor",
     "Assess a Louisiana marsh, rocky or mangrove site against the evidence. It can also say the evidence is insufficient.",
     "Assess a site"),
    ("evidence", "evidence", "Evidence & Confidence",
     "What each model predicts, where it was tested, how it compares with the simplest baseline, and what is unknown.",
     "Check the evidence"),
)

_CSS = """<style>
.sr-ov-hero{background:linear-gradient(120deg,var(--sr-secondary-background),color-mix(in srgb,var(--sr-secondary-background) 70%,var(--sr-teal)));
  border:1px solid var(--sr-border);border-radius:var(--sr-radius);padding:1.4rem 1.5rem;margin:.2rem 0 1rem 0;}
.sr-ov-hero h1{font-size:clamp(1.5rem,3.2vw,2.3rem);line-height:1.15;letter-spacing:-.02em;margin:0 0 .5rem 0;padding:0;max-width:30ch;color:var(--sr-text);}
.sr-ov-hero p{margin:0;max-width:75ch;color:var(--sr-text-secondary);font-size:1rem;line-height:1.5;}
.sr-ov-h{font-size:1.05rem;font-weight:700;margin:1.2rem 0 .5rem 0;color:var(--sr-text);}
.sr-ov-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:.8rem;}
.sr-ov-card{background:var(--sr-card);border:1px solid var(--sr-border);border-radius:var(--sr-radius);padding:.85rem 1rem;}
.sr-ov-card b{display:block;color:var(--sr-text);margin-bottom:.25rem;}
.sr-ov-card p{margin:.2rem 0 0 0;color:var(--sr-text-secondary);font-size:.88rem;line-height:1.45;}
.sr-ov-pills{display:flex;flex-wrap:wrap;gap:.3rem;margin:.35rem 0 .2rem 0;}
[class*="st-key-sr_ov_entry_"]{background:var(--sr-card);border:1px solid var(--sr-border);border-radius:var(--sr-radius);padding:1rem 1.1rem;}
.st-key-sr_ov_entry_explore{border:1.5px solid var(--sr-teal);box-shadow:var(--sr-shadow);}
[class*="st-key-sr_ov_entry_"] h3{margin:0 0 .3rem 0;padding:0;font-size:1.1rem;}
[class*="st-key-sr_ov_entry_"] p{color:var(--sr-text-secondary);font-size:.9rem;line-height:1.45;}
[class*="st-key-sr_ov_entry_"] button{min-height:44px;}
</style>"""


def legend_markdown() -> str:
    """Markdown for the two legends (scientific status of a value; habitat quality of a point), from ui_status."""
    out, scale = [], None
    for row in ST.legend_rows():
        if row["scale"] != scale:
            scale = row["scale"]
            out.append(f"**{scale}**")
        out.append(f"- **{row['label']}**: {row['meaning']}")
    return "\n".join(out)


def render_overview(on_navigate: Callable[[str], None]) -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
    st.markdown(f'<div class="sr-ov-hero"><h1>{HEADLINE}</h1><p>{LEAD}</p></div>', unsafe_allow_html=True)

    st.markdown('<div class="sr-ov-h">Where to start</div>', unsafe_allow_html=True)
    for col, (key, page, title, text, label) in zip(st.columns(len(ENTRY_CARDS), gap="small"), ENTRY_CARDS):
        with col.container(key=f"sr_ov_entry_{key}"):
            st.markdown(f"### {title}")
            st.markdown(text)
            st.button(label, key=f"sr_ov_go_{key}", on_click=on_navigate, args=(page,), type="primary" if key == "explore" else "secondary",
                      width="stretch", icon=":material/arrow_forward:")

    st.markdown('<div class="sr-ov-h">What we can and cannot say today</div>', unsafe_allow_html=True)
    st.markdown('<div class="sr-ov-grid">' + "".join(
        f'<div class="sr-ov-card"><b>{t}</b><p>{x}</p></div>' for t, x in FINDINGS) + "</div>", unsafe_allow_html=True)

    st.markdown('<div class="sr-ov-h">Three outcomes, each with its own status</div>', unsafe_allow_html=True)
    st.markdown('<div class="sr-ov-grid">' + "".join(
        f'<div class="sr-ov-card"><b>{name}</b><div class="sr-ov-pills">{"".join(ST.pill_html(k) for k in keys)}</div>'
        f'<p>{what} {OUTCOME_NOTE[name]}</p></div>' for name, what, keys in OUTCOMES) + "</div>", unsafe_allow_html=True)
    st.caption("Each outcome is modelled separately. Nothing here links one outcome's result to another.")

    with st.expander("What the status labels mean"):
        st.markdown(legend_markdown())
