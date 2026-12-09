/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// Editing the shapes of a Map with the "edit" tool of the DrawControl. A click on a polyline, polygon, rectangle or
// circle selects it and shows handles; dragging a handle reshapes it, dragging the shape itself moves it whole, and on
// release the new geometry goes
// to Python as a "draw_edited" message. Python sets the traits of the shape, which come back through the usual traits.
// `findShape(kind, id)` gives `{object, data}` from the shape stores: shapes added after the first render are only
// there, not in the model's `_<kind>s_data`.
// A polyline or polygon also gets a smaller handle at the middle of each side: dragging it adds a vertex there, and a
// double click on a vertex removes it (not below 2 vertices for a polyline, 3 for a polygon).
// Delete or Backspace sends "draw_deleted". A plain script, put in front of here_map.mjs by _assets.py, after
// here_map_draw.js, which calls it.

const EDIT_HANDLE_SVG =
  '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14">' +
  '<circle cx="7" cy="7" r="5" fill="#fff" stroke="#1d4ed8" stroke-width="2"/></svg>';
const EDIT_MIDPOINT_SVG =
  '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">' +
  '<circle cx="5" cy="5" r="3.5" fill="#fff" fill-opacity="0.8" stroke="#1d4ed8" stroke-width="1.5"/></svg>';
const EDITABLE = ["polyline", "polygon", "rectangle", "circle"];
const FEWEST_VERTICES = { polyline: 2, polygon: 3 };

// The handles of a shape, from its trait data: `{position, index}` for each. A rectangle's corners are numbered
// south-west 0, south-east 1, north-east 2, north-west 3; a circle has its center (0) and a point east of it (1).
function editHandles(H, kind, data) {
  const at = (lat, lng, index) => ({ position: { lat, lng }, index });
  if (kind === "polyline" || kind === "polygon") return (data.points || []).map(([lat, lng], i) => at(lat, lng, i));
  if (kind === "rectangle") {
    const [[south, west], [north, east]] = data.bounds;
    return [at(south, west, 0), at(south, east, 1), at(north, east, 2), at(north, west, 3)];
  }
  const [lat, lng] = data.center;
  const edge = new H.geo.Point(lat, lng).walk(90, data.radius);
  return [at(lat, lng, 0), at(edge.lat, edge.lng, 1)];
}

// The middle of each side of a polyline or polygon (a polygon's last side closes it), `{position, after}`: a vertex
// added there goes after vertex `after`. Other shapes have none.
function editMidpoints(kind, data) {
  if (!(kind in FEWEST_VERTICES)) return [];
  const points = data.points || [];
  const sides = kind === "polygon" ? points.length : points.length - 1;
  const middle = ([a, b], [c, d]) => ({ lat: (a + c) / 2, lng: (b + d) / 2 });
  return Array.from({ length: Math.max(sides, 0) }, (_, i) => ({
    position: middle(points[i], points[(i + 1) % points.length]),
    after: i,
  }));
}

// `data` with a vertex at `point` after vertex `after`.
function withVertex(data, after, point) {
  const points = data.points.slice();
  points.splice(after + 1, 0, [point.lat, point.lng]);
  return { ...data, points };
}

// `data` without vertex `index`, or null when the shape would have too few vertices left.
function withoutVertex(kind, data, index) {
  if (!(kind in FEWEST_VERTICES) || data.points.length <= FEWEST_VERTICES[kind]) return null;
  return { ...data, points: data.points.filter((_, i) => i !== index) };
}

// `data` with handle `index` moved to `point`: what goes back to Python.
function editedData(H, kind, data, index, point) {
  const moved = [point.lat, point.lng];
  if (kind === "polyline" || kind === "polygon") {
    return { ...data, points: data.points.map((p, i) => (i === index ? moved : p)) };
  }
  if (kind === "rectangle") {
    const corners = editHandles(H, kind, data).map((h) => [h.position.lat, h.position.lng]);
    const [lat, lng] = corners[(index + 2) % 4]; // the opposite corner stays
    const south = Math.min(lat, point.lat), north = Math.max(lat, point.lat);
    const west = Math.min(lng, point.lng), east = Math.max(lng, point.lng);
    return { ...data, bounds: [[south, west], [north, east]] };
  }
  if (index === 0) return { ...data, center: moved };
  const center = new H.geo.Point(data.center[0], data.center[1]);
  return { ...data, radius: center.distance(new H.geo.Point(point.lat, point.lng)) };
}

// `data` moved by `dlat`, `dlng` degrees: what goes back to Python when a whole shape is dragged. A plain shift of the
// coordinates, so on a Mercator map a shape dragged north or south keeps its degrees, not its size on screen.
function movedData(kind, data, dlat, dlng) {
  const shift = ([lat, lng]) => [lat + dlat, lng + dlng];
  if (kind === "polyline") return { ...data, points: data.points.map(shift) };
  if (kind === "polygon") {
    return { ...data, points: data.points.map(shift), holes: (data.holes || []).map((hole) => hole.map(shift)) };
  }
  if (kind === "rectangle") return { ...data, bounds: data.bounds.map(shift) };
  return { ...data, center: shift(data.center) };
}

// What a "draw_edited" message carries for a shape of `kind`.
const EDITED_KEYS = { polyline: ["points"], polygon: ["points", "holes"], rectangle: ["bounds"], circle: ["center", "radius"] };

// Puts the geometry of `data` on the SDK object `object` of a shape of `kind`.
function applyEdit(H, kind, object, data) {
  const line = (points) => {
    const ls = new H.geo.LineString();
    points.forEach(([lat, lng]) => ls.pushPoint({ lat, lng }));
    return ls;
  };
  if (kind === "polyline") object.setGeometry(line(data.points));
  else if (kind === "polygon") object.setGeometry(new H.geo.Polygon(line(data.points), (data.holes || []).map(line)));
  else if (kind === "rectangle") {
    const [[south, west], [north, east]] = data.bounds;
    object.setBoundingBox(new H.geo.Rect(north, west, south, east));
  } else {
    object.setCenter({ lat: data.center[0], lng: data.center[1] });
    object.setRadius(data.radius);
  }
}

function setupEditing({ H, map, model, behavior, findShape }) {
  let selected = null; // {kind, id, data}
  let handles = [];
  let dragging = null; // the handle being dragged
  let moving = null; // {from, data}: where a drag of the whole shape started, and the shape's data then
  // The SDK fires dragstart only once the pointer has moved a few pixels: a move starts from where it went down.
  let pressedAt = null;

  const dataOf = (kind, id) => {
    const found = findShape(kind, id);
    return found ? found.data : null;
  };
  const clearHandles = () => {
    handles.forEach((handle) => map.removeObject(handle));
    handles = [];
  };
  // The selected shape takes drags itself, to be moved whole; a shape that is not selected leaves them to the map.
  const setShapeDraggable = (on) => {
    const found = selected && findShape(selected.kind, selected.id);
    if (found) found.object.draggable = on;
  };
  const addHandle = (position, icon, fields) => {
    const handle = new H.map.Marker(position, { icon, volatility: true });
    handle.draggable = true;
    Object.assign(handle, fields);
    map.addObject(handle);
    return handle;
  };
  const showHandles = () => {
    clearHandles();
    setShapeDraggable(true);
    const icon = new H.map.Icon(EDIT_HANDLE_SVG, { anchor: { x: 7, y: 7 } });
    const midpoint = new H.map.Icon(EDIT_MIDPOINT_SVG, { anchor: { x: 5, y: 5 } });
    handles = [
      ...editHandles(H, selected.kind, selected.data).map(({ position, index }) =>
        addHandle(position, icon, { __editIndex: index })),
      ...editMidpoints(selected.kind, selected.data).map(({ position, after }) =>
        addHandle(position, midpoint, { __editInsert: after })),
    ];
  };

  const deselect = () => {
    setShapeDraggable(false);
    clearHandles();
    selected = null;
    dragging = null;
  };
  // A tap in edit mode: on a shape, select it; elsewhere (but not on a handle), deselect.
  const tap = (target) => {
    if (target && handles.includes(target)) return;
    const context = target && target.__hereContext;
    const data = context && EDITABLE.includes(context.kind) && dataOf(context.kind, context.id);
    if (!data) return deselect();
    setShapeDraggable(false);
    selected = { kind: context.kind, id: context.id, data };
    showHandles();
  };
  // After Python changed the shapes: follow the selected one, or let it go if it is gone.
  const refresh = () => {
    if (!selected || dragging || moving) return;
    const data = dataOf(selected.kind, selected.id);
    if (!data) return deselect();
    selected = { ...selected, data };
    showHandles();
  };
  // A double click on a vertex of the selected polyline or polygon removes it. Returns true when it did.
  const dblTap = (target) => {
    if (!selected || !handles.includes(target) || target.__editIndex === undefined) return false;
    const data = withoutVertex(selected.kind, selected.data, target.__editIndex);
    if (!data) return false;
    const found = findShape(selected.kind, selected.id);
    if (found) applyEdit(H, selected.kind, found.object, data);
    selected = { ...selected, data };
    showHandles();
    send(data);
    return true;
  };
  const remove = () => {
    if (!selected) return false;
    model.send({ type: "draw_deleted", shape: selected.kind, id: selected.id });
    deselect();
    return true;
  };

  const pointerAt = (event) => map.screenToGeo(event.currentPointer.viewportX, event.currentPointer.viewportY);
  const PANNING = () => H.mapevents.Behavior.Feature.PANNING;
  const send = (data) => {
    const { kind, id } = selected;
    model.send({ type: "draw_edited", shape: kind, id, ...Object.fromEntries(EDITED_KEYS[kind].map((k) => [k, data[k]])) });
  };
  const moveHandles = (data) => {
    const positions = [...editHandles(H, selected.kind, data), ...editMidpoints(selected.kind, data)];
    handles.forEach((handle, i) => handle.setGeometry(positions[i].position));
  };
  const isSelectedShape = (target) => {
    const found = selected && findShape(selected.kind, selected.id);
    return !!found && found.object === target;
  };

  const onDragStart = (event) => {
    if (!selected) return;
    if (handles.includes(event.target)) {
      dragging = event.target;
      if (dragging.__editInsert !== undefined) {
        // A side's middle handle: the vertex it adds is the one being dragged.
        selected = { ...selected, data: withVertex(selected.data, dragging.__editInsert, pointerAt(event)) };
        dragging.__editIndex = dragging.__editInsert + 1;
        delete dragging.__editInsert;
      }
    }
    else if (isSelectedShape(event.target)) moving = { from: pressedAt || pointerAt(event), data: selected.data };
    else return;
    behavior.disable(PANNING());
  };
  const shapeAt = (event) => {
    if (dragging) return editedData(H, selected.kind, selected.data, dragging.__editIndex, pointerAt(event));
    const point = pointerAt(event);
    return movedData(selected.kind, moving.data, point.lat - moving.from.lat, point.lng - moving.from.lng);
  };
  const onDrag = (event) => {
    if (!(dragging && event.target === dragging) && !(moving && isSelectedShape(event.target))) return;
    const data = shapeAt(event);
    if (dragging) dragging.setGeometry(pointerAt(event));
    else moveHandles(data);
    const found = findShape(selected.kind, selected.id);
    if (found) applyEdit(H, selected.kind, found.object, data);
  };
  const onDragEnd = (event) => {
    if (!(dragging && event.target === dragging) && !(moving && isSelectedShape(event.target))) return;
    behavior.enable(PANNING());
    const data = shapeAt(event);
    dragging = null;
    moving = null;
    selected = { ...selected, data };
    showHandles(); // a moved rectangle corner or circle center moves the other handles too
    send(data);
  };

  const onPointerDown = (event) => {
    pressedAt = event.currentPointer ? pointerAt(event) : null;
  };

  const listeners = [
    ["pointerdown", onPointerDown],
    ["dragstart", onDragStart],
    ["drag", onDrag],
    ["dragend", onDragEnd],
  ];
  listeners.forEach(([type, handler]) => map.addEventListener(type, handler));

  return {
    tap,
    dblTap,
    deselect,
    refresh,
    remove,
    hasSelection: () => selected !== null,
    dispose: () => {
      deselect();
      listeners.forEach(([type, handler]) => map.removeEventListener(type, handler));
    },
  };
}
