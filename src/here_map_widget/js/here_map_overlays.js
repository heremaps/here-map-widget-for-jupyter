/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The overlays of a Map: images laid over a rectangle (`_overlays_data`), and the SDK's own layers named in
// `overlay_layers` (traffic, for example). A plain script, put in front of here_map.mjs by _assets.py.

async function overlayObjectFor(H, overlay) {
  if (!overlay || !overlay.bitmap || !overlay.bounding_box) return null;
  const box = overlay.bounding_box;
  const image = new Image();
  image.crossOrigin = "anonymous";
  
  // Wait for image to load before creating overlay
  await new Promise((resolve, reject) => {
    image.onload = resolve;
    image.onerror = reject;
    image.src = overlay.bitmap;
  });
  
  const object = new H.map.Overlay(
    new H.geo.Rect(box.top, box.left, box.bottom, box.right),
    image,
    { volatility: !!overlay.volatility },
  );
  if (typeof overlay.min === "number" && isFinite(overlay.min)) object.setMin(overlay.min);
  if (typeof overlay.max === "number" && isFinite(overlay.max)) object.setMax(overlay.max);
  if (typeof overlay.opacity === "number" && isFinite(overlay.opacity)) object.setOpacity(overlay.opacity);
  object.setVisibility(overlay.visibility !== false);
  object.__hereImage = image;
  return object;
}

function setupOverlays({ H, map, model, logic, container, defaultLayers }) {
  let overlayObjects = [];
  // Each sync waits for its images to load. A sync that starts while an older one is still waiting replaces it: the
  // older one stops adding as soon as it wakes up, or the map would show the overlays of both.
  let currentSync = 0;

  const syncOverlays = async () => {
    const sync = ++currentSync;
    overlayObjects.forEach((object) => map.removeObject(object));
    overlayObjects = [];
    const overlays = model.get("_overlays_data") || [];
    for (const overlay of overlays) {
      try {
        const object = await overlayObjectFor(H, overlay);
        if (sync !== currentSync) return;
        if (!object) continue;
        overlayObjects.push(object);
        map.addObject(object);
      } catch (error) {
        if (sync !== currentSync) return;
        console.error("Failed to load overlay image:", error);
      }
    }
  };

  let overlayLayerObjects = [];

  const syncOverlayLayers = () => {
    overlayLayerObjects.forEach((layer) => map.removeLayer(layer));
    overlayLayerObjects = [];
    const paths = model.get("overlay_layers") || [];
    for (const path of paths) {
      const layer = logic.resolveLayerPath(defaultLayers, path);
      if (!layer) {
        console.warn(`Map: unknown overlay layer "${path}", skipping`);
        continue;
      }
      logic.applyMinLayerZoom(layer, model.get("min_zoom"));
      map.addLayer(layer);
      overlayLayerObjects.push(layer);
    }
    // Layers actually on the map (base layer included), not the bookkeeping list.
    const onMap = map.getLayers();
    container.dataset.layerCount = String(onMap.getLength ? onMap.getLength() : onMap.length);
  };

  return {
    syncOverlays,
    syncOverlayLayers,
    dispose: () => {
      currentSync += 1; // a sync still loading its images adds nothing to the disposed map
      overlayObjects.forEach((o) => map.removeObject(o));
      overlayLayerObjects.forEach((l) => map.removeLayer(l));
    },
  };
}
