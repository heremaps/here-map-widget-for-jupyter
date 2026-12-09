/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The drawing toolbar of a Map (`DrawControl`, the `_draw_control_data` trait). The frontend only draws: once a shape
// is done, it sends its points to Python as a "draw_created" message, and Python makes it a map object like any other,
// which comes back through the usual traits. A plain script, put in front of here_map.mjs by _assets.py.

const DRAW_TOOLS = {
  marker: { icon: "●", title: "Draw a marker: click where it goes" },
  polyline: { icon: "⟋", title: "Draw a line: click each point, double-click the last one" },
  polygon: { icon: "⬠", title: "Draw a polygon: click each point, double-click the last one" },
  rectangle: { icon: "▭", title: "Draw a rectangle: drag from one corner to the other" },
  circle: { icon: "◯", title: "Draw a circle: drag from the center outwards" },
  edit: { icon: "✎", title: "Edit: click a shape, drag its handles (a side's middle adds a vertex, a double click removes one); Delete removes it" },
};

// Points closer than this on screen are one: a double-click also sends the two clicks it is made of.
const SAME_POINT_PX = 6;

// The points of `latlngs` that are not on the same spot as the one before them, on the screen of `map`.
function distinctPoints(map, latlngs) {
  const kept = [];
  let last = null;
  for (const point of latlngs) {
    const screen = map.geoToScreen(point);
    if (!last || Math.hypot(screen.x - last.x, screen.y - last.y) >= SAME_POINT_PX) {
      kept.push(point);
      last = screen;
    }
  }
  return kept;
}

// The toolbar: one button for each tool, the active one marked. `onPick(tool)` is called on a click.
function drawToolbar(H, tools, onPick) {
  const buttons = {};
  class DrawToolbar extends H.ui.Control {
    renderInternal(el, doc) {
      const box = doc.createElement("div");
      box.className = "H_ctl H_grp here-map-draw";
      for (const tool of tools) {
        const button = doc.createElement("button");
        button.type = "button";
        button.className = "here-map-draw-btn";
        button.dataset.tool = tool;
        button.title = DRAW_TOOLS[tool].title;
        button.textContent = DRAW_TOOLS[tool].icon;
        button.addEventListener("click", () => onPick(tool));
        buttons[tool] = button;
        box.appendChild(button);
      }
      el.appendChild(box);
      super.renderInternal(el, doc);
    }
  }
  const control = new DrawToolbar();
  const setActive = (active) => {
    for (const [tool, button] of Object.entries(buttons)) {
      button.classList.toggle("here-map-draw-active", tool === active);
    }
  };
  return { control, setActive };
}

function setupDrawing({ H, map, model, logic, ui, behavior, editing = null }) {
  const Feature = H.mapevents.Behavior.Feature;
  // While a tool is active, the gesture it uses must not move the map.
  const BLOCKED = {
    polyline: Feature.DBL_TAP_ZOOM,
    polygon: Feature.DBL_TAP_ZOOM,
    rectangle: Feature.PANNING,
    circle: Feature.PANNING,
    edit: Feature.DBL_TAP_ZOOM, // a double click on a vertex removes it
  };
  let style = {};
  let toolbar = null;
  let active = null;
  let vertices = [];
  let dragStart = null;
  let preview = null;

  const at = (event) => {
    const pointer = event.currentPointer;
    return pointer ? map.screenToGeo(pointer.viewportX, pointer.viewportY) : null;
  };
  const showPreview = (object) => {
    if (preview) map.removeObject(preview);
    preview = object;
    if (preview) map.addObject(preview);
  };
  const clearDrawing = () => {
    showPreview(null);
    vertices = [];
    dragStart = null;
  };
  const send = (shape, points, extra = {}) => {
    model.send({ type: "draw_created", shape, points: points.map((p) => [p.lat, p.lng]), ...extra });
    clearDrawing();
  };

  const stop = () => {
    clearDrawing();
    if (editing) editing.deselect();
    if (active && BLOCKED[active]) behavior.enable(BLOCKED[active]);
    active = null;
    if (toolbar) toolbar.setActive(null);
  };
  const pick = (tool) => {
    const again = tool === active;
    stop();
    if (again) return;
    active = tool;
    if (BLOCKED[tool]) behavior.disable(BLOCKED[tool]);
    toolbar.setActive(tool);
  };

  const lineOf = (points) => {
    const line = new H.geo.LineString();
    points.forEach((point) => line.pushPoint(point));
    return line;
  };
  const finishLine = () => {
    const points = distinctPoints(map, vertices);
    const fewest = active === "polygon" ? 3 : 2;
    if (points.length >= fewest) send(active, points);
    else clearDrawing();
  };
  const onTap = (event) => {
    if (active === "edit") return editing && editing.tap(event.target);
    const point = at(event);
    if (!point) return;
    if (active === "marker") send("marker", [point]);
    if (active === "polyline" || active === "polygon") {
      vertices.push(point);
      if (vertices.length > 1) showPreview(new H.map.Polyline(lineOf(vertices), { style: { ...style, lineDash: [4, 4] } }));
    }
  };
  const onDblTap = (event) => {
    if (active === "polyline" || active === "polygon") finishLine();
    else if (active === "edit" && editing) editing.dblTap(event.target);
  };

  const dragShape = (end) => {
    if (active === "circle") return new H.map.Circle(dragStart, dragStart.distance(end), { style });
    const box = logic.normalizeBounds({
      top: Math.max(dragStart.lat, end.lat),
      left: Math.min(dragStart.lng, end.lng),
      bottom: Math.min(dragStart.lat, end.lat),
      right: Math.max(dragStart.lng, end.lng),
    });
    return new H.map.Rect(new H.geo.Rect(box[1][0], box[0][1], box[0][0], box[1][1]), { style });
  };
  const onDragStart = (event) => {
    if (active === "rectangle" || active === "circle") dragStart = at(event);
  };
  const onDrag = (event) => {
    const end = dragStart && at(event);
    if (end) showPreview(dragShape(end));
  };
  const onDragEnd = (event) => {
    const end = dragStart && at(event);
    if (!end) return;
    if (active === "circle") send("circle", [dragStart], { radius: dragStart.distance(end) });
    else send("rectangle", [
      { lat: Math.min(dragStart.lat, end.lat), lng: Math.min(dragStart.lng, end.lng) },
      { lat: Math.max(dragStart.lat, end.lat), lng: Math.max(dragStart.lng, end.lng) },
    ]);
  };
  // Escape drops the shape being drawn, or the shape being edited; a second Escape puts the tool down. Delete or
  // Backspace removes the shape being edited.
  const onKeyDown = (event) => {
    if (!active) return;
    const editingOne = active === "edit" && editing && editing.hasSelection();
    if ((event.key === "Delete" || event.key === "Backspace") && editingOne) {
      event.preventDefault();
      editing.remove();
    } else if (event.key === "Escape") {
      if (vertices.length || dragStart) clearDrawing();
      else if (editingOne) editing.deselect();
      else stop();
    }
  };

  const listeners = [
    ["tap", onTap],
    ["dbltap", onDblTap],
    ["dragstart", onDragStart],
    ["drag", onDrag],
    ["dragend", onDragEnd],
  ];
  listeners.forEach(([type, handler]) => map.addEventListener(type, handler));
  document.addEventListener("keydown", onKeyDown);

  const sync = () => {
    stop();
    if (toolbar) ui.removeControl("draw");
    toolbar = null;
    const data = model.get("_draw_control_data") || {};
    const tools = (data.tools || []).filter((tool) => DRAW_TOOLS[tool] && (tool !== "edit" || editing));
    if (!tools.length) return;
    style = data.style || {};
    toolbar = drawToolbar(H, tools, pick);
    const alignment = H.ui.LayoutAlignment[data.alignment];
    toolbar.control.setAlignment(alignment === undefined ? H.ui.LayoutAlignment.LEFT_TOP : alignment);
    ui.addControl("draw", toolbar.control);
  };

  return {
    sync,
    refreshEditing: () => editing && editing.refresh(),
    dispose: () => {
      stop();
      if (editing) editing.dispose();
      listeners.forEach(([type, handler]) => map.removeEventListener(type, handler));
      document.removeEventListener("keydown", onKeyDown);
      if (toolbar) ui.removeControl("draw");
    },
  };
}
