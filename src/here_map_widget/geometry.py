###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The geometry classes of 1.x (`LineString`, `MultiLineString`, `GeoPolygon`, `GeoMultiPolygon`), kept so that
old notebooks keep working. They are deprecated and raise a ``DeprecationWarning`` when created.

They hold coordinates only and are not drawn themselves. ``Polyline(object=line)`` and ``Polygon(object=polygon)``
copy their coordinates when the map object is made: changing the geometry afterwards does not change the map object
(set its ``points`` instead). The multi geometries become several map objects through ``to_objects()``.
"""

import warnings
from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .objects import Polygon, Polyline


def _deprecated(name: str, instead: str) -> None:
    warnings.warn(
        f"{name} is deprecated and will be removed in a later release: {instead}",
        DeprecationWarning,
        stacklevel=3,
    )


class LineString:
    """Connected line segments, as 1.x had them.

    Parameters
    ----------
    points : list of float
        The points as one flat list ``[lat, lng, alt, lat, lng, alt, ...]``, as before. The altitude is kept but the
        map does not use it.
    """

    def __init__(self, points: Sequence[float] = ()) -> None:
        _deprecated("LineString", "give Polyline(points=[[lat, lng], ...]) the points instead")
        points = [float(value) for value in points]
        if len(points) % 3:
            raise ValueError("LineString points are a flat list of lat, lng, alt triples")
        self.points = points

    def push_point(self, lat: float, lng: float, alt: float = 0) -> None:
        """Add a point at the end of the line."""
        self.points = [*self.points, float(lat), float(lng), float(alt)]

    def lat_lngs(self) -> list[list[float]]:
        """The points as ``[lat, lng]`` pairs, the form of ``Polyline.points``."""
        return [[self.points[i], self.points[i + 1]] for i in range(0, len(self.points), 3)]

    def __repr__(self) -> str:
        return f"LineString({len(self.points) // 3} points)"


class _Collection:
    """A list of geometries of one type with the 1.x push, add and remove methods."""

    _item: type
    _what: str

    def __init__(self, items: Iterable[Any] = ()) -> None:
        self._items: list[Any] = []
        self._add(items)

    def _add(self, items: Iterable[Any]) -> None:
        for item in items:
            if not isinstance(item, self._item):
                raise TypeError(f"expects {self._item.__name__} instances, got {type(item).__name__}")
            if any(item is known for known in self._items):
                raise ValueError(f"this {self._what} is already there: {item!r}")
            self._items.append(item)

    def _remove(self, item: Any) -> None:
        if not any(item is known for known in self._items):
            raise ValueError(f"this {self._what} is not there: {item!r}")
        self._items = [known for known in self._items if known is not item]


class MultiLineString(_Collection):
    """A collection of line strings, as 1.x had it. ``to_objects()`` makes one ``Polyline`` for each line.

    Parameters
    ----------
    lines : list of LineString
    """

    _item = LineString
    _what = "line"

    def __init__(self, lines: Iterable[LineString] = ()) -> None:
        _deprecated("MultiLineString", "add one Polyline for each line instead")
        super().__init__(lines)

    @property
    def lines(self) -> list[LineString]:
        return list(self._items)

    def push_line(self, line: LineString) -> None:
        self._add([line])

    def add_lines(self, line_list: Iterable[LineString]) -> None:
        self._add(line_list)

    def remove_line(self, line: LineString) -> None:
        self._remove(line)

    def to_objects(self, style: dict | None = None) -> "list[Polyline]":
        """One ``Polyline`` for each line, with ``style``: add them with ``map.add_object(...)``."""
        from .objects import Polyline

        return [Polyline(object=line, style=dict(style or {})) for line in self._items]


class GeoPolygon(_Collection):
    """A polygon geometry: an exterior ring and zero or more holes, as 1.x had it.

    Parameters
    ----------
    linestring : LineString
        The exterior ring.
    holes : list of LineString
        The interior rings.
    """

    _item = LineString
    _what = "hole"

    def __init__(self, linestring: LineString, holes: Iterable[LineString] = ()) -> None:
        _deprecated("GeoPolygon", "use Polygon(points=..., holes=...) instead")
        super().__init__(holes)
        self.set_exterior(linestring)

    @property
    def holes(self) -> list[LineString]:
        return list(self._items)

    def set_exterior(self, line: LineString) -> None:
        if not isinstance(line, LineString):
            raise TypeError("the exterior ring must be a LineString")
        self.linestring = line

    def push_hole(self, hole: LineString) -> None:
        self._add([hole])

    def add_holes(self, hole_list: Iterable[LineString]) -> None:
        self._add(hole_list)

    def remove_hole(self, hole: LineString) -> None:
        self._remove(hole)


class GeoMultiPolygon(_Collection):
    """A collection of polygon geometries, as 1.x had it. ``to_objects()`` makes one ``Polygon`` for each.

    Parameters
    ----------
    polygons : list of GeoPolygon
    """

    _item = GeoPolygon
    _what = "polygon"

    def __init__(self, polygons: Iterable[GeoPolygon] = ()) -> None:
        _deprecated("GeoMultiPolygon", "add one Polygon for each polygon instead")
        super().__init__(polygons)

    @property
    def polygons(self) -> list[GeoPolygon]:
        return list(self._items)

    def push_polygon(self, polygon: GeoPolygon) -> None:
        self._add([polygon])

    def add_polygons(self, polygon_list: Iterable[GeoPolygon]) -> None:
        self._add(polygon_list)

    def remove_polygon(self, polygon: GeoPolygon) -> None:
        self._remove(polygon)

    def to_objects(self, style: dict | None = None) -> "list[Polygon]":
        """One ``Polygon`` for each polygon, holes included, with ``style``: add them with ``map.add_object(...)``."""
        from .objects import Polygon

        return [Polygon(object=polygon, style=dict(style or {})) for polygon in self._items]


def line_points(geometry: Any) -> list[list[float]]:
    """The ``[lat, lng]`` points of the ``object=`` of a ``Polyline``: a ``LineString`` or a one-line ``WKT``."""
    if isinstance(geometry, LineString):
        return geometry.lat_lngs()
    if isinstance(geometry, MultiLineString):
        raise TypeError("a Polyline draws one line: use MultiLineString.to_objects() for one Polyline per line")
    return _one_wkt_part(geometry, "line", "Polyline")


def polygon_rings(geometry: Any) -> tuple[list[list[float]], list[list[list[float]]]]:
    """The exterior and the holes of the ``object=`` of a ``Polygon``: a ``GeoPolygon``, a ``LineString`` (the ring
    alone) or a one-polygon ``WKT``."""
    if isinstance(geometry, GeoPolygon):
        return geometry.linestring.lat_lngs(), [hole.lat_lngs() for hole in geometry.holes]
    if isinstance(geometry, LineString):
        return geometry.lat_lngs(), []
    if isinstance(geometry, GeoMultiPolygon):
        raise TypeError("a Polygon draws one polygon: use GeoMultiPolygon.to_objects() for one Polygon each")
    rings = _one_wkt_part(geometry, "polygon", "Polygon")
    return rings[0], rings[1:]


def _one_wkt_part(geometry: Any, kind: str, target: str) -> list:
    from ._wkt import parse_wkt
    from .objects import WKT

    if not isinstance(geometry, WKT):
        raise TypeError(f"{target}(object=...) expects a geometry, got {type(geometry).__name__}")
    parts = parse_wkt(geometry.data)
    if len(parts) != 1 or parts[0][0] != kind:
        raise ValueError(f"{target}(object=WKT(...)) needs a WKT with exactly one {kind}: add the WKT itself instead")
    return parts[0][1]
