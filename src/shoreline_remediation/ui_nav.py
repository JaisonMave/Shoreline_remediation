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

# V6.2 Session 5: four stakeholder areas (NAV_ITEMS). Every older page id stays routable: "evidence" and "models" are ONE area
# ("Evidence & Confidence", the nav highlights it for either id) and "legacy" is reached from inside that area.
# "site" stays the Evidence Assessment; Scenario Studio is a mode of "landing" (V6 Session 1).
NAV_ITEMS = {"overview": "Overview", "landing": "Explore Shorelines", "site": "Remediation Advisor", "evidence": "Evidence & Confidence"}
# Every routable page id -> its label (areas share the label of the nav item that contains them).
PAGES = {"overview": "Overview", "landing": "Explore Shorelines", "site": "Remediation Advisor", "evidence": "Evidence & Confidence",
         "models": "Evidence & Confidence", "legacy": "Research and historical comparisons"}
# V8.3 WP11: secondary routable pages that are not in PAGES (the PAGES contract is pinned by tests). Reached from Evidence & Confidence.
SECONDARY_PAGES = {"validation_v8_3": "Model validation (V8.3)"}
# Pages that are shown under another nav item.
NAV_GROUP = {"models": "evidence", "legacy": "evidence", "validation_v8_3": "evidence"}
# Full page names, shown in the navigation tooltip (the page headers use them too).
PAGE_TITLES = {"overview": "What this platform does, what is validated and where to start",
               "landing": "Explore shorelines: one map of mapped Louisiana marsh, study and benchmark locations, and any shoreline point (Scenario Studio)",
               "site": "Remediation Advisor: evidence-based site assessment",
               "evidence": "Evidence explorer", "models": "Model validation",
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
PAGE_KEY = "page"          # the navigation widget: always one of NAV_ITEMS (so models and legacy are shown as "evidence")
SUBPAGE_KEY = "sr_subpage"  # "models" or "legacy" while Evidence & Confidence shows that sub-page, else absent


def _open(page: str) -> None:
    """Set the navigation widget and sub-page state for any routable id (no alias handling)."""
    if page in NAV_GROUP:
        st.session_state[PAGE_KEY] = NAV_GROUP[page]
        st.session_state[SUBPAGE_KEY] = page
    else:
        st.session_state[PAGE_KEY] = page
        st.session_state.pop(SUBPAGE_KEY, None)


def go(page: str) -> None:
    """Button callback: switch page. An alias ("studio") opens its target page in its map view. Unknown ids are ignored."""
    if page in PAGE_ALIASES:
        target, view = PAGE_ALIASES[page]
        _open(target)
        st.session_state[MAP_VIEW_KEY] = view
    elif page in PAGES or page in SECONDARY_PAGES:
        _open(page)


def nav_item(page: str) -> str:
    """The navigation item that is highlighted for `page` (models and legacy belong to Evidence & Confidence)."""
    return NAV_GROUP.get(page, page)


def _nav_changed() -> None:
    """The nav widget changed: leave any Evidence & Confidence sub-page."""
    st.session_state.pop(SUBPAGE_KEY, None)


def current_page() -> str:
    """The current page id ("models" and "legacy" are sub-pages of the "evidence" nav item). An alias is resolved and an
    invalid or missing value is replaced by the default."""
    page = st.session_state.get(PAGE_KEY)
    if isinstance(page, str) and (page in PAGE_ALIASES or page in NAV_GROUP):
        go(page)
        page = st.session_state[PAGE_KEY]
    if page not in NAV_ITEMS:
        page = DEFAULT_PAGE
        _open(page)
    sub = st.session_state.get(SUBPAGE_KEY)
    if sub is not None and NAV_GROUP.get(sub) != page:
        st.session_state.pop(SUBPAGE_KEY, None)
        sub = None
    return sub or page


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


NAV_CSS = """<style>
.st-key-page{margin-left:auto;width:100%;}
.st-key-page [data-testid="stButtonGroup"]{flex-wrap:wrap;justify-content:flex-end;}
.st-key-page button{min-height:44px;}
.st-key-page button[aria-checked="true"],.st-key-page button[aria-pressed="true"]{background:color-mix(in srgb,var(--sr-teal) 22%,transparent);
  border-color:var(--sr-teal);color:var(--sr-highlight);font-weight:700;}
@media (max-width:640px){
  .st-key-page [data-testid="stButtonGroup"]{display:block;}
  .st-key-page [data-testid="stButtonGroup"]>div:has(>button){display:grid;grid-template-columns:1fr 1fr;gap:.3rem;width:100%;}
  .st-key-page button{width:100%;min-height:44px;padding:.25rem .4rem;font-size:.86rem;line-height:1.2;white-space:normal;}
}
</style>"""


def render_nav() -> str:
    """Draw the navigation and return the current page id. The first run of a session starts at ?page= when it is valid."""
    if PAGE_KEY not in st.session_state:
        try:
            wanted = st.query_params.get(PAGE_KEY)
        except Exception:
            wanted = None
        go(wanted if wanted in PAGES or wanted in SECONDARY_PAGES or wanted in PAGE_ALIASES else DEFAULT_PAGE)
    current_page()
    st.markdown(NAV_CSS, unsafe_allow_html=True)
    with st.container(key="sr_shell"):
        brand, nav = st.columns([4, 7], vertical_alignment="center", gap="small")
        brand.markdown(BRAND_HTML, unsafe_allow_html=True)
        nav.segmented_control("Navigate", list(NAV_ITEMS), key=PAGE_KEY, format_func=NAV_ITEMS.get, required=True,
                              label_visibility="collapsed", on_change=_nav_changed, width="stretch",
                              help="; ".join(f"{NAV_ITEMS[k]}: {PAGE_TITLES[k]}" for k in NAV_ITEMS))
    page = current_page()
    try:
        want = url_page(page)
        if st.query_params.get(PAGE_KEY) != want:
            st.query_params[PAGE_KEY] = want
    except Exception:
        pass
    return page
