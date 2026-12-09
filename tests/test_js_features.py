###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Each feature file of the view (``js/here_map_<feature>.js``) run in node against a fake SDK."""

import json
import shutil
import subprocess

import pytest

from here_map_widget import _assets

NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

# Loads a feature file the way the browser does (a plain script) and gives it the real logic helpers.
PRELUDE = f"""
const fs = require("fs"), vm = require("vm"), path = require("path");
const dir = {json.dumps(str(_assets._JS_DIR))};
const logic = require(path.join(dir, "here_map_logic.js"));
const warnings = [], errors = [];
const load = (file, name, extras = {{}}) => {{
  const context = {{ ...extras, console: {{ warn: (message) => warnings.push(message), error: (message, error) => errors.push(`${{message}} ${{error && error.message}}`) }} }};
  vm.createContext(context);
  vm.runInContext(fs.readFileSync(path.join(dir, file), "utf8") + `\\nthis.fn = ${{name}};`, context);
  return context.fn;
}};
const objects = new Set();
const map = {{ addObject: (o) => objects.add(o), removeObject: (o) => objects.delete(o) }};
"""


def run_node(body: str) -> dict:
    result = subprocess.run([NODE, "-e", PRELUDE + body], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        pytest.fail(f"node failed:\n{result.stderr[-1500:]}")
    return json.loads(result.stdout)


def test_setup_shapes_draws_each_trait_and_removes_them_on_resync_and_dispose():
    report = run_node("""
    const setupShapes = load("here_map_shapes.js", "setupShapes");
    class Shape { constructor(...args) { this.args = args; } }
    const H = {
      map: { Polyline: class extends Shape {}, Polygon: class extends Shape {}, Rect: class extends Shape {}, Circle: class extends Shape {} },
      geo: { Polygon: class extends Shape {}, Rect: class extends Shape {} },
    };
    const data = {
      _polylines_data: [{ id: "l1", points: [[1, 2], [3, 4]], style: { lineWidth: 2 } }],
      _polygons_data: [{ id: "p1", points: [[0, 0], [0, 1], [1, 1]] }],
      _rectangles_data: [{ id: "r1", bounds: [[0, 0], [1, 1]] }, { id: "bad", bounds: "nope" }],
      _circles_data: [{ id: "c1", center: [1, 2], radius: 5 }, { id: "bad", center: null, radius: 1 }],
    };
    const model = { get: (name) => data[name] };
    const shapes = setupShapes({ H, map, model, logic, buildLineString: (points) => ({ points }) });
    shapes.syncPolylines(); shapes.syncPolygons(); shapes.syncRectangles(); shapes.syncCircles();
    const kinds = [...objects].map((o) => o.__hereContext.kind).sort();
    const polyline = [...objects].find((o) => o.__hereContext.kind === "polyline");
    const stores = Object.keys(shapes.stores).sort();
    data._circles_data = [];
    shapes.syncCircles();
    const afterResync = [...objects].map((o) => o.__hereContext.kind).sort();
    shapes.stores.polyline.addOne({ id: "l2", points: [[5, 6], [7, 8]] });
    const withOneMore = objects.size;
    shapes.stores.polyline.removeOne("l2");
    shapes.dispose();
    console.log(JSON.stringify({
      kinds, stores, afterResync, withOneMore, left: objects.size,
      style: polyline.args[1], warned: warnings.length,
    }));
    """)
    assert report == {
        "kinds": ["circle", "polygon", "polyline", "rectangle"],
        "stores": ["circle", "polygon", "polyline", "rectangle"],
        "afterResync": ["polygon", "polyline", "rectangle"],
        "withOneMore": 4,
        "left": 0,
        "style": {"style": {"lineWidth": 2}},
        "warned": 2,
    }


def test_setup_markers_draws_markers_wires_drag_and_info_bubbles_and_disposes():
    report = run_node("""
    const setupMarkers = load("here_map_markers.js", "setupMarkers");
    class Marker {
      constructor(position, options) { this.position = position; this.options = options; this.listeners = {}; }
      addEventListener(type, fn) { this.listeners[type] = fn; }
      getGeometry() { return this.position; }
      setGeometry(position) { this.position = position; }
      setData(data) { this.data = data; }
    }
    const H = { map: { Marker, Icon: class {} }, math: { Point: class { constructor(x, y) { this.x = x; this.y = y; } }, Size: class {} } };
    const behaviorCalls = [], sent = [], bubbles = [];
    const behavior = { enable: () => behaviorCalls.push("enable"), disable: () => behaviorCalls.push("disable") };
    const geoMap = Object.assign({}, map, {
      geoToScreen: () => ({ x: 100, y: 100 }),
      screenToGeo: (x, y) => ({ lat: y, lng: x }),
    });
    const data = [
      { id: "m1", lat: 1, lng: 2, draggable: true, data: { a: 1 } },
      { id: "m2", lat: 3, lng: 4, show_bubble: true, info: "hello", evt_type: "tap" },
    ];
    const model = { get: () => data, send: (message) => sent.push(message) };
    const markers = setupMarkers({
      H, map: geoMap, model, logic, behavior,
      openInfoBubble: (position, content) => bubbles.push({ position, content }),
    });
    markers.sync();
    const [dragged, withBubble] = [...objects];
    dragged.listeners.dragstart({ currentPointer: { viewportX: 110, viewportY: 120 } });
    dragged.listeners.drag({ currentPointer: { viewportX: 210, viewportY: 220 } });
    dragged.listeners.dragend();
    withBubble.listeners.tap();
    const drawn = objects.size;
    markers.store.removeOne("m2");
    const afterRemove = objects.size;
    markers.dispose();
    console.log(JSON.stringify({
      drawn, afterRemove, left: objects.size, volatile: dragged.options.volatility, data: dragged.data,
      behaviorCalls, sent, bubbles, dropped: dragged.position,
    }));
    """)
    assert report == {
        "drawn": 2,
        "afterRemove": 1,
        "left": 0,
        "volatile": True,
        "data": {"a": 1},
        "behaviorCalls": ["disable", "enable"],
        "sent": [{"type": "marker_dragend", "id": "m1", "lat": 200, "lng": 200}],
        "bubbles": [{"position": {"lat": 3, "lng": 4}, "content": "hello"}],
        "dropped": {"lat": 200, "lng": 200},
    }


DATA_LAYER_FAKES = """
class Shape {
  constructor(...args) { this.args = args; this.listeners = {}; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  fire(type, event = {}) { (this.listeners[type] || []).forEach((fn) => fn(event)); }
  setData(data) { this.data = data; }
  setIcon(icon) { this.icon = icon; }
  setStyle(style) { this.style = style; }
}
class LineString { constructor() { this.points = []; } pushPoint(p) { this.points.push(p); } }
const H = {
  map: { Marker: class extends Shape {}, Polyline: class extends Shape {}, Polygon: class extends Shape {}, Icon: class { constructor(markup, options) { this.markup = markup; this.options = options; } } },
  geo: { LineString, Polygon: class { constructor(ring, holes = []) { this.ring = ring; this.holes = holes; } } },
};
"""


def test_setup_data_layers_styles_each_feature_from_its_properties_and_removes_them_on_resync_and_dispose():
    report = run_node(
        DATA_LAYER_FAKES
        + """
    const setupDataLayers = load("here_map_data_layers.js", "setupDataLayers");
    const feature = (id, geometry, properties) => ({ type: "Feature", id, geometry, properties });
    const data = [{
      data: { type: "FeatureCollection", features: [
        feature("low", { type: "Polygon", coordinates: [[[0, 0], [0, 1], [1, 1], [0, 0]]] }, { value: 10 }),
        feature("high", { type: "Polygon", coordinates: [[[2, 2], [2, 3], [3, 3], [2, 2]]] }, { value: 30 }),
        feature("line", { type: "LineString", coordinates: [[0, 0], [1, 1]] }, {}),
        feature("point", { type: "Point", coordinates: [3, 4] }, {}),
        feature("broken", { type: "Polygon", coordinates: null }, {}),
      ] },
      style: { fillColor: "#000000" },
      style_by: { fillColor: { property: "value", colors: ["#000000", "#ffffff"] } },
      extrusion: { property: "value", range: [0, 100] },
      tooltip: "value",
    }];
    const model = { get: (name) => (name === "_layers_data" ? data : undefined), send: () => {} };
    const buildLineStringFromLatLngs = (latlngs) => { const ls = new LineString(); latlngs.forEach((p) => ls.pushPoint(p)); return ls; };
    const layers = setupDataLayers({
      H, map, model, logic, openInfoBubble: () => null, closeInfoBubble: () => {}, pointerMoveDue: () => true, buildLineStringFromLatLngs,
    });
    layers.sync();
    const drawn = [...objects];
    const byId = Object.fromEntries(drawn.map((o) => [o.__hereContext.id, o]));
    const first = drawn.length;
    layers.sync();
    const afterResync = objects.size;
    data.length = 0;
    layers.sync();
    const afterEmpty = objects.size;
    data.push({ data: { type: "FeatureCollection", features: [feature("x", { type: "Point", coordinates: [1, 2] }, {})] } });
    layers.sync();
    layers.dispose();
    console.log(JSON.stringify({
      first, ids: Object.keys(byId).sort(), afterResync, afterEmpty, left: objects.size,
      lowColor: byId['low:0'].args[1].style.fillColor, highColor: byId['high:0'].args[1].style.fillColor,
      lowHeight: byId['low:0'].args[1].extrusion, highHeight: byId['high:0'].args[1].extrusion,
      kind: byId["low:0"].__hereContext.kind, errors: errors.map(String),
    }));
    """
    )
    assert report == {
        "first": 4,
        "ids": ["high:0", "line:0", "low:0", "point"],
        "afterResync": 4,
        "afterEmpty": 0,
        "left": 0,
        "lowColor": "#000000",
        "highColor": "#ffffff",
        "highHeight": 100,
        "kind": "feature",
        "errors": [],
    }


def test_a_feature_opens_its_tooltip_and_hover_style_on_enter_and_closes_the_tooltip_on_leave():
    report = run_node(
        DATA_LAYER_FAKES
        + """
    const setupDataLayers = load("here_map_data_layers.js", "setupDataLayers");
    const data = [{
      data: { type: "FeatureCollection", features: [
        { type: "Feature", id: "a", geometry: { type: "Point", coordinates: [2, 1] }, properties: { name: "Alpha" } },
        { type: "Feature", id: "b", geometry: { type: "Point", coordinates: [4, 3] }, properties: {} },
      ] },
      point_style: { fillColor: "#111111", radius: 5 },
      hover_style: { radius: 9 },
      tooltip: "name",
    }];
    const sent = [], opened = [], closed = [];
    let due = true;
    const model = { get: () => data, send: (message) => sent.push(message) };
    const geoMap = Object.assign({}, map, { screenToGeo: (x, y) => ({ lat: y, lng: x }) });
    const bubble = { id: "the bubble" };
    const layers = setupDataLayers({
      H, map: geoMap, model, logic,
      openInfoBubble: (position, content, options) => { opened.push({ position, content, options }); return bubble; },
      closeInfoBubble: (b) => closed.push(b),
      pointerMoveDue: () => due,
      buildLineStringFromLatLngs: () => null,
    });
    layers.sync();
    const [a, b] = [...objects];
    const iconBefore = a.args[1].icon.markup;
    a.fire("pointerenter", { currentPointer: { viewportX: 10, viewportY: 20 } });
    const iconOnEnter = a.icon.markup;
    a.fire("pointerleave", {});
    const iconAfterLeave = a.icon.markup;
    b.fire("pointerenter", { currentPointer: { viewportX: 1, viewportY: 2 } });  // no value for the tooltip property
    a.fire("pointermove", { currentPointer: { viewportX: 10, viewportY: 20 } });
    due = false;
    a.fire("pointermove", { currentPointer: { viewportX: 11, viewportY: 21 } });
    console.log(JSON.stringify({
      opened, closed, hovered: iconOnEnter !== iconBefore, restored: iconAfterLeave === iconBefore,
      sent: sent.map((m) => ({ type: m.type, coordinates: m.coordinates, id: m.id, properties: m.properties })),
    }));
    """
    )
    assert report == {
        "opened": [{"position": {"lat": 20, "lng": 10}, "content": "Alpha", "options": {"interactive": False}}],
        "closed": [{"id": "the bubble"}],
        "hovered": True,
        "restored": True,
        "sent": [
            {
                "type": "pointermove",
                "coordinates": [20, 10],
                "id": "a",
                "properties": {"name": "Alpha"},
            }
        ],
    }


def test_multipoint_features_are_drawn_one_marker_per_point():
    report = run_node(
        DATA_LAYER_FAKES
        + """
    const setupDataLayers = load("here_map_data_layers.js", "setupDataLayers");
    const data = [{ data: { type: "Feature", id: "pts", geometry: { type: "MultiPoint", coordinates: [[1, 2], [3, 4]] }, properties: {} } }];
    const model = { get: () => data, send: () => {} };
    setupDataLayers({
      H, map, model, logic, openInfoBubble: () => null, closeInfoBubble: () => {}, pointerMoveDue: () => true,
      buildLineStringFromLatLngs: () => null,
    }).sync();
    console.log(JSON.stringify({
      ids: [...objects].map((o) => o.__hereContext.id).sort(),
      positions: [...objects].map((o) => o.args[0]),
      errors,
    }));
    """
    )
    assert report == {
        "ids": ["pts:0", "pts:1"],
        "positions": [{"lat": 2, "lng": 1}, {"lat": 4, "lng": 3}],
        "errors": [],
    }


def test_hover_style_takes_colors_as_colors_and_descriptors_as_descriptors():
    report = run_node(
        DATA_LAYER_FAKES
        + """
    const setupDataLayers = load("here_map_data_layers.js", "setupDataLayers");
    const feature = (id, value) => ({ type: "Feature", id, geometry: { type: "Point", coordinates: [1, 2] }, properties: { value } });
    const data = [{
      data: { type: "FeatureCollection", features: [feature("low", 0), feature("high", 10)] },
      point_style: { fillColor: "#111111", radius: 5, lineWidth: 0 },
      hover_style: { fillColor: "#ff0000", radius: { property: "value", range: [10, 20] } },
    }];
    const model = { get: () => data, send: () => {} };
    setupDataLayers({
      H, map, model, logic, openInfoBubble: () => null, closeInfoBubble: () => {}, pointerMoveDue: () => true,
      buildLineStringFromLatLngs: () => null,
    }).sync();
    const hovered = {};
    for (const o of objects) {
      o.fire("pointerenter", {});
      hovered[o.__hereContext.id] = o.icon.markup;
    }
    console.log(JSON.stringify(hovered));
    """
    )
    # The markup is an SVG made from the style: the hover color and the radius from the property, per feature.
    assert set(report) == {"low", "high"}
    for markup in report.values():
        assert "#ff0000" in markup
        assert "#111111" not in markup
    assert report["low"] != report["high"]


EVENTS_FAKES = """
const listeners = {}, modelListeners = {}, sent = [], attributes = {};
let context_menu = [], long_press_context_menu = [];
const fakeMap = {
  addEventListener: (type, fn) => (listeners[type] ||= []).push(fn),
  removeEventListener: (type, fn) => { listeners[type] = (listeners[type] || []).filter((f) => f !== fn); },
  screenToGeo: (x, y) => ({ lat: y, lng: x }),
  dispatchEvent: (event) => (listeners[event.type] || []).forEach((fn) => fn(event)),
};
const fire = (type, event = {}) => (listeners[type] || []).forEach((fn) => fn(event));
const H = {
  mapevents: { ContextMenuEvent: class { constructor(x, y, target, original) { Object.assign(this, { type: "contextmenu", viewportX: x, viewportY: y, target, originalEvent: original, items: [] }); } } },
  util: { ContextItem: Object.assign(class { constructor(options) { Object.assign(this, options); } }, { SEPARATOR: "---" }) },
  map: { Object: class {}, Marker: class {}, Polyline: class {}, Polygon: class {}, Rect: class {}, Circle: class {} },
};
const model = {
  get: (name) => ({ context_menu, long_press_context_menu })[name],
  send: (message) => sent.push(message),
  on: (name, fn) => (modelListeners[name] ||= []).push(fn),
  off: (name, fn) => { modelListeners[name] = (modelListeners[name] || []).filter((f) => f !== fn); },
};
const container = { setAttribute: (name) => (attributes[name] = true), removeAttribute: (name) => delete attributes[name] };
const timers = [];
let clock = 0;
const extras = { setTimeout: (fn) => timers.push(fn) - 1, clearTimeout: (id) => { timers[id] = null; }, performance: { now: () => clock } };
const setupMapEvents = load("here_map_events.js", "setupMapEvents", extras);
const at = (x, y, extra = {}) => ({ currentPointer: { viewportX: x, viewportY: y, type: "mouse", button: 0 }, ...extra });
"""


def test_map_events_send_clicks_and_throttled_pointer_moves_and_take_their_listeners_off_on_dispose():
    report = run_node(
        EVENTS_FAKES
        + """
    const events = setupMapEvents({ H, map: fakeMap, model, logic, container });
    fire("tap", at(10, 20));
    fire("pointerdown", at(1, 2));
    fire("pointerup", at(3, 4));
    clock = 100; fire("pointermove", at(5, 6));
    clock = 120; fire("pointermove", at(7, 8));   // 20 ms later: throttled
    clock = 200; fire("pointermove", at(9, 10));
    fire("tap", { currentPointer: null });          // no pointer: nothing to send
    clock = 300;
    const duePointerMove = [events.pointerMoveDue(), events.pointerMoveDue()];
    events.dispose();
    fire("tap", at(11, 22));
    console.log(JSON.stringify({ sent, duePointerMove, left: Object.values(listeners).flat().length }));
    """
    )
    assert report == {
        "sent": [
            {"type": "click", "coordinates": [20, 10]},
            {"type": "mousedown", "coordinates": [2, 1], "button": 0},
            {"type": "mouseup", "coordinates": [4, 3], "button": 0},
            {"type": "pointermove", "coordinates": [6, 5]},
            {"type": "pointermove", "coordinates": [10, 9]},
        ],
        "duePointerMove": [True, False],
        "left": 0,
    }


def test_the_context_menu_offers_the_entries_for_the_target_and_marks_the_map_for_jupyterlab():
    report = run_node(
        EVENTS_FAKES
        + """
    context_menu = [
      { id: "center", label: "Center", target: "map" },
      { id: "remove", label: "Remove", target: ["circle", "marker"] },
      { separator: true },
      { id: "inspect", label: "Inspect" },
      { id: 5, label: "bad id" },
    ];
    const events = setupMapEvents({ H, map: fakeMap, model, logic, container });
    const menu = (target) => {
      const event = new H.mapevents.ContextMenuEvent(1, 2, target, {});
      fire("contextmenu", event);
      return event.items.map((i) => (i === "---" ? "---" : i.label));
    };
    const onMap = menu(fakeMap);
    const onCircle = menu(Object.assign(new H.map.Circle(), { __hereContext: { kind: "circle", id: "c" } }));
    const onGround = menu({});   // not an H.map.Object: empty ground counts as the map
    const marked = { ...attributes };
    context_menu = [];
    modelListeners["change:context_menu"].forEach((fn) => fn());
    const unmarked = { ...attributes };
    events.dispose();
    console.log(JSON.stringify({ onMap, onCircle, onGround, marked, unmarked, listening: (modelListeners["change:context_menu"] || []).length }));
    """
    )
    assert report == {
        "onMap": ["Center", "---", "Inspect"],
        "onCircle": ["Remove", "---", "Inspect"],
        "onGround": ["Center", "---", "Inspect"],
        "marked": {"data-jp-suppress-context-menu": True},
        "unmarked": {},
        "listening": 0,
    }


def test_a_long_left_press_opens_the_long_press_menu_and_swallows_the_click_that_ends_it():
    report = run_node(
        EVENTS_FAKES
        + """
    long_press_context_menu = [{ id: "inspect_long_press", label: "Inspect long press" }];
    setupMapEvents({ H, map: fakeMap, model, logic, container });
    const opened = [];
    fakeMap.addEventListener("contextmenu", (event) => opened.push(event.items.map((i) => i.label)));

    fire("pointerdown", at(5, 6));                   // pressed ...
    timers.forEach((fn) => fn && fn());              // ... and held until the timer ran
    fire("pointerup", at(5, 6));
    fire("tap", at(5, 6));                           // the click that ends the press: swallowed
    fire("tap", at(7, 8));                           // the next one is a click again

    fire("pointerdown", at(1, 1));
    fire("pointerup", at(1, 1));                     // released early: the timer is cancelled
    const ranAfterRelease = timers[timers.length - 1];

    fire("pointerdown", { currentPointer: { viewportX: 1, viewportY: 1, type: "touch", button: 0 } });  // touch: not ours
    console.log(JSON.stringify({ opened, sent: sent.filter((m) => m.type === "click"), ranAfterRelease, timersStarted: timers.length }));
    """
    )
    assert report == {
        "opened": [["Inspect long press"]],
        "sent": [{"type": "click", "coordinates": [8, 7]}],
        "ranAfterRelease": None,
        "timersStarted": 2,
    }


def test_python_gets_the_button_a_right_press_as_contextmenu_and_a_held_press_as_longpress_but_not_a_drag():
    report = run_node(
        EVENTS_FAKES
        + """
    setupMapEvents({ H, map: fakeMap, model, logic, container });
    const right = (x, y) => ({ currentPointer: { viewportX: x, viewportY: y, type: "mouse", button: 2 } });
    fire("pointerdown", right(1, 2));
    fire("pointerup", right(1, 2));
    fire("contextmenu", new H.mapevents.ContextMenuEvent(3, 4, fakeMap, {}));   // what the SDK fires on a right press
    const afterRight = sent.splice(0);

    fire("pointerdown", at(5, 6));
    timers.forEach((fn, i) => { timers[i] = null; if (fn) fn(); });   // held until the timer ran
    fire("pointerup", at(5, 6));
    fire("tap", at(5, 6));                                            // the click that ends it: not sent
    const afterHold = sent.splice(0);

    fire("pointerdown", at(10, 10));
    fire("pointermove", at(13, 10));                                  // 3 px: still a press
    const stillHeld = timers.filter(Boolean).length;
    fire("pointermove", at(30, 10));                                  // 20 px: a drag, the hold is cancelled
    const cancelled = timers.filter(Boolean).length;
    console.log(JSON.stringify({ afterRight, afterHold, stillHeld, cancelled }));
    """
    )
    assert report["afterRight"] == [
        {"type": "mousedown", "coordinates": [2, 1], "button": 2},
        {"type": "mouseup", "coordinates": [2, 1], "button": 2},
        {"type": "contextmenu", "coordinates": [4, 3]},
    ]
    # The held press: its mouse down, the longpress, its mouse up, and no click. The long-press menu it opens is not
    # reported as a contextmenu.
    assert report["afterHold"] == [
        {"type": "mousedown", "coordinates": [6, 5], "button": 0},
        {"type": "longpress", "coordinates": [6, 5]},
        {"type": "mouseup", "coordinates": [6, 5], "button": 0},
    ]
    assert report["stillHeld"] == 1
    assert report["cancelled"] == 0


CONTROLS_FAKES = """
const documentListeners = [];
const fakeDocument = {
  fullscreenElement: null,
  addEventListener: (type, fn) => documentListeners.push([type, fn]),
  removeEventListener: (type, fn) => { const i = documentListeners.findIndex(([t, f]) => t === type && f === fn); if (i >= 0) documentListeners.splice(i, 1); },
  createElement: () => ({ addEventListener() {}, appendChild(child) { (this.children ||= []).push(child); }, style: {} }),
};
class Control {
  setAlignment(alignment) { this.alignment = alignment; }
  renderInternal() {}
}
class Standard extends Control { constructor(name) { super(); this.name = name; } }
const H = {
  ui: {
    Control, LayoutAlignment: { TOP_LEFT: "TL", TOP_RIGHT: "TR", BOTTOM_LEFT: "BL", BOTTOM_RIGHT: "BR", RIGHT_BOTTOM: "RB" },
    ZoomControl: class extends Standard { constructor() { super("zoom"); } },
    ScaleBar: class extends Standard { constructor() { super("scalebar"); } },
    ZoomRectangle: class extends Standard { constructor() { super("zoomrectangle"); } },
    DistanceMeasurement: class extends Standard { constructor() { super("distancemeasurement"); } },
  },
};
const attached = new Map();   // name -> control, what the UI shows right now
const elements = new Map();   // name -> the element the control rendered into
const ui = {
  getControl: (name) => attached.get(name),
  addControl: (name, control) => {
    attached.set(name, control);
    const el = { children: [], appendChild(child) { this.children.push(child); } };
    elements.set(name, el);
    control.renderInternal(el, fakeDocument);   // the UI renders a control when it is added
  },
  removeControl: (name) => attached.delete(name),
};
const standard = { zoom: new H.ui.ZoomControl(), scalebar: new H.ui.ScaleBar(), mapsettings: new Standard("mapsettings") };
for (const [name, control] of Object.entries(standard)) attached.set(name, control);   // what createDefault adds
const values = { zoom_control: true, scale_bar: true, map_settings_control: true, zoom_rectangle: false, distance_measurement_control: false, fullscreen_position: "top-right", _controls_data: [] };
const model = { get: (name) => values[name] };
const container = {};
const setupControls = load("here_map_controls.js", "setupControls", { document: fakeDocument });
const names = () => [...attached.keys()].sort();
"""


def test_standard_controls_are_shown_and_hidden_from_the_model_and_the_ones_that_need_an_api_key_say_so():
    report = run_node(
        CONTROLS_FAKES
        + """
    const controls = setupControls({ H, ui, model, logic, container, defaultLayers: {} });
    const initial = names();
    values.zoom_control = false; values.zoom_rectangle = true;
    controls.syncStandardControls();
    const changed = names();
    values.zoom_control = true; values.scale_bar = false;
    controls.syncStandardControls();
    const changedAgain = names();
    values.distance_measurement_control = true;
    controls.syncStandardControls();
    const measuring = attached.get("distancemeasurement");
    values.distance_measurement_control = false;
    controls.syncStandardControls();
    const measuringOff = attached.has("distancemeasurement");
    values.distance_measurement_control = true;
    controls.syncStandardControls();
    const sameMeasuring = attached.get("distancemeasurement") === measuring && measuring.name === "distancemeasurement";
    values.distance_measurement_control = false;
    const sameZoomInstance = attached.get("zoom") === standard.zoom;

    // Without a basemap (no api_key) there is no map settings control to show.
    attached.clear();
    const bare = setupControls({ H, ui, model, logic, container, defaultLayers: null });
    values.zoom_control = true; values.scale_bar = true; values.zoom_rectangle = false; values.map_settings_control = true;
    bare.syncStandardControls();
    console.log(JSON.stringify({ initial, changed, changedAgain, measuringOff, sameMeasuring, sameZoomInstance, bare: names(), warnings }));
    """
    )
    assert report == {
        "initial": ["fullscreen", "mapsettings", "scalebar", "zoom"],
        "changed": ["fullscreen", "mapsettings", "scalebar", "zoomrectangle"],
        "changedAgain": ["fullscreen", "mapsettings", "zoom", "zoomrectangle"],
        "measuringOff": False,
        "sameMeasuring": True,  # the same control, hidden and shown again
        "sameZoomInstance": True,
        "bare": ["fullscreen", "scalebar", "zoom"],
        "warnings": ['Map: "mapsettings" control unavailable without an api_key/HERE basemap'],
    }


def test_the_fullscreen_button_follows_fullscreen_position_and_fullscreen_control_and_is_removed_on_dispose():
    report = run_node(
        CONTROLS_FAKES
        + """
    const controls = setupControls({ H, ui, model, logic, container, defaultLayers: {} });
    const fullscreen = attached.get("fullscreen");
    const first = fullscreen.alignment;
    values.fullscreen_position = "bottom-left";
    controls.updateFullscreenPosition();
    const moved = fullscreen.alignment;
    values.fullscreen_position = "nowhere";
    controls.updateFullscreenPosition();
    const fallback = fullscreen.alignment;
    const listening = documentListeners.map(([type]) => type);
    values.fullscreen_control = false;
    controls.syncStandardControls();
    const hidden = attached.has("fullscreen");
    values.fullscreen_control = true;
    controls.syncStandardControls();
    const shownAgain = attached.get("fullscreen") === fullscreen;  // the same button, where it was
    values.fullscreen_control = false;
    controls.syncStandardControls();
    controls.dispose();                                            // with the button already hidden
    console.log(JSON.stringify({ first, moved, fallback, listening, hidden, shownAgain, afterDispose: documentListeners.length, hasFullscreen: attached.has("fullscreen"), warnings }));
    """
    )
    assert report == {
        "first": "TR",
        "moved": "BL",
        "fallback": "TR",
        "listening": ["fullscreenchange"],
        "hidden": False,
        "shownAgain": True,
        "afterDispose": 0,
        "hasFullscreen": False,
        "warnings": ['Map: unknown fullscreen_position "nowhere", falling back to top-right'],
    }


def test_embedded_widget_controls_are_rebuilt_on_every_sync_and_need_a_widget_manager():
    report = run_node(
        CONTROLS_FAKES
        + """
    (async () => {
    const widgetManager = {
      get_model: (id) => Promise.resolve({ id }),
      create_view: (childModel) => Promise.resolve({ el: { for: childModel.id } }),
    };
    values._controls_data = [
      { id: "a", widget: "anywidget:abc", alignment: "TOP_LEFT", transparent_bg: true },
      { id: "b", widget: "not a reference", alignment: "TOP_LEFT" },
      { id: "c", widget: "anywidget:def", alignment: "NOWHERE" },
    ];
    const controls = setupControls({ H, ui, model, logic, container, defaultLayers: {} });

    controls.syncControls();                       // no widget manager yet: nothing, and a warning
    const withoutManager = names();
    model.widget_manager = widgetManager;
    controls.syncControls();
    const added = names();
    const alignments = { a: attached.get("control-a").alignment, c: attached.get("control-c").alignment };
    await new Promise((resolve) => setTimeout(resolve, 0));
    const transparent = elements.get("control-a").children;
    const framed = elements.get("control-c").children;
    values._controls_data = [];
    controls.syncControls();
    const afterClear = names();
    console.log(JSON.stringify({ withoutManager, added, alignments, transparent, framedChildren: framed.length, framedContent: framed[0].children, afterClear, warnings }));
    })();
    """
    )
    assert report["withoutManager"] == ["fullscreen", "mapsettings", "scalebar", "zoom"]
    assert report["added"] == ["control-a", "control-c", "fullscreen", "mapsettings", "scalebar", "zoom"]
    assert report["alignments"] == {"a": "TL", "c": "RB"}
    # A transparent control holds the widget's element itself; the others wrap it in a div.
    assert report["transparent"] == [{"for": "abc"}]
    assert report["framedChildren"] == 1
    assert report["framedContent"] == [{"for": "def"}]
    assert report["afterClear"] == ["fullscreen", "mapsettings", "scalebar", "zoom"]
    assert report["warnings"] == [
        "Map: controls need a live kernel/widget manager; skipping here.",
        'Map: unknown control alignment "NOWHERE", falling back to RIGHT_BOTTOM',
    ]


CLUSTER_FAKES = """
const layers = new Set(), providers = [], bubbles = [], warned = [];
const fitted = [], delegated = [];
const H = {
  map: { layer: { TileLayer: class { constructor(provider) { this.provider = provider; } } } },
  service: { iml: { Provider: class { constructor(service, hrn, layerId) { Object.assign(this, { service, hrn, layerId }); } } } },
};
const geoMap = {
  addLayer: (l) => layers.add(l), removeLayer: (l) => layers.delete(l),
  getViewPort: () => ({ width: 800, height: 600 }),
  setCenter: (c) => fitted.push(["center", c]), setZoom: (z) => fitted.push(["zoom", z]),
};
const platform = { getIMLService: () => "iml-service" };
let data = {};
const model = { get: (name) => data[name] };
const markerClusters = { syncMarkerClusters: () => delegated.push("sync"), dispose: () => delegated.push("dispose") };
const setupClustersAndIml = load("here_map_clusters_iml.js", "setupClustersAndIml");
const make = () => setupClustersAndIml({ H, map: geoMap, model, logic, platform, markerClusters });
"""

MARKER_CLUSTER_FAKES = """
const bubbles = [];
const view = { zoom: 3, box: [-20, -20, 20, 20] };  // west, south, east, north
const listeners = {};
const geoMap = {
  addObject: (o) => objects.add(o), removeObject: (o) => objects.delete(o),
  getZoom: () => view.zoom,
  getViewModel: () => ({ getLookAtData: () => ({ bounds: { getBoundingBox: () => ({
    getLeft: () => view.box[0], getBottom: () => view.box[1], getRight: () => view.box[2], getTop: () => view.box[3] }) } }) }),
  addEventListener: (type, fn) => { listeners[type] = fn; },
  removeEventListener: (type, fn) => { if (listeners[type] === fn) delete listeners[type]; },
};
class Group {
  constructor() { this.children = new Set(); this.listeners = {}; this.visible = true; }
  addObject(o) { this.children.add(o); } removeObject(o) { this.children.delete(o); }
  setVisibility(v) { this.visible = v; } addEventListener(type, fn) { this.listeners[type] = fn; }
}
class Marker {
  constructor(position, options) { this.position = position; this.options = options; }
  setData(d) { this.data = d; } getData() { return this.data; }
  setGeometry(p) { this.position = p; } getGeometry() { return this.position; }
}
let iconsBuilt = 0;
const H = { map: { Group, Marker, Icon: class { constructor(svg, options) { this.svg = svg; this.options = options; iconsBuilt += 1; } } } };
let now = 0, nextFrame = 1;
const frames = new Map();
const timing = {
  performance: { now: () => now },
  requestAnimationFrame: (fn) => { frames.set(nextFrame, fn); return nextFrame++; },
  cancelAnimationFrame: (id) => frames.delete(id),
};
const flush = (ms) => { now += ms; const due = [...frames.values()]; frames.clear(); due.forEach((fn) => fn(now)); };
const Supercluster = load("vendor_supercluster.js", "HereMapSupercluster");
const setupMarkerClusters = load("here_map_marker_clusters.js", "setupMarkerClusters", timing);
let data = {};
const model = { get: (name) => data[name] };
const openInfoBubble = (position, content) => bubbles.push({ position, content });
const make = () => setupMarkerClusters({ H, map: geoMap, model, logic, openInfoBubble, Supercluster });
const groups = () => [...objects];
const round = (p) => [+p.lat.toFixed(4), +p.lng.toFixed(4)];
const shown = (group) => [...group.children].map((m) => [m.data.properties.cluster ? "cluster" : "point", m.data.properties.weight, ...round(m.position)])
  .sort((a, b) => a[2] - b[2] || a[3] - b[3]);
// Three points close together, with weights 1, 2 and 3, and one far away.
const POINTS = [{ lat: 0, lng: 0, weight: 1, data: "a" }, { lat: 0.01, lng: 0, weight: 2, data: "b" },
  { lat: 0, lng: 0.01, weight: 3, data: "c" }, { lat: 5, lng: 5, data: "far" }, { lat: "bad" }];
"""


def test_cluster_icons_are_shared_within_a_sync_and_made_again_for_the_next_one():
    report = run_node(
        MARKER_CLUSTER_FAKES
        + """
    data._marker_clusters_data = [{ data_points: POINTS, eps: 32, min_weight: 2 }, { data_points: POINTS, eps: 32, min_weight: 2 }];
    const clusters = make();
    clusters.syncMarkerClusters();
    const firstSync = iconsBuilt;  // two layers showing the same pictures: one icon each
    clusters.syncMarkerClusters();
    console.log(JSON.stringify({ firstSync, secondSync: iconsBuilt - firstSync }));
    clusters.dispose();
    """
    )
    assert report == {"firstSync": 2, "secondSync": 2}  # a cluster of 6 and a point, built again after the resync


SDK_CLUSTER_FAKES = """
const layers = new Set(), providers = [], bubbles = [];
class Provider {
  constructor(...args) { this.args = args; this.listeners = {}; providers.push(this); }
  addEventListener(type, fn) { this.listeners[type] = fn; }
}
Provider.Strategy = { FASTGRID: 0, GRID: 1, DYNAMICGRID: 2 };
const H = {
  clustering: { DataPoint: class { constructor(lat, lng, weight, data) { Object.assign(this, { lat, lng, weight, data }); } }, Provider },
  map: { layer: { ObjectLayer: class { constructor(provider) { this.provider = provider; } } } },
};
const listeners = {};
const geoMap = {
  addLayer: (l) => layers.add(l), removeLayer: (l) => layers.delete(l),
  addEventListener: (type) => { listeners[type] = 1; }, removeEventListener: (type) => { delete listeners[type]; },
};
let data = {};
const model = { get: (name) => data[name] };
const openInfoBubble = (position, content) => bubbles.push({ position, content });
const setupMarkerClusters = load("here_map_marker_clusters.js", "setupMarkerClusters");
const Supercluster = load("vendor_supercluster.js", "HereMapSupercluster");
const make = () => setupMarkerClusters({ H, map: geoMap, model, logic, openInfoBubble, Supercluster });
"""


def test_with_the_sdk_clusterer_marker_clusters_are_sdk_layers_rebuilt_on_every_sync_with_their_bubble():
    report = run_node(
        SDK_CLUSTER_FAKES
        + """
    data._marker_clusters_data = [
      { data_points: [{ lat: 1, lng: 2, weight: 3, data: "x" }, { lat: 4 }, null, { lat: 5, lng: 6 }], eps: 10, min_weight: 2, min_zoom: 3, max_zoom: 9, show_bubble: true, evt_type: "pointerenter", clusterer: "sdk", strategy: "fastgrid" },
      { data_points: [], clusterer: "sdk" },
    ];
    const clusters = make();
    clusters.syncMarkerClusters();
    const first = [...layers];
    const provider = providers[0];
    const points = provider.args[0].map((p) => [p.lat, p.lng, p.weight, p.data]);
    const options = provider.args[1];
    const defaultStrategy = providers[1].args[1].clusteringOptions.strategy;
    const events = [Object.keys(provider.listeners), Object.keys(providers[1].listeners)];
    const target = (result) => ({ target: { getData: () => result } });
    provider.listeners.pointerenter(target({ isCluster: () => true, getWeight: () => 7, getPosition: () => "here" }));
    provider.listeners.pointerenter(target({ isCluster: () => false, getData: () => "single", getPosition: () => "there" }));
    provider.listeners.pointerenter(target(null));   // no result: nothing opens

    data._marker_clusters_data = [];
    clusters.syncMarkerClusters();
    const afterClear = layers.size;
    data._marker_clusters_data = [{ data_points: [], clusterer: "sdk" }];
    clusters.syncMarkerClusters();
    const viewListeners = Object.keys(listeners).sort();
    clusters.dispose();
    console.log(JSON.stringify({ firstCount: first.length, points, options, defaultStrategy, events, bubbles, afterClear,
      left: layers.size, viewListeners, listenersLeft: Object.keys(listeners).length }));
    """
    )
    assert report == {
        "firstCount": 2,
        "points": [[1, 2, 3, "x"], [5, 6, 1, None]],
        "options": {"clusteringOptions": {"minWeight": 2, "eps": 10, "strategy": 0}, "min": 3, "max": 9},
        "defaultStrategy": 2,
        "events": [["pointerenter"], []],
        "bubbles": [
            {"position": "here", "content": "7 points"},
            {"position": "there", "content": "single"},
        ],
        "afterClear": 0,
        "left": 0,
        "viewListeners": ["mapviewchange", "mapviewchangeend"],  # registered, but an SDK view never renders
        "listenersLeft": 0,
    }


def test_marker_clusters_sum_the_weights_open_light_groups_and_show_their_bubble_on_the_chosen_event():
    report = run_node(
        MARKER_CLUSTER_FAKES
        + """
    data._marker_clusters_data = [
      { data_points: POINTS, eps: 32, min_weight: 2, show_bubble: true, evt_type: "pointerenter" },
      { data_points: POINTS, eps: 32, min_weight: 7 },
    ];
    const clusters = make();
    clusters.syncMarkerClusters();
    const [first, second] = groups();
    const firstShown = shown(first), secondShown = shown(second);
    const markers = [...first.children];
    const cluster = markers.find((m) => m.data.properties.cluster), point = markers.find((m) => !m.data.properties.cluster);
    first.listeners.pointerenter({ target: cluster });
    first.listeners.pointerenter({ target: point });
    first.listeners.pointerenter({ target: {} });   // not a marker: nothing opens
    const listened = Object.keys(listeners).sort();

    data._marker_clusters_data = [{ data_points: [] }];
    clusters.syncMarkerClusters();
    const afterResync = [objects.size, groups()[0].children.size, Object.keys(groups()[0].listeners).length];
    clusters.dispose();
    console.log(JSON.stringify({ firstShown, secondShown, bubbles: bubbles.map((b) => [round(b.position), b.content]),
      listened, afterResync, left: objects.size, listenersLeft: Object.keys(listeners).length }));
    """
    )
    assert report["firstShown"] == [["cluster", 6, 0.0033, 0.0033], ["point", 1, 5, 5]]
    # The second one needs a weight of 7 to make a cluster: its group of 6 is shown as its points.
    assert report["secondShown"] == [
        ["point", 1, 0, 0],
        ["point", 3, 0, 0.01],
        ["point", 2, 0.01, 0],
        ["point", 1, 5, 5],
    ]
    assert report["bubbles"] == [[[0.0033, 0.0033], "6 points"], [[5, 5], "far"]]
    assert report["listened"] == ["mapviewchange", "mapviewchangeend"]
    assert report["afterResync"] == [1, 0, 0]
    assert report["left"] == 0
    assert report["listenersLeft"] == 0


def test_zooming_in_a_cluster_splits_into_children_that_move_out_of_it_and_zooming_out_they_move_back():
    report = run_node(
        MARKER_CLUSTER_FAKES
        + """
    data._marker_clusters_data = [{ data_points: POINTS.slice(0, 3), eps: 32, min_weight: 2 }];
    const clusters = make();
    clusters.syncMarkerClusters();
    const group = groups()[0];
    const before = shown(group);

    view.zoom = 18.4;                     // a new level: rendered on the next frame, while the camera still moves
    listeners.mapviewchange();
    listeners.mapviewchange();            // one render a frame, not one per event
    const queued = frames.size;
    flush(0);
    const split = shown(group);
    flush(125);
    const halfway = shown(group).map((s) => s[2]);
    flush(200);
    const out = shown(group);

    view.zoom = 3.2;
    listeners.mapviewchangeend();
    flush(0);
    const merging = shown(group).length;
    flush(300);
    const merged = shown(group);

    view.zoom = 3.7;                      // the same level: nothing to do while moving
    listeners.mapviewchange();
    console.log(JSON.stringify({ before, queued, split, halfway, out, merging, merged, idle: frames.size }));
    """
    )
    assert report["before"] == [["cluster", 6, 0.0033, 0.0033]]
    assert report["queued"] == 1
    # The three children start where the cluster was...
    assert report["split"] == [["point", 1, 0.0033, 0.0033], ["point", 2, 0.0033, 0.0033], ["point", 3, 0.0033, 0.0033]]
    assert all(0.0033 < lat < 0.01 or 0 <= lat < 0.0033 for lat in report["halfway"])
    # ...and end at their own places.
    assert report["out"] == [["point", 1, 0, 0], ["point", 3, 0, 0.01], ["point", 2, 0.01, 0]]
    # Zooming out, they move into the cluster, which then takes their place.
    assert report["merging"] == 3
    assert report["merged"] == [["cluster", 6, 0.0033, 0.0033]]
    assert report["idle"] == 0


def test_marker_clusters_are_hidden_outside_their_zoom_range():
    report = run_node(
        MARKER_CLUSTER_FAKES
        + """
    data._marker_clusters_data = [{ data_points: POINTS, min_zoom: 4, max_zoom: 10 }];
    const clusters = make();
    clusters.syncMarkerClusters();
    const group = groups()[0];
    const seen = [];
    for (const zoom of [3, 4, 9.5, 10.5]) { view.zoom = zoom; listeners.mapviewchangeend(); flush(300); seen.push(group.visible); }
    console.log(JSON.stringify({ seen }));
    """
    )
    assert report["seen"] == [False, True, True, False]


def test_iml_layers_are_added_per_valid_provider_and_the_map_fits_the_first_one_when_auto_fit_is_on():
    report = run_node(
        CLUSTER_FAKES
        + """
    data._iml_data = [
      { catalog_hrn: "hrn:here:data::catalog/1", layer_id: "layer", stats_bbox: [[1, 2], [3, 4]] },
      { catalog_hrn: "", layer_id: "bad" },
    ];
    data.auto_fit = false;
    const clusters = make();
    clusters.syncIMLProviders();
    const added = [...layers].map((l) => [l.provider.hrn, l.provider.layerId, l.provider.service]);
    const withoutAutoFit = fitted.length;

    data.auto_fit = true;
    clusters.syncIMLProviders();
    const afterResync = layers.size;
    const fit = fitted.map(([kind]) => kind);

    data._iml_data = [{ catalog_hrn: "hrn:here:data::catalog/2", layer_id: "l2", stats_bbox: "no box" }];
    const fittedBefore = fitted.length;
    clusters.syncIMLProviders();
    clusters.syncMarkerClusters();
    clusters.dispose();
    console.log(JSON.stringify({ added, withoutAutoFit, afterResync, fit, noBoxNoFit: fitted.length === fittedBefore, final: layers.size, delegated }));
    """
    )
    assert report == {
        "added": [["hrn:here:data::catalog/1", "layer", "iml-service"]],
        "withoutAutoFit": 0,
        "afterResync": 1,
        "fit": ["center", "zoom"],
        "noBoxNoFit": True,
        "final": 1,
        "delegated": ["sync", "dispose"],
    }


VIEW_FAKES = """
const sent = [], saved = [], calls = [];
const values = { center: [10, 20], zoom: 5, heading: 0, tilt: 0, bounds: null };
const model = {
  get: (name) => values[name],
  set: (name, value) => { values[name] = value; calls.push(["set", name]); },
  save_changes: () => saved.push(1),
  send: (message) => { if (model.broken) throw new Error("Cannot send"); sent.push(message); },
};
const view = { center: { lat: 10, lng: 20 }, zoom: 5, heading: 180, tilt: 0, size: { width: 800, height: 600 } };  // the SDK's 180 is north up
const geoMap = {
  getCenter: () => view.center,
  getZoom: () => view.zoom,
  setCenter: (c) => { calls.push(["setCenter", c]); view.center = c; },
  setZoom: (z) => { calls.push(["setZoom", z]); view.zoom = z; },
  getViewPort: () => ({ ...view.size, resize: () => calls.push(["resize"]) }),
  screenToGeo: (x, y) => (view.size.width ? { lat: 50 - y / 100, lng: x / 100 } : null),
  getViewModel: () => ({
    getLookAtData: () => ({ heading: view.heading, tilt: view.tilt }),
    setLookAtData: (data, animate) => { calls.push(["lookAt", data, animate]); },
  }),
};
const observers = [];
class FakeResizeObserver {
  constructor(callback) { this.callback = callback; observers.push(this); }
  observe(target) { this.target = target; }
  disconnect() { this.disconnected = true; }
}
const container = { id: "container" };
const setupView = load("here_map_view.js", "setupView", { ResizeObserver: FakeResizeObserver });
const make = () => setupView({ H: {}, map: geoMap, model, logic, container });
"""


def test_the_view_pushes_what_changed_on_the_map_to_the_model_and_nothing_else():
    report = run_node(
        VIEW_FAKES
        + """
    const v = make();
    v.pushToModel();                                   // nothing differs from the model but the bounds
    const first = calls.splice(0).map((c) => c[1]);
    view.center = { lat: 11, lng: 21 }; view.zoom = 7; view.heading = 210; view.tilt = 40;  // 210 in the SDK is 30 on the compass
    v.pushToModel();
    const second = calls.splice(0).map((c) => c[1]);
    view.size = { width: 0, height: 0 };               // not laid out yet: no bounds
    values.bounds = "kept";
    view.zoom = 8;
    v.pushToModel();
    console.log(JSON.stringify({ first, second, values, saved: saved.length, afterEmpty: values.bounds }));
    """
    )
    assert report["first"] == ["bounds"]
    assert report["second"] == ["center", "zoom", "heading", "tilt", "bounds"]
    assert report["values"]["center"] == [11, 21]
    assert report["values"]["zoom"] == 8
    assert report["values"]["heading"] == 30  # the compass heading, not the SDK's
    assert report["afterEmpty"] == "kept"
    assert report["saved"] == 3


def test_the_view_applies_the_model_to_the_map_without_echoing_it_back():
    report = run_node(
        VIEW_FAKES
        + """
    const v = make();
    // While the view changes the map, the map reports itself: that must not be written back to the model.
    const setCenter = geoMap.setCenter;
    geoMap.setCenter = (c) => { setCenter(c); v.pushToModel(); };
    values.center = [1, 2];
    v.onCenterChange();
    geoMap.setCenter = setCenter;
    values.zoom = 99;
    v.onZoomChange();
    values.heading = 370; values.tilt = 200;
    v.onHeadingChange();
    v.onTiltChange();
    console.log(JSON.stringify({ calls: calls.filter((c) => c[0] !== "resize") }));
    """
    )
    assert report["calls"] == [
        ["setCenter", {"lat": 1, "lng": 2}],
        ["setZoom", 22],
        ["lookAt", {"heading": 190}, None],  # 370 wraps to 10 on the compass, 190 in the SDK
        ["lookAt", {"tilt": 90}, None],
    ]


def test_the_view_reports_a_settled_gesture_and_follows_the_container_size_until_disposed():
    report = run_node(
        VIEW_FAKES
        + """
    const v = make();
    const observer = observers[0];
    v.onViewChangeEnd();
    model.broken = true;
    v.onViewChangeEnd();                               // a comm that has gone away is ignored
    let thrown = null;
    model.broken = false;
    values.center = [10, 20];
    observer.callback();
    const resized = calls.filter((c) => c[0] === "resize").length;
    v.dispose();
    console.log(JSON.stringify({ sent, resized, observes: observer.target === container, disconnected: observer.disconnected }));
    """
    )
    assert report == {
        "sent": [{"type": "viewportchange", "center": [10, 20], "zoom": 5}],
        "resized": 1,
        "observes": True,
        "disconnected": True,
    }


def test_the_view_answers_fit_bounds_and_fly_to_and_leaves_other_messages_alone():
    report = run_node(
        VIEW_FAKES
        + """
    const v = make();
    const results = {};
    results.fit = v.handleMessage({ type: "fit_bounds", bounds: [[48, 7], [49, 8]] });
    const fitted = calls.splice(0).map((c) => c[0]);
    results.badFit = v.handleMessage({ type: "fit_bounds", bounds: "nope" });
    results.fly = v.handleMessage({ type: "fly_to", center: [1, 2], zoom: 9, speed: 3 });
    results.flySlow = v.handleMessage({ type: "fly_to", center: [3, 4] });
    results.badFly = v.handleMessage({ type: "fly_to", center: null });
    results.other = v.handleMessage({ type: "add_marker" });
    console.log(JSON.stringify({ results, fitted, calls }));
    """
    )
    assert report["results"] == {
        "fit": True,
        "badFit": True,
        "fly": True,
        "flySlow": True,
        "badFly": True,
        "other": False,
    }
    assert report["fitted"] == ["setCenter", "setZoom"]
    assert report["calls"] == [
        ["lookAt", {"position": {"lat": 1, "lng": 2}, "zoom": 9}, 3],
        ["lookAt", {"position": {"lat": 3, "lng": 4}}, True],
    ]


def test_the_view_answers_to_png_with_the_captured_canvas_or_the_error():
    report = run_node(
        VIEW_FAKES
        + """
    const captured = [];
    let canvas = { toDataURL: (type) => `data:${type};base64,QUJD` };
    geoMap.capture = (callback, ui, x, y, w, h) => { captured.push([ui, x, y, w, h]); callback(canvas); };
    const ui = { id: "ui" };
    const v = setupView({ H: {}, map: geoMap, model, logic, container, ui });
    const handled = v.handleMessage({ type: "to_png", request: 1, controls: false });
    v.handleMessage({ type: "to_png", request: 2, controls: true });
    canvas = { toDataURL: () => { throw new Error("tainted canvas"); } };
    v.handleMessage({ type: "to_png", request: 3, controls: false });
    canvas = null;
    v.handleMessage({ type: "to_png", request: 4, controls: false });
    geoMap.capture = () => { throw new Error("no capture"); };
    v.handleMessage({ type: "to_png", request: 5, controls: false });
    console.log(JSON.stringify({ handled, captured, sent }));
    """
    )
    assert report["handled"] is True
    assert report["captured"] == [[None, 0, 0, 800, 600], [{"id": "ui"}, 0, 0, 800, 600]] + [[None, 0, 0, 800, 600]] * 2
    assert report["sent"] == [
        {"type": "png", "request": 1, "data": "QUJD"},
        {"type": "png", "request": 2, "data": "QUJD"},
        {"type": "png", "request": 3, "error": "tainted canvas"},
        {"type": "png", "request": 4, "error": "the map gave no canvas"},
        {"type": "png", "request": 5, "error": "no capture"},
    ]


def test_fit_map_to_bounds_centers_and_zooms_on_a_rectangle_and_ignores_anything_else():
    report = run_node(
        VIEW_FAKES
        + """
    const fit = load("here_map_view.js", "fitMapToBounds");
    fit(geoMap, logic, [[48, 7], [49, 8]]);
    const fitted = calls.splice(0);
    fit(geoMap, logic, []);
    fit(geoMap, logic, "nope");
    console.log(JSON.stringify({ fitted, calls }));
    """
    )
    assert [call[0] for call in report["fitted"]] == ["setCenter", "setZoom"]
    assert report["fitted"][0][1] == pytest.approx({"lat": 48.5, "lng": 7.5}, abs=0.01)
    assert report["calls"] == []


def test_the_map_fits_the_last_fit_bounds_on_render():
    # Issue #12: an exported page (to_html) or a late view opens at the last fit_bounds.
    esm = _assets._MAP_ESM
    assert 'model.get("_fit_bounds_on_render")' in esm
    assert "fitMapToBounds(map, logic, fit)" in esm


OVERLAY_FAKES = """
const placed = new Set(), layers = new Set(), loaded = [];
class FakeImage {
  set src(value) { this._src = value; loaded.push(value); setTimeout(() => (value.startsWith("bad") ? this.onerror(new Error("no image")) : this.onload()), 0); }
}
class Overlay {
  constructor(rect, image, options) { Object.assign(this, { rect, image, options }); }
  setMin(v) { this.min = v; } setMax(v) { this.max = v; } setOpacity(v) { this.opacity = v; } setVisibility(v) { this.visible = v; }
}
const H = { map: { Overlay }, geo: { Rect: class { constructor(top, left, bottom, right) { Object.assign(this, { top, left, bottom, right }); } } } };
const layerList = { length: 0 };
const geoMap = {
  addObject: (o) => placed.add(o), removeObject: (o) => placed.delete(o),
  addLayer: (l) => { layers.add(l); layerList.length = layers.size + 1; }, removeLayer: (l) => { layers.delete(l); layerList.length = layers.size + 1; },
  getLayers: () => layerList,
};
let data = {};
const model = { get: (name) => data[name] };
const container = { dataset: {} };
const defaultLayers = { vector: { traffic: { map: { name: "traffic" } } } };
const setupOverlays = load("here_map_overlays.js", "setupOverlays", { Image: FakeImage, setTimeout });
const make = () => setupOverlays({ H, map: geoMap, model, logic, container, defaultLayers });
"""


def test_overlays_are_images_on_a_rectangle_that_are_replaced_on_every_sync_and_skipped_when_they_do_not_load():
    report = run_node(
        OVERLAY_FAKES
        + """
    (async () => {
      data._overlays_data = [
        { bitmap: "data:one", bounding_box: { top: 2, left: 1, bottom: 0, right: 3 }, min: 3, max: 9, opacity: 0.5, visibility: false, volatility: true },
        { bitmap: "bad:image", bounding_box: { top: 2, left: 1, bottom: 0, right: 3 } },
        { bitmap: "", bounding_box: { top: 2, left: 1, bottom: 0, right: 3 } },
        { bitmap: "data:two", bounding_box: { top: 5, left: 4, bottom: 3, right: 6 } },
      ];
      const overlays = make();
      await overlays.syncOverlays();
      const first = [...placed].map((o) => ({ rect: o.rect, options: o.options, min: o.min, max: o.max, opacity: o.opacity, visible: o.visible }));
      await overlays.syncOverlays();
      const afterResync = placed.size;
      data._overlays_data = [];
      await overlays.syncOverlays();
      console.log(JSON.stringify({ first, afterResync, afterEmpty: placed.size, errors: errors.length, loaded }));
    })();
    """
    )
    assert [o["rect"] for o in report["first"]] == [
        {"top": 2, "left": 1, "bottom": 0, "right": 3},
        {"top": 5, "left": 4, "bottom": 3, "right": 6},
    ]
    assert report["first"][0] | {"rect": None} == {
        "rect": None,
        "options": {"volatility": True},
        "min": 3,
        "max": 9,
        "opacity": 0.5,
        "visible": False,
    }
    assert report["first"][1]["visible"] is True and report["first"][1]["options"] == {"volatility": False}
    assert report["afterResync"] == 2
    assert report["afterEmpty"] == 0
    assert report["errors"] == 2  # the image that failed, once per sync that had it
    assert report["loaded"].count("data:one") == 2


def test_two_overlay_syncs_at_once_leave_the_overlays_of_the_second_only_and_a_disposed_map_gets_none():
    report = run_node(
        OVERLAY_FAKES
        + """
    (async () => {
      const box = { top: 2, left: 1, bottom: 0, right: 3 };
      data._overlays_data = [{ bitmap: "data:old-1", bounding_box: box }, { bitmap: "data:old-2", bounding_box: box }];
      const overlays = make();
      const older = overlays.syncOverlays();  // waits for its first image
      data._overlays_data = [{ bitmap: "data:new", bounding_box: box }];
      const newer = overlays.syncOverlays();
      await Promise.all([older, newer]);
      const shown = [...placed].map((o) => o.image._src);
      overlays.syncOverlays();  // still loading when the view is taken down
      overlays.dispose();
      await new Promise((resolve) => setTimeout(resolve, 10));
      console.log(JSON.stringify({ shown, afterDispose: placed.size }));
    })();
    """
    )
    assert report == {"shown": ["data:new"], "afterDispose": 0}


def test_overlay_layers_are_the_sdk_layers_named_by_path_and_the_layer_count_is_published():
    report = run_node(
        OVERLAY_FAKES
        + """
    data.overlay_layers = ["vector.traffic.map", "nothing.here"];
    data.min_zoom = 3;
    const overlays = make();
    overlays.syncOverlayLayers();
    const first = { layers: layers.size, count: container.dataset.layerCount, warnings: warnings.slice() };
    data.overlay_layers = [];
    overlays.syncOverlayLayers();
    const afterClear = { layers: layers.size, count: container.dataset.layerCount };
    data.overlay_layers = ["vector.traffic.map"];
    overlays.syncOverlayLayers();
    overlays.dispose();
    console.log(JSON.stringify({ first, afterClear, left: layers.size }));
    """
    )
    assert report == {
        "first": {"layers": 1, "count": "2", "warnings": ['Map: unknown overlay layer "nothing.here", skipping']},
        "afterClear": {"layers": 0, "count": "1"},
        "left": 0,
    }


BASEMAP_FAKES = """
class Tracked {
  constructor(kind, ...args) { this.kind = kind; this.args = args; this.min = null; }
  setMin(value) { this.min = value; }
}
const H = {
  Map: { EngineType: { HARP: "harp" } },
  map: {
    provider: { ImageTileProvider: class { constructor(options) { this.options = options; } } },
    layer: { TileLayer: class extends Tracked { constructor(provider) { super("tiles", provider); this.provider = provider; } } },
    render: { harp: { Style: class { constructor(source) { this.source = source; } } } },
  },
};
const omvCalls = [];
const platform = {
  getOMVService: (options) => ({
    createLayer: (style, layerOptions) => {
      const layer = new Tracked("omv", style);
      Object.assign(layer, { style, layerOptions, service: options || null });
      omvCalls.push(layer);
      return layer;
    },
  }),
};
const named = (name) => Object.assign(new Tracked("default", name), { name });
const defaultLayers = {
  vector: { normal: { map: named("vector.normal.map"), satellite: named("vector.normal.satellite") } },
  raster: { satellite: { map: named("raster.satellite.map") } },
};
const values = { basemap: null, style: {}, basemap_style: "vector.normal.map", min_zoom: 3, language: "en" };
const model = { get: (name) => values[name] };
const container = { dataset: {} };
const baseExtras = { hereMapLogic: logic, logic };
const setupBaseLayer = load("here_map_basemap.js", "setupBaseLayer", baseExtras);
const make = (withKey = true) => setupBaseLayer({
  H, platform: withKey ? platform : null, defaultLayers: withKey ? defaultLayers : null, model, logic, container,
});
const fakeMap = { setBaseLayer: (layer) => { fakeMap.layer = layer; } };
"""


def test_the_base_layer_follows_basemap_style_and_style_and_min_zoom_from_the_model():
    report = run_node(
        BASEMAP_FAKES
        + """
    (async () => {
      const base = await make();
      base.attach(fakeMap);
      const first = [base.layer.name, base.layer.min];

      values.basemap_style = "raster.satellite.map";
      await base.onStyleChange();
      const second = [fakeMap.layer.name, fakeMap.layer.min, container.dataset.basemapStyle];

      values.basemap_style = "no.such.style";           // unknown: the default vector map, with a warning
      await base.onStyleChange();
      const third = [fakeMap.layer.name, warnings.length];

      values.min_zoom = 7;
      base.onMinZoomChange();
      const fourth = fakeMap.layer.min;

      values.basemap_style = "vector.normal.map";
      values.style = { url: "https://example.org/style.json" };    // a custom style: an OMV layer built with it
      await base.onStyleChange();
      const custom = [fakeMap.layer.kind, fakeMap.layer.style.source, fakeMap.layer.layerOptions, fakeMap.layer.min];

      values.style = { layers: [] };                               // an inline style: passed as it is
      await base.onStyleChange();
      const inline = fakeMap.layer.style.source;

      values.style = {}; values.basemap_style = "tko.normal.day";  // Japan core data: its own vector tile path
      await base.onStyleChange();
      const japan = [fakeMap.layer.service, fakeMap.layer.style.source.endsWith("tko.normal.day.json")];
      console.log(JSON.stringify({ first, second, third, fourth, custom, inline, japan }));
    })();
    """
    )
    assert report == {
        "first": ["vector.normal.map", 3],
        "second": ["raster.satellite.map", 3, "raster.satellite.map"],
        "third": ["vector.normal.map", 1],
        "fourth": 7,
        "custom": ["omv", "https://example.org/style.json", {"engineType": "harp", "lg": "en", "pois": True}, 7],
        "inline": {"layers": []},
        "japan": [{"path": "v2/vectortiles/core/mc"}, True],
    }


def test_an_external_basemap_replaces_the_base_layer_and_works_without_a_key():
    report = run_node(
        BASEMAP_FAKES
        + """
    (async () => {
      const hasExternalBasemap = load("here_map_basemap.js", "hasExternalBasemap", baseExtras);
      values.basemap = { url: "https://tiles.example.org/{z}/{x}/{y}.png", min_zoom: 2, max_zoom: 17, attribution: "(c) example" };
      const base = await make(false);        // no api_key: only an external basemap lets the map be built
      base.attach(fakeMap);
      const provider = base.layer.provider;
      const first = {
        tileSize: provider.options.tileSize, min: provider.options.min, max: provider.options.max,
        url: provider.options.getURL(4, 5, 6), copyrights: provider.getCopyrights(), layerMin: base.layer.min,
      };

      values.basemap = null;                 // cleared with no key: nothing to fall back to, keep what is shown
      await base.onStyleChange();
      const kept = [fakeMap.layer === base.layer, warnings.length];

      const check = [hasExternalBasemap(model), (values.basemap = { url: "x" }, hasExternalBasemap(model)), (values.basemap = {}, hasExternalBasemap(model))];
      console.log(JSON.stringify({ first, kept, check }));
    })();
    """
    )
    assert report == {
        "first": {
            "tileSize": 256,
            "min": 2,
            "max": 17,
            "url": "https://tiles.example.org/6/4/5.png",
            "copyrights": [{"label": "(c) example", "alt": ""}],
            "layerMin": 3,
        },
        "kept": [True, 1],
        "check": [False, True, False],
    }


SDK_FAKES = """
const created = [], loadedUrls = [];
let failing = null;
const fakeDocument = {
  querySelector: (selector) => created.find((el) => selector.includes(el.src || el.href)) || null,
  createElement: (tag) => {
    const el = {
      tag, dataset: {}, listeners: {},
      addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); },
      remove() { const i = created.indexOf(this); if (i >= 0) created.splice(i, 1); },
    };
    return el;
  },
  head: {
    appendChild: (el) => {
      created.push(el);
      if (el.tag === "script") {
        loadedUrls.push(el.src);
        setTimeout(() => (el.listeners[el.src === failing ? "error" : "load"] || []).forEach((fn) => fn()), 0);
      }
    },
  },
  createElementNS: undefined,
};
const context = { document: fakeDocument, logic, globalThis: null, setTimeout };
const sdk = (extras = {}) => {
  const ctx = { ...context, ...extras };
  ctx.globalThis = ctx;
  return ctx;
};
"""


def test_the_sdk_is_loaded_once_for_all_the_maps_and_a_failure_is_reported_in_a_box():
    report = run_node(
        SDK_FAKES
        + """
    (async () => {
      const vm2 = require("vm");
      const fresh = () => {
        created.length = 0; loadedUrls.length = 0;
        const ctx = sdk({ H: undefined });
        vm2.createContext(ctx);
        vm2.runInContext(fs.readFileSync(path.join(dir, "here_map_sdk.js"), "utf8") + "\\nthis.load = loadHereSdk; this.error = renderError;", ctx);
        return ctx;
      };
      const urls = logic.sdkScriptUrls();

      let ctx = fresh();
      failing = urls[1];
      let firstError = null;
      try { await ctx.load(); } catch (error) { firstError = error.message; }
      failing = null;
      const afterFailure = loadedUrls.length;           // the first script, and the one that failed: not the rest

      // Same page, a second map: the failed script is gone, so this one tries again and gets through.
      ctx.H = { Map: function () {} };
      const retried = await ctx.load();
      const retryDownloads = loadedUrls.length - afterFailure;

      ctx = fresh();
      let notPopulated = null;
      try { await ctx.load(); } catch (error) { notPopulated = error.message; }

      ctx = fresh();
      ctx.H = { Map: function () {} };
      const H1 = await ctx.load();
      const H2 = await ctx.load();                        // a second map of the page: no second download
      const downloads = loadedUrls.length;
      const stylesheets = created.filter((el) => el.tag === "link").map((el) => el.rel);

      const box = { children: [], appendChild(child) { this.children.push(child); } };
      ctx.error(box, new Error("it broke"));
      ctx.error(box, "plain text");
      console.log(JSON.stringify({
        firstError: firstError && firstError.replace(urls[1], "<url>"), afterFailure, notPopulated,
        retried: typeof retried.Map === "function", retryDownloads: retryDownloads === urls.length - 1,
        same: H1 === H2, downloads: downloads === urls.length, stylesheets,
        boxes: box.children.map((c) => [c.className, c.textContent]),
      }));
    })();
    """
    )
    assert report["firstError"] == "Failed to load <url>"
    assert report["afterFailure"] == 2
    assert report["retried"] is True  # a second try after the failure used to wait for ever
    assert report["retryDownloads"] is True  # the script that failed again, and the ones after it
    assert report["notPopulated"] == "HERE JS SDK loaded but window.H is not populated"
    assert report["same"] is True
    assert report["downloads"] is True
    assert report["stylesheets"] == ["stylesheet"]
    assert report["boxes"] == [["here-map-error", "Map: it broke"], ["here-map-error", "Map: plain text"]]


def test_the_sdk_stylesheet_is_also_put_in_the_shadow_root_a_map_is_in():
    # marimo draws each anywidget inside a shadow root, which the stylesheet in the <head> does not reach: the zoom
    # button of the SDK was then unstyled and covered the whole map.
    report = run_node(
        SDK_FAKES
        + """
    (async () => {
      const vm2 = require("vm");
      const ctx = sdk({ H: { Map: function () {} } });
      vm2.createContext(ctx);
      vm2.runInContext(fs.readFileSync(path.join(dir, "here_map_sdk.js"), "utf8") + "\\nthis.load = loadHereSdk;", ctx);
      const makeShadow = () => {
        const shadow = { host: {}, links: [] };
        shadow.querySelector = (selector) => shadow.links.find((el) => selector.includes(el.href)) || null;
        shadow.appendChild = (el) => shadow.links.push(el);
        return shadow;
      };
      const inShadow = (shadow) => ({ getRootNode: () => shadow });
      const [shadowA, shadowB] = [makeShadow(), makeShadow()];
      const detached = { getRootNode() { return this; } };      // not attached: its root is itself, with no host

      await ctx.load(inShadow(shadowA));
      await ctx.load(inShadow(shadowA));                          // a second map in the same root: no second link
      await ctx.load(inShadow(shadowB));
      await ctx.load(detached);
      await ctx.load();
      console.log(JSON.stringify({
        a: shadowA.links.map((el) => [el.rel, el.href === logic.SDK_STYLESHEET]),
        b: shadowB.links.length,
        head: created.filter((el) => el.tag === "link").length,  // only the <head> appends are recorded in `created`
      }));
    })();
    """
    )
    assert report["a"] == [["stylesheet", True]]
    assert report["b"] == 1
    assert report["head"] == 1  # the page's own <head>, once


def test_two_widget_modules_on_one_page_run_the_patched_core_once():
    # anywidget evaluates the module of each widget on its own, so two maps of a page are two copies of
    # here_map_sdk.js sharing one window. The patched core runs from a new Blob URL each time: before the fix the
    # second map ran it again on top of the first, and the SDK's event code recursed until the stack overflowed.
    report = run_node(
        SDK_FAKES
        + """
    (async () => {
      const vm2 = require("vm");
      let blobs = 0;
      const page = sdk({
        H: undefined,
        fetch: async () => ({ ok: true, text: async () => "u.renderOrder=e.renderOrder-1e-6,u}" }),
        Blob: class { constructor(parts) { this.parts = parts; } },
        URL: { createObjectURL: () => `blob:${++blobs}` },
        console: { warn: () => {} },
      });
      vm2.createContext(page);
      const source = fs.readFileSync(path.join(dir, "here_map_sdk.js"), "utf8");
      // One copy of the module per widget, as anywidget does, each with its own top-level scope.
      const copy = () => vm2.runInContext(`(() => { ${source}\nreturn loadHereSdk; })()`, page);
      const first = copy(), second = copy();
      const loading = first();
      page.H = { Map: function () {} };
      const [H1, H2] = await Promise.all([loading, second()]);
      const H3 = await copy()();                          // a third map, after the SDK is in
      const scripts = created.filter((el) => el.tag === "script").map((el) => el.src);
      console.log(JSON.stringify({
        same: H1 === H2 && H2 === H3, blobs: scripts.filter((src) => src.startsWith("blob:")).length,
        cdn: scripts.filter((src) => !src.startsWith("blob:")).length, urls: logic.sdkScriptUrls().length,
      }));
    })();
    """
    )
    assert report["same"] is True
    assert report["blobs"] == 1  # the patched core, once for the page
    assert report["cdn"] == report["urls"] - 1  # every other script, once


DATA_LAYER_SETUP = """
const setupDataLayers = load("here_map_data_layers.js", "setupDataLayers");
const buildLineStringFromLatLngs = (latlngs) => ({ points: latlngs });
const polygon = (x) => ({ type: "Polygon", coordinates: [[[x, 0], [x, 1], [x + 1, 1], [x, 0]]] });
const feature = (id, geometry, properties = {}) => ({ type: "Feature", id, geometry, properties });
const draw = (layerData) => {
  const data = [layerData];
  const model = { get: (name) => (name === "_layers_data" ? data : undefined), send: () => {} };
  const layers = setupDataLayers({
    H, map, model, logic, openInfoBubble: () => null, closeInfoBubble: () => {}, pointerMoveDue: () => true,
    buildLineStringFromLatLngs,
  });
  layers.sync();
  return [...objects];
};
"""


def test_polygons_get_their_extrusion_and_elevation_from_a_number_a_property_or_a_shorthand_and_extruded_ones_ignore_hover():
    report = run_node(
        DATA_LAYER_FAKES
        + DATA_LAYER_SETUP
        + """
    const drawn = draw({
      data: { type: "FeatureCollection", features: [
        feature("tall", polygon(0), { h: 100, e: 7 }),
        feature("flat", polygon(2), { h: 0, e: 0 }),
        feature("multi", { type: "MultiPolygon", coordinates: [polygon(4).coordinates, polygon(6).coordinates] }, { h: 50 }),
      ] },
      style: { fillColor: "#112233" },
      extrusion: { property: "h", range: [0, 100] },
      elevation_by: "e",
      hover_style: { lineWidth: 5 },
    });
    const byId = Object.fromEntries(drawn.map((o) => [o.__hereContext.id, o]));
    const hover = (id) => { byId[id].fire("pointerenter", {}); return byId[id].style; };
    console.log(JSON.stringify({
      ids: Object.keys(byId).sort(),
      tall: byId["tall:0"].args[1], flat: byId["flat:0"].args[1], multi0: byId["multi:0"].args[1].extrusion, multi1: byId["multi:1"].args[1].extrusion,
      hoverTall: hover("tall:0") || null, hoverFlat: hover("flat:0"),
      ring: byId["tall:0"].args[0].ring.points.length,
    }));
    """
    )
    assert report["ids"] == ["flat:0", "multi:0", "multi:1", "tall:0"]
    assert report["tall"] == {"style": {"fillColor": "#112233"}, "extrusion": 100, "elevation": 7}
    assert report["flat"] == {"style": {"fillColor": "#112233"}}
    assert report["multi0"] == report["multi1"] == 50
    assert report["hoverTall"] is None  # an extruded polygon would grow from the ground again: no hover style
    assert report["hoverFlat"] == {"lineWidth": 5}
    assert report["ring"] == 3


def test_a_geojson_polygon_with_a_hole_is_drawn_with_its_hole():
    report = run_node(
        DATA_LAYER_FAKES
        + DATA_LAYER_SETUP
        + """
    const square = [[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]];
    const hole = [[1, 1], [2, 1], [2, 2], [1, 1]];
    const [drawn] = draw({ data: { type: "FeatureCollection", features: [feature("a", { type: "Polygon", coordinates: [square, hole] })] } });
    const geometry = drawn.args[0];
    console.log(JSON.stringify({ exterior: geometry.ring.points.length, holes: geometry.holes.map((h) => h.points.length) }));
    """
    )
    assert report == {"exterior": 4, "holes": [3]}


def test_points_take_their_color_size_and_style_from_the_layer_the_feature_and_its_properties():
    report = run_node(
        DATA_LAYER_FAKES
        + DATA_LAYER_SETUP
        + """
    const drawn = draw({
      data: { type: "FeatureCollection", features: [
        feature("a", { type: "Point", coordinates: [1, 2] }, { c: "#00ff00", n: 0 }),
        feature("b", { type: "Point", coordinates: [3, 4] }, { c: "#ff0000", n: 10, style: { lineWidth: 3 } }),
        feature("nowhere", { type: "Point", coordinates: [] }),
        feature("m", { type: "MultiPoint", coordinates: [[5, 6], [7, 8]] }, { c: "#0000ff", n: 5 }),
      ] },
      point_style: { radius: 4, lineWidth: 0 },
      color_by: "c",
      size_by: { property: "n", range: [4, 14] },
    });
    const byId = Object.fromEntries(drawn.map((o) => [o.__hereContext.id, o]));
    const markup = (id) => byId[id].args[1].icon.markup;
    console.log(JSON.stringify({
      ids: Object.keys(byId).sort(),
      a: [markup("a").includes('fill="#00ff00"'), markup("a").includes('r="4"')],
      b: [markup("b").includes('fill="#ff0000"'), markup("b").includes('r="14"'), markup("b").includes('stroke-width="3"')],
      m: [markup("m:0").includes('fill="#0000ff"'), markup("m:1").includes('fill="#0000ff"')],
      positions: [byId.a.args[0], byId["m:1"].args[0]],
    }));
    """
    )
    assert report["ids"] == ["a", "b", "m:0", "m:1"]  # the point with no position is skipped, quietly
    assert report["a"] == [True, True]
    assert report["b"] == [True, True, True]  # the feature's own style wins over the layer's point_style
    assert report["m"] == [True, True]
    assert report["positions"] == [{"lat": 2, "lng": 1}, {"lat": 8, "lng": 7}]


def test_lines_and_features_without_an_id_are_numbered_by_their_place_in_the_data_and_each_part_of_a_line_has_its_own():
    report = run_node(
        DATA_LAYER_FAKES
        + DATA_LAYER_SETUP
        + """
    const drawn = draw({
      data: { type: "FeatureCollection", features: [
        { type: "Feature", geometry: { type: "LineString", coordinates: [[0, 0], [1, 1]] }, properties: { w: 8 } },
        { type: "Feature", geometry: { type: "MultiLineString", coordinates: [[[0, 0], [1, 1]], [[2, 2], [3, 3]]] }, properties: {} },
      ] },
      style: { strokeColor: "#abcdef" },
      style_by: { lineWidth: { property: "w", range: [1, 10] } },
      tooltip: "w",
    });
    const byId = Object.fromEntries(drawn.map((o) => [o.__hereContext.id, o]));
    console.log(JSON.stringify({
      ids: Object.keys(byId).sort(),
      style: byId["0:0"].args[1], second: byId["1:1"].args[0].points.length,
      kind: byId["0:0"].__hereContext.kind, listeners: Object.keys(byId["0:0"].listeners).sort(),
    }));
    """
    )
    assert report["ids"] == ["0:0", "1:0", "1:1"]
    assert report["style"] == {
        "style": {"strokeColor": "#abcdef", "lineWidth": 1}
    }  # one value: the domain is that value, so the low end of the range [1, 10]
    assert report["second"] == 2
    assert report["kind"] == "feature"
    assert report["listeners"] == ["pointerenter", "pointerleave", "pointermove"]


def test_a_heatmap_takes_its_points_from_float32_buffers_and_drops_the_ones_that_are_not_numbers():
    report = run_node(
        """
    // The buffers are made here: the file is given this realm's typed arrays, or `instanceof` would not know them.
    const setupHeatmaps = load("here_map_heatmap.js", "setupHeatmaps", { ArrayBuffer, Float32Array });
    const providers = [];
    class Provider { constructor(options) { this.options = options; this.points = []; providers.push(this); } addData(p) { this.points.push(...p); } }
    const H = { data: { heatmap: { Provider, Colors: class { constructor(stops, interpolate) { Object.assign(this, { stops, interpolate }); } } } },
      map: { layer: { TileLayer: class { constructor(provider) { this.provider = provider; } } } } };
    const layers = [];
    const fakeMap = { addLayer: (l) => layers.push(l), removeLayer: () => {} };
    const f32 = (values) => new Float32Array(values).buffer;
    const data = [
      { heatmap_data: { encoding: "float32-le", length: 3, lat: f32([1, NaN, 3]), lng: f32([2, 4, 6]), value: f32([5, 6, 7]) }, opacity: 0.4, assume_values: true },
      { heatmap_data: { encoding: "float32-le", length: 2, lat: f32([1]), lng: f32([2, 3]), value: f32([4, 5]) } },
      { data: [], colors: {}, type: "value", coarseness: 0, sample_depth: 8 },
    ];
    const model = { get: () => data };
    let wrongLength = null;
    const heatmaps = setupHeatmaps({ H, map: fakeMap, model, logic });
    try { heatmaps.sync(); } catch (error) { wrongLength = error.message; }
    data.splice(1, 1);
    providers.length = 0; layers.length = 0;
    heatmaps.sync();
    console.log(JSON.stringify({
      wrongLength, points: providers[0].points, options: providers[0].options,
      emptyAdded: providers[1].points.length, emptyColors: "colors" in providers[1].options, layers: layers.length,
      detail: providers[1].options,
    }));
    """
    )
    assert report["wrongLength"] == "Heatmap latitude has 1 values; expected 2"
    assert report["points"] == [{"lat": 1, "lng": 2, "value": 5}, {"lat": 3, "lng": 6, "value": 7}]
    assert report["options"] == {"opacity": 0.4, "assumeValues": True}
    assert report["emptyAdded"] == 0
    assert report["emptyColors"] is False
    assert report["layers"] == 2
    assert report["detail"] == {"opacity": 1, "assumeValues": False, "type": "value", "coarseness": 0, "sampleDepth": 8}


def test_a_cancelled_heatmap_tile_is_not_reported_as_failed_but_a_real_failure_is():
    # SDK 3.2's heatmap provider calls onError for a tile the map cancelled, and the map never asks for a failed tile
    # again: a quarter of the heatmap stayed empty.
    report = run_node(
        """
    const setupHeatmaps = load("here_map_heatmap.js", "setupHeatmaps", { ArrayBuffer, Float32Array });
    const jobs = [];
    class Provider {
      constructor(options) { this.options = options; }
      addData() {}
      requestInternal(x, y, z, onSuccess, onError) {
        const job = { tile: [x, y, z], onSuccess, onError, cancelled: false, cancel() { this.cancelled = true; this.onError(); } };
        jobs.push(job);
        return job;
      }
    }
    const H = { data: { heatmap: { Provider, Colors: class {} } }, map: { layer: { TileLayer: class { constructor(p) { this.provider = p; } } } } };
    const layers = [];
    const heatmaps = setupHeatmaps({ H, map: { addLayer: (l) => layers.push(l), removeLayer: () => {} }, model: { get: () => [{ data: [] }] }, logic });
    heatmaps.sync();
    const provider = layers[0].provider;
    const seen = [];
    const record = (name) => (value) => seen.push([name, value === undefined ? "undefined" : value]);
    const cancelled = provider.requestInternal(1, 2, 3, record("ok"), record("error"));
    cancelled.cancel();
    provider.requestInternal(4, 5, 6, record("ok"), record("error"));
    jobs[1].onError("broken");
    provider.requestInternal(7, 8, 9, record("ok"), record("error"));
    jobs[2].onSuccess("tile");
    console.log(JSON.stringify({ seen, tiles: jobs.map((j) => j.tile), sdkCancelled: jobs[0].cancelled }));
    """
    )
    assert report["seen"] == [["error", "broken"], ["ok", "tile"]]
    assert report["tiles"] == [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
    assert report["sdkCancelled"] is True


def test_tile_layers_are_image_tile_layers_with_their_url_zooms_size_opacity_and_attribution():
    report = run_node(
        """
    const setupTileLayers = load("here_map_tile_layers.js", "setupTileLayers");
    class ImageTileProvider { constructor(options) { this.options = options; } }
    class TileLayer { constructor(provider) { this.provider = provider; } }
    const H = { map: { provider: { ImageTileProvider }, layer: { TileLayer } } };
    const layers = new Set();
    const fakeMap = { addLayer: (l) => layers.add(l), removeLayer: (l) => layers.delete(l) };
    let data = [
      { url: "https://t.test/{z}/{x}/{y}.png", min_zoom: 2, max_zoom: 18, tile_size: 512, opacity: 0.5, attribution: "(c) t" },
      { url: "https://w.test/?TileMatrix={z}&TileCol={x}&TileRow={y}", min_zoom: 0, max_zoom: 22, tile_size: 256, opacity: 1, attribution: "" },
    ];
    const model = { get: (name) => (name === "_tile_layers_data" ? data : undefined) };
    const tiles = setupTileLayers({ H, map: fakeMap, model, logic });
    tiles.sync();
    const [first, second] = [...layers];
    const o = first.provider.options;
    const report = {
      count: layers.size,
      options: { min: o.min, max: o.max, tileSize: o.tileSize, opacity: o.opacity },
      url: o.getURL(3, 4, 5), wmts: second.provider.options.getURL(3, 4, 5),
      copyrights: first.provider.getCopyrights(), noCopyrights: second.provider.getCopyrights === undefined,
    };
    data = data.slice(1);
    tiles.sync();
    report.afterResync = layers.size;
    report.removedFirst = !layers.has(first);
    tiles.dispose();
    report.left = layers.size;
    console.log(JSON.stringify(report));
    """
    )
    assert report == {
        "count": 2,
        "options": {"min": 2, "max": 18, "tileSize": 512, "opacity": 0.5},
        "url": "https://t.test/5/3/4.png",
        "wmts": "https://w.test/?TileMatrix=5&TileCol=3&TileRow=4",
        "copyrights": [{"label": "(c) t", "alt": ""}],
        "noCopyrights": True,
        "afterResync": 1,
        "removedFirst": True,
        "left": 0,
    }


DRAW_FAKES = """
const sent = [], behaviorCalls = [], controls = new Map(), mapListeners = {}, docListeners = {};
const placed = new Set();
class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.dataset = {}; this.listeners = {}; this.classes = new Set(); }
  appendChild(child) { this.children.push(child); return child; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  get classList() { const c = this.classes; return { toggle: (n, on) => (on ? c.add(n) : c.delete(n)) }; }
}
const fakeDocument = {
  createElement: (tag) => new Element(tag),
  addEventListener: (t, fn) => (docListeners[t] = fn), removeEventListener: (t) => delete docListeners[t],
};
class Point { constructor(lat, lng) { Object.assign(this, { lat, lng }); } distance(o) { return Math.round(Math.hypot(o.lat - this.lat, o.lng - this.lng) * 1000); } }
class Shape { constructor(...args) { this.args = args; } }
const H = {
  mapevents: { Behavior: { Feature: { PANNING: 1, DBL_TAP_ZOOM: 8 } } },
  ui: { Control: class { setAlignment(a) { this.alignment = a; } renderInternal() {} }, LayoutAlignment: { LEFT_TOP: "LT", TOP_LEFT: "TL" } },
  geo: { LineString: class { constructor() { this.points = []; } pushPoint(p) { this.points.push(p); } }, Rect: class extends Shape {} },
  map: { Polyline: class extends Shape {}, Rect: class extends Shape {}, Circle: class extends Shape {} },
};
// One pixel on screen is one hundredth of a degree: two clicks less than 6 px apart are the same point.
const fakeMap = {
  addEventListener: (t, fn) => (mapListeners[t] = fn), removeEventListener: (t) => delete mapListeners[t],
  screenToGeo: (x, y) => new Point(y / 100, x / 100), geoToScreen: (p) => ({ x: p.lng * 100, y: p.lat * 100 }),
  addObject: (o) => placed.add(o), removeObject: (o) => placed.delete(o),
};
const ui = {
  addControl: (name, control) => { controls.set(name, control); control.el = new Element("div"); control.renderInternal(control.el, fakeDocument); },
  removeControl: (name) => controls.delete(name),
};
const behavior = { enable: (f) => behaviorCalls.push(["enable", f]), disable: (f) => behaviorCalls.push(["disable", f]) };
let data = { tools: ["marker", "polyline", "polygon", "rectangle", "circle"], style: { strokeColor: "#f00" }, alignment: "TOP_LEFT" };
const model = { get: () => data, send: (m) => sent.push(m) };
const setupDrawing = load("here_map_draw.js", "setupDrawing", { document: fakeDocument });
const drawing = setupDrawing({ H, map: fakeMap, model, logic, ui, behavior });
drawing.sync();
const button = (tool) => controls.get("draw").el.children[0].children.find((b) => b.dataset.tool === tool);
const click = (tool) => button(tool).listeners.click[0]();
const at = (x, y) => ({ currentPointer: { viewportX: x, viewportY: y } });
const fire = (type, x, y) => mapListeners[type](x === undefined ? {} : at(x, y));
"""


def test_the_toolbar_has_a_button_for_each_tool_and_a_tool_blocks_the_gesture_it_uses_while_it_is_picked():
    report = run_node(
        DRAW_FAKES
        + """
    const toolbar = controls.get("draw");
    const tools = toolbar.el.children[0].children.map((b) => b.dataset.tool);
    click("rectangle");
    const active = [...button("rectangle").classes];
    click("polygon");                       // another tool: the first one is put down
    click("polygon");                       // the same one again: put down
    const afterToggle = [...button("polygon").classes];
    data = { tools: [] };
    drawing.sync();
    console.log(JSON.stringify({ tools, alignment: toolbar.alignment, active, afterToggle, behaviorCalls, hasToolbar: controls.has("draw") }));
    """
    )
    assert report == {
        "tools": ["marker", "polyline", "polygon", "rectangle", "circle"],
        "alignment": "TL",
        "active": ["here-map-draw-active"],
        "afterToggle": [],
        "behaviorCalls": [["disable", 1], ["enable", 1], ["disable", 8], ["enable", 8]],
        "hasToolbar": False,
    }


def test_markers_lines_and_polygons_are_sent_once_drawn_and_the_clicks_of_a_double_click_count_once():
    report = run_node(
        DRAW_FAKES
        + """
    fire("tap", 100, 200);                  // no tool: nothing
    click("marker");
    fire("tap", 150, 250);
    click("polyline");
    fire("tap", 0, 0); fire("tap", 1000, 0);
    const previews = placed.size;
    fire("tap", 1000, 1000); fire("tap", 1002, 1001); fire("dbltap");   // the last point, clicked twice
    click("polygon");
    fire("tap", 0, 0); fire("tap", 500, 0); fire("tap", 502, 0); fire("dbltap");  // two distinct points: not a polygon
    console.log(JSON.stringify({ sent, previews, left: placed.size }));
    """
    )
    assert report["sent"] == [
        {"type": "draw_created", "shape": "marker", "points": [[2.5, 1.5]]},
        {"type": "draw_created", "shape": "polyline", "points": [[0, 0], [0, 10], [10, 10]]},
    ]
    assert report["previews"] == 1  # the dashed line drawn so far
    assert report["left"] == 0  # no preview stays once a shape is sent or dropped


def test_rectangles_and_circles_are_drawn_by_dragging_and_escape_drops_one_then_puts_the_tool_down():
    report = run_node(
        DRAW_FAKES
        + """
    click("rectangle");
    fire("dragstart", 500, 100); fire("drag", 300, 400);
    const preview = [...placed][0];
    fire("dragend", 200, 400);              // from (1, 5) to (4, 2): the corners are put in order
    click("circle");
    fire("dragstart", 100, 100); fire("drag", 400, 500); fire("dragend", 400, 500);
    fire("dragstart", 100, 100); fire("drag", 200, 200);
    docListeners.keydown({ key: "Escape" });   // drops the circle being drawn
    const afterFirstEscape = [placed.size, [...button("circle").classes]];
    docListeners.keydown({ key: "Escape" });   // puts the tool down
    const afterSecondEscape = [...button("circle").classes];
    drawing.dispose();
    console.log(JSON.stringify({
      sent, previewIsRect: preview instanceof H.map.Rect, afterFirstEscape, afterSecondEscape,
      listening: Object.keys(mapListeners).length + Object.keys(docListeners).length, toolbar: controls.has("draw"),
    }));
    """
    )
    assert report["sent"] == [
        {"type": "draw_created", "shape": "rectangle", "points": [[1, 2], [4, 5]]},
        {"type": "draw_created", "shape": "circle", "points": [[1, 1]], "radius": 5000},
    ]
    assert report["previewIsRect"] is True
    assert report["afterFirstEscape"] == [0, ["here-map-draw-active"]]
    assert report["afterSecondEscape"] == []
    assert report["listening"] == 0
    assert report["toolbar"] is False


def test_bubbles_open_update_close_and_tell_python_when_their_close_button_is_used():
    report = run_node(
        """
    const setupBubbles = load("here_map_bubbles.js", "setupBubbles");
    class InfoBubble {
      constructor(position, options) { this.position = position; this.content = options.content; this.state = "OPEN"; this.listeners = []; }
      addEventListener(name, fn) { if (name === "statechange") this.listeners.push(fn); }
      getState() { return this.state; }
      setPosition(p) { this.position = p; }
      setContent(c) { this.content = c; }
      close() { this.state = "CLOSED"; this.listeners.forEach((fn) => fn({ target: this })); }
    }
    InfoBubble.State = { OPEN: "OPEN", CLOSED: "CLOSED" };
    const H = { ui: { InfoBubble } };
    const onUi = new Set();
    const ui = { addBubble: (b) => onUi.add(b), removeBubble: (b) => { onUi.delete(b); b.close(); } };
    let data = [{ id: 1, lat: 1, lng: 2, content: "a" }, { id: 2, lat: 3, lng: 4, content: "b" }];
    const sent = [];
    const model = { get: (name) => (name === "_bubbles_data" ? data : undefined), send: (m) => sent.push(m) };
    const bubbles = setupBubbles({ H, ui, model });
    bubbles.sync();
    const [first, second] = [...onUi];
    const report = { opened: onUi.size, first: [first.position, first.content] };
    data = [{ id: 1, lat: 5, lng: 6, content: "c" }, data[1]];
    bubbles.sync();
    report.updated = [first.position, first.content, onUi.size];
    second.close();  // the close button
    report.afterClose = [onUi.size, sent];
    data = [];  // Python removed bubble 1, and bubble 2 after the message
    bubbles.sync();
    report.afterRemove = [onUi.size, sent.length];
    data = [{ id: 3, lat: 0, lng: 0, content: "d" }];
    bubbles.sync();
    bubbles.dispose();
    report.afterDispose = [onUi.size, sent.length];
    console.log(JSON.stringify(report));
    """
    )
    assert report == {
        "opened": 2,
        "first": [{"lat": 1, "lng": 2}, "a"],
        "updated": [{"lat": 5, "lng": 6}, "c", 2],
        "afterClose": [1, [{"type": "bubble_closed", "id": 2}]],
        # Removing a bubble from Python closes it too; that must not be reported back as a click.
        "afterRemove": [0, 1],
        "afterDispose": [0, 1],
    }


EDIT_FAKES = """
const sent = [], behaviorCalls = [], listeners = {}, placed = new Set();
class Point {
  constructor(lat, lng) { Object.assign(this, { lat, lng }); }
  walk(bearing, meters) { return new Point(this.lat, this.lng + meters / 1000); }  // 1 km east is 1 degree here
  distance(o) { return Math.round(Math.hypot(o.lat - this.lat, o.lng - this.lng) * 1000); }
}
class Obj {
  constructor(...args) { this.args = args; }
  setGeometry(g) { this.geometry = g; }
  setBoundingBox(b) { this.box = b; }
  setCenter(c) { this.center = c; }
  setRadius(r) { this.radius = r; }
}
const H = {
  mapevents: { Behavior: { Feature: { PANNING: 1 } } },
  geo: {
    Point,
    LineString: class { constructor() { this.points = []; } pushPoint(p) { this.points.push([p.lat, p.lng]); } },
    Polygon: class { constructor(exterior, holes) { this.exterior = exterior.points; this.holes = holes.map((h) => h.points); } },
    Rect: class { constructor(top, left, bottom, right) { Object.assign(this, { top, left, bottom, right }); } },
  },
  map: { Marker: class extends Obj { getGeometry() { return this.args[0]; } }, Icon: class {} },
};
const fakeMap = {
  addEventListener: (t, fn) => (listeners[t] = fn), removeEventListener: (t) => delete listeners[t],
  addObject: (o) => placed.add(o), removeObject: (o) => placed.delete(o),
  screenToGeo: (x, y) => new Point(y, x),
};
const behavior = { enable: (f) => behaviorCalls.push(["enable", f]), disable: (f) => behaviorCalls.push(["disable", f]) };
const shapes = {};
const add = (kind, data) => { const object = new Obj(); object.__hereContext = { kind, id: data.id }; shapes[kind + data.id] = { object, data }; return object; };
const findShape = (kind, id) => shapes[kind + id] || null;
const setupEditing = load("here_map_edit.js", "setupEditing");
const editing = setupEditing({ H, map: fakeMap, model: { send: (m) => sent.push(m) }, behavior, findShape });
const at = (h) => h.geometry || h.args[0];
// The vertex, corner or center handles; the middle-of-a-side ones apart.
const handles = () => [...placed].filter((h) => h.__editIndex !== undefined).map(at).map((p) => [p.lat, p.lng]);
const midpoints = () => [...placed].filter((h) => h.__editInsert !== undefined).map(at).map((p) => [p.lat, p.lng]);
const drag = (index, lat, lng) => {
  const handle = [...placed][index];
  const at = { currentPointer: { viewportX: lng, viewportY: lat }, target: handle };
  listeners.dragstart(at); listeners.drag(at); listeners.dragend(at);
};
"""


def test_editing_a_polygon_moves_one_vertex_keeps_its_holes_and_sends_the_new_points():
    report = run_node(
        EDIT_FAKES
        + """
    const polygon = add("polygon", { id: 7, points: [[0, 0], [0, 4], [4, 4]], holes: [[[1, 2], [2, 3], [3, 2]]] });
    editing.tap(polygon);
    const report = { handles: handles(), selected: editing.hasSelection() };
    drag(1, 1, 5);
    report.live = { exterior: polygon.geometry.exterior, holes: polygon.geometry.holes };
    report.sent = sent.slice();
    report.after = handles();
    report.behavior = behaviorCalls;
    editing.tap(null);  // a click on the ground lets it go
    report.afterDeselect = [placed.size, editing.hasSelection()];
    console.log(JSON.stringify(report));
    """
    )
    assert report == {
        "handles": [[0, 0], [0, 4], [4, 4]],
        "selected": True,
        "live": {"exterior": [[0, 0], [1, 5], [4, 4]], "holes": [[[1, 2], [2, 3], [3, 2]]]},
        "sent": [
            {
                "type": "draw_edited",
                "shape": "polygon",
                "id": 7,
                "points": [[0, 0], [1, 5], [4, 4]],
                "holes": [[[1, 2], [2, 3], [3, 2]]],
            }
        ],
        "after": [[0, 0], [1, 5], [4, 4]],
        "behavior": [["disable", 1], ["enable", 1]],
        "afterDeselect": [0, False],
    }


def test_a_side_handle_adds_a_vertex_and_a_double_click_removes_one_down_to_the_fewest():
    report = run_node(
        EDIT_FAKES
        + """
    const polygon = add("polygon", { id: 7, points: [[0, 0], [0, 4], [4, 4]], holes: [] });
    editing.tap(polygon);
    const report = { sides: midpoints() };
    drag(3, 1, 3);  // the middle of the first side, dragged off it
    report.added = [sent.at(-1).points, polygon.geometry.exterior, handles(), midpoints().length];
    const vertex = [...placed].find((h) => h.__editIndex === 1);
    report.removed = [editing.dblTap(vertex), sent.at(-1).points, handles()];
    const last = [...placed].find((h) => h.__editIndex === 0);
    report.fewest = [editing.dblTap(last), sent.length];
    report.notAHandle = editing.dblTap(polygon);
    const line = add("polyline", { id: 3, points: [[0, 0], [1, 1], [2, 0]] });
    editing.tap(line);
    report.lineSides = midpoints();
    const rect = add("rectangle", { id: 1, bounds: [[0, 0], [2, 3]] });
    editing.tap(rect);
    report.rect = [midpoints(), editing.dblTap([...placed][0]), sent.length];
    console.log(JSON.stringify(report));
    """
    )
    assert report["sides"] == [[0, 2], [2, 4], [2, 2]]  # a polygon's last side closes it
    points = [[0, 0], [1, 3], [0, 4], [4, 4]]
    assert report["added"] == [points, points, points, 4]
    assert report["removed"] == [True, [[0, 0], [0, 4], [4, 4]], [[0, 0], [0, 4], [4, 4]]]
    assert report["fewest"] == [False, 2]  # a polygon keeps 3 vertices: nothing sent
    assert report["notAHandle"] is False
    assert report["lineSides"] == [[0.5, 0.5], [1.5, 0.5]]  # a polyline has no closing side
    assert report["rect"] == [[], False, 2]


def test_editing_a_rectangle_keeps_the_opposite_corner_and_a_circle_moves_or_resizes():
    report = run_node(
        EDIT_FAKES
        + """
    const rect = add("rectangle", { id: 1, bounds: [[0, 0], [2, 3]] });
    editing.tap(rect);
    const report = { corners: handles() };
    drag(2, 5, 4);  // the north-east corner, past the old one
    report.rect = [sent.at(-1).bounds, rect.box];
    const circle = add("circle", { id: 2, center: [10, 10], radius: 2000 });
    editing.tap(circle);
    report.circleHandles = handles();
    drag(1, 10, 15);  // the edge: 5 degrees east, so 5000 m here
    report.radius = [sent.at(-1).radius, circle.radius];
    drag(0, 20, 20);  // the center
    report.center = [sent.at(-1).center, sent.at(-1).radius, handles()];
    console.log(JSON.stringify(report));
    """
    )
    assert report == {
        "corners": [[0, 0], [0, 3], [2, 3], [2, 0]],
        "rect": [[[0, 0], [5, 4]], {"top": 5, "left": 0, "bottom": 0, "right": 4}],
        "circleHandles": [[10, 10], [10, 12]],
        "radius": [5000, 5000],
        "center": [[20, 20], 5000, [[20, 20], [20, 25]]],
    }


def test_delete_sends_the_selected_shape_and_a_marker_is_not_editable():
    report = run_node(
        EDIT_FAKES
        + """
    const line = add("polyline", { id: 3, points: [[0, 0], [1, 1]] });
    const report = { nothingSelected: editing.remove() };
    const marker = new Obj(); marker.__hereContext = { kind: "marker", id: 9 };
    editing.tap(marker);
    report.marker = editing.hasSelection();
    editing.tap(line);
    report.removed = editing.remove();
    report.sent = sent;
    report.left = [placed.size, editing.hasSelection()];
    console.log(JSON.stringify(report));
    """
    )
    assert report == {
        "nothingSelected": False,
        "marker": False,
        "removed": True,
        "sent": [{"type": "draw_deleted", "shape": "polyline", "id": 3}],
        "left": [0, False],
    }


def test_the_edit_tool_hands_taps_and_keys_to_the_editor_and_is_hidden_without_one():
    report = run_node(
        DRAW_FAKES.replace(
            'tools: ["marker", "polyline", "polygon", "rectangle", "circle"]', 'tools: ["marker", "edit"]'
        )
        + """
    const report = { withoutEditor: controls.get("draw").el.children[0].children.map((b) => b.dataset.tool) };
    const calls = [];
    let selection = false;
    const editing = {
      tap: (t) => { calls.push(["tap", t]); selection = true; }, deselect: () => { calls.push(["deselect"]); selection = false; },
      remove: () => { calls.push(["remove"]); selection = false; }, hasSelection: () => selection,
      refresh: () => calls.push(["refresh"]), dispose: () => calls.push(["dispose"]),
    };
    const withEditor = setupDrawing({ H, map: fakeMap, model, logic, ui, behavior, editing });
    withEditor.sync();
    report.withEditor = controls.get("draw").el.children[0].children.map((b) => b.dataset.tool);
    calls.length = 0;
    click("edit");
    mapListeners.tap({ target: "a shape" });
    let prevented = false;
    docListeners.keydown({ key: "Backspace", preventDefault: () => (prevented = true) });
    mapListeners.tap({ target: "a shape" });
    docListeners.keydown({ key: "Escape" });  // lets the shape go, the tool stays
    report.toolStays = button("edit").classes.has("here-map-draw-active");
    docListeners.keydown({ key: "Escape" });  // puts the tool down
    report.toolDown = !button("edit").classes.has("here-map-draw-active");
    withEditor.refreshEditing();
    report.calls = calls.map((c) => c[0]);
    report.prevented = prevented;
    report.sent = sent;
    console.log(JSON.stringify(report));
    """
    )
    assert report == {
        "withoutEditor": ["marker"],
        "withEditor": ["marker", "edit"],
        "toolStays": True,
        "toolDown": True,
        "calls": ["deselect", "tap", "remove", "tap", "deselect", "deselect", "refresh"],
        "prevented": True,
        "sent": [],
    }


def test_dragging_the_selected_shape_moves_it_whole_holes_and_handles_included():
    report = run_node(
        EDIT_FAKES
        + """
    const polygon = add("polygon", { id: 7, points: [[0, 0], [0, 4], [4, 4]], holes: [[[1, 2], [2, 3], [3, 2]]] });
    const other = add("circle", { id: 8, center: [9, 9], radius: 1000 });
    const report = { beforeSelect: polygon.draggable === true };
    editing.tap(polygon);
    report.draggable = [polygon.draggable, other.draggable === true];
    const ev = (lat, lng, target) => ({ currentPointer: { viewportX: lng, viewportY: lat }, target });
    listeners.dragstart(ev(1, 1, polygon));
    listeners.drag(ev(2, 3, polygon));
    report.live = { exterior: polygon.geometry.exterior, holes: polygon.geometry.holes, handles: handles() };
    listeners.dragend(ev(3, 4, polygon));
    report.sent = sent.slice();
    report.behavior = behaviorCalls.slice();
    listeners.dragstart(ev(9, 9, other));  // a shape that is not selected: the map pans, nothing is sent
    listeners.dragend(ev(5, 5, other));
    report.sentAfterOther = sent.length;
    editing.tap(null);
    report.afterDeselect = polygon.draggable;
    console.log(JSON.stringify(report));
    """
    )
    assert report == {
        "beforeSelect": False,
        "draggable": [True, False],
        "live": {
            "exterior": [[1, 2], [1, 6], [5, 6]],
            "holes": [[[2, 4], [3, 5], [4, 4]]],
            "handles": [[1, 2], [1, 6], [5, 6]],
        },
        "sent": [
            {
                "type": "draw_edited",
                "shape": "polygon",
                "id": 7,
                "points": [[2, 3], [2, 7], [6, 7]],
                "holes": [[[3, 5], [4, 6], [5, 5]]],
            }
        ],
        "behavior": [["disable", 1], ["enable", 1]],
        "sentAfterOther": 1,
        "afterDeselect": False,
    }


def test_moving_a_rectangle_or_a_circle_shifts_its_bounds_or_center_and_keeps_the_radius():
    report = run_node(
        EDIT_FAKES
        + """
    const ev = (lat, lng, target) => ({ currentPointer: { viewportX: lng, viewportY: lat }, target });
    const rect = add("rectangle", { id: 1, bounds: [[0, 0], [2, 3]] });
    editing.tap(rect);
    listeners.dragstart(ev(1, 1, rect)); listeners.drag(ev(2, 2, rect)); listeners.dragend(ev(2, 2, rect));
    const circle = add("circle", { id: 2, center: [10, 10], radius: 2000 });
    editing.tap(circle);
    listeners.dragstart(ev(10, 10, circle)); listeners.drag(ev(12, 9, circle)); listeners.dragend(ev(12, 9, circle));
    console.log(JSON.stringify({ sent, circle: [circle.center, circle.radius], handles: handles() }));
    """
    )
    assert report == {
        "sent": [
            {"type": "draw_edited", "shape": "rectangle", "id": 1, "bounds": [[1, 1], [3, 4]]},
            {"type": "draw_edited", "shape": "circle", "id": 2, "center": [12, 9], "radius": 2000},
        ],
        "circle": [{"lat": 12, "lng": 9}, 2000],
        "handles": [[12, 9], [12, 11]],
    }


def test_a_move_starts_where_the_pointer_went_down_not_where_the_sdk_saw_the_drag_start():
    report = run_node(
        EDIT_FAKES
        + """
    const ev = (lat, lng, target) => ({ currentPointer: { viewportX: lng, viewportY: lat }, target });
    const rect = add("rectangle", { id: 1, bounds: [[0, 0], [2, 3]] });
    editing.tap(rect);
    listeners.pointerdown(ev(0, 0, rect));
    listeners.dragstart(ev(1, 1, rect));  // the SDK reports the drag a little after the pointer went down
    listeners.dragend(ev(2, 2, rect));
    console.log(JSON.stringify(sent.at(-1).bounds));
    """
    )
    assert report == [[2, 2], [4, 5]]


def test_polygons_rectangles_and_circles_get_their_extrusion_and_elevation_and_polylines_none():
    report = run_node("""
    const setupShapes = load("here_map_shapes.js", "setupShapes");
    class Shape { constructor(...args) { this.args = args; } }
    const H = {
      map: { Polyline: class extends Shape {}, Polygon: class extends Shape {}, Rect: class extends Shape {}, Circle: class extends Shape {} },
      geo: { Polygon: class extends Shape {}, Rect: class extends Shape {} },
    };
    const data = {
      _polylines_data: [{ id: "l", points: [[1, 2], [3, 4]], style: {} }],
      _polygons_data: [{ id: "p", points: [[0, 0], [0, 1], [1, 1]], style: { fillColor: "red" }, extrusion: 300, elevation: 20 }],
      _rectangles_data: [{ id: "r", bounds: [[0, 0], [1, 1]], extrusion: 100, elevation: 0 }],
      _circles_data: [{ id: "c", center: [1, 2], radius: 5 }],
    };
    const shapes = setupShapes({ H, map, model: { get: (n) => data[n] }, logic, buildLineString: (points) => ({ points }) });
    shapes.syncPolylines(); shapes.syncPolygons(); shapes.syncRectangles(); shapes.syncCircles();
    const options = Object.fromEntries([...objects].map((o) => [o.__hereContext.kind, o.args.at(-1)]));
    console.log(JSON.stringify(options));
    """)
    assert report == {
        "polyline": {"style": {}},
        "polygon": {"style": {"fillColor": "red"}, "extrusion": 300, "elevation": 20},
        "rectangle": {"style": {}, "extrusion": 100, "elevation": 0},
        "circle": {"style": {}, "extrusion": 0, "elevation": 0},
    }


def test_a_line_with_fewer_than_2_points_and_a_polygon_with_fewer_than_3_are_skipped_until_they_have_them():
    # The SDK throws on them, and that stopped the whole map from being built: the controls added after an empty
    # line (MeasurementWorkflow.attach) were never shown.
    report = run_node("""
    const setupShapes = load("here_map_shapes.js", "setupShapes");
    class Shape { constructor(...args) { this.args = args; } }
    const H = {
      map: { Polyline: class extends Shape {}, Polygon: class extends Shape {}, Rect: class extends Shape {}, Circle: class extends Shape {} },
      geo: { Polygon: class extends Shape {}, Rect: class extends Shape {} },
    };
    const data = {
      _polylines_data: [{ id: "empty", points: [] }, { id: "one", points: [[1, 2]] }, { id: "two", points: [[1, 2], [3, 4]] }],
      _polygons_data: [{ id: "flat", points: [[0, 0], [0, 1], [0, 0]] }, { id: "triangle", points: [[0, 0], [0, 1], [1, 1]] }],
    };
    const shapes = setupShapes({ H, map, model: { get: (n) => data[n] }, logic, buildLineString: (points) => ({ points }) });
    shapes.syncPolylines(); shapes.syncPolygons();
    const ids = () => [...objects].map((o) => o.__hereContext.id).sort();
    const before = ids();
    data._polylines_data[0].points = [[5, 6], [7, 8]];  // the empty line gets its points
    shapes.syncPolylines();
    console.log(JSON.stringify({ before, after: ids() }));
    """)
    assert report == {"before": ["triangle", "two"], "after": ["empty", "triangle", "two"]}
