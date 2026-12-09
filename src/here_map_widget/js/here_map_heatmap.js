/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The heatmap layers of a Map: the `_heatmaps_data` trait drawn as H.data.heatmap tile layers.
// A plain script, put in front of here_map.mjs by _assets.py: it sets up one map's heatmaps and hands back what the
// rest of the view needs.
function setupHeatmaps({ H, map, model, logic }) {
  let heatmapLayers = [];

  const float32View = (value, expectedLength, name) => {
    if (value == null) {
      throw new Error(`Missing heatmap ${name} buffer`);
    }

    let buffer;
    let byteOffset;
    let byteLength;

    if (value instanceof ArrayBuffer) {
      buffer = value;
      byteOffset = 0;
      byteLength = value.byteLength;
    } else if (ArrayBuffer.isView(value)) {
      buffer = value.buffer;
      byteOffset = value.byteOffset;
      byteLength = value.byteLength;
    } else {
      throw new TypeError(
        `Heatmap ${name} must be an ArrayBuffer or typed-array view`
      );
    }

    if (byteLength % Float32Array.BYTES_PER_ELEMENT !== 0) {
      throw new Error(
        `Heatmap ${name} buffer has invalid byte length ${byteLength}`
      );
    }

    const array = new Float32Array(
      buffer,
      byteOffset,
      byteLength / Float32Array.BYTES_PER_ELEMENT
    );

    if (
      typeof expectedLength === "number" &&
      array.length !== expectedLength
    ) {
      throw new Error(
        `Heatmap ${name} has ${array.length} values; ` +
        `expected ${expectedLength}`
      );
    }

    return array;
  };

  // The points of a heatmap sent as three float32 buffers (`Heatmap.from_data`, fast for many points). A point whose
  // latitude, longitude or value is not a number is dropped.
  const pointsFromBuffers = (binary) => {
    const lat = float32View(binary.lat, binary.length, "latitude");
    const lng = float32View(binary.lng, binary.length, "longitude");
    const value = float32View(binary.value, binary.length, "value");
    const points = [];
    for (let index = 0; index < binary.length; index += 1) {
      const latitude = lat[index];
      const longitude = lng[index];
      const weight = value[index];
      if (Number.isFinite(latitude) && Number.isFinite(longitude) && Number.isFinite(weight)) {
        points.push({ lat: latitude, lng: longitude, value: weight });
      }
    }
    return points;
  };

  const heatmapPoints = (hd) => {
    const binary = hd.heatmap_data;
    if (binary && binary.encoding === "float32-le" && Number.isInteger(binary.length)) {
      return pointsFromBuffers(binary);
    }
    return (hd.data || []).map(logic.normalizeHeatmapPoint).filter((point) => point !== null);
  };

  // SDK 3.2: when the map cancels a heatmap tile it no longer needs (as it does while the HARP basemap starts), the
  // provider reports that tile as failed, and a failed tile is never requested again: a quarter of the heatmap stayed
  // empty ("failed to load tile" in the console). A cancelled request here reports nothing, so the tile is requested
  // again when it is needed.
  const keepCancelledTiles = (provider) => {
    if (typeof provider.requestInternal !== "function") return provider;
    const request = provider.requestInternal.bind(provider);
    provider.requestInternal = (x, y, z, onSuccess, onError) => {
      let cancelled = false;
      const job = request(x, y, z, onSuccess, (error) => {
        if (!cancelled) onError(error);
      });
      return {
        cancel: () => {
          cancelled = true;
          if (job && typeof job.cancel === "function") job.cancel();
        },
      };
    };
    return provider;
  };

  const buildHeatmapLayer = (hd) => {
    const options = {
      opacity: typeof hd.opacity === "number" ? hd.opacity : 1,
      assumeValues: !!hd.assume_values,
    };
    if (hd.type === "value") options.type = "value";
    if (Number.isInteger(hd.coarseness)) options.coarseness = hd.coarseness;
    if (Number.isInteger(hd.sample_depth)) options.sampleDepth = hd.sample_depth;
    if (hd.colors && Object.keys(hd.colors).length !== 0) {
      options.colors = new H.data.heatmap.Colors(hd.colors, !!hd.interpolate);
    }
    const provider = keepCancelledTiles(new H.data.heatmap.Provider(options));
    const points = heatmapPoints(hd);
    if (points.length !== 0) {
      provider.addData(points);
    }
    // H.data.heatmap.Provider is a raster tile provider, so it belongs
    // in a TileLayer rather than an ObjectLayer.
    return new H.map.layer.TileLayer(provider);
  };

  const syncHeatmaps = () => {
    heatmapLayers.forEach((l) => map.removeLayer(l));
    heatmapLayers = (model.get("_heatmaps_data") || []).map((hd) => {
      const layer = buildHeatmapLayer(hd);
      map.addLayer(layer);
      return layer;
    });
  };

  return {
    sync: syncHeatmaps,
    dispose: () => heatmapLayers.forEach((l) => map.removeLayer(l)),
  };
}
