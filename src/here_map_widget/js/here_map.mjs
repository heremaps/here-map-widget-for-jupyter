/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

/*
 * anywidget frontend for `here_map_widget.Map`.
 *
 * `here_map_logic*.js` (the parts and the file that puts them together) and
 * `credentials_loader_logic.js` are prepended to this module by the Python side, which is
 * why their helpers are read off `globalThis.hereMapLogic`/
 * `globalThis.hereMapCredentialsLogic` rather than imported.
 */

const logic = globalThis.hereMapLogic;

// The default "no center/zoom given" viewport: roughly the populated world,
// excluding Antarctica and the sparsely-populated far north. See
// boundsLookAt's comment in here_map_logic_core.js for why this isn't done via
// the SDK's own bounds-fit.
const WORLD_FIT_NORTH_LAT = 70;
const WORLD_FIT_SOUTH_LAT = -58;
const WORLD_FIT_WEST_LNG = -180;
const WORLD_FIT_EAST_LNG = 180;

// Builds the H.Map with its first base layer, and marks the container while it draws: `data-map-ready` is "true" each
// time the engine is idle (the browser tests wait for it), with `data-map-render-revision` counting the times.
function createMap(H, container, baseLayer, model) {
  const center = model.get("center");
  const map = new H.Map(container, baseLayer.layer, {
    center: { lat: center[0], lng: center[1] },
    zoom: logic.clampZoom(model.get("zoom")),
    pixelRatio: globalThis.devicePixelRatio || 1,
  });
  baseLayer.attach(map);
  container.dataset.basemapStyle = String(model.get("basemap_style") ?? "");
  let mapRenderRevision = 0;
  container.dataset.mapReady = "false";
  container.dataset.mapRenderRevision = String(mapRenderRevision);
  map.addEventListener("enginestatechange", (event) => {
    if (event.newValue === H.Map.EngineState.IDLE) {
      mapRenderRevision += 1;
      container.dataset.mapReady = "true";
      container.dataset.mapRenderRevision = String(mapRenderRevision);
    } else {
      container.dataset.mapReady = "false";
    }
  });
  setInitialCamera(map, model);
  return map;
}

function setInitialCamera(map, model) {
  const initialHeading = logic.normalizeHeading(model.get("heading"));
  const initialTilt = logic.clampTilt(model.get("tilt"));
  // A map that is north up and flat is the SDK's own default view: leave it alone. (The "mirrored and flipped" map
  // this used to guard against was a heading passed to the SDK without logic.sdkHeading: its 0 is south up.)
  if (initialHeading !== 0 || initialTilt !== 0) {
    map.getViewModel().setLookAtData({
      heading: logic.sdkHeading(initialHeading),
      tilt: initialTilt,
    });
  }

  // No explicit center/zoom at construction: fit roughly the populated world
  // instead of using center/zoom's own (arbitrary) default values. Computed
  // directly (plain Mercator math, boundsLookAt) rather than via the SDK's
  // own bounds-fit (setLookAtData({bounds})) -- see boundsLookAt's comment.
  if (model.get("_fit_world_on_render")) {
    const viewPort = map.getViewPort();
    const lookAt = logic.boundsLookAt(
      viewPort.width,
      viewPort.height,
      WORLD_FIT_SOUTH_LAT,
      WORLD_FIT_WEST_LNG,
      WORLD_FIT_NORTH_LAT,
      WORLD_FIT_EAST_LNG,
    );
    map.setCenter({ lat: lookAt.lat, lng: lookAt.lng });
    // Not model.get("min_zoom") -- that exists to stop interactive zoom-out from
    // repeating the world, but the computed world-fit zoom is deliberately below
    // it by design; logic.clampZoom's default [0, 22] is just a NaN/Infinity guard.
    map.setZoom(logic.clampZoom(lookAt.zoom));
  }

  // The last fit_bounds, if no center or zoom was set after it: an exported page or a late view opens fitted too.
  const fit = model.get("_fit_bounds_on_render");
  if (fit && fit.length) fitMapToBounds(map, logic, fit);
}

function createUi(H, map, defaultLayers, model) {
  const locale = logic.uiLocale(model.get("language"));
  // Without defaultLayers (no api_key), H.ui.UI.createDefault isn't usable -- it
  // dereferences defaultLayers internally to build the zoom/mapsettings/scalebar/traffic
  // controls (see mapsjs/modules/ui/src/ui/UI.js). A plain `new H.ui.UI(map, ...)` with
  // none of those option keys set skips those default controls but is otherwise fully
  // functional -- InfoBubble and our own FullscreenControl below both still work.
  return defaultLayers
    ? locale
      ? H.ui.UI.createDefault(map, defaultLayers, locale)
      : H.ui.UI.createDefault(map, defaultLayers)
    : new H.ui.UI(map, locale ? { locale } : undefined);
}

// Map.on_interaction wouldn't fit info-bubble popups: they're a distinct, nameable UI
// element (an H.ui.InfoBubble), not just an event to report -- mirrors legacy's
// Marker(info=..., evt_type=..., show_bubble=True) (legacy/js/lib/objects/Marker.js),
// simplified to plain string content instead of a nested InfoBubble widget with its own
// independent position. Unlike legacy, which left every previously opened bubble on
// screen indefinitely, opening a new one here closes whichever this Map last opened.
function infoBubbles(H, ui) {
  let currentInfoBubble = null;
  const openInfoBubble = (position, content, options = {}) => {
    if (currentInfoBubble) {
      ui.removeBubble(currentInfoBubble);
    }
    currentInfoBubble = new H.ui.InfoBubble(position, { content });
    ui.addBubble(currentInfoBubble);
    if (options.interactive === false) {
      // Tooltip bubbles are purely informational (no close button to click).
      // Left interactive (the default), the bubble's own DOM sits on top of
      // the map canvas at/near the cursor -- as soon as the pointer strays
      // onto the bubble itself instead of the canvas below it, the SDK sees
      // that as the pointer leaving the feature (pointerleave), which closes
      // the bubble, which lets the pointer "re-enter" the feature
      // (pointerenter), reopening it -- an open/close flicker loop on the
      // slightest mouse movement. Disabling pointer events on the bubble lets
      // every mouse event pass through to the map underneath, so hovering
      // stays a stable enter/leave pair for as long as the pointer is
      // actually over the feature.
      const element = currentInfoBubble.getElement && currentInfoBubble.getElement();
      if (element) element.style.pointerEvents = "none";
    }
    return currentInfoBubble;
  };
  // Closes `bubble` unless another one has replaced it since.
  const closeInfoBubble = (bubble) => {
    if (bubble && bubble === currentInfoBubble) {
      ui.removeBubble(currentInfoBubble);
      currentInfoBubble = null;
    }
  };
  return { openInfoBubble, closeInfoBubble };
}

function lineStringBuilders(H) {
  const buildLineStringFromLatLngs = (latlngs) => {
    const lineString = new H.geo.LineString();
    for (const point of latlngs) {
      lineString.pushPoint(point);
    }
    return lineString;
  };
  const buildLineString = (points) => buildLineStringFromLatLngs(logic.toLatLngArray(points));
  return { buildLineStringFromLatLngs, buildLineString };
}

// Listens to `listeners`, a list of [model event, handler] pairs, in their order; returns what takes them off again.
function listenToTheModel(model, listeners) {
  for (const [name, handler] of listeners) model.on(name, handler);
  return () => {
    for (const [name, handler] of listeners) model.off(name, handler);
  };
}

// What a map is made of before its features: the platform (none without an api_key), the base layer, the H.Map, the
// gestures and the UI.
async function createMapParts(H, model, container) {
  const apiKey = model.get("api_key");
  // Only viable without an api_key when hasExternalBasemap(model) is why start() let this
  // call through in the first place -- Platform itself requires a real apikey.
  const platform = apiKey ? new H.service.Platform({ apikey: apiKey }) : null;
  const defaultLayers = platform
    ? platform.createDefaultLayers({
        lg: model.get("language") || "en",
        pois: true,
      })
    : null;
  const baseLayer = await setupBaseLayer({ H, platform, defaultLayers, model, logic, container });
  const map = createMap(H, container, baseLayer, model);
  const behavior = new H.mapevents.Behavior(new H.mapevents.MapEvents(map));
  const ui = createUi(H, map, defaultLayers, model);
  return { platform, defaultLayers, baseLayer, map, behavior, ui };
}

// One `setupX` for each feature file, given what it shares with the others.
function setupFeatures(H, model, container, { platform, defaultLayers, map, behavior, ui }) {
  const { openInfoBubble, closeInfoBubble } = infoBubbles(H, ui);
  const { buildLineStringFromLatLngs, buildLineString } = lineStringBuilders(H);
  const mapEvents = setupMapEvents({ H, map, model, logic, container });
  const shapes = setupShapes({ H, map, model, logic, buildLineString });
  const findShape = (kind, id) => (shapes.stores[kind] ? shapes.stores[kind].get(id) : null);
  const editing = setupEditing({ H, map, model, behavior, findShape });
  return {
    controls: setupControls({ H, ui, model, logic, container, defaultLayers }),
    view: setupView({ H, map, model, logic, container, ui }),
    overlays: setupOverlays({ H, map, model, logic, container, defaultLayers }),
    tileLayers: setupTileLayers({ H, map, model, logic }),
    drawing: setupDrawing({ H, map, model, logic, ui, behavior, editing }),
    bubbles: setupBubbles({ H, ui, model }),
    mapEvents,
    markers: setupMarkers({ H, map, model, logic, behavior, openInfoBubble }),
    dataLayers: setupDataLayers({
      H,
      map,
      model,
      logic,
      openInfoBubble,
      closeInfoBubble,
      pointerMoveDue: mapEvents.pointerMoveDue,
      buildLineStringFromLatLngs,
    }),
    shapes,
    clustersAndIml: setupClustersAndIml({
      H,
      map,
      model,
      logic,
      platform,
      markerClusters: setupMarkerClusters({ H, map, model, logic, openInfoBubble, Supercluster: HereMapSupercluster }),
    }),
    heatmaps: setupHeatmaps({ H, map, model, logic }),
  };
}

// The one-off commands Python sends after the first render: the camera ones, and the add_<x>/remove_<x> of the
// objects that have a store.
function customMessageHandler({ view, markers, shapes }) {
  const INCREMENTAL_STORES = {
    marker: markers.store,
    ...shapes.stores,
  };
  return (msg) => {
    if (!msg || typeof msg.type !== "string") return;
    if (view.handleMessage(msg)) return;
    // Post-render singular add_<x>/remove_<x> land here as one-off commands instead of
    // a full _<x>s_data resync.
    for (const [name, store] of Object.entries(INCREMENTAL_STORES)) {
      if (msg.type === `add_${name}`) return store.addOne(msg);
      if (msg.type === `remove_${name}`) return store.removeOne(msg.id);
    }
  };
}

// What the view does when a trait of the model changes, in the order it starts listening.
function modelListeners({ baseLayer }, features, onCustomMessage, { model, container }) {
  const { view, controls, markers, dataLayers, shapes, overlays, tileLayers, clustersAndIml, heatmaps, drawing, bubbles } =
    features;
  const onStandardControlsChange = () => controls.syncStandardControls();
  return [
    ["change:center", view.onCenterChange],
    ["change:zoom", view.onZoomChange],
    ["change:heading", view.onHeadingChange],
    ["change:tilt", view.onTiltChange],
    ["change:basemap_style", baseLayer.onStyleChange],
    ["change:basemap", baseLayer.onStyleChange],
    ["change:style", baseLayer.onStyleChange],
    // The container's ResizeObserver (here_map_view.js) then resizes the map to it.
    ["change:height", () => { container.style.height = model.get("height") || "600px"; }],
    ["change:min_zoom", baseLayer.onMinZoomChange],
    ["change:fullscreen_position", () => controls.updateFullscreenPosition()],
    ["change:_markers_data", () => markers.sync()],
    ["change:_layers_data", () => dataLayers.sync()],
    ["change:_polylines_data", () => { shapes.syncPolylines(); drawing.refreshEditing(); }],
    ["change:_polygons_data", () => { shapes.syncPolygons(); drawing.refreshEditing(); }],
    ["change:_rectangles_data", () => { shapes.syncRectangles(); drawing.refreshEditing(); }],
    ["change:_circles_data", () => { shapes.syncCircles(); drawing.refreshEditing(); }],
    ["change:_overlays_data", () => overlays.syncOverlays()],
    ["change:_iml_data", () => clustersAndIml.syncIMLProviders()],
    ["change:overlay_layers", () => overlays.syncOverlayLayers()],
    ["change:_tile_layers_data", () => tileLayers.sync()],
    ["change:_controls_data", () => controls.syncControls()],
    ["change:_draw_control_data", () => drawing.sync()],
    ["change:_bubbles_data", () => bubbles.sync()],
    ["change:_marker_clusters_data", () => clustersAndIml.syncMarkerClusters()],
    ["change:_heatmaps_data", () => heatmaps.sync()],
    ["change:zoom_control", onStandardControlsChange],
    ["change:scale_bar", onStandardControlsChange],
    ["change:map_settings_control", onStandardControlsChange],
    ["change:zoom_rectangle", onStandardControlsChange],
    ["change:distance_measurement_control", onStandardControlsChange],
    ["change:fullscreen_control", onStandardControlsChange],
    ["msg:custom", onCustomMessage],
  ];
}

// The first render: everything the model holds already, in this order.
function showWhatTheModelHolds(features) {
  const { view, markers, dataLayers, shapes, overlays, tileLayers, clustersAndIml, controls, heatmaps, drawing, bubbles } =
    features;
  view.pushToModel();
  markers.sync();
  dataLayers.sync();
  shapes.syncPolylines();
  shapes.syncPolygons();
  shapes.syncRectangles();
  shapes.syncCircles();
  overlays.syncOverlays();
  clustersAndIml.syncIMLProviders();
  overlays.syncOverlayLayers();
  tileLayers.sync();
  controls.syncControls();
  drawing.sync();
  bubbles.sync();
  clustersAndIml.syncMarkerClusters();
  heatmaps.sync();
  controls.syncStandardControls();
}

async function buildMap({ model, el, container }) {
  let H;
  try {
    H = await loadHereSdk(el);
  } catch (error) {
    renderError(el, error);
    return null;
  }

  const parts = await createMapParts(H, model, container);
  const { map, ui, behavior } = parts;
  const features = setupFeatures(H, model, container, parts);
  const { view, mapEvents } = features;
  map.addEventListener("mapviewchangeend", view.onViewChangeEnd);
  const stopListening = listenToTheModel(model, modelListeners(parts, features, customMessageHandler(features), { model, container }));
  // The center and zoom this first push publishes are the fit_bounds one, not a camera change: Python is told.
  model.send({ type: "_view_starting" });
  showWhatTheModelHolds(features);

  // Tells the Python side this view has applied its initial full-list snapshot and is
  // now listening for one-off add_<x>/remove_<x> commands -- see Map._add_one's
  // docstring in map.py. Sent last, after every model.on(...) listener above (including
  // onCustomMessage) is already registered, so no one-off command sent in response can
  // arrive before this view is ready to handle it.
  model.send({ type: "_ready" });

  return () => {
    view.dispose();
    map.removeEventListener("mapviewchangeend", view.onViewChangeEnd);
    mapEvents.dispose();
    stopListening();
    for (const name of [
      "markers",
      "dataLayers",
      "shapes",
      "overlays",
      "tileLayers",
      "clustersAndIml",
      "heatmaps",
      "controls",
      "drawing",
      "bubbles",
    ]) {
      features[name].dispose();
    }
    ui.dispose();
    behavior.dispose();
    map.dispose();
  };
}

// Building the map, and building it again when the key changes. `start` and `rebuild` never reject: an error while
// building (the SDK refusing a key, say) is shown in place of the map.
function mapLifecycle({ model, el, container, notice }) {
  let teardown = null;
  let building = false;
  let disposed = false;
  let rebuildWhenBuilt = false;
  const needsKey = () => !model.get("api_key") && !hasExternalBasemap(model);

  const start = async () => {
    if (building) {
      rebuildWhenBuilt = true;
      return;
    }
    if (teardown || disposed || needsKey()) return;
    building = true;
    try {
      notice.remove();
      const built = await buildMap({ model, el, container });
      if (disposed) {
        if (built) built();
        return;
      }
      teardown = built;
    } catch (error) {
      console.error("Map: could not build the map", error);
      renderError(el, error);
    } finally {
      building = false;
    }
    if (rebuildWhenBuilt && !disposed) {
      rebuildWhenBuilt = false;
      await rebuild();
    }
  };

  // The platform and the default layers are made with the key: a new key needs a new map. Without a key (and no
  // external basemap) the notice comes back.
  const rebuild = async () => {
    if (building) {
      rebuildWhenBuilt = true;
      return;
    }
    if (teardown) {
      teardown();
      teardown = null;
      container.replaceChildren();
    }
    if (needsKey()) {
      if (!notice.isConnected) container.appendChild(notice);
      return;
    }
    await start();
  };

  const dispose = () => {
    disposed = true;
    if (teardown) teardown();
  };
  return { start, rebuild, dispose, needsKey };
}

async function render({ model, el }) {
  const container = document.createElement("div");
  container.className = "here-map-container";
  container.style.height = model.get("height") || "600px";
  el.appendChild(container);

  const notice = apiKeyNotice(model);
  const lifecycle = mapLifecycle({ model, el, container, notice });
  // A key in the page address fills a map that has none, before the listeners below: the map is then built once.
  // Python gets it too, as with a dropped credentials file.
  const keyInAddress = model.get("api_key") ? "" : apiKeyFromPageAddress();
  if (keyInAddress) {
    model.set("api_key", keyInAddress);
    model.save_changes();
  }
  const onApiKeyChange = () => lifecycle.rebuild();
  model.on("change:api_key", onApiKeyChange);
  // A basemap set after construction, with no api_key ever supplied, should also let an
  // otherwise-stuck "waiting for an API key" page start rendering (see hasExternalBasemap).
  const onBasemapChange = () => lifecycle.start();
  model.on("change:basemap", onBasemapChange);

  // In the map's own box, which keeps the map's height: the notice is where the map will be.
  if (lifecycle.needsKey()) container.appendChild(notice);
  else await lifecycle.start();

  return () => {
    model.off("change:api_key", onApiKeyChange);
    model.off("change:basemap", onBasemapChange);
    lifecycle.dispose();
  };
}

export default { render };
