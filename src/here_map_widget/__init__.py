# Copyright (C) 2019-2024 HERE Europe B.V.
# SPDX-License-Identifier: MIT

"""HERE Map Widget for Jupyter.

Use HERE Maps API for JavaScript in your Jupyter notebooks via anywidget.
"""

from .__about__ import __version__
from .auth import Credentials
from .configs import DefaultLayerNames
from .contrib import to_geojson
from .credentials import CredentialsLoader
from .draw import DrawControl
from .geometry import GeoMultiPolygon, GeoPolygon, LineString, MultiLineString
from .heatmap import Heatmap
from .layers import IML, Bbox, GeoJSONSource, Layer, MarkerCluster, Overlay, WidgetControl
from .map import Map
from .measurement import MeasurementWorkflow
from .objects import (
    WKT,
    Circle,
    Group,
    Icon,
    InfoBubble,
    Marker,
    Point,
    Polygon,
    Polyline,
    Rectangle,
)
from .styling import Choropleth, LayerOptions, Style, build_color_stops
from .tile_layer import TileLayer

__all__ = [
    "IML",
    "WKT",
    "Bbox",
    "Choropleth",
    "Circle",
    "Credentials",
    "CredentialsLoader",
    "DefaultLayerNames",
    "DrawControl",
    "GeoJSONSource",
    "GeoMultiPolygon",
    "GeoPolygon",
    "Group",
    "Heatmap",
    "Icon",
    "InfoBubble",
    "Layer",
    "LayerOptions",
    "LineString",
    "Map",
    "Marker",
    "MarkerCluster",
    "MeasurementWorkflow",
    "MultiLineString",
    "Overlay",
    "Point",
    "Polygon",
    "Polyline",
    "Rectangle",
    "Style",
    "TileLayer",
    "WidgetControl",
    "__version__",
    "build_color_stops",
    "to_geojson",
]
