"""Click-anywhere map for the Scenario Studio quick view (S8). Presentation only.

Why a custom component: st.pydeck_chart's selection reports only the objects that were clicked, never the coordinate of a click
on empty map, so it cannot place a new point anywhere. This is a small Streamlit Components v2 element: a slippy map of
OpenStreetMap standard raster tiles (TILE_URL), darkened with a CSS filter to match the palette, drawn with plain JavaScript,
with no third-party script and no new Python dependency. Carto's raster tiles (used before 28 Nov 2026 in this design) now
return an "API key required" image; the app's pydeck maps use Carto's vector style, which a plain image map cannot draw.
OpenStreetMap's tile usage policy allows light interactive use with attribution; a heavy or public deployment should set
TILE_URL to its own or a contracted tile service. Drag to pan, scroll or use the +/- buttons to zoom, click to place the point. The arrow keys pan
and Enter places the point at the map centre, so it also works from the keyboard.

If the tiles cannot load (offline, blocked network), the map still shows a coordinate grid and clicks still return
coordinates; the coordinate inputs on the page are the always-available alternative.

The component returns one trigger, `click` = {"lat", "lon"}, for the rerun the click starts. Nothing here creates a site,
an observation or a scope status.
"""
from __future__ import annotations

from typing import Callable

import streamlit as st

_HTML = """
<div class="cm-wrap" tabindex="0" role="application"
     aria-label="Map. Drag to pan, scroll to zoom, click to place a hypothetical point. Arrow keys pan, plus and minus zoom, Enter places the point at the centre.">
  <div class="cm-tiles"></div>
  <div class="cm-grid"></div>
  <div class="cm-marker" hidden><span></span></div>
  <div class="cm-cross" aria-hidden="true"></div>
  <div class="cm-zoom"><button type="button" class="cm-in" aria-label="Zoom in">+</button>
       <button type="button" class="cm-out" aria-label="Zoom out">&minus;</button></div>
  <div class="cm-hint">Click anywhere on a shoreline to place a hypothetical point</div>
  <div class="cm-coord" aria-live="polite"></div>
  <div class="cm-attr">&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors</div>
</div>
"""

_CSS = """
.cm-wrap { position: relative; overflow: hidden; width: 100%; height: var(--cm-height, 460px); background: #111A29;
  border-radius: 10px; border: 1px solid rgba(166,178,194,.25); cursor: crosshair; touch-action: none; user-select: none;
  outline: none; font-family: var(--st-font, sans-serif); }
.cm-wrap:focus-visible { box-shadow: 0 0 0 2px #28B8A5; }
.cm-wrap.cm-drag { cursor: grabbing; }
.cm-tiles, .cm-grid { position: absolute; inset: 0; }
.cm-tiles img { position: absolute; width: 256px; height: 256px; pointer-events: none;
  filter: invert(1) hue-rotate(180deg) brightness(.78) contrast(.92) saturate(.55); }
.cm-grid { pointer-events: none; }
.cm-grid .gl { position: absolute; background: rgba(166,178,194,.16); }
.cm-grid .gt { position: absolute; color: #A6B2C2; font-size: 10px; opacity: .7; }
.cm-marker { position: absolute; width: 0; height: 0; pointer-events: none; }
.cm-marker span { position: absolute; left: -9px; top: -9px; width: 14px; height: 14px; border-radius: 50%;
  background: #28B8A5; border: 2px solid #F4F7FA; box-shadow: 0 0 0 6px rgba(40,184,165,.28); }
.cm-cross { position: absolute; left: 50%; top: 50%; width: 14px; height: 14px; margin: -7px 0 0 -7px; pointer-events: none;
  display: none; border: 1px dashed #B6D9CF; border-radius: 50%; }
.cm-wrap:focus-visible .cm-cross { display: block; }
.cm-zoom { position: absolute; right: 10px; top: 10px; display: flex; flex-direction: column; gap: 4px; }
.cm-zoom button { width: 32px; height: 32px; border-radius: 6px; border: 1px solid rgba(166,178,194,.35); background: #182438;
  color: #F4F7FA; font-size: 18px; line-height: 1; cursor: pointer; }
.cm-zoom button:hover { border-color: #28B8A5; }
.cm-hint { position: absolute; left: 10px; top: 10px; padding: 4px 8px; border-radius: 6px; background: rgba(8,13,23,.82);
  color: #F4F7FA; font-size: 12px; pointer-events: none; max-width: calc(100% - 70px); }
.cm-coord { position: absolute; left: 10px; bottom: 22px; padding: 3px 7px; border-radius: 6px; background: rgba(8,13,23,.82);
  color: #B6D9CF; font-size: 11px; pointer-events: none; }
.cm-attr { position: absolute; right: 4px; bottom: 2px; color: #A6B2C2; font-size: 9px; background: rgba(8,13,23,.6);
  padding: 0 4px; }
.cm-attr a { color: #B6D9CF; }
"""

_JS = """
const STATE = new WeakMap();
const TILE = 256, MINZ = 2, MAXZ = 18;

function clampLat(lat) { return Math.max(-85.05, Math.min(85.05, lat)); }
function wrapLon(lon) { let x = ((lon + 180) % 360 + 360) % 360 - 180; return x; }
function project(lat, lon, z) {
  const n = TILE * Math.pow(2, z), s = Math.sin(clampLat(lat) * Math.PI / 180);
  return [(lon + 180) / 360 * n, (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n];
}
function unproject(x, y, z) {
  const n = TILE * Math.pow(2, z);
  const lon = x / n * 360 - 180;
  const lat = Math.atan(Math.sinh(Math.PI * (1 - 2 * y / n))) * 180 / Math.PI;
  return [lat, lon];
}

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const wrap = parentElement.querySelector(".cm-wrap");
  if (!wrap) return;
  const tiles = wrap.querySelector(".cm-tiles"), grid = wrap.querySelector(".cm-grid");
  const marker = wrap.querySelector(".cm-marker"), coord = wrap.querySelector(".cm-coord");
  wrap.style.setProperty("--cm-height", (data && data.height ? data.height : 460) + "px");

  let st = STATE.get(parentElement);
  if (!st) {
    st = { lat: data.lat, lon: data.lon, z: data.zoom, rev: data.view_rev, imgs: new Map() };
    STATE.set(parentElement, st);
  } else if (st.rev !== data.view_rev) {          // the page asked to recentre (jump to region, typed coordinates)
    st.lat = data.lat; st.lon = data.lon; st.z = data.zoom; st.rev = data.view_rev;
  }
  st.selected = data.selected || null;

  function size() { return [wrap.clientWidth || 600, wrap.clientHeight || 460]; }
  function pointToLatLon(px, py) {
    const [w, h] = size(), [cx, cy] = project(st.lat, st.lon, st.z);
    const [lat, lon] = unproject(cx + px - w / 2, cy + py - h / 2, st.z);
    return [clampLat(lat), wrapLon(lon)];
  }
  function draw() {
    const [w, h] = size(), z = st.z, n = Math.pow(2, z);
    const [cx, cy] = project(st.lat, st.lon, z);
    const x0 = cx - w / 2, y0 = cy - h / 2;
    const seen = new Set();
    for (let ty = Math.floor(y0 / TILE); ty <= Math.floor((y0 + h) / TILE); ty++) {
      if (ty < 0 || ty >= n) continue;
      for (let tx = Math.floor(x0 / TILE); tx <= Math.floor((x0 + w) / TILE); tx++) {
        const wx = ((tx % n) + n) % n, id = z + "/" + tx + "/" + ty;
        seen.add(id);
        let img = st.imgs.get(id);
        if (!img) {
          img = document.createElement("img");
          img.alt = "";
          img.onerror = () => { img.style.visibility = "hidden"; };
          img.src = data.tile_url.replace("{z}", z).replace("{x}", wx).replace("{y}", ty);
          st.imgs.set(id, img);
          tiles.appendChild(img);
        }
        img.style.left = Math.round(tx * TILE - x0) + "px";
        img.style.top = Math.round(ty * TILE - y0) + "px";
      }
    }
    for (const [id, img] of st.imgs) { if (!seen.has(id)) { img.remove(); st.imgs.delete(id); } }
    // coordinate grid: visible when tiles fail, faint otherwise
    const step = z <= 3 ? 30 : z <= 5 ? 10 : z <= 7 ? 2 : z <= 9 ? 0.5 : z <= 11 ? 0.1 : 0.02;
    let html = "";
    const [latTop, lonLeft] = unproject(x0, y0, z), [latBot, lonRight] = unproject(x0 + w, y0 + h, z);
    for (let lo = Math.ceil(lonLeft / step) * step; lo <= lonRight; lo += step) {
      const x = project(0, lo, z)[0] - x0;
      html += '<div class="gl" style="left:' + x.toFixed(1) + 'px;top:0;width:1px;height:100%"></div>' +
              '<div class="gt" style="left:' + (x + 2).toFixed(1) + 'px;bottom:2px">' + (+wrapLon(lo).toFixed(2)) + '°</div>';
    }
    for (let la = Math.ceil(latBot / step) * step; la <= latTop; la += step) {
      const y = project(la, 0, z)[1] - y0;
      html += '<div class="gl" style="top:' + y.toFixed(1) + 'px;left:0;height:1px;width:100%"></div>' +
              '<div class="gt" style="top:' + (y + 1).toFixed(1) + 'px;right:46px">' + (+la.toFixed(2)) + '°</div>';
    }
    grid.innerHTML = html;
    if (st.selected) {
      let [mx, my] = project(st.selected.lat, st.selected.lon, z);
      const world = TILE * n;                       // nearest copy of the marker across the antimeridian
      while (mx - x0 > world / 2 + w / 2) mx -= world;
      while (x0 - mx > world / 2 - w / 2) mx += world;
      marker.hidden = false;
      marker.style.left = (mx - x0) + "px"; marker.style.top = (my - y0) + "px";
    } else { marker.hidden = true; }
    coord.textContent = "Centre " + st.lat.toFixed(4) + ", " + wrapLon(st.lon).toFixed(4) + " · zoom " + z;
  }
  function zoomAt(dz, px, py) {
    const nz = Math.max(MINZ, Math.min(MAXZ, st.z + dz));
    if (nz === st.z) return;
    const [w, h] = size();
    if (px === undefined) { px = w / 2; py = h / 2; }
    const [lat, lon] = pointToLatLon(px, py);            // keep the point under the pointer fixed
    const [ax, ay] = project(lat, lon, nz);
    const [clat, clon] = unproject(ax - (px - w / 2), ay - (py - h / 2), nz);
    st.z = nz; st.lat = clampLat(clat); st.lon = clon;
    draw();
  }
  function pan(dx, dy) {
    const [cx, cy] = project(st.lat, st.lon, st.z);
    const [lat, lon] = unproject(cx + dx, cy + dy, st.z);
    st.lat = clampLat(lat); st.lon = lon;
    draw();
  }
  function place(lat, lon) {
    st.selected = { lat: lat, lon: lon };
    draw();
    setTriggerValue("click", { lat: +lat.toFixed(6), lon: +wrapLon(lon).toFixed(6) });
  }

  let drag = null;
  wrap.onpointerdown = (e) => {
    if (e.target.closest(".cm-zoom, .cm-attr")) return;
    drag = { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, moved: false };
    wrap.setPointerCapture(e.pointerId);
  };
  wrap.onpointermove = (e) => {
    if (!drag) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (Math.abs(e.clientX - drag.sx) + Math.abs(e.clientY - drag.sy) > 5) { drag.moved = true; wrap.classList.add("cm-drag"); }
    if (drag.moved) { pan(-dx, -dy); drag.x = e.clientX; drag.y = e.clientY; }
  };
  wrap.onpointerup = (e) => {
    if (!drag) return;
    const moved = drag.moved;
    drag = null; wrap.classList.remove("cm-drag");
    if (!moved) {
      const r = wrap.getBoundingClientRect();
      const [lat, lon] = pointToLatLon(e.clientX - r.left, e.clientY - r.top);
      place(lat, lon);
    }
  };
  wrap.onpointercancel = () => { drag = null; wrap.classList.remove("cm-drag"); };
  wrap.onwheel = (e) => {
    e.preventDefault();
    const r = wrap.getBoundingClientRect();
    zoomAt(e.deltaY < 0 ? 1 : -1, e.clientX - r.left, e.clientY - r.top);
  };
  wrap.ondblclick = (e) => e.preventDefault();
  wrap.querySelector(".cm-in").onclick = (e) => { e.stopPropagation(); zoomAt(1); };
  wrap.querySelector(".cm-out").onclick = (e) => { e.stopPropagation(); zoomAt(-1); };
  wrap.onkeydown = (e) => {
    const k = e.key, step = 80;
    if (k === "ArrowLeft") pan(-step, 0); else if (k === "ArrowRight") pan(step, 0);
    else if (k === "ArrowUp") pan(0, -step); else if (k === "ArrowDown") pan(0, step);
    else if (k === "+" || k === "=") zoomAt(1); else if (k === "-" || k === "_") zoomAt(-1);
    else if (k === "Enter" || k === " ") place(st.lat, st.lon);
    else return;
    e.preventDefault();
  };
  if (!st.ro) {
    st.ro = new ResizeObserver(() => draw());
    st.ro.observe(wrap);
  }
  draw();
  return () => { if (st.ro) { st.ro.disconnect(); st.ro = null; } };
}
"""

TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"

_COMPONENT = st.components.v2.component("shoreline_click_map", html=_HTML, css=_CSS, js=_JS)


def click_map(*, center: tuple, zoom: int, selected: tuple | None, view_rev: int, key: str, height: int = 460,
              on_click: Callable[[], None] | None = None):
    """Mount the map. `center` (lat, lon) and `zoom` apply on first mount and whenever `view_rev` changes. `selected` draws the
    placed point. The callback runs on a click; read the coordinate from st.session_state[key].click inside it."""
    data = {"tile_url": TILE_URL, "lat": float(center[0]), "lon": float(center[1]), "zoom": int(zoom), "view_rev": int(view_rev),
            "height": int(height), "selected": None if selected is None else {"lat": float(selected[0]),
                                                                              "lon": float(selected[1])}}
    return _COMPONENT(data=data, key=key, on_click_change=on_click or (lambda: None))


def clicked(key: str) -> tuple | None:
    """(lat, lon) of the click that started this rerun, or None. For use inside the on_click callback."""
    state = st.session_state.get(key)
    value = None
    try:
        value = state.get("click") if hasattr(state, "get") else getattr(state, "click", None)
    except Exception:
        value = None
    if not isinstance(value, dict):
        return None
    try:
        lat, lon = float(value["lat"]), float(value["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    return lat, lon
