/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/


/*
 * Constants, view maths (zoom, tilt, heading, bounds), small normalizers and the object store.
 *
 * One part of the pure, DOM-free helpers for the Map anywidget; `here_map_logic.js` puts the parts
 * together. A plain script (no ESM syntax), so that `here_map.mjs` can load it in the browser and
 * `tests/js/here_map.test.mjs` can `require` it in node.
 */

(function (root) {
  var SDK_VERSION = "3.2";

  var SDK_BASE_URL = "https://js.api.here.com/v3/" + SDK_VERSION + "/";

  var SDK_SCRIPTS = [
    "mapsjs-core.js",
    "mapsjs-service.js",
    "mapsjs-ui.js",
    "mapsjs-mapevents.js",
    // H.clustering.* (MarkerCluster with clusterer="sdk") and H.data.heatmap.* (Heatmap) each live in their own
    // CDN module -- confirmed against the SDK's own demo harness (mapsjs/tools/demo/demo.html's `modules` list), not
    // guessed from H.* naming. Loaded unconditionally alongside the rest.
    "mapsjs-data.js",
    "mapsjs-clustering.js",
  ];

  var SDK_STYLESHEET = SDK_BASE_URL + "mapsjs-ui.css";

  var MIN_ZOOM = 0;

  var MAX_ZOOM = 22;

  // Fallback when applyMinLayerZoom is called without an explicit minZoom (e.g. from
  // tests). Map.min_zoom (default 3.0) is the value actually used at runtime, to avoid
  // the world repeating side by side across the viewport while zooming out.
  // See https://docs.here.com/here-kb/docs/avoid-showing-the-map-too-many-times-while-zooming-out
  var MIN_LAYER_ZOOM = 3;

  var MIN_TILT = 0;

  var MAX_TILT = 90;

  // boundsLookAt's fallback zoom for a single-point (zero-extent) bbox.
  var DEFAULT_POINT_FIT_ZOOM = 15;

  function mercatorY(latDeg) {
    return Math.log(Math.tan(Math.PI / 4 + (latDeg * Math.PI) / 360));
  }

  function mercatorYToLat(y) {
    return (2 * Math.atan(Math.exp(y)) * 180) / Math.PI - 90;
  }

  function boundsLookAt(viewportWidth, viewportHeight, southLat, westLng, northLat, eastLng) {
    // Center and zoom that fit [southLat, northLat] x [westLng, eastLng] inside a
    // viewportWidth x viewportHeight container, computed directly in plain Web
    // Mercator terms -- no dependency on the SDK's own bounds-fit
    // (setLookAtData({bounds})), which (empirically) doesn't handle a bound
    // anywhere near a pole well: it forces a much lower zoom just to fit that one
    // edge, which then overshoots badly on the *other* edge too (a north=85/
    // south=-58 request rendered far closer to south=-80 in practice) -- and the
    // same lower zoom, applied to the *whole* viewport width, repeats the world
    // side by side. This bypasses that: latitude and longitude are each fitted to
    // their own axis, and the more-zoomed-out of the two wins (so neither is
    // cropped), same "letterbox" behavior any standard fitBounds gives.
    // Doesn't handle a bbox that crosses the antimeridian (west > east).
    var north = mercatorY(northLat);
    var south = mercatorY(southLat);
    var latHalfExtent = (north - south) / 2;
    var lngHalfExtent = (eastLng - westLng) / 2;
    var zoomForHeight = Math.log2((viewportHeight * Math.PI) / (256 * latHalfExtent));
    var zoomForWidth = Math.log2((viewportWidth * 180) / (256 * lngHalfExtent));
    var zoom = Math.min(zoomForHeight, zoomForWidth);
    // A single-point bbox (e.g. fitting one Marker) has zero extent on both axes,
    // making both zooms +Infinity -- fall back to a reasonable "single point"
    // zoom instead (clampZoom would otherwise treat +Infinity as invalid and
    // zoom all the way *out*, the opposite of what fitting a point should do).
    return {
      lat: mercatorYToLat((north + south) / 2),
      lng: (westLng + eastLng) / 2,
      zoom: isFinite(zoom) ? zoom : DEFAULT_POINT_FIT_ZOOM,
    };
  }

  function sdkScriptUrls() {
    return SDK_SCRIPTS.map(function (name) {
      return SDK_BASE_URL + name;
    });
  }

  // The SDK (3.2.13) draws an extruded H.map.Polygon as a depth pre-pass mesh, placed 1e-6 before its face mesh in
  // renderOrder, then the face, which only draws where the pre-pass marked the stencil. renderOrder is the object's
  // getGlobalZOrder(), which grows by 2^31 for every object added to a map: from the fourth object on, a double cannot
  // hold a 1e-6 step at that size, the two meshes tie, the face can draw first and fails its stencil test, and the
  // building is missing. The step is made relative to the value instead. Returns the source unchanged (patched: false)
  // when the SDK no longer has that code.
  var PREPASS_ORDER = "u.renderOrder=e.renderOrder-1e-6,u}";
  var PREPASS_ORDER_FIX = "u.renderOrder=e.renderOrder-Math.max(1e-6,Math.abs(e.renderOrder)*1e-12),u}";

  function patchSdkCore(source) {
    if (source.split(PREPASS_ORDER).length !== 2) return { source: source, patched: false };
    return { source: source.replace(PREPASS_ORDER, PREPASS_ORDER_FIX), patched: true };
  }

  function normalizeBounds(rect) {
    if (!rect) return null;
    var south = rect.bottom;
    var west = rect.left;
    var north = rect.top;
    var east = rect.right;
    var values = [south, west, north, east];
    for (var i = 0; i < values.length; i += 1) {
      if (typeof values[i] !== "number" || !isFinite(values[i])) return null;
    }
    return [
      [south, west],
      [north, east],
    ];
  }

  function nearlyEqual(a, b, epsilon) {
    var tolerance = typeof epsilon === "number" ? epsilon : 1e-7;
    if (typeof a !== "number" || typeof b !== "number") return false;
    if (!isFinite(a) || !isFinite(b)) return false;
    return Math.abs(a - b) <= tolerance;
  }

  function nearlyEqualPair(a, b, epsilon) {
    if (!Array.isArray(a) || !Array.isArray(b)) return false;
    if (a.length !== 2 || b.length !== 2) return false;
    return nearlyEqual(a[0], b[0], epsilon) && nearlyEqual(a[1], b[1], epsilon);
  }

  function clampZoom(zoom, minZoom, maxZoom) {
    var lo = typeof minZoom === "number" ? minZoom : MIN_ZOOM;
    var hi = typeof maxZoom === "number" ? maxZoom : MAX_ZOOM;
    if (typeof zoom !== "number" || !isFinite(zoom)) return lo;
    return Math.min(hi, Math.max(lo, zoom));
  }

  function normalizeHeading(heading) {
    if (typeof heading !== "number" || !isFinite(heading)) return 0;
    var wrapped = heading % 360;
    return wrapped < 0 ? wrapped + 360 : wrapped;
  }

  // Map.heading is a compass heading: the direction at the top of the screen, 0 for north up, 90 for east up. The
  // SDK's lookAt heading (with the HARP engine of 3.2) is half a turn away from it: 180 is north up, its default.
  // The same shift converts both ways.
  function sdkHeading(heading) {
    return normalizeHeading(normalizeHeading(heading) + 180);
  }

  function clampTilt(tilt) {
    if (typeof tilt !== "number" || !isFinite(tilt)) return MIN_TILT;
    return Math.min(MAX_TILT, Math.max(MIN_TILT, tilt));
  }

  function uiLocale(language) {
    if (typeof language !== "string") return null;
    return language.indexOf("-") > 0 ? language : null;
  }

  function markerOptions(markerData) {
    return { volatility: !!(markerData && markerData.draggable) };
  }

  function markerIconBitmap(markerData) {
    if (!markerData || typeof markerData.icon !== "string" || markerData.icon === "") return null;
    return markerData.icon;
  }

  function numeric(value) {
    return typeof value === "number" && isFinite(value) ? value : null;
  }

  // MarkerCluster.data_points entries -> {lat, lng, weight, data}, the arguments of mapsjs.clustering.DataPoint, with
  // its defaults (weight 1, data undefined). Returns null for an entry missing a numeric lat/lng, so
  // the caller can filter bad data out instead of clustering a point it can't place.
  function normalizeClusterDataPoint(point) {
    if (!point || typeof point.lat !== "number" || typeof point.lng !== "number") return null;
    var weight = typeof point.weight === "number" ? point.weight : 1;
    return { lat: point.lat, lng: point.lng, weight: weight, data: point.data };
  }

  // Heatmap.data entries -> mapsjs.data.heatmap.Provider#addData's own {lat, lng,
  // value} shape, defaulting value to 1 (mapsjs.data.heatmap.IDataPoint's own
  // documented default) when omitted.
  function normalizeHeatmapPoint(point) {
    if (!point || typeof point.lat !== "number" || typeof point.lng !== "number") return null;
    var value = typeof point.value === "number" ? point.value : 1;
    return { lat: point.lat, lng: point.lng, value: value };
  }

  function normalizeImlProvider(provider) {
    if (!provider || typeof provider.catalog_hrn !== "string" || typeof provider.layer_id !== "string") return null;
    if (!provider.catalog_hrn || !provider.layer_id) return null;
    var result = { catalog_hrn: provider.catalog_hrn, layer_id: provider.layer_id };
    if (Array.isArray(provider.stats_bbox)) result.stats_bbox = provider.stats_bbox;
    return result;
  }

  // Strips the "anywidget:" wire prefix anywidget.WidgetTrait serializes an embedded
  // ipywidget/anywidget reference to (see WidgetControl.widget in map.py), returning
  // the bare model id model.widget_manager.get_model expects -- or null if `ref` isn't
  // a recognized widget reference (e.g. no widget ever assigned to that control).
  var WIDGET_REF_PREFIX = "anywidget:";

  function parseWidgetRef(ref) {
    if (typeof ref !== "string" || ref.indexOf(WIDGET_REF_PREFIX) !== 0) return null;
    return ref.slice(WIDGET_REF_PREFIX.length);
  }

  var FULLSCREEN_POSITIONS = {
    "top-left": "TOP_LEFT",
    "top-right": "TOP_RIGHT",
    "bottom-left": "BOTTOM_LEFT",
    "bottom-right": "BOTTOM_RIGHT",
  };

  function resolveFullscreenAlignment(position) {
    return FULLSCREEN_POSITIONS[position] || null;
  }

  function resolveLayerPath(defaultLayers, path) {
    if (typeof path !== "string" || path === "") return null;
    var node = defaultLayers;
    var parts = path.split(".");
    for (var i = 0; i < parts.length; i += 1) {
      if (!node || typeof node !== "object" || !(parts[i] in node)) return null;
      node = node[parts[i]];
    }
    return node || null;
  }

  function resolveTileUrl(template, x, y, z) {
    // {x}/{y}/{z} are the only placeholders left unresolved by Map.basemap's
    // Python-side build_url() call (see _resolve_external_basemap in map.py) --
    // every other placeholder (subdomain, API key, retina, ...) is already
    // resolved by then, once, not per-tile.
    if (typeof template !== "string") return "";
    return template.replace("{z}", z).replace("{x}", x).replace("{y}", y);
  }

  function shouldThrottle(lastTimestamp, now, minIntervalMs) {
    // Gates high-frequency events (e.g. pointermove, which fires far more often than
    // any Python callback needs) to at most once per minIntervalMs. lastTimestamp is
    // typically -Infinity before the first call, so the first call is never throttled.
    if (typeof lastTimestamp !== "number" || typeof now !== "number") return false;
    return now - lastTimestamp < minIntervalMs;
  }

  function applyMinLayerZoom(layer, minZoom) {
    var value = typeof minZoom === "number" && isFinite(minZoom) ? minZoom : MIN_LAYER_ZOOM;
    if (layer && typeof layer.setMin === "function") {
      layer.setMin(value);
    }
    return layer;
  }

  // Tracks `map.addObject`/`removeObject` H.map.Object instances by the `id` field each
  // data dict carries (see item_dict in _serialize.py), so a later one-off `removeOne(id)`
  // can find and remove exactly one object without touching any other -- the JS-side half
  // of the singular add_<x>/remove_<x> incremental path. `syncAll` is the "remove all,
  // rebuild all" reconciler used for the initial render snapshot and for bulk
  // add_<x>s/remove_<x>s syncs; `addOne`/`removeOne` are the incremental path used for
  // post-render singular add_<x>/remove_<x> calls.
  function makeObjectStore(map, build) {
    var byId = {};
    var dataById = {};

    function removeAll() {
      for (var key in byId) {
        if (Object.prototype.hasOwnProperty.call(byId, key)) {
          map.removeObject(byId[key]);
        }
      }
      byId = {};
      dataById = {};
    }

    function addOne(data) {
      var obj = build(data);
      if (!obj) return null;
      map.addObject(obj);
      byId[data.id] = obj;
      dataById[data.id] = data;
      return obj;
    }

    function removeOne(id) {
      var obj = byId[id];
      if (obj === undefined) return;
      map.removeObject(obj);
      delete byId[id];
      delete dataById[id];
    }

    function syncAll(itemsData) {
      removeAll();
      for (var i = 0; i < itemsData.length; i += 1) {
        addOne(itemsData[i]);
      }
    }

    return {
      syncAll: syncAll,
      // The SDK object of `id` and the data it was built from, or null.
      get: function (id) {
        return byId[id] === undefined ? null : { object: byId[id], data: dataById[id] };
      },
      addOne: addOne,
      removeOne: removeOne,
      disposeAll: removeAll,
    };
  }

  var api = {
    SDK_VERSION: SDK_VERSION,
    SDK_BASE_URL: SDK_BASE_URL,
    SDK_STYLESHEET: SDK_STYLESHEET,
    MIN_ZOOM: MIN_ZOOM,
    MAX_ZOOM: MAX_ZOOM,
    MIN_LAYER_ZOOM: MIN_LAYER_ZOOM,
    MIN_TILT: MIN_TILT,
    MAX_TILT: MAX_TILT,
    DEFAULT_POINT_FIT_ZOOM: DEFAULT_POINT_FIT_ZOOM,
    boundsLookAt: boundsLookAt,
    sdkScriptUrls: sdkScriptUrls,
    patchSdkCore: patchSdkCore,
    normalizeBounds: normalizeBounds,
    nearlyEqual: nearlyEqual,
    nearlyEqualPair: nearlyEqualPair,
    clampZoom: clampZoom,
    normalizeHeading: normalizeHeading,
    sdkHeading: sdkHeading,
    clampTilt: clampTilt,
    uiLocale: uiLocale,
    markerOptions: markerOptions,
    markerIconBitmap: markerIconBitmap,
    resolveLayerPath: resolveLayerPath,
    resolveTileUrl: resolveTileUrl,
    shouldThrottle: shouldThrottle,
    applyMinLayerZoom: applyMinLayerZoom,
    makeObjectStore: makeObjectStore,
    resolveFullscreenAlignment: resolveFullscreenAlignment,
    parseWidgetRef: parseWidgetRef,
    normalizeClusterDataPoint: normalizeClusterDataPoint,
    normalizeHeatmapPoint: normalizeHeatmapPoint,
    normalizeImlProvider: normalizeImlProvider,
    _numeric: numeric,  // for the sibling parts; the aggregator leaves `_`-names out
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.hereMapLogicCore = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
