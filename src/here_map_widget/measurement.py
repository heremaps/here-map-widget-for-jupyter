###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

import math

import ipywidgets
import traitlets

from . import WidgetControl
from .map import Map
from .objects import Marker, Polyline


class MeasurementWorkflow(traitlets.HasTraits):
    """Composable click/drag distance measurement workflow for ``Map``.

    Attach it to a map to collect click-picked points, render them as draggable
    markers and a polyline, and keep a running distance readout.
    """

    map = traitlets.Instance(Map)
    embed_ui = traitlets.Bool(True)
    ui_alignment = traitlets.Unicode("TOP_RIGHT")
    line_color = traitlets.Unicode("rgba(37, 99, 235, 0.9)")
    line_width = traitlets.Float(4.0)
    start_color = traitlets.Unicode("#16a34a")
    middle_color = traitlets.Unicode("#f59e0b")
    end_color = traitlets.Unicode("#dc2626")

    def __init__(self, map: Map, **kwargs) -> None:
        super().__init__(map=map, **kwargs)
        self._points: list[list[float]] = []
        self._markers: list[Marker] = []
        self._path = Polyline(points=[], style={"strokeColor": self.line_color, "lineWidth": self.line_width})
        self._attached = False
        self._distance_m = 0.0

        self.readout = ipywidgets.HTML("<b>Distance:</b> 0 m")
        self.hint = ipywidgets.HTML(
            '<span style="font-size: 12px; color: #555;">Click to add points, drag to refine.</span>'
        )
        self.reset_button = ipywidgets.Button(description="Reset")
        self.panel = ipywidgets.VBox([self.readout, self.hint, self.reset_button])
        self.panel.layout.width = "220px"
        self._control = WidgetControl(widget=self.panel, alignment=self.ui_alignment)

    @property
    def points(self) -> list[list[float]]:
        return [list(point) for point in self._points]

    @property
    def distance_m(self) -> float:
        return self._distance_m

    def attach(self) -> None:
        if self._attached:
            return
        self.map.add_object(self._path)
        if self.embed_ui:
            self.map.add_control(self._control)
        self.reset_button.on_click(self.clear)
        self.map.on_interaction(self._handle_event)
        self._attached = True

    def detach(self) -> None:
        if not self._attached:
            return
        self.map.on_interaction(self._handle_event, remove=True)
        self.reset_button.on_click(self.clear, remove=True)
        self.clear()
        self.map.remove_object(self._path)
        if self.embed_ui:
            self.map.remove_control(self._control)
        self._attached = False

    def clear(self, _=None) -> None:
        for marker in list(self._markers):
            self.map.remove_object(marker)
        self._markers.clear()
        self._points.clear()
        self._path.points = []
        self._distance_m = 0.0
        self.readout.value = "<b>Distance:</b> 0 m"

    def _handle_event(self, **event) -> None:
        event_type = event.get("type")
        if event_type == "click":
            self._add_point(*event["coordinates"])
        elif event_type == "dragend":
            self._sync_points_from_markers()

    def _add_point(self, lat: float, lng: float) -> None:
        point = [float(lat), float(lng)]
        marker = Marker(lat=point[0], lng=point[1], draggable=True, icon=self._marker_icon(self.start_color))
        self._points.append(point)
        self._markers.append(marker)
        self.map.add_object(marker)
        self._redraw()

    def _sync_points_from_markers(self) -> None:
        self._points[:] = [[marker.lat, marker.lng] for marker in self._markers]
        self._redraw()

    def _redraw(self) -> None:
        self._path.points = self._points
        self._refresh_icons()
        if len(self._points) < 2:
            self._distance_m = 0.0
            self.readout.value = "<b>Distance:</b> 0 m"
            return
        self._distance_m = sum(self._haversine_meters(a, b) for a, b in zip(self._points, self._points[1:]))
        if self._distance_m >= 1000:
            self.readout.value = f"<b>Distance:</b> {self._distance_m / 1000:.2f} km"
        else:
            self.readout.value = f"<b>Distance:</b> {self._distance_m:.0f} m"

    def _refresh_icons(self) -> None:
        if not self._markers:
            return
        if len(self._markers) == 1:
            self._markers[0].icon = self._marker_icon(self.start_color)
            return
        for index, marker in enumerate(self._markers):
            if index == 0:
                marker.icon = self._marker_icon(self.start_color)
            elif index == len(self._markers) - 1:
                marker.icon = self._marker_icon(self.end_color)
            else:
                marker.icon = self._marker_icon(self.middle_color)

    @staticmethod
    def _marker_icon(color: str) -> str:
        return (
            '<svg width="20" height="20" version="1.1" xmlns="http://www.w3.org/2000/svg">'
            f'<circle cx="10" cy="10" r="7" fill="white" stroke="{color}" stroke-width="4"/>'
            "</svg>"
        )

    @staticmethod
    def _haversine_meters(start: list[float], end: list[float]) -> float:
        lat1, lng1 = map(math.radians, start)
        lat2, lng2 = map(math.radians, end)
        dlat = lat2 - lat1
        dlng = lng2 - lng1
        h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
        return 2 * 6_371_000 * math.asin(math.sqrt(h))
