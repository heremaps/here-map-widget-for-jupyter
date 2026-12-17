/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The HERE IML catalog layers of a Map (`_iml_data`), and the marker clusters of here_map_marker_clusters.js
// (`markerClusters`), which are synced and disposed of from here. A plain script, put in front of here_map.mjs by
// _assets.py.

function imlLayerFor(H, platform, providerData) {
  const service = platform.getIMLService();
  const provider = new H.service.iml.Provider(service, providerData.catalog_hrn, providerData.layer_id);
  return new H.map.layer.TileLayer(provider);
}

function imlBounds(providerData) {
  if (!providerData || !Array.isArray(providerData.stats_bbox) || providerData.stats_bbox.length !== 2) return null;
  const [southWest, northEast] = providerData.stats_bbox;
  if (!Array.isArray(southWest) || !Array.isArray(northEast) || southWest.length !== 2 || northEast.length !== 2) return null;
  const south = southWest[0];
  const west = southWest[1];
  const north = northEast[0];
  const east = northEast[1];
  const values = [south, west, north, east];
  if (!values.every((value) => typeof value === "number" && isFinite(value))) return null;
  return [[south, west], [north, east]];
}

function setupClustersAndIml({ H, map, model, logic, platform, markerClusters }) {
  // IML layers are provider-backed (H.map.layer.TileLayer), not H.map.Object instances, so they're added/removed via
  // map.addLayer/removeLayer. Full "remove all, rebuild all" reconciler on any change -- a map typically has a handful
  // of these, not enough to need the incremental add_<x>/remove_<x> path.
  let imlLayers = [];

  const buildIMLLayer = (pd) => imlLayerFor(H, platform, pd);
  const syncIMLProviders = () => {
    imlLayers.forEach((l) => map.removeLayer(l));
    imlLayers = (model.get("_iml_data") || [])
      .map(logic.normalizeImlProvider)
      .filter((p) => p !== null)
      .map((pd) => {
        const layer = buildIMLLayer(pd);
        map.addLayer(layer);
        return layer;
      });
    const bounds = imlBounds((model.get("_iml_data") || [])[0]);
    if (model.get("auto_fit") && bounds) {
      const viewPort = map.getViewPort();
      const lookAt = logic.boundsLookAt(viewPort.width, viewPort.height, bounds[0][0], bounds[0][1], bounds[1][0], bounds[1][1]);
      map.setCenter({ lat: lookAt.lat, lng: lookAt.lng });
      map.setZoom(logic.clampZoom(lookAt.zoom));
    }
  };

  return {
    syncMarkerClusters: () => markerClusters.syncMarkerClusters(),
    syncIMLProviders,
    // Only the clusters are taken off the map here, as before: map.dispose() drops everything else.
    dispose: () => markerClusters.dispose(),
  };
}
