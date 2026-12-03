"""Page navigation and brand header for the dashboard (V5.1 Session 2 Stage 3; V5.4 shell; V6 Session 1). No page config
here, so tests can import it.

One source of truth: st.session_state["page"] is the key of the navigation widget. The page is mirrored into the URL query
string (?page=...) so a browser reload stays on the same page.

V6 Session 1 merged the Map and Scenario Studio pages into one map-led workspace ("landing") with a spatial-mode switch
(st.session_state[MAP_VIEW_KEY]). The former "studio" page id is a lossless alias: ?page=studio (with any qlat/qlon/qshore
share parameters) and go("studio") open "landing" in Scenario Studio mode, and the address bar keeps ?page=studio while that
mode is shown, so S8.1 share links are unchanged.
"""
from __future__ import annotations

import streamlit as st

# Visible labels are short so the navigation fits beside the brand; the page ids (and ?page= routing) are unchanged.
# "site" stays the Evidence Assessment; Scenario Studio is a mode of "landing" (V6 Session 1).
PAGES = {"landing": "Map & Studio", "site": "Assessment", "evidence": "Evidence", "models": "Models", "legacy": "Research"}
# Full page names, shown in the navigation tooltip (the page headers use them too).
PAGE_TITLES = {"landing": "Map and Scenario Studio (mapped Louisiana marsh, study and benchmark locations, any shoreline point)",
               "site": "Site assessment", "evidence": "Evidence explorer", "models": "Model validation",
               "legacy": "Legacy and research"}
# Spatial mode of the unified map page (the widget lives in ui_intl_cases.render_view_switch, which uses this key).
MAP_VIEW_KEY = "home_view"
STUDIO_VIEW = "studio"
# Former page ids kept as aliases: id -> (page, map view).
PAGE_ALIASES = {"studio": ("landing", STUDIO_VIEW)}
BRAND_NAME = "Shoreline Remediation"
BRAND_TAGLINE = "Scientific decision support for oil spill response"
BRAND_HTML = ('<div class="sr-brand"><svg class="sr-brand-mark" viewBox="0 0 48 48" aria-hidden="true" focusable="false">'
              '<path d="M3 17c5-7 10-7 15 0s10 7 15 0 8-5 12-2" fill="none" stroke="#28B8A5" stroke-width="3.2" stroke-linecap="round"/>'
              '<path d="M3 27c5-7 10-7 15 0s10 7 15 0 8-5 12-2" fill="none" stroke="#4E9BE8" stroke-width="3.2" stroke-linecap="round"/>'
              '<path d="M3 37c5-7 10-7 15 0s10 7 15 0 8-5 12-2" fill="none" stroke="#B6D9CF" stroke-width="3.2" stroke-linecap="round"/>'
              f'</svg><div><div class="sr-brand-name">{BRAND_NAME}</div><div class="sr-brand-tag">{BRAND_TAGLINE}</div></div></div>')
DEFAULT_PAGE = "landing"
PAGE_KEY = "page"


def go(page: str) -> None:
    """Button callback: switch page. An alias ("studio") opens its target page in its map view. Unknown ids are ignored."""
    if page in PAGE_ALIASES:
        target, view = PAGE_ALIASES[page]
        st.session_state[PAGE_KEY] = target
        st.session_state[MAP_VIEW_KEY] = view
    elif page in PAGES:
        st.session_state[PAGE_KEY] = page


def current_page() -> str:
    """The current page id; an alias is resolved and an invalid or missing value is replaced by the default."""
    page = st.session_state.get(PAGE_KEY)
    if isinstance(page, str) and page in PAGE_ALIASES:
        go(page)
        page = st.session_state[PAGE_KEY]
    if page not in PAGES:
        page = DEFAULT_PAGE
        st.session_state[PAGE_KEY] = page
    return page


def url_page(page: str) -> str:
    """The ?page= value for `page`: "studio" while the map page shows Scenario Studio, so share links keep their S8.1 form."""
    for alias, (target, view) in PAGE_ALIASES.items():
        if page == target and st.session_state.get(MAP_VIEW_KEY) == view:
            return alias
    return page


def keep_alive(keys) -> None:
    """Streamlit drops the state of widgets that are not drawn in a run; re-assigning the value keeps it (site selection)."""
    for k in keys:
        if k in st.session_state:
            st.session_state[k] = st.session_state[k]


def render_nav() -> str:
    """Draw the navigation and return the current page id. The first run of a session starts at ?page= when it is valid."""
    if PAGE_KEY not in st.session_state:
        try:
            wanted = st.query_params.get(PAGE_KEY)
        except Exception:
            wanted = None
        if wanted in PAGE_ALIASES:
            go(wanted)
        else:
            st.session_state[PAGE_KEY] = wanted if wanted in PAGES else DEFAULT_PAGE
    current_page()
    with st.container(key="sr_shell"):
        brand, nav = st.columns([5, 6], vertical_alignment="center", gap="small")
        brand.markdown(BRAND_HTML, unsafe_allow_html=True)
        nav.segmented_control("Navigate", list(PAGES), key=PAGE_KEY, format_func=PAGES.get, required=True,
                              label_visibility="collapsed", wrap=True,
                              help="; ".join(f"{PAGES[k]}: {PAGE_TITLES[k]}" for k in PAGES))
    page = current_page()
    try:
        want = url_page(page)
        if st.query_params.get(PAGE_KEY) != want:
            st.query_params[PAGE_KEY] = want
    except Exception:
        pass
    return page
