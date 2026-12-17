/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// What the user does on the map itself, as opposed to on one of its objects: click, mouse down and up, pointer move,
// the context menu, and a long press with the mouse as the context menu of touch screens. A plain script, put in front
// of here_map.mjs by _assets.py. It registers its own listeners on the map and the model, and takes them off in
// `dispose`; `pointerMoveDue` is the throttle clock that the features of the data layers share.
function setupMapEvents({ H, map, model, logic, container }) {
  const emitAt = (type, x, y, extra = {}) => {
    const point = map.screenToGeo(x, y);
    if (!point) return;
    try {
      model.send({ type, coordinates: [point.lat, point.lng], ...extra });
    } catch (error) {
      // Ignore late pointer events after the widget comm has already gone away.
      if (!error || !String(error.message || error).includes("Cannot send")) throw error;
    }
  };
  const emit = (type, event, extra = {}) => {
    const pointer = event.currentPointer;
    if (pointer) emitAt(type, pointer.viewportX, pointer.viewportY, extra);
  };
  // The button of a mouse down or up, as the SDK pointer gives it: 0 left (or a touch or pen contact), 1 middle,
  // 2 right.
  const buttonOf = (event) => ({ button: event.currentPointer ? event.currentPointer.button : null });

  let suppressNextTap = false;
  const onTap = (event) => {
    if (suppressNextTap) {
      suppressNextTap = false;
      return;
    }
    emit("click", event);
  };
  const onPointerDown = (event) => emit("mousedown", event, buttonOf(event));
  const onPointerUp = (event) => emit("mouseup", event, buttonOf(event));

  // pointermove fires on every pixel the pointer crosses -- far more often than any
  // Python callback needs -- so throttle it to at most once per POINTER_MOVE_THROTTLE_MS,
  // matching common hover-callback conventions elsewhere.
  const POINTER_MOVE_THROTTLE_MS = 50;
  let lastPointerMoveAt = -Infinity;
  // One clock for the map's own pointermove and for the features' (data layers), as before: true when one is due.
  const pointerMoveDue = () => {
    const now = performance.now();
    if (logic.shouldThrottle(lastPointerMoveAt, now, POINTER_MOVE_THROTTLE_MS)) return false;
    lastPointerMoveAt = now;
    return true;
  };
  const onPointerMove = (event) => {
    if (!pointerMoveDue()) return;
    emit("pointermove", event);
  };

  const contextTarget = (target) => {
    if (!target || target === map) return { kind: "map" };
    if (target.__hereContext) return target.__hereContext;
    // On empty ground the SDK reports an internal target that is not the H.Map itself (nor any
    // H.map.Object), so anything that is not a map object counts as the map.
    if (!(target instanceof H.map.Object)) return { kind: "map" };
    let kind = "object";
    if (target instanceof H.map.Marker) kind = "marker";
    else if (target instanceof H.map.Polyline) kind = "polyline";
    else if (target instanceof H.map.Polygon) kind = "polygon";
    else if (target instanceof H.map.Rect) kind = "rectangle";
    else if (target instanceof H.map.Circle) kind = "circle";
    return { kind };
  };

  const contextTargetMatches = (item, target) => {
    const targets = item.target === undefined ? ["any"] : Array.isArray(item.target) ? item.target : [item.target];
    return targets.includes("any") || targets.includes(target.kind);
  };

  const populateContextMenu = (event, items) => {
    const target = contextTarget(event.target);
    const point = map.screenToGeo(event.viewportX, event.viewportY);
    const coordinates = point ? [point.lat, point.lng] : null;
    for (const item of items || []) {
      if (!item || item.separator) {
        if (item && item.separator) event.items.push(H.util.ContextItem.SEPARATOR);
        continue;
      }
      if (typeof item.id !== "string" || typeof item.label !== "string" || !contextTargetMatches(item, target)) continue;
      event.items.push(
        new H.util.ContextItem({
          label: item.label,
          disabled: !!item.disabled,
          callback: () => {
            try {
              model.send({
                type: "contextmenu_action",
                action_id: item.id,
                label: item.label,
                target,
                coordinates,
              });
            } catch (error) {
              if (!error || !String(error.message || error).includes("Cannot send")) throw error;
            }
          },
        }),
      );
    }
  };
  // The SDK's own context menu event: a right press with a mouse, or its long press on a touch screen. Python gets
  // it as "contextmenu", whether or not `context_menu` has items to show.
  const onContextMenu = (event) => {
    if (event.__hereLongPressContextMenu) return;
    populateContextMenu(event, model.get("context_menu"));
    emitAt("contextmenu", event.viewportX, event.viewportY);
  };

  // JupyterLab and JupyterLite open their own cell menu on a right-click and cover the map's.
  // They skip elements marked data-jp-suppress-context-menu, so mark the map while it has
  // menu items of its own to show. Outside those hosts the attribute does nothing.
  const syncContextMenuSuppression = () => {
    const items = model.get("context_menu");
    if (items && items.length) container.setAttribute("data-jp-suppress-context-menu", "");
    else container.removeAttribute("data-jp-suppress-context-menu");
  };
  syncContextMenuSuppression();
  model.on("change:context_menu", syncContextMenuSuppression);

  // HERE's built-in longpress context menu is wired for touch pointers. Add
  // the equivalent desktop gesture for a primary-button hold, while dispatching
  // the same public ContextMenuEvent so the SDK UI and our item population stay
  // on one path.
  // Python gets the hold as "longpress", whether or not `long_press_context_menu` has items to show. A pointer that
  // moves more than LONG_LEFT_PRESS_SLOP_PX while held is a drag (a pan), not a press: the hold is cancelled.
  const LONG_LEFT_PRESS_MS = 650;
  const LONG_LEFT_PRESS_SLOP_PX = 5;
  let longLeftPressTimer = null;
  let longLeftPressStart = null;
  const clearLongLeftPress = () => {
    if (longLeftPressTimer !== null) {
      clearTimeout(longLeftPressTimer);
      longLeftPressTimer = null;
    }
    longLeftPressStart = null;
  };
  const onLongLeftPressDown = (event) => {
    const pointer = event.currentPointer;
    if (!pointer || pointer.type !== "mouse" || pointer.button !== 0) return;
    clearLongLeftPress();
    suppressNextTap = false;
    longLeftPressStart = [pointer.viewportX, pointer.viewportY];
    longLeftPressTimer = setTimeout(() => {
      longLeftPressTimer = null;
      longLeftPressStart = null;
      suppressNextTap = true;
      emitAt("longpress", pointer.viewportX, pointer.viewportY);
      const target = event.target && typeof event.target.dispatchEvent === "function" ? event.target : map;
      const contextEvent = new H.mapevents.ContextMenuEvent(
        pointer.viewportX,
        pointer.viewportY,
        target,
        event.originalEvent,
      );
      contextEvent.__hereLongPressContextMenu = true;
      populateContextMenu(contextEvent, model.get("long_press_context_menu"));
      target.dispatchEvent(contextEvent);
    }, LONG_LEFT_PRESS_MS);
  };
  const onLongLeftPressUp = () => {
    clearLongLeftPress();
  };
  const onLongLeftPressMove = (event) => {
    const pointer = event.currentPointer;
    if (longLeftPressStart === null || !pointer) return;
    const [x, y] = longLeftPressStart;
    if (Math.hypot(pointer.viewportX - x, pointer.viewportY - y) > LONG_LEFT_PRESS_SLOP_PX) clearLongLeftPress();
  };

  map.addEventListener("tap", onTap);
  map.addEventListener("pointerdown", onPointerDown);
  map.addEventListener("pointerup", onPointerUp);
  map.addEventListener("pointermove", onPointerMove);
  map.addEventListener("pointerdown", onLongLeftPressDown);
  map.addEventListener("pointerup", onLongLeftPressUp);
  map.addEventListener("pointercancel", onLongLeftPressUp);
  map.addEventListener("pointermove", onLongLeftPressMove);
  map.addEventListener("contextmenu", onContextMenu);

  return {
    pointerMoveDue,
    dispose: () => {
      map.removeEventListener("tap", onTap);
      map.removeEventListener("pointerdown", onPointerDown);
      map.removeEventListener("pointerup", onPointerUp);
      map.removeEventListener("pointermove", onPointerMove);
      map.removeEventListener("pointerdown", onLongLeftPressDown);
      map.removeEventListener("pointerup", onLongLeftPressUp);
      map.removeEventListener("pointercancel", onLongLeftPressUp);
      map.removeEventListener("pointermove", onLongLeftPressMove);
      map.removeEventListener("contextmenu", onContextMenu);
      model.off("change:context_menu", syncContextMenuSuppression);
      clearLongLeftPress();
    },
  };
}
