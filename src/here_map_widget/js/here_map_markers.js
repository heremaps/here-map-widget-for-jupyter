/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The markers of a Map: the `_markers_data` trait as H.map.Marker objects, with the drag and info-bubble behaviors.
// A plain script, put in front of here_map.mjs by _assets.py. `openInfoBubble` is the view's own, shared with the
// other features that open a bubble.
function setupMarkers({ H, map, model, logic, behavior, openInfoBubble }) {
  // Map.on_interaction's "dragend" event + syncing the dropped position back onto the
  // dragged Marker's own lat/lng traits (see Map._handle_frontend_event's "marker_dragend"
  // branch in map.py) -- mirrors legacy's exact drag recipe (legacy/js/lib/objects/Marker.js):
  // an SDK H.map.Marker doesn't reposition itself on drag by default, so the offset between
  // the pointer and the marker's own screen position has to be tracked and re-applied via
  // setGeometry on every "drag" tick, with the default map-pan behavior disabled meanwhile.
  // Only the final ("dragend") position is sent to Python -- see Map.on_interaction's
  // docstring for why continuous in-flight syncing isn't done too.
  const wireMarkerDrag = (marker, id) => {
    marker.addEventListener(
      "dragstart",
      (event) => {
        const pointer = event.currentPointer;
        const targetPosition = map.geoToScreen(marker.getGeometry());
        marker.dragOffset = new H.math.Point(pointer.viewportX - targetPosition.x, pointer.viewportY - targetPosition.y);
        behavior.disable();
      },
      false,
    );
    marker.addEventListener(
      "drag",
      (event) => {
        const pointer = event.currentPointer;
        marker.setGeometry(map.screenToGeo(pointer.viewportX - marker.dragOffset.x, pointer.viewportY - marker.dragOffset.y));
      },
      false,
    );
    marker.addEventListener(
      "dragend",
      () => {
        behavior.enable();
        const position = marker.getGeometry();
        model.send({ type: "marker_dragend", id, lat: position.lat, lng: position.lng });
      },
      false,
    );
  };

  const wireMarkerInfoBubble = (marker, md) => {
    marker.addEventListener(
      md.evt_type,
      () => openInfoBubble(marker.getGeometry(), md.info),
      false,
    );
  };

  const buildMarkerObject = (md) => {
    const options = logic.markerOptions(md);
    const iconBitmap = logic.markerIconBitmap(md);
    if (iconBitmap) {
      const iconOptions = {};
      if (typeof md.icon_width === "number" && typeof md.icon_height === "number") {
        iconOptions.size = new H.math.Size(md.icon_width, md.icon_height);
      }
      if (md.icon_anchor && typeof md.icon_anchor === "object") {
        iconOptions.anchor = new H.math.Point(md.icon_anchor.x, md.icon_anchor.y);
      }
      options.icon = new H.map.Icon(iconBitmap, iconOptions);
    }
    const marker = new H.map.Marker({ lat: md.lat, lng: md.lng }, options);
    if (md.draggable) {
      marker.draggable = true;
      wireMarkerDrag(marker, md.id);
    }
    if (md.data) {
      marker.setData(md.data);
    }
    if (md.show_bubble && md.info) {
      wireMarkerInfoBubble(marker, md);
    }
    marker.__hereContext = { kind: "marker", id: md.id };
    return marker;
  };

  const markerStore = logic.makeObjectStore(map, buildMarkerObject);
  const syncMarkers = () => markerStore.syncAll(model.get("_markers_data") || []);

  return {
    store: markerStore,
    sync: syncMarkers,
    dispose: () => markerStore.disposeAll(),
  };
}
