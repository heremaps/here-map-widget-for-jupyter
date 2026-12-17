###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

from here_map_widget.types import LatLng


def is_geojson_position(node: object) -> bool:
    """Whether ``node`` is a GeoJSON position (a leaf, not a nested array): ``[lng, lat]``, or ``[lng, lat, altitude]``
    and more numbers, which RFC 7946 allows."""
    return isinstance(node, (list, tuple)) and len(node) >= 2 and all(isinstance(v, (int, float)) for v in node)


def flatten_geojson_positions(node: object) -> list[LatLng]:
    """Every ``(lat, lng)`` position nested anywhere inside a GeoJSON ``coordinates`` tree.

    Handles every geometry type (``Point``, ``MultiPoint``, ``LineString``,
    ``MultiLineString``, ``Polygon``, ``MultiPolygon``) by recursively descending
    through however many array levels wrap each ``[lng, lat]`` leaf, without
    needing to know which geometry type it came from -- sufficient for
    ``auto_fit``'s bounding box, unlike rendering (see ``here_map_logic_geo.js``'s
    geometry-type-aware ``geoJSONLineStringCoordinates``/``geoJSONPolygonCoordinates``,
    which do need to know).
    """
    if is_geojson_position(node):
        lng, lat = node[0], node[1]
        return [(lat, lng)]
    if isinstance(node, (list, tuple)):
        return [p for child in node for p in flatten_geojson_positions(child)]
    return []


def geojson_geometry_latlngs(geometry: dict | None) -> list[LatLng]:
    """Every vertex's ``(lat, lng)`` in a single GeoJSON geometry."""
    if not isinstance(geometry, dict):
        return []
    return flatten_geojson_positions(geometry.get("coordinates"))


def geojson_latlngs(geojson: dict | None) -> list[LatLng]:
    """Every vertex's ``(lat, lng)`` in a GeoJSON ``Feature``/``FeatureCollection``/geometry."""
    if not isinstance(geojson, dict):
        return []
    geojson_type = geojson.get("type")
    if geojson_type == "FeatureCollection":
        features = geojson.get("features")
        if not isinstance(features, list):
            return []
        return [p for f in features if isinstance(f, dict) for p in geojson_geometry_latlngs(f.get("geometry"))]
    if geojson_type == "Feature":
        return geojson_geometry_latlngs(geojson.get("geometry"))
    return geojson_geometry_latlngs(geojson)
