/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The view of a Map: its center, zoom, heading and tilt kept the same in the model and on the map, the bounds and the
// "viewportchange" event reported back, the resize of the container, and the `fit_bounds` and `fly_to` commands. A plain
// script, put in front of here_map.mjs by _assets.py. It starts watching the container at once; `dispose` stops it.

// Centers and zooms `map` on `bounds`, [[south, west], [north, east]]: for the `fit_bounds` command, and on render for
// the last fit (`_fit_bounds_on_render`). Anything else is ignored.
function fitMapToBounds(map, logic, bounds) {
  if (!Array.isArray(bounds) || bounds.length !== 2) return;
  const [[south, west], [north, east]] = bounds;
  // Computed directly (boundsLookAt), not via the SDK's own bounds-fit
  // (setLookAtData({bounds})) -- see boundsLookAt's comment in
  // here_map_logic_core.js: that forces a much lower zoom whenever the bbox gets
  // anywhere near a pole (e.g. auto_fit over a GeoJSON dataset that includes
  // Antarctica), which then repeats the world side by side.
  const viewPort = map.getViewPort();
  const lookAt = logic.boundsLookAt(viewPort.width, viewPort.height, south, west, north, east);
  map.setCenter({ lat: lookAt.lat, lng: lookAt.lng });
  map.setZoom(logic.clampZoom(lookAt.zoom));
}

function setupView({ H, map, model, logic, container, ui = null }) {
  let syncing = false;

  const viewportBounds = () => {
    const viewPort = map.getViewPort();
    if (!viewPort.width || !viewPort.height) return null;
    const northWest = map.screenToGeo(0, 0);
    const southEast = map.screenToGeo(viewPort.width, viewPort.height);
    if (!northWest || !southEast) return null;
    return logic.normalizeBounds({
      top: northWest.lat,
      left: northWest.lng,
      bottom: southEast.lat,
      right: southEast.lng,
    });
  };

  const pushToModel = () => {
    if (syncing) return;
    syncing = true;
    try {
      const mapCenter = map.getCenter();
      const nextCenter = [mapCenter.lat, mapCenter.lng];
      if (!logic.nearlyEqualPair(nextCenter, model.get("center"))) {
        model.set("center", nextCenter);
      }
      const nextZoom = map.getZoom();
      if (!logic.nearlyEqual(nextZoom, model.get("zoom"))) {
        model.set("zoom", nextZoom);
      }
      const lookAt = map.getViewModel().getLookAtData();
      const heading = logic.sdkHeading(lookAt.heading);
      if (!logic.nearlyEqual(heading, model.get("heading"))) {
        model.set("heading", heading);
      }
      if (!logic.nearlyEqual(lookAt.tilt, model.get("tilt"))) {
        model.set("tilt", lookAt.tilt);
      }
      const bounds = viewportBounds();
      if (bounds) {
        model.set("bounds", bounds);
      }
      model.save_changes();
    } finally {
      syncing = false;
    }
  };

  // Map.on_interaction's "viewportchange" event -- reported only for an actual
  // mapviewchangeend (a pan/zoom/rotate gesture settling), not for pushToModel's other
  // two call sites (initial mount, container resize), which aren't a viewport "change" a
  // callback should be notified about. Sent after pushToModel so center/zoom already
  // reflect the settled view, even if a nearlyEqual comparison skipped reassigning them.
  const onViewChangeEnd = () => {
    try {
      pushToModel();
      model.send({ type: "viewportchange", center: model.get("center"), zoom: model.get("zoom") });
    } catch (error) {
      if (!error || !String(error.message || error).includes("Cannot send")) throw error;
    }
  };

  const resizeObserver = new ResizeObserver(() => {
    map.getViewPort().resize();
    pushToModel();
  });
  resizeObserver.observe(container);

  const onCenterChange = () => {
    if (syncing) return;
    syncing = true;
    try {
      const next = model.get("center");
      map.setCenter({ lat: next[0], lng: next[1] });
    } finally {
      syncing = false;
    }
  };

  const onZoomChange = () => {
    if (syncing) return;
    syncing = true;
    try {
      map.setZoom(logic.clampZoom(model.get("zoom")));
    } finally {
      syncing = false;
    }
  };

  const onHeadingChange = () => {
    if (syncing) return;
    syncing = true;
    try {
      map.getViewModel().setLookAtData({ heading: logic.sdkHeading(model.get("heading")) });
    } finally {
      syncing = false;
    }
  };

  const onTiltChange = () => {
    if (syncing) return;
    syncing = true;
    try {
      map.getViewModel().setLookAtData({ tilt: logic.clampTilt(model.get("tilt")) });
    } finally {
      syncing = false;
    }
  };

  // An image of the map as the view shows it, sent back as base64 PNG (see Map.to_png). A canvas that holds tiles of
  // another origin with no CORS header cannot be read (toDataURL throws): the view answers with that error instead.
  const capturePng = (request, controls) => {
    const answer = (fields) => model.send({ type: "png", request, ...fields });
    const viewPort = map.getViewPort();
    try {
      map.capture(
        (canvas) => {
          if (!canvas) return answer({ error: "the map gave no canvas" });
          try {
            answer({ data: canvas.toDataURL("image/png").split(",")[1] });
          } catch (error) {
            answer({ error: String((error && error.message) || error) });
          }
        },
        controls ? ui : null,
        0,
        0,
        viewPort.width,
        viewPort.height,
      );
    } catch (error) {
      answer({ error: String((error && error.message) || error) });
    }
  };

  // The one-off commands about the camera, and the capture. Returns true when `msg` was one of them.
  const handleMessage = (msg) => {
    if (msg.type === "fit_bounds") {
      fitMapToBounds(map, logic, msg.bounds);
      return true;
    }
    if (msg.type === "to_png") {
      capturePng(msg.request, msg.controls);
      return true;
    }
    if (msg.type === "fly_to") {
      if (!Array.isArray(msg.center)) return true;
      const [lat, lng] = msg.center;
      // One combined setLookAtData({position, zoom}, true) call -- not the separate
      // setCenter(..., true) + setZoom(..., true) this used to be. Each of those fires
      // its own animated ViewModel update independently, and the second (zoom-only) one
      // was observed to cut the first's in-flight position animation short (e.g. flying
      // Manhattan -> Sydney stalled zoomed out over NJ/Brooklyn once the zoom update
      // landed, never actually panning further). `position & zoom` together is a
      // documented single case for setLookAtData (see ViewModel.js's own doc comment),
      // and only ever carries position/zoom, so it leaves heading and tilt as they are.
      const lookAt = { position: { lat, lng } };
      if (typeof msg.zoom === "number") {
        lookAt.zoom = logic.clampZoom(msg.zoom);
      }
      // setLookAtData's animate param doubles as a speed factor when given a positive
      // number instead of a bare boolean -- 2 flies twice as fast, 0.5 half as fast
      // (see ViewModel.js's own doc comment). There's no equivalent knob for how far
      // the flight zooms out en route -- that's entirely internal to the SDK's own
      // flight-path animation (CameraAnimationBuilder, from the external
      // @here/harp-map-controls package, not vendored here), with nothing exposed on
      // H.Map/H.map.ViewModel's public API to cap it.
      const animate = typeof msg.speed === "number" && msg.speed > 0 ? msg.speed : true;
      map.getViewModel().setLookAtData(lookAt, animate);
      return true;
    }
    return false;
  };

  return {
    pushToModel,
    onViewChangeEnd,
    onCenterChange,
    onZoomChange,
    onHeadingChange,
    onTiltChange,
    handleMessage,
    dispose: () => resizeObserver.disconnect(),
  };
}
