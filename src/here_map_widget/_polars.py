###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Polars DataFrames and LazyFrames as layer data, with no dependency beyond polars itself.

A frame is drawn from one geometry column, found by its name:

- ``geometry``, ``geom``, ``wkb`` or ``wkt``: WKB bytes (a ``Binary`` column, as in GeoParquet) or WKT text (a
  ``String`` column, as in many Athena results);
- otherwise a latitude and a longitude column (``lat``/``latitude`` and ``lng``/``lon``/``longitude``): one point per
  row.

The other columns become the properties of the features, so ``style_by`` and ``tooltip`` read them. A row whose
geometry is null is left out. This module never imports polars: it is recognized by the module of the frame's class.
"""

import struct
from typing import Any

from ._wkt import parse_wkt

GEOMETRY_COLUMNS = ("geometry", "geom", "wkb", "wkt")
LAT_COLUMNS = ("lat", "latitude")
LNG_COLUMNS = ("lng", "lon", "longitude")


def is_polars_frame(obj: Any) -> bool:
    """Whether ``obj`` is a polars ``DataFrame`` or ``LazyFrame``."""
    cls = type(obj)
    return cls.__module__.split(".")[0] == "polars" and cls.__name__ in ("DataFrame", "LazyFrame")


def polars_to_geojson(frame: Any) -> dict:
    """A GeoJSON ``FeatureCollection`` with one feature per row of ``frame`` that has a geometry."""
    if type(frame).__name__ == "LazyFrame":
        frame = frame.collect()
    columns = list(frame.columns)
    geometry = next((name for name in GEOMETRY_COLUMNS if name in columns), None)
    if geometry is not None:
        rows = frame.drop(geometry).to_dicts()
        geometries = [_geometry(value, geometry) for value in frame.get_column(geometry).to_list()]
    else:
        lat = next((name for name in LAT_COLUMNS if name in columns), None)
        lng = next((name for name in LNG_COLUMNS if name in columns), None)
        if lat is None or lng is None:
            raise TypeError(
                "a polars frame needs a geometry column named one of "
                f"{', '.join(GEOMETRY_COLUMNS)} (WKB or WKT), or a latitude column ({', '.join(LAT_COLUMNS)}) and a "
                f"longitude column ({', '.join(LNG_COLUMNS)}); it has {', '.join(columns) or 'no columns'}. "
                "Rename the column with frame.rename(...)"
            )
        rows = frame.drop(lat, lng).to_dicts()
        geometries = [
            None if y is None or x is None else {"type": "Point", "coordinates": [float(x), float(y)]}
            for y, x in zip(frame.get_column(lat).to_list(), frame.get_column(lng).to_list(), strict=True)
        ]
    features = [
        {"type": "Feature", "properties": properties, "geometry": shape}
        for properties, shape in zip(rows, geometries, strict=True)
        if shape is not None
    ]
    return {"type": "FeatureCollection", "features": features}


def _geometry(value: Any, column: str) -> "dict | None":
    if value is None:
        return None
    if isinstance(value, (bytes, bytearray, memoryview)):
        return wkb_to_geojson(bytes(value))
    if isinstance(value, str):
        return wkt_to_geojson(value)
    raise TypeError(f"column {column!r} must hold WKB bytes or WKT text, not {type(value).__name__}")


def wkt_to_geojson(text: str) -> "dict | None":
    """The GeoJSON geometry of the WKT ``text``, ``None`` when it is empty."""
    parts = parse_wkt(text)
    if not parts:
        return None
    shapes = [_part_to_geojson(kind, coordinates) for kind, coordinates in parts]
    if len(shapes) == 1:
        return shapes[0]
    kinds = {shape["type"] for shape in shapes}
    if len(kinds) == 1:
        return {"type": "Multi" + kinds.pop(), "coordinates": [shape["coordinates"] for shape in shapes]}
    return {"type": "GeometryCollection", "geometries": shapes}


def _part_to_geojson(kind: str, coordinates: list) -> dict:
    """A part of ``parse_wkt`` (``[lat, lng]`` order, rings not closed) as a GeoJSON geometry."""

    def position(point):
        return [point[1], point[0]]

    if kind == "point":
        return {"type": "Point", "coordinates": position(coordinates)}
    if kind == "line":
        return {"type": "LineString", "coordinates": [position(p) for p in coordinates]}
    rings = []
    for ring in coordinates:
        closed = [position(p) for p in ring]
        if closed and closed[0] != closed[-1]:
            closed.append(closed[0])
        rings.append(closed)
    return {"type": "Polygon", "coordinates": rings}


_WKB_TYPES = {1: "Point", 2: "LineString", 3: "Polygon", 4: "MultiPoint", 5: "MultiLineString", 6: "MultiPolygon"}
_EWKB_Z, _EWKB_M, _EWKB_SRID = 0x80000000, 0x40000000, 0x20000000
_ISO_DIMENSIONS = {0: 0, 1: 1, 2: 1, 3: 2}  # ISO WKB: 1000 + type for Z, 2000 for M, 3000 for ZM


def wkb_to_geojson(data: bytes) -> "dict | None":
    """The GeoJSON geometry of the WKB (or EWKB) ``data``; a Z or M coordinate is dropped. ``None`` for an empty
    point. Raises ``ValueError``."""
    reader = _WkbReader(data)
    try:
        shape = reader.geometry()
    except struct.error as error:
        raise ValueError("not WKB: the data ends inside a geometry") from error
    if reader.offset != len(data):
        raise ValueError(f"not WKB: {len(data) - reader.offset} bytes after the geometry")
    return shape


class _WkbReader:
    """Reads one geometry at ``offset``, each with its own byte order and dimensions, as WKB nests them."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.offset = 0
        self.order = "<"
        self.dimensions = 2

    def unpack(self, kind: str, count: int = 1) -> tuple:
        values = struct.unpack_from(self.order + kind * count, self.data, self.offset)
        self.offset += struct.calcsize(self.order + kind * count)
        return values

    def header(self) -> int:
        """The geometry type, after reading the byte order, the dimensions and an optional SRID."""
        self.order = {0: ">", 1: "<"}.get(self.data[self.offset], "")
        if not self.order:
            raise ValueError(f"not WKB: byte order {self.data[self.offset]}")
        self.offset += 1
        (code,) = self.unpack("I")
        if code & _EWKB_SRID:
            (srid,) = self.unpack("I")
            if srid != 4326:
                raise ValueError(f"SRID={srid}: only WGS 84 (SRID=4326) coordinates can be drawn")
        iso, kind = divmod(code & 0x0FFFFFFF, 1000)
        self.dimensions = 2 + bool(code & _EWKB_Z) + bool(code & _EWKB_M) + _ISO_DIMENSIONS.get(iso, 0)
        return kind

    def points(self) -> list:
        (count,) = self.unpack("I")
        values = self.unpack("d", count * self.dimensions)
        return [list(values[i : i + 2]) for i in range(0, len(values), self.dimensions)]

    def rings(self) -> list:
        (count,) = self.unpack("I")
        return [self.points() for _ in range(count)]

    def members(self) -> list:
        (count,) = self.unpack("I")
        return [shape for shape in (self.geometry() for _ in range(count)) if shape is not None]

    def geometry(self) -> "dict | None":
        kind = self.header()
        if kind == 7:
            return {"type": "GeometryCollection", "geometries": self.members()}
        if kind not in _WKB_TYPES:
            raise ValueError(f"not WKB, or a geometry type the map cannot draw: {kind}")
        name = _WKB_TYPES[kind]
        if kind == 1:
            values = self.unpack("d", self.dimensions)
            return None if values[0] != values[0] else {"type": name, "coordinates": list(values[:2])}  # empty: NaN
        read = {2: self.points, 3: self.rings}.get(kind)
        coordinates = read() if read else [member["coordinates"] for member in self.members()]
        return {"type": name, "coordinates": coordinates}
