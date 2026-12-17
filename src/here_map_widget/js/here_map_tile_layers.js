/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The tile layers of a Map: the `_tile_layers_data` trait, raster tiles from XYZ or WMTS servers drawn over the base
// layer (`Map.basemap` is the one that replaces it). A plain script, put in front of here_map.mjs by _assets.py.
// They are rebuilt on every change: a map has a few of them, not enough to need the incremental path of the objects.

function setupTileLayers({ H, map, model, logic }) {
  let tileLayers = [];

  const buildTileLayer = (td) => {
    const provider = new H.map.provider.ImageTileProvider({
      min: td.min_zoom,
      max: td.max_zoom,
      tileSize: td.tile_size,
      opacity: td.opacity,
      getURL: (x, y, z) => logic.resolveTileUrl(td.url, x, y, z),
    });
    if (td.attribution) {
      provider.getCopyrights = () => [{ label: td.attribution, alt: "" }];
    }
    return new H.map.layer.TileLayer(provider);
  };

  const sync = () => {
    tileLayers.forEach((layer) => map.removeLayer(layer));
    tileLayers = (model.get("_tile_layers_data") || []).map((td) => {
      const layer = buildTileLayer(td);
      map.addLayer(layer);
      return layer;
    });
  };

  return {
    sync,
    dispose: () => tileLayers.forEach((layer) => map.removeLayer(layer)),
  };
}
