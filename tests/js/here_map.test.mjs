/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const {
  SDK_BASE_URL,
  MIN_ZOOM,
  MAX_ZOOM,
  MIN_LAYER_ZOOM,
  MIN_TILT,
  MAX_TILT,
  sdkScriptUrls,
  patchSdkCore,
  normalizeBounds,
  nearlyEqual,
  nearlyEqualPair,
  clampZoom,
  normalizeHeading,
  clampTilt,
  boundsLookAt,
  DEFAULT_POINT_FIT_ZOOM,
  uiLocale,
  markerOptions,
  markerIconBitmap,
  circleIcon,
  geoJSONPoint,
  geoJSONPointCoordinates,
  geoJSONFeatures,
  geoJSONLineStrings,
  geoJSONLineStringCoordinates,
  geoJSONPolygonRings,
  geoJSONPolygons,
  geoJSONPolygonCoordinates,
  toLatLng,
  toLatLngArray,
  openRing,
  rectangleGeoRect,
  resolveLayerPath,
  resolveTileUrl,
  shouldThrottle,
  applyMinLayerZoom,
  makeObjectStore,
  resolveFullscreenAlignment,
  parseWidgetRef,
  normalizeClusterDataPoint,
  normalizeHeatmapPoint,
  normalizeImlProvider,
  interpolateNumber,
  resolveStyleValue,
  resolveFeatureStyle,
} = require("../../src/here_map_widget/js/here_map_logic.js");

var assert = {
  equal: function (left, right) {
    if (left !== right) {
      throw new Error("Assertion failed: expected " + JSON.stringify(right) + " but got " + JSON.stringify(left));
    }
  },
  deepEqual: function (left, right) {
    if (JSON.stringify(left) !== JSON.stringify(right)) {
      throw new Error("Assertion failed: expected " + JSON.stringify(right) + " but got " + JSON.stringify(left));
    }
  },
  close: function (left, right, epsilon) {
    if (Math.abs(left - right) > (epsilon || 1e-6)) {
      throw new Error("Assertion failed: expected " + right + " to be close to " + left);
    }
  },
};

function run(name, fn) {
  try {
    fn();
    console.log(`ok - ${name}`);
  } catch (error) {
    console.error(`not ok - ${name}`);
    console.error(error);
    process.exitCode = 1;
  }
}

run("patchSdkCore makes the depth pre-pass step relative to the renderOrder", () => {
  const source = "a;u.renderOrder=e.renderOrder-1e-6,u};b";
  const result = patchSdkCore(source);
  assert.equal(result.patched, true);
  assert.equal(result.source.includes("e.renderOrder-1e-6,"), false);
  // The step it computes still separates the two meshes at the z order of the 1000th object.
  const order = 1000 * 2 ** 31;
  assert.equal(order - Math.max(1e-6, Math.abs(order) * 1e-12) < order, true);
  assert.equal(order - 1e-6 < order, false);
});

run("patchSdkCore leaves the source as is when the code is missing or not unique", () => {
  for (const source of ["no such code", "u.renderOrder=e.renderOrder-1e-6,u}u.renderOrder=e.renderOrder-1e-6,u}"]) {
    assert.deepEqual(patchSdkCore(source), { source, patched: false });
  }
});

run("sdkScriptUrls loads core before the dependent modules", () => {
  const urls = sdkScriptUrls();
  assert.equal(urls.length, 6);
  assert.equal(urls[0], SDK_BASE_URL + "mapsjs-core.js");
  assert.equal(
    urls.every((url) => url.startsWith("https://js.api.here.com/v3/")),
    true,
  );
  assert.equal(urls.indexOf(SDK_BASE_URL + "mapsjs-core.js") < urls.indexOf(SDK_BASE_URL + "mapsjs-ui.js"), true);
  assert.equal(urls.indexOf(SDK_BASE_URL + "mapsjs-data.js") >= 0, true);
  assert.equal(urls.indexOf(SDK_BASE_URL + "mapsjs-clustering.js") >= 0, true);
});

run("normalizeClusterDataPoint defaults weight and passes data through", () => {
  assert.deepEqual(normalizeClusterDataPoint({ lat: 1, lng: 2 }), { lat: 1, lng: 2, weight: 1, data: undefined });
  assert.deepEqual(normalizeClusterDataPoint({ lat: 1, lng: 2, weight: 5, data: "x" }), {
    lat: 1,
    lng: 2,
    weight: 5,
    data: "x",
  });
  assert.equal(normalizeClusterDataPoint(null), null);
  assert.equal(normalizeClusterDataPoint({ lat: "1", lng: 2 }), null);
});

run("normalizeHeatmapPoint defaults value to 1", () => {
  assert.deepEqual(normalizeHeatmapPoint({ lat: 1, lng: 2 }), { lat: 1, lng: 2, value: 1 });
  assert.deepEqual(normalizeHeatmapPoint({ lat: 1, lng: 2, value: 7 }), { lat: 1, lng: 2, value: 7 });
  assert.equal(normalizeHeatmapPoint(undefined), null);
  assert.equal(normalizeHeatmapPoint({ lat: 1 }), null);
});

run("normalizeImlProvider requires both catalog_hrn and layer_id", () => {
  assert.deepEqual(normalizeImlProvider({ catalog_hrn: "hrn:here:data::catalog/1", layer_id: "layer" }), {
    catalog_hrn: "hrn:here:data::catalog/1",
    layer_id: "layer",
  });
  assert.equal(normalizeImlProvider({ catalog_hrn: "", layer_id: "layer" }), null);
  assert.equal(normalizeImlProvider({ catalog_hrn: "hrn:here:data::catalog/1" }), null);
});

run("normalizeImlProvider preserves stats bbox for auto-fit", () => {
  const value = normalizeImlProvider({
    catalog_hrn: "hrn:here:data::catalog/1",
    layer_id: "layer",
    stats_bbox: [[1, 2], [3, 4]],
  });
  assert.deepEqual(value, {
    catalog_hrn: "hrn:here:data::catalog/1",
    layer_id: "layer",
    stats_bbox: [[1, 2], [3, 4]],
  });
});

run("core layer style falls back to Japan core URL without custom style", () => {
  const source = require("node:fs").readFileSync(
    new URL("../../src/here_map_widget/js/here_map_basemap.js", import.meta.url),
    "utf8",
  );
  assert.equal(source.includes('const styleConfig = model.get("style");'), true);
  assert.equal(source.includes("new H.map.render.harp.Style(styleConfig.url)"), true);
  assert.equal(source.includes("new H.map.render.harp.Style(styleConfig)"), true);
  assert.equal(source.includes("new H.map.render.harp.Style(JAPAN_CORE_STYLE_URL)"), true);
  assert.equal(source.includes(".createLayer(style, {"), true);
});

run("geoJSONFeatures preserves feature properties and stable identity", () => {
  const features = geoJSONFeatures({
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        id: "building-1",
        geometry: { type: "Point", coordinates: [2, 1] },
        properties: { height: 42 },
      },
      { type: "Feature", geometry: { type: "Point", coordinates: [4, 3] } },
    ],
  });

  run("a GeoJSON polygon keeps its holes, and a ring of fewer than 3 points is dropped", () => {
    const square = [[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]];
    const hole = [[1, 1], [2, 1], [2, 2], [1, 1]];
    const tooSmall = [[3, 3], [3, 3]];
    const [polygon] = geoJSONPolygons({ type: "Polygon", coordinates: [square, hole, tooSmall] });
    assert.equal(polygon.exterior.length, 4);
    assert.deepEqual(polygon.holes, [[{ lat: 1, lng: 1 }, { lat: 1, lng: 2 }, { lat: 2, lng: 2 }]]);
    const multi = geoJSONPolygons({ type: "MultiPolygon", coordinates: [[square, hole], [square], [tooSmall]] });
    assert.deepEqual(multi.map((p) => p.holes.length), [1, 0]);
    assert.deepEqual(geoJSONPolygonRings({ type: "Polygon", coordinates: [square, hole] }), [polygon.exterior]);
  });

  run("geometry-level GeoJSON helpers parse direct geometry objects", () => {
    assert.deepEqual(geoJSONPoint({ type: "Point", coordinates: [2, 1] }), { lat: 1, lng: 2 });
    assert.deepEqual(geoJSONLineStrings({ type: "LineString", coordinates: [[2, 1], [3, 2]] }), [
      [
        { lat: 1, lng: 2 },
        { lat: 2, lng: 3 },
      ],
    ]);
    assert.deepEqual(
      geoJSONPolygonRings({
        type: "Polygon",
        coordinates: [[[2, 1], [3, 1], [3, 2], [2, 1]]],
      }),
      [[
        { lat: 1, lng: 2 },
        { lat: 1, lng: 3 },
        { lat: 2, lng: 3 },
      ]],
    );
  });
  assert.equal(features.length, 2);
  assert.equal(features[0].id, "building-1");
  assert.deepEqual(features[0].properties, { height: 42 });
  assert.equal(features[1].id, 1);
  assert.equal(features[1].geometry.type, "Point");
});

run("numeric style descriptors interpolate numbers and colors", () => {
  assert.equal(interpolateNumber(5, [[0, 2], [10, 12]]), 7);
  assert.equal(interpolateNumber(-1, [[0, 2], [10, 12]]), 2);
  assert.equal(interpolateNumber(5, [[0, "#000000"], [10, "#ffffff"]]), "rgb(128,128,128)");
  assert.equal(interpolateNumber(5, [[0, "blue"], [10, "red"]]), "rgb(128,0,128)");
  assert.equal(resolveStyleValue({ property: "height", range: [2, 12], domain: [0, 10] }, { height: 5 }), 7);
});

run("resolveFeatureStyle preserves flat styles and applies property-driven overrides", () => {
  assert.deepEqual(
    resolveFeatureStyle(
      { fillColor: "blue", lineWidth: 1 },
      { fillColor: { property: "score", stops: [[0, "blue"], [10, "red"]] } },
      { score: 10 },
      { lineWidth: 3 },
    ),
    { fillColor: "red", lineWidth: 3 },
  );
  assert.equal(resolveFeatureStyle({}, { radius: "count" }, { count: 4 }, {}).radius, 4);
  assert.equal(
    resolveStyleValue({ property: "score", colors: ["#000000", "#ffffff"], domain: [0, 10] }, { score: 5 }),
    "rgb(128,128,128)",
  );
});

run("normalizeBounds maps a HERE rect onto the ipyleaflet shape", () => {
  assert.deepEqual(normalizeBounds({ top: 48.0, left: 4.0, bottom: 45.0, right: 8.0 }), [
    [45.0, 4.0],
    [48.0, 8.0],
  ]);
});

run("normalizeBounds rejects unusable rects", () => {
  assert.equal(normalizeBounds(null), null);
  assert.equal(normalizeBounds(undefined), null);
  assert.equal(normalizeBounds({ top: 48.0, left: 4.0, bottom: 45.0 }), null);
  assert.equal(normalizeBounds({ top: NaN, left: 4.0, bottom: 45.0, right: 8.0 }), null);
  assert.equal(normalizeBounds({ top: Infinity, left: 4.0, bottom: 45.0, right: 8.0 }), null);
});

run("nearlyEqual absorbs float noise but not real movement", () => {
  assert.equal(nearlyEqual(48.57436, 48.57436 + 1e-9), true);
  assert.equal(nearlyEqual(48.57436, 48.57437), false);
  assert.equal(nearlyEqual(48.57436, 48.5744, 1e-3), true);
});

run("nearlyEqual rejects non-numbers", () => {
  assert.equal(nearlyEqual(NaN, NaN), false);
  assert.equal(nearlyEqual(undefined, 1), false);
  assert.equal(nearlyEqual("1", 1), false);
});

run("nearlyEqualPair compares coordinate pairs", () => {
  assert.equal(nearlyEqualPair([48.5, 7.7], [48.5, 7.7 + 1e-9]), true);
  assert.equal(nearlyEqualPair([48.5, 7.7], [48.5, 7.8]), false);
  assert.equal(nearlyEqualPair([48.5], [48.5, 7.7]), false);
  assert.equal(nearlyEqualPair(null, [48.5, 7.7]), false);
});

run("clampZoom keeps the zoom inside the SDK range", () => {
  assert.equal(clampZoom(12), 12);
  assert.equal(clampZoom(-3), MIN_ZOOM);
  assert.equal(clampZoom(99), MAX_ZOOM);
  assert.equal(clampZoom(NaN), MIN_ZOOM);
  assert.equal(clampZoom(undefined), MIN_ZOOM);
  assert.equal(clampZoom(30, 5, 18), 18);
});

run("normalizeHeading wraps into the 0-360 range", () => {
  assert.equal(normalizeHeading(45), 45);
  assert.equal(normalizeHeading(0), 0);
  assert.equal(normalizeHeading(360), 0);
  assert.equal(normalizeHeading(370), 10);
  assert.equal(normalizeHeading(-10), 350);
  assert.equal(normalizeHeading(NaN), 0);
  assert.equal(normalizeHeading(undefined), 0);
});

run("clampTilt keeps the tilt inside the SDK range", () => {
  assert.equal(clampTilt(45), 45);
  assert.equal(clampTilt(-10), MIN_TILT);
  assert.equal(clampTilt(120), MAX_TILT);
  assert.equal(clampTilt(NaN), MIN_TILT);
  assert.equal(clampTilt(undefined), MIN_TILT);
});

run("boundsLookAt centers on the equator for symmetric latitude bounds", () => {
  const lookAt = boundsLookAt(1200, 600, -60, -180, 60, 180);
  assert.close(lookAt.lat, 0, 1e-9);
  assert.close(lookAt.lng, 0, 1e-9);
  assert.close(lookAt.zoom, 2.228818690495881);
});

run("boundsLookAt centers north of the equator for an asymmetric latitude range", () => {
  // Regression test for the default world-fit view: a north/south pair further
  // from the equator on one side pulls the center that way too (in Mercator
  // terms, not naive lat averaging).
  const lookAt = boundsLookAt(1200, 600, -58, -180, 70, 180);
  assert.close(lookAt.lat, 13.794923174022149);
});

run("boundsLookAt picks the more-zoomed-out axis so neither is cropped", () => {
  // A wide/short container needs more zoom-out to fit 360 degrees of longitude
  // than to fit +-60 of latitude -- the width constraint should win (letterbox
  // top/bottom, not crop left/right).
  const wide = boundsLookAt(1200, 600, -60, -180, 60, 180);
  assert.close(wide.zoom, 2.228818690495881);
  // A narrower container flips which axis is tighter: same latitude range, but
  // now width no longer dominates.
  const narrow = boundsLookAt(400, 1200, -60, -180, 60, 180);
  assert.close(narrow.zoom, 0.6438561897747247);
  // A small, roughly-square-degree bbox (no pole proximity) is height-bound
  // instead, since its longitude span is much narrower than the container.
  const small = boundsLookAt(1200, 600, 37.0, -109.0, 41.0, -102.0);
  assert.close(small.zoom, 7.356251613008245);
});

run("boundsLookAt falls back to a fixed zoom for a single-point (zero-extent) bbox", () => {
  // south===north and west===east (fitting one Marker) would otherwise divide
  // by zero and produce +Infinity, which clampZoom treats as invalid and zooms
  // all the way *out* to MIN_ZOOM -- the opposite of fitting a point.
  const lookAt = boundsLookAt(1200, 600, 1.0, 2.0, 1.0, 2.0);
  assert.close(lookAt.lat, 1.0);
  assert.close(lookAt.lng, 2.0);
  assert.equal(lookAt.zoom, DEFAULT_POINT_FIT_ZOOM);
});

run("uiLocale only forwards a region-qualified locale", () => {
  assert.equal(uiLocale("en-US"), "en-US");
  assert.equal(uiLocale("fr-FR"), "fr-FR");
  assert.equal(uiLocale("en"), null);
  assert.equal(uiLocale(""), null);
  assert.equal(uiLocale("-US"), null);
  assert.equal(uiLocale(undefined), null);
});

run("markerOptions carries draggable through as volatility", () => {
  assert.deepEqual(markerOptions({ draggable: true }), { volatility: true });
  assert.deepEqual(markerOptions({ draggable: false }), { volatility: false });
  assert.deepEqual(markerOptions({}), { volatility: false });
  assert.deepEqual(markerOptions(null), { volatility: false });
});

run("markerIconBitmap only returns a non-empty icon string", () => {
  assert.equal(markerIconBitmap({ icon: "http://x/pin.png" }), "http://x/pin.png");
  assert.equal(markerIconBitmap({ icon: "" }), null);
  assert.equal(markerIconBitmap({}), null);
  assert.equal(markerIconBitmap({ icon: 123 }), null);
  assert.equal(markerIconBitmap(null), null);
});

run("circleIcon falls back to the default point style", () => {
  const { markup, anchor } = circleIcon({});
  assert.equal(markup.indexOf('fill="#1b468d"') !== -1, true);
  assert.equal(markup.indexOf('fill-opacity="0.7"') !== -1, true);
  assert.equal(markup.indexOf('stroke="white"') !== -1, true);
  assert.equal(markup.indexOf('stroke-width="1"') !== -1, true);
  assert.equal(markup.indexOf('r="5"') !== -1, true);
  assert.deepEqual(anchor, { x: 7, y: 7 });
});

run("circleIcon merges style overrides onto the defaults", () => {
  const { markup, anchor } = circleIcon({ fillColor: "#ff0000", radius: 10, lineWidth: 2 });
  assert.equal(markup.indexOf('fill="#ff0000"') !== -1, true);
  assert.equal(markup.indexOf('r="10"') !== -1, true);
  assert.equal(markup.indexOf('stroke-width="2"') !== -1, true);
  assert.deepEqual(anchor, { x: 13, y: 13 });
});

run("circleIcon ignores malformed style values", () => {
  const { markup } = circleIcon({ radius: "big", fillColor: 42, fillOpacity: null });
  assert.equal(markup.indexOf('r="5"') !== -1, true);
  assert.equal(markup.indexOf('fill="#1b468d"') !== -1, true);
  assert.equal(markup.indexOf('fill-opacity="0.7"') !== -1, true);
});

run("circleIcon tolerates a missing/non-object style", () => {
  assert.equal(circleIcon(null).markup.indexOf('r="5"') !== -1, true);
  assert.equal(circleIcon(undefined).markup.indexOf('r="5"') !== -1, true);
});

run("geoJSONPointCoordinates reads points out of a FeatureCollection", () => {
  const geojson = {
    type: "FeatureCollection",
    features: [
      { type: "Feature", geometry: { type: "Point", coordinates: [7.75, 48.58] }, properties: {} },
      { type: "Feature", geometry: { type: "LineString", coordinates: [[0, 0], [1, 1]] }, properties: {} },
      { type: "Feature", geometry: { type: "Point", coordinates: [4.83, 45.76] }, properties: {} },
    ],
  };
  assert.deepEqual(geoJSONPointCoordinates(geojson), [
    { lat: 48.58, lng: 7.75 },
    { lat: 45.76, lng: 4.83 },
  ]);
});

run("geoJSONPointCoordinates reads a single Feature or bare geometry", () => {
  assert.deepEqual(
    geoJSONPointCoordinates({ type: "Feature", geometry: { type: "Point", coordinates: [7.75, 48.58] } }),
    [{ lat: 48.58, lng: 7.75 }],
  );
  assert.deepEqual(geoJSONPointCoordinates({ type: "Point", coordinates: [7.75, 48.58] }), [
    { lat: 48.58, lng: 7.75 },
  ]);
});

run("geoJSONPointCoordinates rejects unusable input", () => {
  assert.deepEqual(geoJSONPointCoordinates(null), []);
  assert.deepEqual(geoJSONPointCoordinates({}), []);
  assert.deepEqual(geoJSONPointCoordinates({ type: "FeatureCollection" }), []);
  assert.deepEqual(geoJSONPointCoordinates({ type: "Point", coordinates: [NaN, 48.58] }), []);
  assert.deepEqual(geoJSONPointCoordinates({ type: "Point", coordinates: [7.75] }), []);
});

run("geoJSONLineStringCoordinates reads LineStrings out of a FeatureCollection, ignoring other geometry types", () => {
  const geojson = {
    type: "FeatureCollection",
    features: [
      { type: "Feature", geometry: { type: "Point", coordinates: [7.75, 48.58] }, properties: {} },
      {
        type: "Feature",
        geometry: {
          type: "LineString",
          coordinates: [
            [0, 0],
            [1, 1],
          ],
        },
        properties: {},
      },
    ],
  };
  assert.deepEqual(geoJSONLineStringCoordinates(geojson), [
    [
      { lat: 0, lng: 0 },
      { lat: 1, lng: 1 },
    ],
  ]);
});

run("geoJSONLineStringCoordinates reads every line out of a MultiLineString", () => {
  const geometry = {
    type: "MultiLineString",
    coordinates: [
      [
        [0, 0],
        [1, 1],
      ],
      [
        [2, 2],
        [3, 3],
      ],
    ],
  };
  assert.deepEqual(geoJSONLineStringCoordinates(geometry), [
    [
      { lat: 0, lng: 0 },
      { lat: 1, lng: 1 },
    ],
    [
      { lat: 2, lng: 2 },
      { lat: 3, lng: 3 },
    ],
  ]);
});

run("geoJSONLineStringCoordinates reads a single Feature or bare geometry", () => {
  assert.deepEqual(
    geoJSONLineStringCoordinates({
      type: "Feature",
      geometry: {
        type: "LineString",
        coordinates: [
          [7.75, 48.58],
          [4.83, 45.76],
        ],
      },
    }),
    [
      [
        { lat: 48.58, lng: 7.75 },
        { lat: 45.76, lng: 4.83 },
      ],
    ],
  );
});

run("geoJSONLineStringCoordinates drops degenerate (< 2 point) or malformed lines", () => {
  assert.deepEqual(geoJSONLineStringCoordinates({ type: "LineString", coordinates: [[0, 0]] }), []);
  assert.deepEqual(geoJSONLineStringCoordinates(null), []);
  assert.deepEqual(geoJSONLineStringCoordinates({}), []);
  // A malformed position drops the line entirely once too few valid points remain.
  assert.deepEqual(
    geoJSONLineStringCoordinates({
      type: "LineString",
      coordinates: [
        [NaN, 0],
        [1, 1],
      ],
    }),
    [],
  );
});

run("geoJSONPolygonCoordinates reads a Polygon's exterior ring, dropping the closing duplicate point", () => {
  const geometry = {
    type: "Polygon",
    coordinates: [
      [
        [7.0, 48.0],
        [7.0, 48.1],
        [7.1, 48.1],
        [7.0, 48.0],
      ],
    ],
  };
  assert.deepEqual(geoJSONPolygonCoordinates(geometry), [
    [
      { lat: 48.0, lng: 7.0 },
      { lat: 48.1, lng: 7.0 },
      { lat: 48.1, lng: 7.1 },
    ],
  ]);
});

run("geoJSONPolygonCoordinates drops holes, keeping only the exterior ring", () => {
  const geometry = {
    type: "Polygon",
    coordinates: [
      [
        [0, 0],
        [0, 10],
        [10, 10],
        [10, 0],
        [0, 0],
      ],
      [
        [2, 2],
        [2, 4],
        [4, 4],
        [4, 2],
        [2, 2],
      ],
    ],
  };
  assert.equal(geoJSONPolygonCoordinates(geometry).length, 1);
});

run("geoJSONPolygonCoordinates reads every exterior ring out of a MultiPolygon", () => {
  const geometry = {
    type: "MultiPolygon",
    coordinates: [
      [
        [
          [0, 0],
          [0, 1],
          [1, 1],
          [0, 0],
        ],
      ],
      [
        [
          [10, 10],
          [10, 11],
          [11, 11],
          [10, 10],
        ],
      ],
    ],
  };
  assert.equal(geoJSONPolygonCoordinates(geometry).length, 2);
});

run("geoJSONPolygonCoordinates drops degenerate (< 3 point) or malformed rings", () => {
  assert.deepEqual(
    geoJSONPolygonCoordinates({
      type: "Polygon",
      coordinates: [
        [
          [0, 0],
          [1, 1],
        ],
      ],
    }),
    [],
  );
  assert.deepEqual(geoJSONPolygonCoordinates(null), []);
  assert.deepEqual(geoJSONPolygonCoordinates({}), []);
});

run("resolveLayerPath walks a dotted path into the default layers object", () => {
  const defaultLayers = {
    vector: { normal: { map: "VECTOR_NORMAL_MAP" } },
    hybrid: { day: { vector: "HYBRID_DAY_VECTOR" } },
  };
  assert.equal(resolveLayerPath(defaultLayers, "vector.normal.map"), "VECTOR_NORMAL_MAP");
  assert.equal(resolveLayerPath(defaultLayers, "hybrid.day.vector"), "HYBRID_DAY_VECTOR");
});

run("resolveLayerPath returns null for a path that doesn't resolve", () => {
  const defaultLayers = { vector: { normal: { map: "VECTOR_NORMAL_MAP" } } };
  assert.equal(resolveLayerPath(defaultLayers, "raster.satellite.map"), null);
  assert.equal(resolveLayerPath(defaultLayers, "vector.normal.map.extra"), null);
  assert.equal(resolveLayerPath(defaultLayers, ""), null);
  assert.equal(resolveLayerPath(defaultLayers, undefined), null);
  assert.equal(resolveLayerPath(defaultLayers, null), null);
  assert.equal(resolveLayerPath(null, "vector.normal.map"), null);
});

run("resolveTileUrl substitutes the z/x/y placeholders", () => {
  assert.equal(resolveTileUrl("https://tile.example.com/{z}/{x}/{y}.png", 1, 2, 3), "https://tile.example.com/3/1/2.png");
});

run("resolveTileUrl tolerates a malformed template", () => {
  assert.equal(resolveTileUrl(null, 1, 2, 3), "");
  assert.equal(resolveTileUrl(undefined, 1, 2, 3), "");
  assert.equal(resolveTileUrl(42, 1, 2, 3), "");
});

run("shouldThrottle rejects a call too soon after the last one", () => {
  assert.equal(shouldThrottle(1000, 1010, 50), true);
});

run("shouldThrottle allows a call once the interval has elapsed", () => {
  assert.equal(shouldThrottle(1000, 1050, 50), false);
  assert.equal(shouldThrottle(1000, 1100, 50), false);
});

run("shouldThrottle never throttles the first call", () => {
  assert.equal(shouldThrottle(-Infinity, 0, 50), false);
});

run("shouldThrottle tolerates non-numeric input", () => {
  assert.equal(shouldThrottle(null, 1000, 50), false);
  assert.equal(shouldThrottle(1000, null, 50), false);
  assert.equal(shouldThrottle(undefined, undefined, 50), false);
});

run("applyMinLayerZoom calls setMin with the given minZoom", () => {
  const calls = [];
  const layer = { setMin: (v) => calls.push(v) };
  const returned = applyMinLayerZoom(layer, 5);
  assert.deepEqual(calls, [5]);
  assert.equal(returned, layer);
});

run("applyMinLayerZoom falls back to the default minZoom when omitted or invalid", () => {
  const calls = [];
  const layer = { setMin: (v) => calls.push(v) };
  applyMinLayerZoom(layer);
  applyMinLayerZoom(layer, NaN);
  applyMinLayerZoom(layer, "3");
  assert.deepEqual(calls, [MIN_LAYER_ZOOM, MIN_LAYER_ZOOM, MIN_LAYER_ZOOM]);
});

run("applyMinLayerZoom tolerates a layer without setMin", () => {
  const layer = {};
  assert.equal(applyMinLayerZoom(layer, 5), layer);
  assert.equal(applyMinLayerZoom(null, 5), null);
  assert.equal(applyMinLayerZoom(undefined, 5), undefined);
});

run("resolveFullscreenAlignment maps friendly corner names to H.ui.LayoutAlignment keys", () => {
  assert.equal(resolveFullscreenAlignment("top-right"), "TOP_RIGHT");
  assert.equal(resolveFullscreenAlignment("top-left"), "TOP_LEFT");
  assert.equal(resolveFullscreenAlignment("bottom-right"), "BOTTOM_RIGHT");
  assert.equal(resolveFullscreenAlignment("bottom-left"), "BOTTOM_LEFT");
});

run("resolveFullscreenAlignment returns null for an unknown position", () => {
  assert.equal(resolveFullscreenAlignment("middle"), null);
  assert.equal(resolveFullscreenAlignment(""), null);
  assert.equal(resolveFullscreenAlignment(undefined), null);
  assert.equal(resolveFullscreenAlignment(null), null);
});

run("parseWidgetRef strips the anywidget: wire prefix", () => {
  assert.equal(parseWidgetRef("anywidget:abc123"), "abc123");
  assert.equal(parseWidgetRef("anywidget:"), "");
});

run("parseWidgetRef returns null for a non widget reference", () => {
  assert.equal(parseWidgetRef(null), null);
  assert.equal(parseWidgetRef(undefined), null);
  assert.equal(parseWidgetRef(""), null);
  assert.equal(parseWidgetRef("IPY_MODEL_abc123"), null);
  assert.equal(parseWidgetRef(42), null);
});

run("toLatLng converts a [lat, lng] pair", () => {
  assert.deepEqual(toLatLng([48.58, 7.75]), { lat: 48.58, lng: 7.75 });
});

run("toLatLng rejects malformed pairs", () => {
  assert.equal(toLatLng([48.58]), null);
  assert.equal(toLatLng([48.58, 7.75, 0]), null);
  assert.equal(toLatLng(["48.58", 7.75]), null);
  assert.equal(toLatLng([NaN, 7.75]), null);
  assert.equal(toLatLng(null), null);
  assert.equal(toLatLng(undefined), null);
});

run("toLatLngArray converts every pair and drops malformed ones", () => {
  assert.deepEqual(toLatLngArray([[48.58, 7.75], [45.75, 4.84]]), [
    { lat: 48.58, lng: 7.75 },
    { lat: 45.75, lng: 4.84 },
  ]);
  assert.deepEqual(toLatLngArray([[48.58, 7.75], "nope", [45.75, 4.84]]), [
    { lat: 48.58, lng: 7.75 },
    { lat: 45.75, lng: 4.84 },
  ]);
});

run("toLatLngArray rejects non-arrays", () => {
  assert.deepEqual(toLatLngArray(null), []);
  assert.deepEqual(toLatLngArray(undefined), []);
  assert.deepEqual(toLatLngArray("nope"), []);
});

run("rectangleGeoRect converts [[south, west], [north, east]] bounds", () => {
  assert.deepEqual(rectangleGeoRect([[45.0, 4.0], [48.0, 8.0]]), {
    south: 45.0,
    west: 4.0,
    north: 48.0,
    east: 8.0,
  });
});

run("rectangleGeoRect rejects malformed bounds", () => {
  assert.equal(rectangleGeoRect([[45.0, 4.0]]), null);
  assert.equal(rectangleGeoRect([[45.0, 4.0], [48.0]]), null);
  assert.equal(rectangleGeoRect([[45.0, 4.0], [48.0, NaN]]), null);
  assert.equal(rectangleGeoRect(null), null);
  assert.equal(rectangleGeoRect(undefined), null);
});

run("openRing drops a duplicated closing point (a closed GeoJSON ring)", () => {
  // Regression test: H.map.Polygon auto-closes its ring and rejects an
  // already-closed one (a degenerate zero-length closing segment) -- every
  // valid GeoJSON polygon ring is closed like this by spec.
  const closed = [
    [48.0, 7.0],
    [48.1, 7.0],
    [48.1, 7.1],
    [48.0, 7.0],
  ];
  assert.deepEqual(openRing(closed), [
    [48.0, 7.0],
    [48.1, 7.0],
    [48.1, 7.1],
  ]);
});

run("openRing leaves an already-open ring untouched", () => {
  const open = [
    [48.0, 7.0],
    [48.1, 7.0],
    [48.1, 7.1],
  ];
  assert.deepEqual(openRing(open), open);
});

run("openRing tolerates edge cases", () => {
  assert.deepEqual(openRing([]), []);
  assert.deepEqual(openRing([[48.0, 7.0]]), [[48.0, 7.0]]);
  assert.equal(openRing(null), null);
  assert.equal(openRing(undefined), undefined);
});

function fakeMap() {
  const calls = [];
  return {
    calls,
    addObject: (o) => calls.push(["add", o]),
    removeObject: (o) => calls.push(["remove", o]),
  };
}

run("makeObjectStore.syncAll adds every item once, tagged by id", () => {
  const map = fakeMap();
  const store = makeObjectStore(map, (data) => ({ tag: data.id }));
  store.syncAll([{ id: 1 }, { id: 2 }]);
  assert.deepEqual(map.calls, [
    ["add", { tag: 1 }],
    ["add", { tag: 2 }],
  ]);
});

run("makeObjectStore.syncAll removes the previous set before rebuilding", () => {
  const map = fakeMap();
  const store = makeObjectStore(map, (data) => ({ tag: data.id }));
  store.syncAll([{ id: 1 }]);
  map.calls.length = 0;
  store.syncAll([{ id: 2 }]);
  assert.deepEqual(map.calls, [
    ["remove", { tag: 1 }],
    ["add", { tag: 2 }],
  ]);
});

run("makeObjectStore.addOne adds incrementally, leaving prior objects untouched", () => {
  const map = fakeMap();
  const store = makeObjectStore(map, (data) => ({ tag: data.id }));
  store.syncAll([{ id: 1 }]);
  map.calls.length = 0;
  store.addOne({ id: 2 });
  assert.deepEqual(map.calls, [["add", { tag: 2 }]]);
});

run("makeObjectStore.removeOne removes only the object matching that id", () => {
  const map = fakeMap();
  const store = makeObjectStore(map, (data) => ({ tag: data.id }));
  store.syncAll([{ id: 1 }, { id: 2 }]);
  map.calls.length = 0;
  store.removeOne(1);
  assert.deepEqual(map.calls, [["remove", { tag: 1 }]]);
});

run("makeObjectStore.removeOne tolerates an unknown id", () => {
  const map = fakeMap();
  const store = makeObjectStore(map, (data) => ({ tag: data.id }));
  store.syncAll([{ id: 1 }]);
  map.calls.length = 0;
  store.removeOne(999);
  assert.deepEqual(map.calls, []);
});

run("makeObjectStore skips a build() that returns null, in both syncAll and addOne", () => {
  const map = fakeMap();
  const store = makeObjectStore(map, (data) => (data.valid ? { tag: data.id } : null));
  store.syncAll([{ id: 1, valid: false }, { id: 2, valid: true }]);
  assert.deepEqual(map.calls, [["add", { tag: 2 }]]);
  map.calls.length = 0;
  store.addOne({ id: 3, valid: false });
  assert.deepEqual(map.calls, []);
});

run("makeObjectStore.disposeAll removes everything and resets the store", () => {
  const map = fakeMap();
  const store = makeObjectStore(map, (data) => ({ tag: data.id }));
  store.syncAll([{ id: 1 }, { id: 2 }]);
  map.calls.length = 0;
  store.disposeAll();
  assert.deepEqual(map.calls, [
    ["remove", { tag: 1 }],
    ["remove", { tag: 2 }],
  ]);
  map.calls.length = 0;
  store.removeOne(1);
  assert.deepEqual(map.calls, []);
});
