/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The base layer of a Map: what `basemap_style`, `style`, `basemap` and `min_zoom` ask for, as an SDK layer. A plain
// script, put in front of here_map.mjs by _assets.py.

async function harpStyleFor(H, styleConfig) {
  if (!styleConfig || !Object.keys(styleConfig).length) return null;
  if (styleConfig.url) {
    return new H.map.render.harp.Style(styleConfig.url);
  }
  return new H.map.render.harp.Style(styleConfig);
}

function layerFor(defaultLayers, style, minZoom) {
  const layer = logic.resolveLayerPath(defaultLayers, style);
  if (!layer) {
    console.warn(`Map: unknown basemap_style "${style}", falling back to vector.normal.map`);
    return logic.applyMinLayerZoom(defaultLayers.vector.normal.map, minZoom);
  }
  return logic.applyMinLayerZoom(layer, minZoom);
}

// basemap_style="tko.normal.day" -- per https://docs.here.com/maps-api-for-js/docs/get-started-japan.
// SDK createDefaultLayers() does not set a Vector Tile API path, so it's always
// "base" data (only basic Japan coverage); the detailed Japan streets/POIs
// ("core" data) need a hand-built OMV pipeline instead, only confirmed in that
// tutorial paired with this specific style.
const JAPAN_CORE_STYLE = "tko.normal.day";
// Read off globalThis here, not through `logic`: that constant is declared in here_map.mjs, after this file.
const JAPAN_CORE_STYLE_URL = `${globalThis.hereMapLogic.SDK_BASE_URL}styles/harp/oslo/${JAPAN_CORE_STYLE}.json`;

async function coreLayerFor(H, platform, model, minZoom) {
  const styleConfig = model.get("style");
  const style =
    (await harpStyleFor(H, styleConfig)) || new H.map.render.harp.Style(JAPAN_CORE_STYLE_URL);
  const layer = platform.getOMVService({ path: "v2/vectortiles/core/mc" }).createLayer(style, {
    engineType: H.Map.EngineType.HARP,
    lg: model.get("language") || "en",
    pois: true,
  });
  return logic.applyMinLayerZoom(layer, minZoom);
}

async function styledVectorLayerFor(H, platform, model, minZoom) {
  const style = await harpStyleFor(H, model.get("style"));
  const layer = platform.getOMVService().createLayer(style, {
    engineType: H.Map.EngineType.HARP,
    lg: model.get("language") || "en",
    pois: true,
  });
  return logic.applyMinLayerZoom(layer, minZoom);
}

// Map.basemap -- an external xyzservices-style raster tile basemap (see
// _resolve_external_basemap in map.py), replacing the base layer entirely, the
// same way basemap_style does. Mirrors legacy's ImageTileProviderView
// (legacy/js/lib/provider/ImageTile.js): a plain H.map.provider.ImageTileProvider
// with a getURL callback, plus a static attribution via getCopyrights.
// tileSize is a *required* ImageTileProvider option (H.map.provider.TileProvider.Options
// in the vendored SDK's @types/H.d.ts, not optional) -- omitting it left tiles rendered at
// the wrong scale (reported as the whole basemap looking blurry/low-resolution). 256 is the
// near-universal XYZ/slippy-map tile size (OSM, CARTO, most xyzservices providers), and
// matches legacy's own ImageTileProviderModel default (legacy/js/lib/provider/ImageTile.js).
const XYZ_TILE_SIZE = 256;

function externalBasemapLayerFor(H, basemap, minZoom) {
  const provider = new H.map.provider.ImageTileProvider({
    min: basemap.min_zoom,
    max: basemap.max_zoom,
    tileSize: XYZ_TILE_SIZE,
    getURL: (x, y, z) => logic.resolveTileUrl(basemap.url, x, y, z),
  });
  if (basemap.attribution) {
    provider.getCopyrights = () => [{ label: basemap.attribution, alt: "" }];
  }
  return logic.applyMinLayerZoom(new H.map.layer.TileLayer(provider), minZoom);
}

// H.service.Platform's constructor throws synchronously without a real apikey (see
// mapsjs/modules/service/src/service/Platform.js), so an api_key-less map is only viable
// when an external basemap (which never touches Platform) is configured instead.
function hasExternalBasemap(model) {
  const basemap = model.get("basemap");
  return !!(basemap && basemap.url);
}

// Resolves the first base layer, which the H.Map is built with, and then follows the model. The map does not exist
// yet when the first layer is made: `attach` is given it once it does.
async function setupBaseLayer({ H, platform, defaultLayers, model, logic, container }) {
  let map = null;

  const resolveBaseLayer = async () => {
    const basemap = model.get("basemap");
    const styleConfig = model.get("style");
    if (basemap && basemap.url) {
      return externalBasemapLayerFor(H, basemap, model.get("min_zoom"));
    }
    if (!defaultLayers) {
      // No api_key and basemap was just cleared/changed away from the external source
      // that let this map build without one -- there's no HERE layer to fall back to.
      // Keep whatever was showing rather than letting layerFor's defaultLayers.vector...
      // dereference throw on the null defaultLayers.
      console.warn(
        "Map: basemap cleared with no api_key set; a HERE basemap_style needs one. Keeping the current layer.",
      );
      return currentBaseLayer;
    }
    if (model.get("basemap_style") === JAPAN_CORE_STYLE) {
      return coreLayerFor(H, platform, model, model.get("min_zoom"));
    }
    if (
      styleConfig &&
      Object.keys(styleConfig).length &&
      model.get("basemap_style") === "vector.normal.map"
    ) {
      return styledVectorLayerFor(H, platform, model, model.get("min_zoom"));
    }
    return layerFor(defaultLayers, model.get("basemap_style"), model.get("min_zoom"));
  };
  let currentBaseLayer = await resolveBaseLayer();

  const onStyleChange = async () => {
    container.dataset.basemapStyle = String(model.get("basemap_style") ?? "");
    currentBaseLayer = await resolveBaseLayer();
    map.setBaseLayer(currentBaseLayer);
  };

  const onMinZoomChange = () => {
    const minZoom = model.get("min_zoom");
    logic.applyMinLayerZoom(currentBaseLayer, minZoom);
  };

  return {
    layer: currentBaseLayer,
    attach: (theMap) => {
      map = theMap;
    },
    onStyleChange,
    onMinZoomChange,
  };
}
