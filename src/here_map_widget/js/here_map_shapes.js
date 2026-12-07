/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The shapes of a Map: polylines, polygons, rectangles and circles, each an H.map object kept in sync with its trait
// (`_polylines_data`, ...) by a makeObjectStore. A plain script, put in front of here_map.mjs by _assets.py.
// `buildLineString` is the view's own, shared with the data layers.
// The SDK options of a polygon, rectangle or circle: its style, and its 3D height (`extrusion`, `elevation`).
const solidOptions = (data) => ({ style: data.style || {}, extrusion: data.extrusion || 0, elevation: data.elevation || 0 });

function setupShapes({ H, map, model, logic, buildLineString }) {
  // A line needs 2 points and a polygon 3: the SDK throws on fewer, and that would stop the whole map from being built
  // (a MeasurementWorkflow starts with an empty line). Such a shape is drawn once a sync gives it enough points.
  const buildPolylineObject = (pd) => {
    if (!Array.isArray(pd.points) || pd.points.length < 2) return null;
    const object = new H.map.Polyline(buildLineString(pd.points), { style: pd.style || {} });
    object.__hereContext = { kind: "polyline", id: pd.id };
    return object;
  };
  const polylineStore = logic.makeObjectStore(map, buildPolylineObject);
  const syncPolylines = () => polylineStore.syncAll(model.get("_polylines_data") || []);
  const onPolylinesChange = () => syncPolylines();

  const buildPolygonObject = (pd) => {
    if (!Array.isArray(pd.points) || logic.openRing(pd.points).length < 3) return null;
    const exterior = buildLineString(logic.openRing(pd.points));
    const holes = (pd.holes || []).map((hole) => buildLineString(logic.openRing(hole)));
    const object = new H.map.Polygon(new H.geo.Polygon(exterior, holes), solidOptions(pd));
    object.__hereContext = { kind: "polygon", id: pd.id };
    return object;
  };
  const polygonStore = logic.makeObjectStore(map, buildPolygonObject);
  const syncPolygons = () => polygonStore.syncAll(model.get("_polygons_data") || []);
  const onPolygonsChange = () => syncPolygons();

  const buildRectangleObject = (rd) => {
    const rect = logic.rectangleGeoRect(rd.bounds);
    if (!rect) {
      console.warn(`Map: invalid rectangle bounds ${JSON.stringify(rd.bounds)}, skipping`);
      return null;
    }
    const object = new H.map.Rect(new H.geo.Rect(rect.north, rect.west, rect.south, rect.east), solidOptions(rd));
    object.__hereContext = { kind: "rectangle", id: rd.id };
    return object;
  };
  const rectangleStore = logic.makeObjectStore(map, buildRectangleObject);
  const syncRectangles = () => rectangleStore.syncAll(model.get("_rectangles_data") || []);
  const onRectanglesChange = () => syncRectangles();

  const buildCircleObject = (cd) => {
    const center = logic.toLatLng(cd.center);
    if (!center) {
      console.warn(`Map: invalid circle center ${JSON.stringify(cd.center)}, skipping`);
      return null;
    }
    const object = new H.map.Circle(center, cd.radius, solidOptions(cd));
    object.__hereContext = { kind: "circle", id: cd.id };
    return object;
  };
  const circleStore = logic.makeObjectStore(map, buildCircleObject);
  const syncCircles = () => circleStore.syncAll(model.get("_circles_data") || []);

  return {
    stores: { polyline: polylineStore, polygon: polygonStore, rectangle: rectangleStore, circle: circleStore },
    syncPolylines,
    syncPolygons,
    syncRectangles,
    syncCircles,
    dispose: () => {
      polylineStore.disposeAll();
      polygonStore.disposeAll();
      rectangleStore.disposeAll();
      circleStore.disposeAll();
    },
  };
}
