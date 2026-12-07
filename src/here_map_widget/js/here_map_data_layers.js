/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The data layers of a Map: the `_layers_data` trait, GeoJSON features drawn as H.map objects and styled from their own
// properties (style_by, extrusion, hover_style, tooltip, ...). A plain script, put in front of here_map.mjs by
// _assets.py. The info bubble, the pointermove clock and the line string builder are the view's own, shared with the
// other features.
// What styles a data layer, read once for all its features (module level: they use nothing of a map). A descriptor
// with a range or colors and no domain gets, as its domain, the lowest and the highest value of its property in the
// layer.
const dataLayerDomains = (features) => (spec) => {
  if (
    !spec ||
    typeof spec !== "object" ||
    Array.isArray(spec) ||
    (spec.property === undefined && spec.attribute === undefined && spec.field === undefined)
  )
    return spec;
  const property = spec.property ?? spec.attribute ?? spec.field;
  if (spec.domain || spec.min !== undefined || spec.max !== undefined) return spec;
  if (!Array.isArray(spec.range) && !Array.isArray(spec.colors)) return spec;
  const values = features
    .map((item) => item.properties && item.properties[property])
    .filter((value) => typeof value === "number" && Number.isFinite(value));
  if (!values.length) return spec;
  return {
    ...spec,
    domain: [
      values.reduce((minimum, value) => Math.min(minimum, value), Infinity),
      values.reduce((maximum, value) => Math.max(maximum, value), -Infinity),
    ],
  };
};

const dataLayerStyles = (ld, autoDomain) => {
  const resolveAll = (descriptors) =>
    Object.fromEntries(Object.entries(descriptors || {}).map(([key, value]) => [key, autoDomain(value)]));
  const asDescriptor = (value) => (typeof value === "string" ? { property: value } : value);
  const propertyStyle = resolveAll(ld.style_by);
  const propertyPointStyle = resolveAll(ld.point_style_by);
  if (ld.color_by !== undefined && ld.color_by !== null) {
    propertyStyle.fillColor = autoDomain(asDescriptor(ld.color_by));
    propertyPointStyle.fillColor = autoDomain(asDescriptor(ld.color_by));
  }
  if (ld.size_by !== undefined && ld.size_by !== null) {
    propertyPointStyle.radius = autoDomain(asDescriptor(ld.size_by));
  }
  const pick = (value, by, fromStyle) =>
    value !== undefined
      ? autoDomain(asDescriptor(value))
      : by !== undefined
        ? autoDomain(asDescriptor(by))
        : fromStyle;
  return {
    propertyStyle,
    propertyPointStyle,
    extrusionSpec: pick(ld.extrusion, ld.extrusion_by, propertyStyle.extrusion),
    elevationSpec: pick(ld.elevation, ld.elevation_by, propertyStyle.elevation),
    resolveAll,
  };
};

function setupDataLayers({
  H,
  map,
  model,
  logic,
  openInfoBubble,
  closeInfoBubble,
  pointerMoveDue,
  buildLineStringFromLatLngs,
}) {
  let dataLayerObjects = [];

  const setObjectStyle = (object, isPoint, style) => {
    if (isPoint) {
      const { markup, anchor } = logic.circleIcon(style);
      object.setIcon(new H.map.Icon(markup, { anchor }));
    } else if (object.setStyle) {
      object.setStyle(style || {});
    }
  };

  const wireFeatureObject = (object, featureData, normalStyle, hoverStyle, isPoint, tooltipProperty) => {
    const metadata = {
      id: featureData.id,
      feature: featureData.feature,
      properties: featureData.properties,
    };
    object.__hereContext = {
      kind: "feature",
      id: featureData.id,
      feature: featureData.feature,
      properties: featureData.properties,
    };
    if (object.setData) object.setData(metadata);
    const sendFeatureEvent = (event) => {
      if (!pointerMoveDue()) return;
      const pointer = event.currentPointer;
      const point = pointer ? map.screenToGeo(pointer.viewportX, pointer.viewportY) : null;
      if (!point) return;
      model.send({
        type: "pointermove",
        coordinates: [point.lat, point.lng],
        feature: featureData.feature,
        properties: featureData.properties,
        id: featureData.id,
      });
    };
    // Apply/restore hoverStyle only on the enter/leave transition (each fires
    // once per hover), not on every pointermove tick -- setStyle() replaces
    // the whole style and forces a full repaint (invalidate(VISUAL) in the
    // vendored SDK's Spatial.js), so calling it on every pointermove tick
    // continuously re-rendered the (possibly extruded) shape while the
    // pointer moved over it.
    if (hoverStyle && Object.keys(hoverStyle).length) {
      object.addEventListener("pointerenter", () => setObjectStyle(object, isPoint, hoverStyle));
      object.addEventListener("pointerleave", () => setObjectStyle(object, isPoint, normalStyle));
    }
    // tooltip uses a plain H.ui.InfoBubble rather than setStyle/setIcon, so it
    // doesn't force a repaint of the object itself -- unlike hoverStyle above,
    // this works the same on extruded polygons as on flat ones (no regrow).
    if (tooltipProperty) {
      let openedBubble = null;
      object.addEventListener("pointerenter", (event) => {
        const value = featureData.properties ? featureData.properties[tooltipProperty] : undefined;
        if (value === undefined || value === null) return;
        const pointer = event.currentPointer;
        const point = pointer ? map.screenToGeo(pointer.viewportX, pointer.viewportY) : null;
        if (!point) return;
        openedBubble = openInfoBubble(point, String(value), { interactive: false });
      });
      object.addEventListener("pointerleave", () => {
        closeInfoBubble(openedBubble);
        openedBubble = null;
      });
    }
    object.addEventListener("pointermove", sendFeatureEvent);
  };

  const addToMap = (object) => {
    map.addObject(object);
    dataLayerObjects.push(object);
  };

  const pointMarker = (point, normalStyle) => {
    const { markup, anchor } = logic.circleIcon(normalStyle);
    return new H.map.Marker(point, { icon: new H.map.Icon(markup, { anchor }) });
  };

  // One function for each kind of geometry. `feature` is what the builders share: the layer, its styles, the
  // GeoJSON feature with its identity, and the hover style resolved for it.
  const addPoint = (feature) => {
    const point = logic.geoJSONPoint(feature.geometry);
    if (!point) return;
    const { ld, styles, properties } = feature;
    const normalStyle = logic.resolveFeatureStyle(ld.point_style, styles.propertyPointStyle, properties, properties.style);
    const marker = pointMarker(point, normalStyle);
    wireFeatureObject(marker, feature.data, normalStyle, feature.hoverStyle, true, ld.tooltip);
    addToMap(marker);
  };

  const addMultiPoint = (feature) => {
    const { ld, styles, properties, data } = feature;
    logic.geoJSONLatLngArray(feature.geometry.coordinates).forEach((point, pointIndex) => {
      const normalStyle = logic.resolveFeatureStyle(ld.point_style, styles.propertyPointStyle, properties, properties.style);
      const markerData = { ...data, id: `${data.id}:${pointIndex}` };
      const marker = pointMarker(point, normalStyle);
      wireFeatureObject(marker, markerData, normalStyle, feature.hoverStyle, true, ld.tooltip);
      addToMap(marker);
    });
  };

  const addLines = (feature) => {
    const { ld, styles, properties, data } = feature;
    const normalStyle = logic.resolveFeatureStyle(ld.style, styles.propertyStyle, properties, properties.style);
    logic.geoJSONLineStrings(feature.geometry).forEach((line, lineIndex) => {
      const lineData = { ...data, id: `${data.id}:${lineIndex}` };
      const polyline = new H.map.Polyline(buildLineStringFromLatLngs(line), { style: normalStyle });
      wireFeatureObject(polyline, lineData, normalStyle, feature.hoverStyle, false, ld.tooltip);
      addToMap(polyline);
    });
  };

  // extrusion/elevation are H.map.Polygon *constructor* options (read once in its constructor, see
  // mapsjs/modules/core/src/mapsjs/map/Polygon.js), not SpatialStyle keys -- they must stay top-level, sibling to
  // `style`, not merged into it.
  const polygonOptions = (feature, normalStyle) => {
    const { styles, properties } = feature;
    const extrusion = logic.resolveStyleValue(styles.extrusionSpec, properties);
    const elevation = logic.resolveStyleValue(styles.elevationSpec, properties);
    return {
      style: normalStyle,
      ...(extrusion !== undefined && extrusion !== null && extrusion > 0 ? { extrusion } : {}),
      ...(elevation !== undefined && elevation !== null && elevation > 0 ? { elevation } : {}),
    };
  };

  const addPolygons = (feature) => {
    const { ld, styles, properties, data } = feature;
    const normalStyle = logic.resolveFeatureStyle(ld.style, styles.propertyStyle, properties, properties.style);
    const options = polygonOptions(feature, normalStyle);
    const isExtruded = options.extrusion !== undefined && options.extrusion > 0;
    // Restyling an extruded polygon (setStyle -> invalidate(VISUAL)) makes
    // the harp.gl-based 3D renderer rebuild and replay its "grow from the
    // ground" phase-in animation for that feature -- an internal render
    // engine behavior (confirmed against mapsjs/modules/harp), not
    // something toggled via the public H.map.Polygon API. Skip hover
    // restyling for extruded polygons so hovering a building doesn't
    // visibly regrow it; flat (non-extruded) polygons/lines/markers still
    // get the normal instant hover restyle.
    const hoverStyle = isExtruded ? {} : feature.hoverStyle;
    logic.geoJSONPolygons(feature.geometry).forEach(({ exterior, holes }, ringIndex) => {
      const polygonData = { ...data, id: `${data.id}:${ringIndex}` };
      const geometry = new H.geo.Polygon(buildLineStringFromLatLngs(exterior), holes.map(buildLineStringFromLatLngs));
      const polygon = new H.map.Polygon(geometry, options);
      wireFeatureObject(polygon, polygonData, normalStyle, hoverStyle, false, ld.tooltip);
      addToMap(polygon);
    });
  };

  const BUILDERS = {
    Point: addPoint,
    MultiPoint: addMultiPoint,
    LineString: addLines,
    MultiLineString: addLines,
    Polygon: addPolygons,
    MultiPolygon: addPolygons,
  };

  const addFeature = (ld, styles, autoDomain, featureData, layerIndex, featureIndex) => {
    const geometry = featureData.geometry;
    const properties = featureData.properties || {};
    const identity = featureData.id === undefined ? `${layerIndex}:${featureIndex}` : featureData.id;
    const data = { ...featureData, id: identity };
    // hover_style holds style values (a color is "#fbbf24", not the name of a property), so it goes in as the
    // feature style, not as the property-driven one, where a string is read as a property name.
    const hoverStyle = logic.resolveFeatureStyle({}, {}, properties, styles.resolveAll(ld.hover_style));
    const build = BUILDERS[geometry.type];
    if (build) build({ ld, styles, geometry, properties, data, hoverStyle });
  };

  const addLayer = (ld, layerIndex) => {
    const features = logic.geoJSONFeatures(ld.data);
    const autoDomain = dataLayerDomains(features);
    const styles = dataLayerStyles(ld, autoDomain);
    features.forEach((featureData, featureIndex) => {
      try {
        addFeature(ld, styles, autoDomain, featureData, layerIndex, featureIndex);
      } catch (error) {
        // A single malformed/unexpected feature should not blank the whole
        // layer -- surface it in the console (with enough context to find it)
        // and keep rendering the rest.
        console.error(
          `Map: failed to render layer ${layerIndex} feature ${featureIndex} ` +
            `(geometry type ${featureData && featureData.geometry && featureData.geometry.type}):`,
          error,
        );
      }
    });
  };

  const syncDataLayers = () => {
    dataLayerObjects.forEach((o) => map.removeObject(o));
    dataLayerObjects = [];
    (model.get("_layers_data") || []).forEach(addLayer);
  };

  return {
    sync: syncDataLayers,
    dispose: () => dataLayerObjects.forEach((o) => map.removeObject(o)),
  };
}
