###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""HERE map object model classes."""

from collections.abc import Sequence
from typing import TYPE_CHECKING

import traitlets

from ._traits import LatLngs
from ._wkt import parse_wkt
from .geometry import line_points, polygon_rings
from .icon import Icon  # noqa: F401  (here_map_widget.objects.Icon, as before)
from .types import LatLng

if TYPE_CHECKING:
    from .map import Map


class MapObject(traitlets.HasTraits):
    pass


class _Extruded(MapObject):
    """``extrusion`` and ``elevation`` in meters, for the shapes that have them (polygon, rectangle, circle): the
    shape is drawn as a block ``extrusion`` meters high, standing ``elevation`` meters above the ground. Seen on a
    tilted map. Each is 0 or more, and together at most 2047 m, the SDK's limit."""

    MAX_HEIGHT = 2047.0
    extrusion = traitlets.Float(0.0)
    elevation = traitlets.Float(0.0)

    @traitlets.validate("extrusion", "elevation")
    def _validate_height(self, proposal: dict) -> float:
        value = float(proposal["value"])
        other = self.elevation if proposal["trait"].name == "extrusion" else self.extrusion
        if value < 0 or value + other > self.MAX_HEIGHT:
            raise traitlets.TraitError(
                f"{proposal['trait'].name} must be 0 or more, and extrusion + elevation at most {self.MAX_HEIGHT:g} m"
            )
        return value


class Marker(MapObject):
    """A map marker to be added to a Map via ``map.add_object(marker)``.

    Parameters
    ----------
    lat : float
        Latitude of the marker.
    lng : float
        Longitude of the marker.
    data : str
        Optional arbitrary data associated with the marker.
    draggable : bool
        Whether the marker can be dragged. Dropping it applies the new
        position to ``lat``/``lng`` (see ``Map.on_interaction``'s
        ``"dragend"`` event) -- position isn't synced continuously while
        still being dragged, only once dropped.
    icon : str | Icon
        URL/SVG marker icon content. ``Icon(bitmap=...)`` is also accepted for
        migration compatibility and converted to its bitmap string.
    info : str | InfoBubble
        Popup content for this marker -- see ``show_bubble``. Either a plain
        HTML string or an ``InfoBubble`` instance (position is ignored, the
        bubble is anchored to the marker's position). Mirrors legacy's simplified
        ``Marker(info=...)``.
    evt_type : str
        Which interaction on this marker opens the popup, when ``show_bubble``
        is set -- any event name the SDK fires per-object (``"tap"`` (default),
        ``"pointerenter"`` for hover, ...). Passed straight through to
        ``object.addEventListener``, unvalidated, the same as legacy did.
    show_bubble : bool
        Whether ``info`` opens as a popup on ``evt_type``. Opening a new one
        closes whichever this ``Map`` last opened -- unlike legacy, which
        left every previously opened bubble on screen indefinitely.
    """

    lat = traitlets.Float(0.0)
    lng = traitlets.Float(0.0)
    data = traitlets.Unicode("")
    draggable = traitlets.Bool(False)
    icon = traitlets.Unicode("")
    icon_height = traitlets.Float(default_value=None, allow_none=True)
    icon_width = traitlets.Float(default_value=None, allow_none=True)
    icon_anchor = traitlets.Dict(default_value=None, allow_none=True)
    info = traitlets.Unicode("")
    evt_type = traitlets.Unicode("tap")
    show_bubble = traitlets.Bool(False)

    def __init__(self, lat: float = 0.0, lng: float = 0.0, **kwargs) -> None:
        icon = kwargs.get("icon")
        if icon is not None and hasattr(icon, "bitmap"):
            kwargs["icon"] = str(icon.bitmap)
            if hasattr(icon, "height"):
                kwargs["icon_height"] = icon.height
            if hasattr(icon, "width"):
                kwargs["icon_width"] = icon.width
            if hasattr(icon, "anchor"):
                kwargs["icon_anchor"] = icon.anchor
        info = kwargs.get("info")
        if info is not None and hasattr(info, "content"):
            kwargs["info"] = info.content
        super().__init__(lat=lat, lng=lng, **kwargs)


class Polyline(MapObject):
    """A polyline to be added to a Map via ``map.add_object(polyline)``.

    Parameters
    ----------
    points : list of [lat, lng]
        The line's vertices, in order.
    style : dict
        Style overrides, e.g. ``strokeColor``, ``lineWidth``.
    object : LineString or WKT, optional
        Instead of ``points``, as in 1.x: the points are copied from this geometry.
    """

    points = LatLngs()
    style = traitlets.Dict(default_value={})

    def __init__(self, points: Sequence[LatLng] | None = None, object: object = None, **kwargs) -> None:
        if object is not None:
            if points is not None:
                raise TypeError("give either points or object, not both")
            points = line_points(object)
        super().__init__(points=list(points or []), **kwargs)


class Polygon(_Extruded):
    """A polygon to be added to a Map via ``map.add_object(polygon)``.

    Parameters
    ----------
    points : list of [lat, lng]
        The polygon's ring vertices, in order.
    holes : list of lists of [lat, lng]
        Rings cut out of the polygon, each a list of vertices like ``points``.
    object : GeoPolygon, LineString or WKT, optional
        Instead of ``points`` and ``holes``, as in 1.x: they are copied from this geometry.
    style : dict
        Style overrides, e.g. ``strokeColor``, ``lineWidth``, ``fillColor``,
        ``fillOpacity``.
    extrusion, elevation : float
        Height and height above the ground in meters, for a 3D block on a tilted map (0: flat).
    """

    points = LatLngs()
    holes = traitlets.List(LatLngs(), default_value=[])
    style = traitlets.Dict(default_value={})

    def __init__(
        self,
        points: Sequence[LatLng] | None = None,
        holes: Sequence[Sequence[LatLng]] | None = None,
        object: object = None,
        **kwargs,
    ) -> None:
        if object is not None:
            if points is not None or holes is not None:
                raise TypeError("give either points and holes, or object, not both")
            points, holes = polygon_rings(object)
        super().__init__(points=list(points or []), holes=[list(hole) for hole in (holes or [])], **kwargs)


class Rectangle(_Extruded):
    """A rectangle to be added to a Map via ``map.add_object(rectangle)``.

    Parameters
    ----------
    bounds : [[south, west], [north, east]]
        The rectangle's bounding box.
    bbox : Bbox, optional
        Instead of ``bounds``, as in 1.x.
    style : dict
        Style overrides, e.g. ``strokeColor``, ``lineWidth``, ``fillColor``,
        ``fillOpacity``.
    extrusion, elevation : float
        Height and height above the ground in meters, for a 3D block on a tilted map (0: flat).
    """

    bounds = LatLngs(counts=(0, 2))
    style = traitlets.Dict(default_value={})

    def __init__(self, bounds: tuple[LatLng, LatLng] | None = None, bbox: object = None, **kwargs) -> None:
        if bbox is not None:  # 1.x: a Bbox
            if bounds is not None:
                raise TypeError("give either bounds or bbox, not both")
            bounds = ((bbox.bottom, bbox.left), (bbox.top, bbox.right))
        if bounds is not None:
            (south, west), (north, east) = bounds
            bounds = [[float(south), float(west)], [float(north), float(east)]]
        else:
            bounds = []
        super().__init__(bounds=bounds, **kwargs)


class Circle(_Extruded):
    """A circle to be added to a Map via ``map.add_object(circle)``.

    Parameters
    ----------
    center : [lat, lng]
        The circle's center.
    radius : float
        The circle's radius, in meters.
    style : dict
        Style overrides, e.g. ``strokeColor``, ``lineWidth``, ``fillColor``,
        ``fillOpacity``.
    extrusion, elevation : float
        Height and height above the ground in meters, for a 3D block on a tilted map (0: flat).
    """

    center = traitlets.List(traitlets.Float(), default_value=[0.0, 0.0], minlen=2, maxlen=2)
    radius = traitlets.Float(1000.0)
    style = traitlets.Dict(default_value={})

    def __init__(self, center: LatLng = (0.0, 0.0), radius: float = 1000.0, **kwargs) -> None:
        super().__init__(center=[float(center[0]), float(center[1])], radius=float(radius), **kwargs)


class Group(MapObject):
    """A container for grouping multiple map objects.

    Add it to a Map via ``map.add_object(group)``. Objects within the group
    are added to and removed from the map as a unit.

    Parameters
    ----------
    volatility : bool
        Accepted for code written for 1.x, where it was the SDK's hint that
        the group changes often. It has no effect: the objects of a group are
        drawn as separate map objects. To add or remove many objects at once,
        give a list to ``Map.add_object``/``Map.remove_object``: a list is sent
        in one update per kind of object.
    """

    volatility = traitlets.Bool(False)
    _objects = traitlets.List(default_value=[])

    def __init__(self, volatility: bool = False, **kwargs) -> None:
        super().__init__(volatility=volatility, **kwargs)
        self._objects_list: list[MapObject] = []
        self._map: Map | None = None

    def add_object(self, obj: "MapObject | Sequence[MapObject]") -> None:
        """Add one or more map objects to the group.

        Parameters
        ----------
        obj : MapObject or Sequence[MapObject]
            Single object or sequence of objects to add
            (Marker, Polyline, Polygon, Circle, Rectangle, or another Group).
        """
        objects = obj if isinstance(obj, (list, tuple)) else [obj]
        for o in objects:
            if not isinstance(o, MapObject):
                raise TypeError(f"add_object expects a MapObject instance, got {type(o).__name__}")
            if o in self._objects_list:  # once in a group, as on a map
                continue
            self._objects_list.append(o)
            if self._map is not None:
                self._map.add_object(o)

    def remove_object(self, obj: "MapObject | Sequence[MapObject]") -> None:
        """Remove one or more map objects from the group.

        Parameters
        ----------
        obj : MapObject or Sequence[MapObject]
            Single object or sequence of objects to remove.
        """
        # Normalize to sequence for unified handling
        if isinstance(obj, (list, tuple)):
            objects = obj
        else:
            objects = [obj]

        for o in objects:
            try:
                self._objects_list.remove(o)
                if self._map is not None:
                    self._map.remove_object(o)
            except ValueError:
                raise ValueError("Object not found in group")

    def objects(self) -> list[MapObject]:
        """Return a copy of the objects in this group."""
        return list(self._objects_list)


class WKT(Group):
    """A WKT (Well-Known Text) geometry, drawn on the map with ``map.add_object(wkt)``.

    The geometry becomes the map objects that draw it: a ``Marker`` for each point, a ``Polyline`` for each line and
    a ``Polygon`` (with its holes) for each polygon. ``WKT`` is a ``Group`` of them: ``map.remove_object(wkt)``
    takes them all away, and ``objects()`` returns them. Setting ``data`` or ``style`` redraws them.

    Parameters
    ----------
    data : str
        A WKT geometry: ``POINT``, ``LINESTRING``, ``POLYGON``, their ``MULTI`` forms or a ``GEOMETRYCOLLECTION``,
        e.g. ``"POINT (7.7510 48.5818)"``. Coordinates are longitude then latitude, as WKT has them; Z and M values
        are ignored. An EWKT ``SRID=4326;`` prefix is accepted. A ``ValueError`` is raised for anything else.
    style : dict
        The style of its lines and polygons (``strokeColor``, ``lineWidth``, ``fillColor``, ...).

    Examples
    --------
    >>> m.add_object(WKT("POLYGON ((13.39 52.51, 13.41 52.51, 13.41 52.53, 13.39 52.53, 13.39 52.51))"))
    """

    data = traitlets.Unicode("")
    style = traitlets.Dict(default_value={})

    def __init__(self, data: str = "", style: dict | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.style = dict(style or {})
        self.data = data
        self._objects_list = self._build()
        self.observe(self._redraw, names=["data", "style"])

    @traitlets.validate("data")
    def _validate_data(self, proposal: dict) -> str:
        parse_wkt(proposal["value"])  # raises ValueError
        return proposal["value"]

    def _build(self) -> list[MapObject]:
        objects: list[MapObject] = []
        for kind, value in parse_wkt(self.data):
            if kind == "point":
                objects.append(Marker(lat=value[0], lng=value[1]))
            elif kind == "line":
                objects.append(Polyline(value, style=dict(self.style)))
            else:
                objects.append(Polygon(value[0], holes=value[1:], style=dict(self.style)))
        return objects

    def _redraw(self, _change: dict | None = None) -> None:
        if self._map is not None and self._objects_list:
            self._map.remove_object(list(self._objects_list))
        self._objects_list = self._build()
        if self._map is not None and self._objects_list:
            self._map.add_object(list(self._objects_list))


class Point:
    """A geographic point location.

    Simple helper for representing a latitude/longitude coordinate pair.

    Parameters
    ----------
    lat : float
        Latitude of the point.
    lng : float
        Longitude of the point.
    """

    def __init__(self, lat: float, lng: float) -> None:
        self.lat = lat
        self.lng = lng

    def __repr__(self) -> str:
        return f"Point(lat={self.lat}, lng={self.lng})"


class InfoBubble(traitlets.HasTraits):
    """An information bubble: HTML content in a popup at a place on the map.

    Show it with ``map.add_bubble(bubble)`` and take it away with ``map.remove_bubble(bubble)``; closing it with its
    close button takes it away too. A map shows any number of them, and changing ``lat``, ``lng``, ``position`` or
    ``content`` of a bubble on the map updates it. An ``InfoBubble`` can also be given to ``Marker(info=...)``, which
    uses its content only.

    Parameters
    ----------
    position : Point or (lat, lng)
        Where the bubble points to.
    content : str
        HTML content of the bubble.

    Examples
    --------
    >>> from here_map_widget import InfoBubble, Point
    >>> bubble = InfoBubble(position=Point(lat=52.5163, lng=13.3777), content="<b>Brandenburg Gate</b>")
    >>> m.add_bubble(bubble)
    """

    lat = traitlets.Float(0.0)
    lng = traitlets.Float(0.0)
    content = traitlets.Unicode("")

    def __init__(self, position: "Point | LatLng" = (0.0, 0.0), content: str = "", **kwargs) -> None:
        super().__init__(content=content, **kwargs)
        self.position = position

    @property
    def position(self) -> Point:
        return Point(lat=self.lat, lng=self.lng)

    @position.setter
    def position(self, value: "Point | LatLng") -> None:
        lat, lng = (value.lat, value.lng) if isinstance(value, Point) else value
        with self.hold_trait_notifications():
            self.lat, self.lng = float(lat), float(lng)

    def __repr__(self) -> str:
        return f"InfoBubble(position={self.position}, content={self.content[:30]}...)"
