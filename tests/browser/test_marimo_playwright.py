###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The map in a marimo app (``marimo run``), which draws each anywidget inside a shadow root.

The app is ``tests/browser/marimo/map_app.py``: marimo UI elements whose cells change the map from Python. What the
browser shows is read from the SDK's own ``H.Map`` (center, zoom, the markers and polygons on it) and from the pixels
of the map (the magenta heatmap); what Python holds is read from the app's last cell.
"""

import base64
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from playwright.sync_api import expect

from . import offline_network
from .conftest import OFFLINE_KERNEL_DIR, _free_port, _wait_for_http, server_environment
from .test_heatmaps_playwright import MAGENTA_SHARE

pytest.importorskip("marimo")

APP = Path(__file__).resolve().parent / "marimo" / "map_app.py"

# Keeps the H.Map instances the widget calls into: the SDK has no list of its maps, and the widget gives none.
HOOK_MAPS = """
() => {
    if (window.__hereMaps) return;
    window.__hereMaps = new Set();
    const names = ["setCenter", "setZoom", "getCenter", "getZoom", "getViewModel", "addObject", "removeObject", "addLayer"];
    for (const name of names) {
        const original = H.Map.prototype[name];
        H.Map.prototype[name] = function (...args) { window.__hereMaps.add(this); return original.apply(this, args); };
    }
}
"""

# The view of the last map the widget built, as the SDK has it.
MAP_STATE = """
() => {
    const maps = [...(window.__hereMaps || [])];
    const map = maps[maps.length - 1];
    if (!map) return null;
    const objects = map.getObjects(true);
    const center = map.getCenter();
    return {
        lat: Number(center.lat.toFixed(4)), lng: Number(center.lng.toFixed(4)), zoom: Number(map.getZoom().toFixed(2)),
        markers: objects.filter((o) => o instanceof H.map.Marker).length,
        polygons: objects.filter((o) => o instanceof H.map.Polygon).length,
    };
}
"""

# Where the zoom button of the SDK is, and whether it is the element a click at its middle lands on.
ZOOM_BUTTON = """
() => {
    function all(root, out = []) {
        root.querySelectorAll('[aria-label="Zoom in"]').forEach((el) => out.push(el));
        root.querySelectorAll("*").forEach((el) => el.shadowRoot && all(el.shadowRoot, out));
        return out;
    }
    const button = all(document)[0];
    const box = button.getBoundingClientRect();
    const hit = button.getRootNode().elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
    return {
        inShadowRoot: button.getRootNode() instanceof ShadowRoot,
        width: Math.round(box.width), height: Math.round(box.height), hit: button.contains(hit),
    };
}
"""


@pytest.fixture(scope="module")
def marimo_app():
    """``marimo run`` of the app, on a free port of 127.0.0.1, with the key of the other browser tests.

    Offline, the server (which runs the cells) gets the guard of the offline kernel, and the test fails at teardown
    with the hosts it tried to reach.
    """
    repo_root = Path(__file__).resolve().parents[2]
    env = server_environment(repo_root)
    work_dir = Path(tempfile.mkdtemp(prefix="here-map-widget-marimo-"))
    kernel_log = None
    if offline_network.mode() == "offline":
        kernel_log = work_dir / "offline-kernel-requests.log"
        kernel_log.touch()
        env["PYTHONPATH"] = ":".join(p for p in (str(OFFLINE_KERNEL_DIR), env.get("PYTHONPATH", "")) if p)
        env["HERE_MAP_OFFLINE_KERNEL_LOG"] = str(kernel_log)
    port = _free_port()
    url = f"http://127.0.0.1:{port}/"
    log_path = work_dir / "marimo.log"
    with log_path.open("w", encoding="utf-8") as server_log:
        command = [sys.executable, "-m", "marimo", "run", str(APP), "--host", "127.0.0.1", "--port", str(port)]
        process = subprocess.Popen(
            [*command, "--headless", "--no-token"], cwd=work_dir, env=env, stdout=server_log, stderr=subprocess.STDOUT
        )
        try:
            try:
                _wait_for_http(url)
            except RuntimeError as error:
                server_log.flush()
                raise RuntimeError(f"{error}\nmarimo said:\n{log_path.read_text(errors='replace')[-3000:]}") from None
            yield {"url": url, "kernel_log": kernel_log}
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
            shutil.rmtree(work_dir, ignore_errors=True)


@pytest.fixture
def marimo_page(page, marimo_app):
    """The app open in a page, its map drawn and its H.Map hooked; fails at teardown on a request the offline mode
    could not serve, a host the cells tried to reach offline, or a script error of the page."""
    misses: list[str] = []
    errors: list[str] = []
    offline_network.install(page.context, misses)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    log = marimo_app["kernel_log"]
    start = log.stat().st_size if log else 0
    page.goto(marimo_app["url"])
    page.locator('.here-map-container[data-map-ready="true"]').wait_for(timeout=60000)
    page.evaluate(HOOK_MAPS)
    yield page
    if offline_network.mode() == "record":
        page.wait_for_timeout(5000)  # style assets the map asks for late are still recorded
    if log:
        misses += [f"server: {line}" for line in log.read_text()[start:].split() if line]
    assert not misses, "offline test asked for URLs that are not served locally:\n" + "\n".join(sorted(set(misses)))
    assert not errors, "\n".join(errors)


def _python(page):
    """What the last cell of the app shows: the center and zoom that Python holds."""
    text = page.get_by_text(re.compile(r"^python: center=")).inner_text()
    lat, lng, zoom = (float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", text))
    return {"lat": round(lat, 4), "lng": round(lng, 4), "zoom": round(zoom, 2)}


def _state(page):
    """The SDK's view of the map, once it no longer changes (a view change of the SDK is animated)."""
    expect(page.get_by_text(re.compile(r"^python: center="))).to_be_visible(timeout=30000)
    previous = None
    for _ in range(20):
        page.wait_for_timeout(500)
        state = page.evaluate(MAP_STATE)
        if state is not None and state == previous:
            return state
        previous = state
    return previous


def _until(page, check, timeout=30000):
    """The state of the map once ``check(state)`` holds, or the last one read when it never did."""
    state = None
    for _ in range(timeout // 500):
        state = _state(page)
        if state is not None and check(state):
            return state
        page.wait_for_timeout(500)
    return state


def test_the_sdk_controls_are_styled_inside_the_shadow_root_of_marimo(marimo_page):
    # Before the stylesheet went into the shadow root, the zoom button was 711 x 711 px and covered the map. The
    # stylesheet of the shadow root loads after the map is ready, so the button gets its size a moment later.
    expected = {"inShadowRoot": True, "width": 40, "height": 40, "hit": True}
    for _ in range(20):
        button = marimo_page.evaluate(ZOOM_BUTTON)
        if button == expected:
            break
        marimo_page.wait_for_timeout(500)
    assert button == expected


def test_python_moves_the_map_and_adds_and_removes_a_marker(marimo_page):
    page = marimo_page
    page.get_by_role("slider", name="zoom").focus()
    for _ in range(4):
        page.keyboard.press("ArrowRight")  # 12 -> 16
    zoomed = _until(page, lambda s: s["zoom"] == 16)
    assert zoomed["zoom"] == 16

    page.get_by_role("combobox", name="city").select_option("Paris")
    moved = _until(page, lambda s: (s["lat"], s["lng"]) == (48.8566, 2.3522))
    assert (moved["lat"], moved["lng"], moved["zoom"]) == (48.8566, 2.3522, 16)
    assert _python(page) == {"lat": 48.8566, "lng": 2.3522, "zoom": 16}

    marker = page.get_by_role("checkbox", name="marker")
    marker.check()
    assert _until(page, lambda s: s["markers"] == 1)["markers"] == 1
    marker.uncheck()
    assert _until(page, lambda s: s["markers"] == 0)["markers"] == 0


def test_python_adds_and_removes_a_geojson_layer_and_a_heatmap(marimo_page):
    page = marimo_page
    container = page.locator(".here-map-container").first
    square = page.get_by_role("checkbox", name="square")
    square.check()
    assert _until(page, lambda s: s["polygons"] == 1)["polygons"] == 1
    square.uncheck()
    assert _until(page, lambda s: s["polygons"] == 0)["polygons"] == 0

    def magenta():
        page.wait_for_timeout(3000)
        return page.evaluate(MAGENTA_SHARE, base64.b64encode(container.screenshot()).decode())

    before = magenta()
    heatmap = page.get_by_role("checkbox", name="heatmap")
    heatmap.check()
    shown = magenta()
    heatmap.uncheck()
    removed = magenta()
    print("magenta share", round(before, 4), round(shown, 4), round(removed, 4))
    assert shown > before + 0.02
    assert shown < 0.6  # a blob around the points, not the whole map
    assert abs(removed - before) < 0.005


def test_a_pan_in_the_browser_reaches_python(marimo_page):
    page = marimo_page
    before = _python(page)
    box = page.locator(".here-map-container canvas").first.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x - 150, y + 80, steps=10)
    page.mouse.up()
    view = _state(page)
    expect(page.get_by_text(re.compile(r"^python: center="))).not_to_have_text(
        re.compile(rf"center=\[{before['lat']}, "), timeout=30000
    )
    after = _python(page)
    assert (after["lat"], after["lng"]) != (before["lat"], before["lng"])
    assert abs(after["lat"] - view["lat"]) < 1e-3 and abs(after["lng"] - view["lng"]) < 1e-3
