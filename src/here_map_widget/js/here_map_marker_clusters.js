/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The marker clusters of a Map (`_marker_clusters_data`). A plain script, put in front of here_map.mjs by _assets.py.
//
// By default (`clusterer="supercluster"`), each MarkerCluster is one H.map.Group of H.map.Marker objects, clustered by
// supercluster (HereMapSupercluster, vendor_supercluster.js, which _assets.py puts first). supercluster builds one
// tree: a cluster at zoom z is the union of its children at z + 1, so going down a level a cluster splits into its own
// children, which move out of it, and going up they move into their parent.
//
// With `clusterer="sdk"`, a MarkerCluster is an H.clustering.Provider in an H.map.layer.ObjectLayer, as before. It
// clusters each whole zoom level on its own grid, so a cluster of one level is not made of the clusters of the next
// one: the points regroup at every level.

const CLUSTER_MOVE_MS = 250;
const CLUSTER_MAX_ZOOM = 20; // above it every point stands alone

function clusterIndex(Supercluster, logic, clusterData) {
  const points = (clusterData.data_points || []).map(logic.normalizeClusterDataPoint).filter((p) => p !== null);
  // HERE zoom z has a world of 256 * 2^z pixels: extent 256 keeps the radius in screen pixels, as `eps` was.
  const index = new Supercluster({
    radius: typeof clusterData.eps === "number" ? clusterData.eps : 32,
    extent: 256,
    maxZoom: CLUSTER_MAX_ZOOM,
    minPoints: 2,
    map: (properties) => ({ weight: properties.weight }),
    reduce: (sum, properties) => {
      sum.weight += properties.weight;
    },
  });
  const features = points.map((p, i) => ({
    type: "Feature",
    id: i,
    properties: { weight: p.weight, data: p.data },
    geometry: { type: "Point", coordinates: [p.lng, p.lat] },
  }));
  return index.load(features);
}

function clusterKey(feature) {
  return feature.properties.cluster ? "c" + feature.properties.cluster_id : "p" + feature.id;
}

function clusterPosition(feature) {
  return { lat: feature.geometry.coordinates[1], lng: feature.geometry.coordinates[0] };
}

// A group lighter than `minWeight` is not a cluster: its points are shown one by one (the SDK's "noise points").
function clusterOpen(index, feature, minWeight) {
  const p = feature.properties;
  return p.cluster && p.weight < minWeight ? index.getLeaves(p.cluster_id, Infinity) : [feature];
}

function clusterViewItems(index, map, zoom, minWeight) {
  const box = map.getViewModel().getLookAtData().bounds.getBoundingBox();
  const padLng = Math.abs(box.getRight() - box.getLeft()) / 4;
  const padLat = Math.abs(box.getTop() - box.getBottom()) / 4;
  const bbox = [
    box.getLeft() - padLng,
    Math.max(-90, box.getBottom() - padLat),
    box.getRight() + padLng,
    Math.min(90, box.getTop() + padLat),
  ];
  return index.getClusters(bbox, zoom).flatMap((feature) => clusterOpen(index, feature, minWeight));
}

// The key of each item that `tops` (items of a lower zoom level) hold at level `zoom`, mapped to the top holding it.
// Found down the tree: a cluster is still whole at `zoom` when its expansion zoom is above it. It costs per cluster,
// not per point.
function clusterParents(index, tops, zoom, minWeight) {
  const parents = new Map();
  const down = (top, feature) => {
    const p = feature.properties;
    if (!p.cluster || index.getClusterExpansionZoom(p.cluster_id) > zoom) {
      clusterOpen(index, feature, minWeight).forEach((item) => parents.set(clusterKey(item), top));
      return;
    }
    index.getChildren(p.cluster_id).forEach((child) => down(top, child));
  };
  tops.forEach((top) => down(top, top));
  return parents;
}

function clusterLabel(weight) {
  return Number.isInteger(weight) ? String(weight) : weight.toFixed(1);
}

function clusterSvg(feature) {
  const weight = feature.properties.weight;
  if (!feature.properties.cluster) {
    return '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><circle cx="8" cy="8" r="6" fill="#1f6fe0" fill-opacity=".85" stroke="#fff" stroke-width="2"/></svg>';
  }
  const r = Math.min(28, 10 + 3 * Math.log2(Math.max(2, weight)));
  const fill = weight >= 100 ? "#b0002a" : weight >= 10 ? "#ff6a00" : "#77c200";
  const s = Math.ceil(2 * r + 4);
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="${s}" height="${s}">` +
    `<circle cx="${s / 2}" cy="${s / 2}" r="${r}" fill="${fill}" fill-opacity=".85" stroke="#fff" stroke-width="2"/>` +
    `<text x="${s / 2}" y="${s / 2 + 4}" text-anchor="middle" font-size="11" font-family="sans-serif" fill="#fff">` +
    `${clusterLabel(weight)}</text></svg>`
  );
}

// Moves each marker of `moves` ([marker, from, to]) over CLUSTER_MOVE_MS, then calls `done`. Returns a function that
// ends the move at once (markers at `to`, `done` called), for a new zoom level that comes before the end.
function clusterTween(moves, done) {
  let frame = null;
  let finished = false;
  const start = performance.now();
  const finish = () => {
    if (finished) return;
    finished = true;
    cancelAnimationFrame(frame);
    moves.forEach(([marker, , to]) => marker.setGeometry(to));
    done();
  };
  const step = (now) => {
    const t = Math.min(1, (now - start) / CLUSTER_MOVE_MS);
    const eased = 1 - Math.pow(1 - t, 3);
    moves.forEach(([marker, a, b]) =>
      marker.setGeometry({ lat: a.lat + (b.lat - a.lat) * eased, lng: a.lng + (b.lng - a.lng) * eased }),
    );
    if (t < 1) frame = requestAnimationFrame(step);
    else finish();
  };
  frame = requestAnimationFrame(step);
  return finish;
}

function clusterBubbleContent(feature) {
  return feature.properties.cluster ? `${feature.properties.weight} points` : String(feature.properties.data);
}

// The state of one MarkerCluster on the map (`view`): its group, `shown` (key -> {marker, item}), the zoom `level`
// it shows and `stop`, which ends the running move. The functions below change it from one render to the next.
function clusterMarker(view, item, at) {
  const marker = new view.H.map.Marker(at || clusterPosition(item), { icon: view.icon(item), volatility: true });
  marker.setData(item);
  view.group.addObject(marker);
  return marker;
}

function clusterPlace(view, items, at = () => null) {
  return new Map(items.map((f) => [clusterKey(f), { marker: clusterMarker(view, f, at(f)), item: f }]));
}

function clusterRemove(view, entries) {
  entries.forEach((entry) => view.group.removeObject(entry.marker));
}

function clusterSameLevel(view, items) {
  const next = new Map(items.map((f) => [clusterKey(f), f]));
  view.shown.forEach((entry, key) => {
    if (next.has(key)) return;
    view.group.removeObject(entry.marker);
    view.shown.delete(key);
  });
  next.forEach((f, key) => {
    if (!view.shown.has(key)) view.shown.set(key, { marker: clusterMarker(view, f), item: f });
  });
}

// Down a level: each new item starts at its parent and moves out. The new markers are in before the old go out.
function clusterZoomIn(view, items, zoom) {
  const tops = [...view.shown.values()].map((entry) => entry.item);
  const parents = clusterParents(view.index, tops, zoom, view.minWeight);
  const parentOf = (f) => parents.get(clusterKey(f));
  const old = view.shown;
  view.shown = clusterPlace(view, items, (f) => (parentOf(f) ? clusterPosition(parentOf(f)) : null));
  clusterRemove(view, old);
  const moves = items
    .filter((f) => parentOf(f) && parentOf(f) !== f)
    .map((f) => [view.shown.get(clusterKey(f)).marker, clusterPosition(parentOf(f)), clusterPosition(f)]);
  view.stop = clusterTween(moves, () => (view.stop = null));
}

// Up a level: each old item moves into its new parent, then the parents take their place.
function clusterZoomOut(view, items) {
  const parents = clusterParents(view.index, items, view.level, view.minWeight);
  const moves = [];
  view.shown.forEach((entry, key) => {
    if (parents.has(key)) moves.push([entry.marker, entry.marker.getGeometry(), clusterPosition(parents.get(key))]);
  });
  view.stop = clusterTween(moves, () => {
    view.stop = null;
    const old = view.shown;
    view.shown = clusterPlace(view, items);
    clusterRemove(view, old);
  });
}

function clusterRender(view, map) {
  const current = map.getZoom();
  view.group.setVisibility(current >= view.minZoom && current <= view.maxZoom);
  const zoom = Math.max(0, Math.min(CLUSTER_MAX_ZOOM + 1, Math.floor(current)));
  if (view.stop) view.stop();
  const items = clusterViewItems(view.index, map, zoom, view.minWeight);
  if (view.level === null || zoom === view.level) clusterSameLevel(view, items);
  else if (zoom > view.level) clusterZoomIn(view, items, zoom);
  else clusterZoomOut(view, items);
  view.level = zoom;
}

function clusterOption(clusterData, name, fallback) {
  return typeof clusterData[name] === "number" ? clusterData[name] : fallback;
}

// One MarkerCluster on the map. Returns {render, levelChanged, dispose}.
function clusterView({ H, map, index, clusterData, icon, openInfoBubble }) {
  const view = {
    H,
    index,
    icon,
    group: new H.map.Group(),
    minWeight: clusterOption(clusterData, "min_weight", 2),
    minZoom: clusterOption(clusterData, "min_zoom", 0),
    maxZoom: clusterOption(clusterData, "max_zoom", 22),
    shown: new Map(),
    level: null,
    stop: null,
  };
  map.addObject(view.group);
  if (clusterData.show_bubble) {
    view.group.addEventListener(clusterData.evt_type || "tap", (event) => {
      const target = event.target;
      const item = target && typeof target.getData === "function" ? target.getData() : null;
      if (item && item.geometry) openInfoBubble(target.getGeometry(), clusterBubbleContent(item));
    });
  }
  return {
    render: () => clusterRender(view, map),
    levelChanged: () => Math.floor(map.getZoom()) !== view.level,
    dispose: () => {
      if (view.stop) view.stop();
      map.removeObject(view.group);
    },
  };
}

// The SDK clusterer: one H.clustering.Provider per MarkerCluster. Returns the same {render, levelChanged, dispose} as
// clusterView; the SDK does its own rendering.
function sdkClusterStrategy(H, name) {
  // FASTGRID, the SDK default, hides every cluster for a moment each time the zoom crosses a whole level.
  const strategies = H.clustering.Provider.Strategy || {};
  return strategies[String(name || "dynamicgrid").toUpperCase()] ?? strategies.DYNAMICGRID;
}

function sdkClusterView({ H, map, logic, clusterData, openInfoBubble }) {
  const dataPoints = (clusterData.data_points || [])
    .map(logic.normalizeClusterDataPoint)
    .filter((p) => p !== null)
    .map((p) => new H.clustering.DataPoint(p.lat, p.lng, p.weight, p.data));
  const provider = new H.clustering.Provider(dataPoints, {
    clusteringOptions: {
      minWeight: clusterData.min_weight,
      eps: clusterData.eps,
      strategy: sdkClusterStrategy(H, clusterData.strategy),
    },
    min: clusterData.min_zoom,
    max: clusterData.max_zoom,
  });
  if (clusterData.show_bubble) {
    // Per mapsjs.clustering.theme.Circular's own source, every cluster/noise-point marker carries its IResult via
    // setData: evt.target.getData() is that public IResult (isCluster/getWeight/getData/getPosition).
    provider.addEventListener(clusterData.evt_type || "tap", (event) => {
      const result = event.target.getData();
      if (!result || typeof result.getPosition !== "function") return;
      const content =
        typeof result.isCluster === "function" && !result.isCluster()
          ? String(result.getData())
          : `${typeof result.getWeight === "function" ? result.getWeight() : ""} points`;
      openInfoBubble(result.getPosition(), content);
    });
  }
  const layer = new H.map.layer.ObjectLayer(provider);
  map.addLayer(layer);
  return { render: () => {}, levelChanged: () => false, dispose: () => map.removeLayer(layer) };
}

// A MarkerCluster with `clusterer: "sdk"` is clustered by the SDK; so is every one when `Supercluster` is missing.
function setupMarkerClusters({ H, map, model, logic, openInfoBubble, Supercluster }) {
  // Full "remove all, rebuild all" on any change: a map has a handful of these, each holding many points.
  let views = [];
  let queued = false;
  // One icon per distinct cluster picture (its weight sets size and label). Kept for the data of the current sync
  // only: a new sync, or dispose, starts it again, or it would grow with every weight ever shown.
  const icons = new Map();
  const icon = (item) => {
    const svg = clusterSvg(item);
    if (!icons.has(svg)) {
      const size = Number(/width="(\d+)"/.exec(svg)[1]);
      icons.set(svg, new H.map.Icon(svg, { anchor: { x: size / 2, y: size / 2 } }));
    }
    return icons.get(svg);
  };

  const renderAll = () => views.forEach((view) => view.render());
  // While the camera moves, only a new zoom level is worth a render (once a frame); the end of a move renders the
  // view it has come to.
  const onViewChange = () => {
    if (queued || !views.some((view) => view.levelChanged())) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      renderAll();
    });
  };
  map.addEventListener("mapviewchange", onViewChange);
  map.addEventListener("mapviewchangeend", renderAll);

  const syncMarkerClusters = () => {
    views.forEach((view) => view.dispose());
    icons.clear();
    views = (model.get("_marker_clusters_data") || []).map((clusterData) =>
      Supercluster && clusterData.clusterer !== "sdk"
        ? clusterView({ H, map, index: clusterIndex(Supercluster, logic, clusterData), clusterData, icon, openInfoBubble })
        : sdkClusterView({ H, map, logic, clusterData, openInfoBubble }),
    );
    renderAll();
  };

  return {
    syncMarkerClusters,
    dispose: () => {
      map.removeEventListener("mapviewchange", onViewChange);
      map.removeEventListener("mapviewchangeend", renderAll);
      views.forEach((view) => view.dispose());
      icons.clear();
      views = [];
    },
  };
}
