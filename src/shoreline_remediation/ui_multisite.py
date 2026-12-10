"""V8.2 WP05: multi-site workspace page (Streamlit, presentation only; logic lives in multisite and site_profile)."""
from __future__ import annotations

import csv
import io
import json

import streamlit as st

from . import multisite as M
from . import site_profile as SP

K_SITES, K_GROUPS = "ms_sites", "ms_groups"
K_BATCH, K_BATCH_FP = "ms_batch_result", "ms_batch_fp"


def _fingerprint(sites: list) -> str:
    return json.dumps(sites, sort_keys=True, default=str)


def _drop_batch() -> None:
    """Discard a batch assessment: its downloads describe a site list that no longer exists."""
    st.session_state.pop(K_BATCH, None)
    st.session_state.pop(K_BATCH_FP, None)
EXAMPLE = "site_id,lat,lon,habitat,label\nbayjimmy_1,29.43598,-89.83912,salt marsh,Barataria cell\n"


def _merge(new: list, replace: bool) -> None:
    cur = [] if replace else list(st.session_state.get(K_SITES, []))
    ids = {s["site_id"] for s in cur}
    added = 0
    for s in new:
        if s["site_id"] in ids:
            continue
        cur.append(s)
        ids.add(s["site_id"])
        added += 1
    if len(cur) > M.MAX_SITES:
        st.error(f"The workspace would hold {len(cur)} sites; the limit is {M.MAX_SITES}. Nothing was added.")
        return
    st.session_state[K_SITES] = cur
    _drop_batch()
    st.success(f"{added} site(s) added; {len(new) - added} skipped as duplicate site_id. Workspace: {len(cur)} site(s).")


def _import_panel() -> None:
    st.markdown("##### Add sites")
    up = st.file_uploader("CSV file (site_id, lat, lon; optional habitat, label)", type=["csv"], key="ms_upload")
    txt = st.text_area("Or paste CSV text", value="", height=110, key="ms_text", placeholder=EXAMPLE)
    replace = st.checkbox("Replace the current workspace instead of adding to it", key="ms_replace")
    if st.button("Import sites", key="ms_import"):
        src = up.getvalue() if up is not None else txt
        res = M.parse_sites_csv(src)
        for e in res.errors:
            st.error(("File: " if e["row"] == 0 else f"Row {e['row']}: ") + e["message"])
        if res.sites:
            _merge(res.sites, replace)
        elif not res.errors:
            st.warning("Nothing to import.")
    with st.expander("Add one site by coordinates"):
        c = st.columns(5)
        sid = c[0].text_input("site_id", key="ms_one_id")
        lat = c[1].text_input("lat", key="ms_one_lat")
        lon = c[2].text_input("lon", key="ms_one_lon")
        hab = c[3].text_input("habitat (optional)", key="ms_one_hab")
        if c[4].button("Add site", key="ms_one_add"):
            buf = io.StringIO()
            w = csv.writer(buf, lineterminator="\n")
            w.writerow(["site_id", "lat", "lon", "habitat"])
            w.writerow([sid, lat, lon, hab])
            res = M.parse_sites_csv(buf.getvalue())
            for e in res.errors:
                st.error(e["message"])
            if res.sites:
                _merge(res.sites, False)


def _group_panel(sites: list) -> None:
    st.markdown("##### Groups")
    groups = st.session_state.setdefault(K_GROUPS, {})
    name = st.text_input("Group name", key="ms_group_name")
    c = st.columns(3)
    if c[0].button("Save workspace as group", key="ms_group_save"):
        try:
            M.group_to_json(name, sites)
            groups[name.strip()] = [dict(s) for s in sites]
            st.success(f"Saved group '{name.strip()}' ({len(sites)} sites) for this session; download it to keep it.")
        except ValueError as e:
            st.error(str(e))
    if groups:
        pick = c[1].selectbox("Saved groups", list(groups), key="ms_group_pick", label_visibility="collapsed")
        if c[2].button("Load group", key="ms_group_load"):
            st.session_state[K_SITES] = [dict(s) for s in groups[pick]]
            _drop_batch()
            st.rerun()
        st.download_button("Download group (JSON)", M.group_to_json(pick, groups[pick]), file_name=f"{pick}.json",
                           mime="application/json", key="ms_group_dl")
    gup = st.file_uploader("Restore a group file (JSON)", type=["json"], key="ms_group_up")
    if gup is not None and st.button("Restore group", key="ms_group_restore"):
        try:
            gname, gsites = M.group_from_json(gup.getvalue())
            groups[gname] = gsites
            st.session_state[K_SITES] = [dict(s) for s in gsites]
            _drop_batch()
            st.rerun()
        except ValueError as e:
            st.error(str(e))


def render_multisite() -> None:
    st.subheader("Multi-site workspace")
    st.caption(f"Up to {M.MAX_SITES} sites. {M.NOT_A_RISK}")
    _import_panel()
    sites = st.session_state.get(K_SITES, [])
    if st.session_state.get(K_BATCH_FP) != _fingerprint(sites):      # stale: made for a different site list
        _drop_batch()
    if not sites:
        st.info("No sites yet. Import a CSV, paste text or add one site above.")
        _group_panel(sites)
        return
    c1, c2 = st.columns([4, 1])
    c1.markdown(f"**{len(sites)} site(s) in the workspace**")
    if c2.button("Clear workspace", key="ms_clear"):
        st.session_state[K_SITES] = []
        _drop_batch()
        st.rerun()
    _group_panel(sites)

    st.markdown("##### Comparison")
    profiles = [M.profile_site(s) for s in sites]
    df = M.compare_sites(sites, profiles)
    st.dataframe(df, width="stretch", hide_index=True)
    st.caption("Applicability: validated_in_scope, experimental_in_scope, extrapolation or abstain (no number). "
               "Empty cells are missing data, not low values. Evidence records are catalogue counts for the habitat "
               "class, not site-specific evidence.")

    st.markdown("##### Export batch assessment")
    n_eng = st.checkbox(f"Run the Evidence Assessment engine where possible (Louisiana SCAT cells only, at most "
                        f"{M.MAX_DECISION_RUNS} sites; otherwise profile and applicability only)", value=False, key="ms_engine")
    if st.button("Build batch assessment", key="ms_batch"):
        with st.spinner("Assessing sites"):
            st.session_state[K_BATCH] = M.batch_assessment(sites, run_engine=n_eng)
            st.session_state[K_BATCH_FP] = _fingerprint(sites)
    b = st.session_state.get(K_BATCH)
    if b:
        st.caption(f"{b['n_sites']} site(s); engine run for {b['n_engine_runs']}. {b['scope_note']}")
        d = st.columns(2)
        d[0].download_button("Download CSV", M.batch_to_csv(b), file_name="batch_assessment.csv", mime="text/csv",
                             key="ms_dl_csv")
        d[1].download_button("Download JSON", M.batch_to_json(b), file_name="batch_assessment.json",
                             mime="application/json", key="ms_dl_json")

    st.markdown("##### Site profiles")
    for s, p in zip(sites, profiles):
        title = f"{s['site_id']}" + (f" - {s['label']}" if s.get("label") else "") + \
                f"  ({p.n_missing} of {p.n_attributes} attributes unavailable)"
        with st.expander(title):
            pf = p.to_frame()
            pf["value"] = pf["value"].map(lambda v: "Unavailable" if v is None else str(v))
            st.dataframe(pf, width="stretch", hide_index=True)
            for mid, a in p.applicability.items():
                why = "; ".join(a["abstain_reasons"] or a["reasons"])
                st.markdown(f"**{mid}**: {a['label']}" + (f" - {why}" if why else ""))
            st.caption(p.note)
