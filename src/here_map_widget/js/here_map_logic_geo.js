/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/


/*
 * GeoJSON geometry and lat/lng helpers.
 *
 * One part of the pure, DOM-free helpers for the Map anywidget; `here_map_logic.js` puts the parts
 * together. A plain script (no ESM syntax), so that `here_map.mjs` can load it in the browser and
 * `tests/js/here_map.test.mjs` can `require` it in node.
 */

(function (root) {
  function load(name, path) {
    return typeof module !== "undefined" && module.exports ? require(path) : root[name];
  }

  var numeric = load("hereMapLogicCore", "./here_map_logic_core.js")._numeric;

  function pointCoordinate(geometry) {
    if (!geometry || geometry.type !== "Point" || !Array.isArray(geometry.coordinates)) return null;
    var lng = geometry.coordinates[0];
    var lat = geometry.coordinates[1];
    if (typeof lat !== "number" || typeof lng !== "number" || !isFinite(lat) || !isFinite(lng)) return null;
    return { lat: lat, lng: lng };
  }

  // Every geometry object nested in a GeoJSON FeatureCollection/Feature/bare
  // geometry, with Feature/properties wrapping discarded -- the shared
  // normalization step behind geoJSONPointCoordinates/geoJSONLineStringCoordinates/
  // geoJSONPolygonCoordinates below, each of which then extracts whichever
  // geometry type(s) it cares about and ignores the rest.
  function geoJSONGeometries(geojson) {
    if (!geojson || typeof geojson !== "object") return [];
    if (geojson.type === "FeatureCollection") {
      if (!Array.isArray(geojson.features)) return [];
      return geojson.features
        .map(function (feature) {
          return feature && feature.geometry;
        })
        .filter(Boolean);
    }
    if (geojson.type === "Feature") {
      return geojson.geometry ? [geojson.geometry] : [];
    }
    return geojson.type ? [geojson] : [];
  }

  // Return features without losing their properties.  The older geometry helpers
  // intentionally return coordinates only and remain available for callers that
  // only need a bounding box.
  function geoJSONFeatures(geojson) {
    if (!geojson || typeof geojson !== "object") return [];
    if (geojson.type === "FeatureCollection") {
      if (!Array.isArray(geojson.features)) return [];
      return geojson.features
        .filter(function (feature) {
          return feature && typeof feature === "object" && feature.geometry;
        })
        .map(function (feature, index) {
          return {
            feature: feature,
            geometry: feature.geometry,
            properties: feature.properties && typeof feature.properties === "object" ? feature.properties : {},
            id: feature.id !== undefined ? feature.id : index,
          };
        });
    }
    if (geojson.type === "Feature") {
      return geojson.geometry
        ? [
            {
              feature: geojson,
              geometry: geojson.geometry,
              properties: geojson.properties && typeof geojson.properties === "object" ? geojson.properties : {},
              id: geojson.id !== undefined ? geojson.id : 0,
            },
          ]
        : [];
    }
    if (!geojson.type) return [];
    // Preserve backward compatibility for bare geometry objects that used to
    // carry ad-hoc style metadata at top level.
    var inherited = {};
    Object.keys(geojson).forEach(function (key) {
      if (key !== "type" && key !== "coordinates" && key !== "geometries") inherited[key] = geojson[key];
    });
    return [{ feature: geojson, geometry: geojson, properties: inherited, id: 0 }];
  }

  function geoJSONPointCoordinates(geojson) {
    return geoJSONGeometries(geojson).map(pointCoordinate).filter(Boolean);
  }

  // GeoJSON positions are [lng, lat] -- the opposite order from toLatLng/
  // toLatLngArray above, which read the [lat, lng] pairs this package's own
  // Python objects (Polyline/Polygon/...) already send.
  function geoJSONLatLng(position) {
    if (!Array.isArray(position) || position.length < 2) return null;
    var lng = position[0];
    var lat = position[1];
    if (typeof lat !== "number" || typeof lng !== "number" || !isFinite(lat) || !isFinite(lng)) return null;
    return { lat: lat, lng: lng };
  }

  function geoJSONLatLngArray(positions) {
    if (!Array.isArray(positions)) return [];
    return positions.map(geoJSONLatLng).filter(Boolean);
  }

  // Array<Array<{lat, lng}>> -- one line per LineString, or per element of a
  // MultiLineString.
  function geoJSONLineStrings(geometry) {
    if (!geometry || typeof geometry !== "object") return [];
    if (geometry.type === "LineString") {
      var line = geoJSONLatLngArray(geometry.coordinates);
      return line.length >= 2 ? [line] : [];
    }
    if (geometry.type === "MultiLineString" && Array.isArray(geometry.coordinates)) {
      return geometry.coordinates.map(geoJSONLatLngArray).filter(function (line) {
        return line.length >= 2;
      });
    }
    return [];
  }

  function geoJSONPoint(geometry) {
    return pointCoordinate(geometry);
  }

  function geoJSONLineStringCoordinates(geojson) {
    var lines = [];
    geoJSONGeometries(geojson).forEach(function (geometry) {
      lines = lines.concat(geoJSONLineStrings(geometry));
    });
    return lines;
  }

  // One ring as Array<{lat, lng}>. openRing (below) is generic over any array of 2-element arrays, so it works just as
  // well on GeoJSON's raw [lng, lat] positions as on the [lat, lng] pairs it was originally written for
  // (Polygon.points) -- drop the spec-mandated duplicate closing point before converting.
  function geoJSONRing(ring) {
    return geoJSONLatLngArray(openRing(ring));
  }

  // Array<{exterior, holes}> -- one per Polygon, or per element of a MultiPolygon: the exterior ring and the rings
  // after it (holes), each Array<{lat, lng}>. A polygon whose exterior has fewer than 3 points is dropped, and so is
  // such a hole.
  function geoJSONPolygons(geometry) {
    if (!geometry || typeof geometry !== "object" || !Array.isArray(geometry.coordinates)) return [];
    var polygons = geometry.type === "Polygon" ? [geometry.coordinates] : geometry.type === "MultiPolygon" ? geometry.coordinates : [];
    return polygons
      .filter(Array.isArray)
      .map(function (rings) {
        var holes = rings.slice(1).map(geoJSONRing).filter(function (ring) {
          return ring.length >= 3;
        });
        return { exterior: geoJSONRing(rings[0]), holes: holes };
      })
      .filter(function (polygon) {
        return polygon.exterior.length >= 3;
      });
  }

  // Array<Array<{lat, lng}>> -- the exterior ring of each polygon of geoJSONPolygons.
  function geoJSONPolygonRings(geometry) {
    return geoJSONPolygons(geometry).map(function (polygon) {
      return polygon.exterior;
    });
  }

  function geoJSONPolygonCoordinates(geojson) {
    var rings = [];
    geoJSONGeometries(geojson).forEach(function (geometry) {
      rings = rings.concat(geoJSONPolygonRings(geometry));
    });
    return rings;
  }

  function toLatLng(pair) {
    if (!Array.isArray(pair) || pair.length !== 2) return null;
    var lat = pair[0];
    var lng = pair[1];
    if (typeof lat !== "number" || typeof lng !== "number" || !isFinite(lat) || !isFinite(lng)) return null;
    return { lat: lat, lng: lng };
  }

  function toLatLngArray(points) {
    if (!Array.isArray(points)) return [];
    return points.map(toLatLng).filter(Boolean);
  }

  function openRing(points) {
    // Defensive normalization: every valid GeoJSON polygon ring is closed (first
    // point repeated as the last) by spec, and H.geo.Polygon's exterior LineString
    // is conceptually a closed loop already, so drop the redundant duplicate.
    // Note: this alone did not fix the "H.map.Polygon#setGeometry (Argument #0
    // LINESTRING (...))" rejection seen in practice -- see openRing's caller for
    // the actual cause (a bare LineString where H.map.Polygon needs an
    // H.geo.Polygon/H.geo.MultiPolygon).
    if (!Array.isArray(points) || points.length < 2) return points;
    var first = points[0];
    var last = points[points.length - 1];
    if (
      Array.isArray(first) &&
      Array.isArray(last) &&
      first.length === 2 &&
      last.length === 2 &&
      first[0] === last[0] &&
      first[1] === last[1]
    ) {
      return points.slice(0, -1);
    }
    return points;
  }

  function rectangleGeoRect(bounds) {
    if (!Array.isArray(bounds) || bounds.length !== 2) return null;
    var southWest = toLatLng(bounds[0]);
    var northEast = toLatLng(bounds[1]);
    if (!southWest || !northEast) return null;
    return { south: southWest.lat, west: southWest.lng, north: northEast.lat, east: northEast.lng };
  }

  var api = {
    geoJSONPoint: geoJSONPoint,
    geoJSONPointCoordinates: geoJSONPointCoordinates,
    geoJSONFeatures: geoJSONFeatures,
    geoJSONLineStrings: geoJSONLineStrings,
    geoJSONLineStringCoordinates: geoJSONLineStringCoordinates,
    geoJSONPolygonRings: geoJSONPolygonRings,
    geoJSONPolygons: geoJSONPolygons,
    geoJSONPolygonCoordinates: geoJSONPolygonCoordinates,
    geoJSONLatLngArray: geoJSONLatLngArray,
    toLatLng: toLatLng,
    toLatLngArray: toLatLngArray,
    openRing: openRing,
    rectangleGeoRect: rectangleGeoRect,
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.hereMapLogicGeo = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
