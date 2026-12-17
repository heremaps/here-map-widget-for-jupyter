###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""`DrawControl`: a toolbar on the map to draw markers, lines, polygons, rectangles and circles, and to edit shapes."""

from collections.abc import Callable
from typing import Any

import traitlets

from .objects import Circle, MapObject, Marker, Polygon, Polyline, Rectangle

TOOLS = ("marker", "polyline", "polygon", "rectangle", "circle", "edit")
# The kinds of shape the edit tool reshapes, and their map object classes.
EDITABLE = {"polyline": Polyline, "polygon": Polygon, "rectangle": Rectangle, "circle": Circle}
DEFAULT_STYLE = {"strokeColor": "#1d4ed8", "lineWidth": 3, "fillColor": "rgba(29, 78, 216, 0.25)"}


class DrawControl(traitlets.HasTraits):
    """A toolbar on the map to draw markers, lines, polygons, rectangles and circles, and to edit shapes.

    Add it with ``map.add_control(draw_control)``. Each shape drawn becomes a real map object (``Marker``,
    ``Polyline``, ``Polygon``, ``Rectangle`` or ``Circle``) on the map, the same as one added with
    ``map.add_object(...)``: its traits can be read and changed, and ``map.remove_object(shape)`` takes it away.

    How to draw, once a tool of the toolbar is picked (pick it again, or press Escape, to stop):

    - marker: click where it goes;
    - polyline, polygon: click each point, double-click the last one;
    - rectangle: drag from one corner to the other;
    - circle: drag from the center outwards;
    - edit: click a polyline, polygon, rectangle or circle on the map, then drag its handles (the vertices, the
      corners, or the center and the edge of a circle) to reshape it, or drag the shape itself to move it whole.
      Delete or Backspace removes it, Escape lets it go.

    Editing works on any of these shapes on the map, drawn or added with ``add_object``. An edit sets the traits of
    the shape (``points``, ``bounds``, ``center``, ``radius``); a deletion is ``map.remove_object(shape)``.

    Parameters
    ----------
    tools : list of str
        The tools of the toolbar, in order: any of ``"marker"``, ``"polyline"``, ``"polygon"``, ``"rectangle"``,
        ``"circle"`` and ``"edit"`` (all of them by default).
    style : dict
        The style of the lines, polygons, rectangles and circles drawn, with the same keys as their ``style``
        (``strokeColor``, ``lineWidth``, ``fillColor``, ...).
    alignment : str
        Where the toolbar sits, one of ``H.ui.LayoutAlignment``'s keys (``"LEFT_TOP"`` by default); see
        ``WidgetControl``.

    Examples
    --------
    >>> draw = DrawControl(tools=["polygon", "marker"])
    >>> draw.on_draw(lambda action, shape: print(action, shape))
    >>> m.add_control(draw)
    """

    tools = traitlets.List(traitlets.Unicode(), default_value=list(TOOLS))
    style = traitlets.Dict(default_value=DEFAULT_STYLE)
    alignment = traitlets.Unicode("LEFT_TOP")

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._draw_handlers: list[Callable[..., None]] = []

    @traitlets.validate("tools")
    def _validate_tools(self, proposal: dict) -> list:
        unknown = [tool for tool in proposal["value"] if tool not in TOOLS]
        if unknown:
            raise traitlets.TraitError(f"unknown drawing tool(s) {unknown}; the tools are {list(TOOLS)}")
        return proposal["value"]

    def on_draw(self, callback: Callable[..., None], remove: bool = False) -> None:
        """Call ``callback(action=..., shape=...)`` for each shape drawn, edited or deleted with the toolbar.

        ``action`` is ``"created"`` (``shape`` is the map object made, already on the map), ``"edited"`` (its traits
        already hold the new geometry) or ``"deleted"`` (it is already off the map). Pass ``remove=True`` to stop
        calling a callback.
        """
        if remove:
            if callback in self._draw_handlers:
                self._draw_handlers.remove(callback)
        elif callback not in self._draw_handlers:
            self._draw_handlers.append(callback)

    def _shape(self, content: dict) -> MapObject:
        """The map object for a ``draw_created`` message of the frontend.

        ``content["points"]`` holds ``[lat, lng]`` pairs: one for a marker or the center of a circle, the south-west
        and north-east corners for a rectangle, the vertices for a line or a polygon. A circle also has a
        ``radius`` in meters.
        """
        kind = content.get("shape")
        points = [(float(lat), float(lng)) for lat, lng in content.get("points") or []]
        style = dict(self.style)
        builders: dict[str, tuple[int, Callable[[], MapObject]]] = {
            "marker": (1, lambda: Marker(lat=points[0][0], lng=points[0][1])),
            "polyline": (2, lambda: Polyline(points=points, style=style)),
            "polygon": (3, lambda: Polygon(points=points, style=style)),
            "rectangle": (2, lambda: Rectangle(bounds=(points[0], points[1]), style=style)),
            "circle": (1, lambda: Circle(center=points[0], radius=float(content.get("radius", 0)), style=style)),
        }
        if kind not in builders:
            raise ValueError(f"unknown drawn shape {kind!r}")
        fewest, build = builders[kind]
        if len(points) < fewest:
            raise ValueError(f"a drawn {kind} needs at least {fewest} point(s), got {len(points)}")
        return build()

    def _notify(self, action: str, shape: MapObject) -> None:
        for callback in list(self._draw_handlers):
            callback(action=action, shape=shape)

    def _created(self, shape: MapObject) -> None:
        self._notify("created", shape)

    @staticmethod
    def _edit(shape: MapObject, content: dict) -> None:
        """Sets the geometry of a ``draw_edited`` message on ``shape``, the shape it names."""
        pairs = lambda key: [[float(lat), float(lng)] for lat, lng in content[key]]
        if isinstance(shape, (Polyline, Polygon)):
            fewest = 3 if isinstance(shape, Polygon) else 2
            points = pairs("points")
            if len(points) < fewest:
                raise ValueError(f"an edited {type(shape).__name__} needs at least {fewest} points, got {len(points)}")
            with shape.hold_trait_notifications():
                shape.points = points
                if isinstance(shape, Polygon) and "holes" in content:
                    shape.holes = [[[float(lat), float(lng)] for lat, lng in hole] for hole in content["holes"]]
        elif isinstance(shape, Rectangle):
            shape.bounds = pairs("bounds")
        else:
            with shape.hold_trait_notifications():
                shape.center = [float(content["center"][0]), float(content["center"][1])]
                shape.radius = float(content["radius"])

    def _data(self) -> dict:
        """What the frontend needs to show the toolbar and draw."""
        return {"id": id(self), "tools": list(self.tools), "style": dict(self.style), "alignment": self.alignment}
