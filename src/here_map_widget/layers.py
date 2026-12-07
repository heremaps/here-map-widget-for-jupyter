###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

import anywidget
import traitlets

from .auth import Credentials
from .http import HTTPSession

if TYPE_CHECKING:
    from .map import Map


class Bbox:
    """Bounding box for georeferencing overlays.

    Parameters
    ----------
    top : float
        Northern latitude boundary.
    left : float
        Western longitude boundary.
    bottom : float
        Southern latitude boundary.
    right : float
        Eastern longitude boundary.
    """

    def __init__(self, top: float, left: float, bottom: float, right: float) -> None:
        self.top = float(top)
        self.left = float(left)
        self.bottom = float(bottom)
        self.right = float(right)

    def to_dict(self) -> dict:
        """Convert Bbox to dictionary for JSON serialization."""
        return {
            "top": self.top,
            "left": self.left,
            "bottom": self.bottom,
            "right": self.right,
        }

    def __repr__(self) -> str:
        return f"Bbox(top={self.top}, left={self.left}, bottom={self.bottom}, right={self.right})"


class Overlay(traitlets.HasTraits):
    """An image overlay layer for georeferenced imagery.

    Add it to a Map via ``map.add_layer(overlay)``.

    Parameters
    ----------
    bounding_box : Bbox
        The geographic bounding box for this overlay.
    bitmap : str
        URL of the image to overlay (PNG, JPEG, or similar).
    volatility : bool
        If True, multiple property mutations don't trigger individual redraws.
        Default False.
    """

    bounding_box = traitlets.Instance(Bbox, allow_none=True)
    bitmap = traitlets.Unicode("")
    min = traitlets.Float(float("inf"))
    max = traitlets.Float(float("inf"))
    opacity = traitlets.Float(1.0)
    visibility = traitlets.Bool(True)
    volatility = traitlets.Bool(False)

    def __init__(self, bounding_box: Bbox | None = None, bitmap: str = "", **kwargs) -> None:
        super().__init__(bounding_box=bounding_box, bitmap=bitmap, **kwargs)
        self._map: Map | None = None

    def set_bitmap(self, bitmap_url: str) -> None:
        """Update the overlay's image.

        Useful for animating overlays by swapping images.

        Parameters
        ----------
        bitmap_url : str
            URL of the new image to display.
        """
        self.bitmap = bitmap_url


class GeoJSONSource(traitlets.HasTraits):
    """A GeoJSON data source, rendered by one or more ``Layer`` instances.

    Parameters
    ----------
    data : dict
        A GeoJSON ``Feature`` or ``FeatureCollection``.
    """

    data = traitlets.Dict(default_value={})

    def __init__(self, data: dict | None = None, **kwargs) -> None:
        super().__init__(data=data or {}, **kwargs)


class Provider(traitlets.HasTraits):
    """Base class for map data providers (HeatMap, MarkerCluster, etc.).

    Providers render aggregated or processed data on the map.
    Add them to a Map via ``map.add_layer(provider)``.
    """


class Layer(traitlets.HasTraits):
    """A layer rendering a ``GeoJSONSource``'s features. Add it to a Map via
    ``map.add_layer(layer)``.

    ``Point``/``MultiPoint`` features render as circle markers, styled via
    ``point_style``; ``LineString``/``MultiLineString``/``Polygon``/
    ``MultiPolygon`` features render as lines/polygons, styled via ``style``.
    The inner rings of a polygon are drawn as holes, as the ``holes`` of a
    native ``Polygon`` are.

    Parameters
    ----------
    source : GeoJSONSource
        The data source this layer renders.
    point_style : dict
        Style overrides for point markers: ``fillColor``, ``fillOpacity``,
        ``strokeColor``, ``lineWidth``, ``radius``.
    style : dict
        Style overrides for lines/polygons: ``strokeColor``, ``lineWidth``,
        plus ``fillColor``/``fillOpacity`` for polygons -- the same keys
        ``Polyline``/``Polygon`` already use.
    hover_style : dict
        Optional style overrides applied while the pointer is over a feature.
        The feature's normal (including property-driven) style is restored on
        pointer leave.
    style_by : dict
        Property-driven overrides for lines and polygons. Keys are style keys
        and values are descriptors such as ``{"property": "height",
        "stops": [[0, "blue"], [100, "red"]]}``. Numeric values are
        interpolated continuously between stops.
    point_style_by : dict
        Property-driven overrides for point markers, using the same descriptor
        syntax (for example, ``{"radius": {"property": "population",
        "range": [3, 18]}}``).
    extrusion, elevation : number or dict
        Polygon height in meters and base elevation in meters. Either may be a
        number (the historical flat value) or a property descriptor using the
        ``style_by`` syntax.
    color_by, size_by : str or dict
        Convenience property descriptors. ``color_by`` drives ``fillColor`` and
        ``size_by`` drives point ``radius``; use ``style_by``/
        ``point_style_by`` for other style keys.
    extrusion_by, elevation_by : str or dict
        Convenience property descriptors for polygon height and base elevation.
    tooltip : str
        Name of a feature property to show in a small popup while the pointer
        is over a feature -- e.g. ``tooltip="height"``. Unlike ``hover_style``,
        this doesn't call the object's ``setStyle``/``setIcon``, so it doesn't
        retrigger the 3D renderer's extrusion phase-in animation (see
        ``hover_style``'s note below) -- it works the same on extruded
        polygons as on flat ones, lines, and points. Empty/missing values for
        a given feature are shown as-is (falsy values still open the popup).
    """

    source = traitlets.Instance(GeoJSONSource)
    point_style = traitlets.Dict(default_value={})
    style = traitlets.Dict(default_value={})
    hover_style = traitlets.Dict(default_value={})
    style_by = traitlets.Dict(default_value={})
    point_style_by = traitlets.Dict(default_value={})
    extrusion = traitlets.Any(default_value=0)
    elevation = traitlets.Any(default_value=0)
    color_by = traitlets.Any(default_value=None)
    size_by = traitlets.Any(default_value=None)
    extrusion_by = traitlets.Any(default_value=None)
    elevation_by = traitlets.Any(default_value=None)
    tooltip = traitlets.Unicode("")

    def __init__(self, source: GeoJSONSource, **kwargs) -> None:
        super().__init__(source=source, **kwargs)


class MarkerCluster(Provider):
    """Clusters many point markers into aggregated circles as you zoom, instead of
    rendering each one individually. Add it to a Map via ``map.add_layer(cluster)``.

    Ports legacy's ``MarkerCluster`` as a plain state object, the same reconciler pattern every other class in this
    module uses. The clusters are made by `supercluster <https://github.com/mapbox/supercluster>`_ (ISC, vendored in
    the widget) and drawn as markers: a cluster at one zoom level is made of the clusters of the next one, so zooming in
    a cluster splits into its own children, which move out of it, and zooming out they move into it. With
    ``clusterer="sdk"`` they are made by the SDK's ``H.clustering.Provider`` instead, which clusters each whole zoom
    level on its own grid, so the points regroup at each level. Unlike ``Marker``/``Polyline``/etc., this has no plural ``add_marker_clusters`` and no
    post-render one-off incremental command -- a map typically has a handful of clustering layers (each already
    covering many points internally), not hundreds of them.

    Parameters
    ----------
    data_points : list of dict
        Each dict is ``{"lat": ..., "lng": ..., "weight": ..., "data": ...}`` --
        ``weight`` (default 1) and ``data`` (an arbitrary associated payload,
        shown in a popup when ``show_bubble`` is set) are both optional.
    eps : float
        Cluster radius in screen pixels: points closer than about that are grouped into the same cluster.
    min_weight : int
        Minimum combined weight for a group of points to form a cluster instead
        of staying separate noise points.
    min_zoom, max_zoom : float
        Zoom range the layer is shown over. Outside it, the whole layer is hidden, clusters and single points
        alike: points do not appear unclustered there.
    show_bubble : bool
        Whether clicking a cluster/point opens a popup -- the cluster's total weight (its number of points when
        every weight is 1), or the point's own ``data``, depending on which was clicked.
    evt_type : str
        Which interaction opens the popup, when ``show_bubble`` is set. Passed
        straight through to the ``addEventListener`` of the SDK provider (or, with supercluster, of the clusters'
        ``H.map.Group``), unvalidated, the same as ``Marker.evt_type``.
    clusterer : str
        ``"supercluster"`` (default) or ``"sdk"``, the clusterer of the HERE Maps API for JavaScript.
    strategy : str
        With ``clusterer="sdk"``, the SDK clustering strategy: ``"dynamicgrid"`` (default), ``"fastgrid"`` or ``"grid"``. With
        ``"fastgrid"``, the SDK's own default, every cluster disappears for a moment each time the zoom crosses a
        whole level, then the new clusters appear; ``"dynamicgrid"`` replaces them without that gap.
    """

    data_points = traitlets.List(default_value=[])
    eps = traitlets.Float(32.0)
    min_weight = traitlets.Int(2)
    min_zoom = traitlets.Float(0.0)
    max_zoom = traitlets.Float(22.0)
    show_bubble = traitlets.Bool(False)
    evt_type = traitlets.Unicode("tap")
    clusterer = traitlets.Enum(("supercluster", "sdk"), default_value="supercluster")
    strategy = traitlets.Enum(("dynamicgrid", "fastgrid", "grid"), default_value="dynamicgrid")

    def __init__(self, data_points: Sequence[dict] | None = None, **kwargs) -> None:
        super().__init__(data_points=list(data_points or []), **kwargs)


class IML(Provider):
    """An Interactive Map Layer provider rendered from a HERE catalog/layer pair."""

    catalog_hrn = traitlets.Unicode("")
    layer_id = traitlets.Unicode("")
    stats_bbox = traitlets.List(default_value=[])
    _api_key = traitlets.Unicode("", help="API key used to fetch statistics").tag(sync=False)

    def __init__(
        self,
        catalog_hrn: str,
        layer_id: str,
        stats_bbox: Sequence[Sequence[float]] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(catalog_hrn=catalog_hrn, layer_id=layer_id, stats_bbox=list(stats_bbox or []), **kwargs)

    @property
    def statistics_bbox(self) -> list:
        """Cached statistics bbox returned by the HERE statistics API."""
        return self.stats_bbox

    def bbox_points(self) -> list[tuple[float, float]]:
        if len(self.stats_bbox) != 2:
            return []
        south_west, north_east = self.stats_bbox
        if not (
            isinstance(south_west, Sequence)
            and isinstance(north_east, Sequence)
            and len(south_west) == 2
            and len(north_east) == 2
        ):
            return []
        return [(float(south_west[0]), float(south_west[1])), (float(north_east[0]), float(north_east[1]))]

    @statistics_bbox.setter
    def statistics_bbox(self, value: Sequence[Sequence[float]] | None) -> None:
        self.stats_bbox = list(value or [])

    async def fetch_statistics(self, api_key: str) -> list[list[float]]:
        url = f"https://interactive.data.api.platform.here.com/interactive/v1/catalogs/{self.catalog_hrn}/layers/{self.layer_id}/statistics"

        async with (
            HTTPSession() as session,
            session.get(
                url,
                params={"apiKey": api_key},
                headers={"Cache-Control": "no-cache"},
            ) as response,
        ):
            response.raise_for_status()
            data = await response.json()

        bbox = data.get("bbox", {}).get("value")
        if not isinstance(bbox, list) or len(bbox) != 4:
            return []
        west, south, east, north = bbox
        values = [south, west, north, east]
        if not all(isinstance(v, (int, float)) for v in values):
            return []
        self.stats_bbox = [[float(south), float(west)], [float(north), float(east)]]
        return self.stats_bbox

    async def statistics(self, api_key: str | None = None) -> list[list[float]]:
        if api_key is None:
            api_key = self._api_key or Credentials().api_key
        if not api_key:
            return []
        if self.stats_bbox:
            return self.stats_bbox
        return await self.fetch_statistics(api_key)

    @classmethod
    async def from_hrn(cls, catalog_hrn: str, layer_id: str, api_key: str | None = None, **kwargs) -> "IML":
        provider = cls(catalog_hrn, layer_id, **kwargs)
        api_key = api_key or Credentials().api_key
        if api_key:
            provider._api_key = api_key
            await provider.statistics(api_key)
        return provider


class WidgetControl(traitlets.HasTraits):
    """Embeds an arbitrary ipywidget inside the map's own UI chrome.

    Add it to a Map via ``map.add_control(control)``. Unlike ``Marker``/
    ``Polyline``/``Layer``/etc. (plain state reconciled into HERE-native map
    objects), the wrapped ``widget`` is an independently-rendered ipywidget
    with its own live view and no HERE-native equivalent to reconcile it into.
    This is the one legacy class that genuinely deserves real widget composition,
    unlike everything else in the legacy ``Control``/``Layer``/``Provider``/
    ``Geometry`` family, which is a config-object concern.

    ``widget`` is an ``anywidget.WidgetTrait`` rather than a plain
    ``traitlets.Instance`` -- it validates anything ipywidgets-/anywidget-
    compatible (i.e. has a resolvable ``model_id``), and its own declared
    ``to_json`` (reused directly by ``Map._sync_controls``) is what turns a
    live widget into a wire-transmissible reference (``"anywidget:<model_id>"``)
    that the map's frontend resolves back into a real widget view via
    ``model.widget_manager`` -- the same primitive underlying every ipywidget
    composition, anywidget or classic.

    Parameters
    ----------
    widget : ipywidgets.DOMWidget or anywidget.AnyWidget, optional
        The widget to embed, e.g. an ``ipywidgets.Button()`` or ``VBox(...)``.
        May be left unset (``None``) and assigned later.
    alignment : str
        Corner/edge of the map to anchor to -- one of ``H.ui.LayoutAlignment``'s
        keys: ``"TOP_LEFT"``, ``"TOP_CENTER"``, ``"TOP_RIGHT"``, ``"LEFT_TOP"``,
        ``"LEFT_MIDDLE"``, ``"LEFT_BOTTOM"``, ``"RIGHT_TOP"``, ``"RIGHT_MIDDLE"``,
        ``"RIGHT_BOTTOM"`` (default), ``"BOTTOM_LEFT"``, ``"BOTTOM_CENTER"``,
        ``"BOTTOM_RIGHT"`` -- an unrecognized value falls back to
        ``"RIGHT_BOTTOM"`` on the frontend, with a console warning.
    transparent_bg : bool
        If ``True``, no background chrome is drawn around the widget -- just
        the widget itself.
    """

    widget = anywidget.WidgetTrait()
    alignment = traitlets.Unicode("RIGHT_BOTTOM")
    transparent_bg = traitlets.Bool(False)

    def __init__(self, widget: Any = None, **kwargs) -> None:
        super().__init__(widget=widget, **kwargs)
