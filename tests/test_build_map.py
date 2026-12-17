###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The whole frontend, as the browser gets it, builds a map against a fake SDK and takes it down again.

``buildMap`` of ``here_map.mjs`` puts the features together: it makes the map, calls each ``setupX``, listens to the
model, shows what the model holds and listens for the one-off commands. These tests run it for real, with a fake HERE
SDK, to pin what it does: which model traits it listens to, in which order it shows things, that it tells Python it is
ready last, and that nothing is left listening once it is taken down.
"""

import json
import re
import shutil
import subprocess

import pytest

from here_map_widget import Map, Marker

NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

HARNESS = r"""
import { readFileSync } from "node:fs";
const state = JSON.parse(readFileSync(process.argv[3], "utf8"));
const scenario = JSON.parse(readFileSync(process.argv[4], "utf8"));

// Anything the SDK is asked for that this test does not care about is a class that can be built and called. What the
// test sets on it wins. It is not a promise: an object with a `then` would be waited on for ever by `await`.
const auto = (name) => new Proxy(function () {}, {
  get: (target, prop) => {
    if (prop in target) return target[prop];
    if (prop === "then" || typeof prop === "symbol") return undefined;
    return (target[prop] = auto(`${name}.${String(prop)}`));
  },
  construct: () => auto(`new ${name}`),
  apply: () => auto(`${name}()`),
});

const log = [];
const maps = [];
class FakeMap {
  constructor(container, layer, options) {
    this.container = container; this.layer = layer; this.options = options; this.listeners = {};
    this.objects = new Set(); this.layers = new Set(); this.calls = []; this.center = options.center; this.zoom = options.zoom;
    maps.push(this);
  }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); log.push(["map.on", type]); }
  removeEventListener(type, fn) { this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn); log.push(["map.off", type]); }
  addObject(o) { this.objects.add(o); } removeObject(o) { this.objects.delete(o); }
  addLayer(l) { this.layers.add(l); } removeLayer(l) { this.layers.delete(l); }
  getLayers() { return { length: this.layers.size + 1 }; }
  getCenter() { return this.center; } setCenter(c) { this.calls.push(["setCenter", c]); this.center = c; }
  getZoom() { return this.zoom; } setZoom(z) { this.calls.push(["setZoom", z]); this.zoom = z; }
  setBaseLayer(l) { this.calls.push(["setBaseLayer"]); this.layer = l; }
  getViewPort() { return { width: 800, height: 600, resize() {} }; }
  getViewModel() { return { getLookAtData: () => ({ heading: 0, tilt: 0 }), setLookAtData: (d, a) => this.calls.push(["lookAt", d, a]) }; }
  screenToGeo(x, y) { return { lat: 50 - y / 100, lng: x / 100 }; }
  geoToScreen() { return { x: 0, y: 0 }; }
  dispose() { this.disposed = true; log.push(["map.dispose"]); }
}
FakeMap.EngineType = { HARP: "harp" };
FakeMap.EngineState = { IDLE: "idle" };

const layer = () => ({ setMin() {} });
const defaultLayers = new Proxy({}, { get: () => new Proxy({}, { get: () => new Proxy({}, { get: () => layer() }) }) });
const H = auto("H");
H.Map = FakeMap;
H.service = { Platform: class { createDefaultLayers() { return defaultLayers; } getOMVService() { return { createLayer: layer }; } getIMLService() { return {}; } } };
H.ui = {
  Control: class { setAlignment() {} renderInternal() {} },
  LayoutAlignment: new Proxy({}, { get: (_, prop) => String(prop) }),
  UI: Object.assign(class { addControl() {} removeControl() {} getControl() { return undefined; } addBubble() {} removeBubble() {} dispose() { log.push(["ui.dispose"]); } }, {}),
  ZoomControl: class {}, ScaleBar: class {}, ZoomRectangle: class {}, DistanceMeasurement: class {},
};
H.ui.UI.createDefault = () => new H.ui.UI();
H.mapevents = {
  Behavior: Object.assign(class { enable() {} disable() {} dispose() { log.push(["behavior.dispose"]); } }, { Feature: { PANNING: 1, DBL_TAP_ZOOM: 8 } }),
  MapEvents: class {},
};
H.map.Marker = class { constructor(position, options) { this.position = position; this.options = options; } addEventListener() {} setData() {} getGeometry() { return this.position; } };
globalThis.H = H;

class FakeElement {
  constructor(tag) { this.tag = tag; this.children = []; this.dataset = {}; this.style = {}; this.listeners = {}; this.classList = { add() {}, remove() {} }; }
  appendChild(child) { this.children.push(child); child.parent = this; return child; }
  replaceChildren() { this.children = []; }
  get isConnected() { return !!this.parent && this.parent.children.includes(this); }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter((c) => c !== this); }
  setAttribute() {} removeAttribute() {}
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener() {}
}
globalThis.document = {
  createElement: (tag) => new FakeElement(tag),
  querySelector: () => null,
  head: Object.assign(new FakeElement("head"), {
    appendChild(child) {
      this.children.push(child);
      if (child.tag === "script") setTimeout(() => (child.listeners.load || []).forEach((fn) => fn()), 0);
      return child;
    },
  }),
  addEventListener() {}, removeEventListener() {},
  fullscreenElement: null,
};
globalThis.ResizeObserver = class { constructor(cb) { this.cb = cb; } observe() {} disconnect() { log.push(["resizeObserver.disconnect"]); } };
globalThis.devicePixelRatio = 1;
// No network: the loader cannot fetch the SDK core to patch it, so it falls back to the plain script tag.
globalThis.fetch = async () => { throw new Error("offline"); };
const warn = console.warn;
console.warn = (...args) => (String(args[0]).startsWith("here-map-widget: could not patch") ? undefined : warn(...args));

const modelListeners = {};
const sent = [];
const sets = [];
const model = {
  get: (name) => state[name],
  set: (name, value) => { state[name] = value; sets.push(name); },
  save_changes() {},
  send: (message) => { sent.push(message); log.push(["send", message.type]); },
  on: (name, fn) => { (modelListeners[name] ||= []).push(fn); log.push(["on", name]); },
  off: (name, fn) => { modelListeners[name] = (modelListeners[name] || []).filter((f) => f !== fn); log.push(["off", name]); },
};

const bundle = await import(`data:text/javascript;base64,${Buffer.from(readFileSync(process.argv[2], "utf8")).toString("base64")}`);
const el = new FakeElement("div");

if (scenario.noKey) {
  // No key and no external basemap: the notice, and no map. Then a file that holds no key, then a basemap.
  state.api_key = "";
  const stop = await bundle.default.render({ model, el });
  // The notice is in the map's own box, which keeps the map's height.
  const container = el.children.find((child) => child.className === "here-map-container");
  const notice = container.children.find((child) => child.className === "here-map-notice");
  const out = { notice: !!notice, maps: maps.length };
  notice.classList = { list: [], add(name) { this.list.push(name); }, remove() {} };
  for (const fn of notice.listeners.drop || []) fn({ preventDefault() {}, dataTransfer: { files: [{ text: async () => "no key here" }] } });
  await new Promise((resolve) => setTimeout(resolve, 20));
  out.flashed = notice.classList.list;
  out.keySet = state.api_key;
  state.basemap = { url: "https://tiles.test/{z}/{x}/{y}.png" };
  for (const fn of modelListeners["change:basemap"] || []) fn();
  await new Promise((resolve) => setTimeout(resolve, 40));
  out.mapsAfterBasemap = maps.length;
  stop();
  out.listeningAfterStop = Object.entries(modelListeners).filter(([, fns]) => fns.length).map(([name]) => name);
  console.log(JSON.stringify(out));
  process.exit(0);
}

if (scenario.keyInAddress) {
  // `?apiKey=` in the page address: a map with no key takes it, a map with a key keeps its own.
  globalThis.location = { search: "?path=demo.ipynb&apiKey=from-the-address" };
  state.api_key = scenario.keyInAddress === "noKey" ? "" : "from-python";
  const stop = await bundle.default.render({ model, el });
  await new Promise((resolve) => setTimeout(resolve, 30));
  const container = el.children.find((child) => child.className === "here-map-container");
  const out = {
    key: state.api_key, set: sets.includes("api_key"), maps: maps.length,
    notice: container.children.some((child) => child.className === "here-map-notice"),
  };
  stop();
  console.log(JSON.stringify(out));
  process.exit(0);
}

if (scenario.keyChange) {
  // A map built with one key, then given another, then none (and no external basemap).
  const settle = () => new Promise((resolve) => setTimeout(resolve, 30));
  const stop = await bundle.default.render({ model, el });
  await settle();
  const out = { first: maps.length };
  state.api_key = "another-key";
  for (const fn of modelListeners["change:api_key"] || []) fn();
  await settle();
  out.afterNewKey = maps.length;
  out.firstDisposed = !!maps[0].disposed;
  state.api_key = "";
  for (const fn of modelListeners["change:api_key"] || []) fn();
  await settle();
  out.secondDisposed = !!maps[1].disposed;
  const container = el.children.find((child) => child.className === "here-map-container");
  out.notice = container.children.some((child) => child.className === "here-map-notice");
  stop();
  console.log(JSON.stringify(out));
  process.exit(0);
}

if (scenario.buildFails) {
  // The SDK refuses to build a map: render() still resolves, the error is shown, and nothing is left unhandled.
  let unhandled = 0;
  process.on("unhandledRejection", () => { unhandled += 1; });
  H.Map = class { constructor() { throw new Error("refused key"); } };
  H.Map.EngineType = { HARP: "harp" };
  const quiet = console.error;
  console.error = () => {};
  await bundle.default.render({ model, el });
  state.api_key = "another-key";
  for (const fn of modelListeners["change:api_key"] || []) fn();
  await new Promise((resolve) => setTimeout(resolve, 30));
  console.error = quiet;
  const errors = el.children.filter((child) => child.className === "here-map-error").map((child) => child.textContent);
  console.log(JSON.stringify({ errors, unhandled }));
  process.exit(0);
}

if (scenario.lateView) {
  // A first view, then a marker sent to it as a one-off command, then a second view of the same model, built from
  // lists that do not hold that marker, then the full sync of the list that Python sends when that view is ready.
  const settle = () => new Promise((resolve) => setTimeout(resolve, 20));
  const stopFirst = await bundle.default.render({ model, el });
  await settle();
  const [first] = maps;
  const base = first.objects.size;
  for (const handler of modelListeners["msg:custom"] || []) handler({ type: "add_marker", ...scenario.marker });
  const out = { firstAfterOneOff: first.objects.size - base };
  const stopSecond = await bundle.default.render({ model, el: new FakeElement("div") });
  await settle();
  const second = maps[1];
  out.views = maps.length;
  out.ready = sent.filter((message) => message.type === "_ready").length;
  out.customHandlers = (modelListeners["msg:custom"] || []).length;
  out.secondAtStart = second.objects.size - base;
  state._markers_data = [scenario.marker];
  for (const handler of modelListeners["change:_markers_data"] || []) handler();
  out.afterFullSync = [first.objects.size - base, second.objects.size - base];
  stopSecond();
  stopFirst();
  console.log(JSON.stringify(out));
  process.exit(0);
}

const teardown = await bundle.default.render({ model, el });
// render() returns once the map is built when there is an api_key; give the promises that follow their turn.
await new Promise((resolve) => setTimeout(resolve, 20));
const map = maps[0];

const result = { built: maps.length, options: map && { zoom: map.options.zoom, center: map.options.center }, calls: map && map.calls.slice() };
// render() listens to api_key and basemap itself, before the map exists: only what follows the map is buildMap's.
const firstMapListener = log.findIndex(([kind]) => kind === "map.on");
result.onNames = log.slice(firstMapListener).filter(([kind]) => kind === "on").map(([, name]) => name);
result.readyIsLast = log.slice(-1)[0] && log.slice(-1)[0][0] === "send" && log.slice(-1)[0][1] === "_ready";
result.mapListeners = log.filter(([kind]) => kind === "map.on").map(([, type]) => type);
result.dataset = map && { ...map.container.dataset };

// One-off commands: a marker added after the first render, then one taken away, then a camera command.
const customHandlers = modelListeners["msg:custom"] || [];
const before = map.objects.size;
for (const handler of customHandlers) handler({ type: "add_marker", id: "m1", lat: 1, lng: 2 });
result.afterAddMarker = map.objects.size - before;
for (const handler of customHandlers) handler({ type: "remove_marker", id: "m1" });
result.afterRemoveMarker = map.objects.size - before;
for (const handler of customHandlers) handler({ type: "fit_bounds", bounds: [[48, 7], [49, 8]] });
for (const handler of customHandlers) handler({ type: "nothing_known" });
result.fitted = map.calls.filter(([kind]) => kind === "setCenter" || kind === "setZoom").length;
result.customHandlers = customHandlers.length;

// A trait the model changes reaches the map.
state.center = [10, 20];
for (const handler of modelListeners["change:center"] || []) handler();
result.centerFollowed = JSON.stringify(map.calls.filter(([kind]) => kind === "setCenter").slice(-1)[0][1]);
// Height and style changed after the first render reach the view too.
state.height = "321px";
for (const handler of modelListeners["change:height"] || []) handler();
result.heightFollowed = map.container.style.height;
const baseLayersBefore = map.calls.filter(([kind]) => kind === "setBaseLayer").length;
state.style = { "background-color": "#000" };
for (const handler of modelListeners["change:style"] || []) await handler();
result.styleSetBaseLayer = map.calls.filter(([kind]) => kind === "setBaseLayer").length - baseLayersBefore;

log.length = 0;
teardown();
// render() takes its own two listeners off first, then calls buildMap's teardown.
result.offNames = log.filter(([kind]) => kind === "off").map(([, name]) => name).slice(2);
result.stillListening = Object.entries(modelListeners).filter(([, fns]) => fns.length).map(([name]) => name);
result.mapOffs = log.filter(([kind]) => kind === "map.off").map(([, type]) => type);
result.disposed = log.filter(([kind]) => ["map.dispose", "ui.dispose", "behavior.dispose", "resizeObserver.disconnect"].includes(kind)).map(([kind]) => kind).sort();
console.log(JSON.stringify(result));
"""


def run_the_bundle(tmp_path, scenario=None, **traits):
    widget = Map(api_key="a-key", **traits)
    state = {name: getattr(widget, name) for name in Map.class_own_traits(sync=True)}
    state["api_key"] = "a-key"
    (tmp_path / "bundle.mjs").write_text(widget._esm, encoding="utf-8")
    (tmp_path / "harness.mjs").write_text(HARNESS, encoding="utf-8")
    (tmp_path / "state.json").write_text(json.dumps(state), encoding="utf-8")
    (tmp_path / "scenario.json").write_text(json.dumps(scenario or {}), encoding="utf-8")
    result = subprocess.run(
        [
            NODE,
            str(tmp_path / "harness.mjs"),
            str(tmp_path / "bundle.mjs"),
            str(tmp_path / "state.json"),
            str(tmp_path / "scenario.json"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        # The bundle is imported from a data: URL; keep it out of the message, which is about the error.
        stderr = re.sub(r"data:text/javascript;base64,[A-Za-z0-9+/=]+", "<bundle>", result.stderr)
        pytest.fail(f"the harness failed:\n{stderr[-2500:]}")
    return json.loads(result.stdout.strip().splitlines()[-1])


# The traits of the model that the view listens to, in the order it starts listening to them.
LISTENED_TO = [
    "change:center",
    "change:zoom",
    "change:heading",
    "change:tilt",
    "change:basemap_style",
    "change:basemap",
    "change:style",
    "change:height",
    "change:min_zoom",
    "change:fullscreen_position",
    "change:_markers_data",
    "change:_layers_data",
    "change:_polylines_data",
    "change:_polygons_data",
    "change:_rectangles_data",
    "change:_circles_data",
    "change:_overlays_data",
    "change:_iml_data",
    "change:overlay_layers",
    "change:_tile_layers_data",
    "change:_controls_data",
    "change:_draw_control_data",
    "change:_bubbles_data",
    "change:_marker_clusters_data",
    "change:_heatmaps_data",
    "change:zoom_control",
    "change:scale_bar",
    "change:map_settings_control",
    "change:zoom_rectangle",
    "msg:custom",
]


def test_the_map_is_built_listens_to_the_model_and_tells_python_it_is_ready_last(tmp_path):
    report = run_the_bundle(tmp_path)
    assert report["built"] == 1
    assert report["options"]["zoom"] == Map(api_key="a-key").zoom
    assert [name for name in report["onNames"] if name in LISTENED_TO] == LISTENED_TO
    assert report["readyIsLast"] is True
    assert report["mapListeners"][0] == "enginestatechange"  # set before anything else: it tells when the map is drawn
    assert {"mapviewchangeend", "tap", "pointermove", "contextmenu"} <= set(report["mapListeners"])
    assert report["dataset"]["mapReady"] == "false"  # until the engine reports itself idle


def test_one_off_commands_reach_the_stores_and_the_camera_and_a_changed_trait_reaches_the_map(tmp_path):
    report = run_the_bundle(tmp_path)
    assert report["customHandlers"] == 1
    assert report["afterAddMarker"] == 1
    assert report["afterRemoveMarker"] == 0
    assert report["fitted"] >= 2  # fit_bounds sets the center and the zoom
    assert report["centerFollowed"] == '{"lat":10,"lng":20}'
    assert report["heightFollowed"] == "321px"
    assert report["styleSetBaseLayer"] == 1  # a new Map.style rebuilds the base layer


def test_a_new_api_key_rebuilds_the_map_and_no_key_brings_the_notice_back(tmp_path):
    report = run_the_bundle(tmp_path, {"keyChange": True})
    assert report == {"first": 1, "afterNewKey": 2, "firstDisposed": True, "secondDisposed": True, "notice": True}


def test_a_map_the_sdk_refuses_to_build_shows_the_error_and_rejects_nothing(tmp_path):
    report = run_the_bundle(tmp_path, {"buildFails": True})
    assert report["errors"] == ["Map: refused key", "Map: refused key"]  # the first render, then the new key
    assert report["unhandled"] == 0


def test_a_view_that_joins_late_says_it_is_ready_and_the_full_sync_that_answers_it_reaches_both_views(tmp_path):
    # The view is built from the lists, which a one-off command left behind; Python answers its _ready with a full
    # sync of that list (tests/test_ready_handshake.py), and both views then show the marker once.
    widget = Map(api_key="a-key")
    widget.add_object(Marker(lat=48.58, lng=7.75))
    marker = widget._markers_data[0]

    report = run_the_bundle(tmp_path, {"lateView": True, "marker": marker})

    assert report["firstAfterOneOff"] == 1
    assert (report["views"], report["ready"], report["customHandlers"]) == (2, 2, 2)
    assert report["secondAtStart"] == 0  # built from the lists, before the full sync that answers its _ready
    assert report["afterFullSync"] == [1, 1]  # the first view keeps one marker for that id, not two


def test_taking_the_view_down_removes_every_listener_it_added_and_disposes_the_map(tmp_path):
    report = run_the_bundle(tmp_path)
    assert [name for name in report["offNames"] if name in LISTENED_TO] == LISTENED_TO
    assert report["stillListening"] == []
    assert "mapviewchangeend" in report["mapOffs"]
    assert report["disposed"] == ["behavior.dispose", "map.dispose", "resizeObserver.disconnect", "ui.dispose"]


def test_a_map_asked_for_a_tilt_sets_the_camera_once_and_a_map_at_the_default_camera_does_not(tmp_path):
    tilted = run_the_bundle(tmp_path, tilt=40.0, heading=10.0)
    # Map.heading 10 (compass) is the SDK's 190: its 180 is north up.
    assert [call[1] for call in tilted["calls"] if call[0] == "lookAt"] == [{"heading": 190, "tilt": 40}]
    plain = run_the_bundle(tmp_path)
    assert not any(call[0] == "lookAt" for call in plain["calls"]), (
        "a map at the default camera leaves the SDK's own view alone"
    )


def test_a_map_with_no_key_takes_the_one_in_the_page_address_and_a_map_with_a_key_keeps_it(tmp_path):
    taken = run_the_bundle(tmp_path, scenario={"keyInAddress": "noKey"})
    assert taken == {"key": "from-the-address", "set": True, "maps": 1, "notice": False}
    kept = run_the_bundle(tmp_path, scenario={"keyInAddress": "hasKey"})
    assert kept == {"key": "from-python", "set": False, "maps": 1, "notice": False}


def test_without_a_key_it_shows_the_notice_refuses_a_file_with_no_key_and_starts_once_a_basemap_is_set(tmp_path):
    report = run_the_bundle(tmp_path, scenario={"noKey": True})
    assert report["notice"] is True
    assert report["maps"] == 0
    assert report["flashed"] == ["here-map-notice-error"]
    assert report["keySet"] == ""
    assert report["mapsAfterBasemap"] == 1
    assert report["listeningAfterStop"] == []
