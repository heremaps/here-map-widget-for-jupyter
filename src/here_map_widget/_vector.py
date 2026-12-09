###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################


"""Rendering GeoJSON, GeoPandas data and the layer-like providers through Map.add_layer."""

from typing import TYPE_CHECKING, Any

from ._polars import is_polars_frame
from .contrib import to_geojson
from .heatmap import Heatmap
from .layers import IML, GeoJSONSource, Layer, MarkerCluster, Overlay
from .objects import MapObject
from .styling import Choropleth, LayerOptions
from .tile_layer import TileLayer

if TYPE_CHECKING:
    from collections.abc import Callable


class VectorFeature:
    """Rendering GeoJSON, GeoPandas data and the layer-like providers through Map.add_layer."""

    # What this feature needs from Map. Map declares each of them; tests/test_feature_contracts.py checks
    # that every `self.x` used below is listed here, and that Map really has it.
    _HEATMAP_TRAITS: tuple[str, ...]
    _IML_TRAITS: tuple[str, ...]
    _MARKER_CLUSTER_TRAITS: tuple[str, ...]
    _OVERLAY_TRAITS: tuple[str, ...]
    _TILE_LAYER_TRAITS: tuple[str, ...]
    _heatmaps: "list[Heatmap]"
    _iml_providers: "list[IML]"
    _marker_clusters: "list[MarkerCluster]"
    _overlays: "list[Overlay]"
    _tile_layers: "list[TileLayer]"
    api_key: str
    overlay_layers: list[str]
    _add: "Callable[..., Any]"  # defined by LayerStateFeature
    _auto_fit: "Callable[..., Any]"  # defined by ViewFeature
    _mark_auto_fit_stale: "Callable[..., Any]"  # defined by ViewFeature
    _sync_heatmaps: "Callable[..., Any]"  # defined by LayerStateFeature
    _sync_iml: "Callable[..., Any]"  # defined by LayerStateFeature
    _sync_marker_clusters: "Callable[..., Any]"  # defined by LayerStateFeature
    _sync_overlays: "Callable[..., Any]"  # defined by LayerStateFeature
    _sync_tile_layers: "Callable[..., Any]"  # defined by LayerStateFeature

    def add_geojson(
        self,
        data: dict,
        style: dict | None = None,
        *,
        style_by: dict | None = None,
        extrusion: Any = 0,
        tooltip: str = "",
        options: "LayerOptions | dict | None" = None,
    ) -> "Layer":
        """Add GeoJSON data to the map as a layer whose ``style`` styles the points.

        Every geometry type is drawn: ``style`` goes to the points (circle markers, as ``point_style`` of
        ``add_vector``), and lines and polygons get the default style. ``add_vector`` styles them too.
        A convenience wrapper around GeoJSONSource/Layer for the common case of
        a single styled layer. Construct them directly instead for more
        control, e.g. reusing one source across multiple layers.

        Returns the created Layer, so it can be styled further, removed via
        ``remove_layer``, or have its data replaced via ``layer.source.data = ...``.
        ``options`` (a ``LayerOptions`` or a dict with the same keys) holds the less common ones: ``hover_style``,
        ``point_style_by``, ``elevation``, ``color_by``, ``size_by``, ``extrusion_by`` and ``elevation_by``.
        """
        layer = Layer(
            GeoJSONSource(data=data),
            point_style=style or {},
            style_by=style_by or {},
            extrusion=extrusion,
            tooltip=tooltip,
            **LayerOptions.coerce(options).layer_kwargs(),
        )
        self._add(layer)
        return layer

    def add_vector(
        self,
        data: dict,
        style: dict | None = None,
        point_style: dict | None = None,
        *,
        style_by: dict | None = None,
        extrusion: Any = 0,
        tooltip: str = "",
        options: "LayerOptions | dict | None" = None,
    ) -> "Layer":
        """Add GeoJSON data of any geometry type to the map as a styled layer.

        As with ``add_geojson``, every geometry type is drawn; here each has its
        own style: ``Point``/``MultiPoint`` as circle markers (styled via
        ``point_style``, same keys as ``add_geojson``'s ``style``), and
        ``LineString``/``MultiLineString``/``Polygon``/``MultiPolygon`` as
        lines/polygons (styled via ``style``: ``strokeColor``, ``lineWidth``,
        plus ``fillColor``/``fillOpacity`` for polygons -- the same keys
        ``Polyline``/``Polygon`` already use). The holes of a polygon (its rings
        after the first) are drawn as holes, as for ``Polygon(holes=...)``.

        Returns the created Layer, so it can be styled further, removed via
        ``remove_layer``, or have its data replaced via ``layer.source.data = ...``.
        ``options`` (a ``LayerOptions`` or a dict with the same keys) holds the less common ones: ``hover_style``,
        ``point_style_by``, ``elevation``, ``color_by``, ``size_by``, ``extrusion_by`` and ``elevation_by``.
        """
        layer = Layer(
            GeoJSONSource(data=data),
            style=style or {},
            point_style=point_style or {},
            style_by=style_by or {},
            extrusion=extrusion,
            tooltip=tooltip,
            **LayerOptions.coerce(options).layer_kwargs(),
        )
        self._add(layer)
        return layer

    def add_layer(
        self,
        geo_obj: Any,
        style: dict | None = None,
        point_style: dict | None = None,
        *,
        style_by: dict | None = None,
        extrusion: Any = 0,
        tooltip: str = "",
        options: "LayerOptions | dict | None" = None,
    ) -> "Layer | list[Layer] | Overlay | TileLayer | MarkerCluster | IML | Heatmap":
        """Add data, overlays, or providers as layers.

        Can accept:
        - Named overlay layer string, e.g. ``"hybrid.day.vector"`` → added to overlay_layers
        - GeoJSON/GeoPandas/Shapely data → rendered as a ``Layer`` with styling
        - ``Overlay`` instances (image overlays)
        - ``TileLayer`` instances (raster tiles from an XYZ or WMTS server, over the base layer)
        - ``Choropleth`` instances (thematic maps)
        - ``Provider`` instances (``MarkerCluster``, ``IML``, ``Heatmap``) → rendered as providers

        Layers are data-driven visualizations optimized for datasets. Use for:
        - Large datasets (hundreds to millions of features)
        - Statistical/analytical visualization (heatmaps, choropleths, proportional symbols)
        - Data that changes as a unit (replace the whole dataset rather than edit features)

        Providers aggregate or process map data. Use for:
        - Point clustering (``MarkerCluster``)
        - Density-based visualization (``Heatmap``)

        Returns a ``Layer`` object (or list of layers for batch input), ``Overlay``,
        or ``Provider`` depending on input. Individual features in a layer are not
        separately mutable; to edit individual geometries, use object-oriented methods
        (``add_object`` / ``add_objects``) instead.

        ``geo_obj`` may be a string (overlay layer name), GeoJSON dict, any object
        implementing the ``__geo_interface__`` protocol (a GeoPandas ``GeoDataFrame``/
        ``GeoSeries`` or a Shapely geometry, for example), a polars ``DataFrame`` or ``LazyFrame`` (a WKB or WKT
        column named ``geometry``, ``geom``, ``wkb`` or ``wkt``, or ``lat`` and ``lng`` columns; the other columns
        become the feature properties), a ``Layer`` (returned as it
        is, styled by its own traits), a ``Provider`` instance, or sequences of these.

        HERE map objects such as ``Circle``/``Polyline``/``Polygon``/
        ``Rectangle`` are intentionally not accepted here: use
        ``add_object(...)`` / ``add_objects(...)`` for live mutable object
        rendering instead.

        ``style``, ``point_style``, ``style_by``, ``extrusion`` and ``tooltip`` style the data. The less common
        options (``hover_style``, ``point_style_by``, ``elevation``, ``color_by``, ``size_by``, ``extrusion_by``,
        ``elevation_by``) go in ``options``, a ``LayerOptions`` or a dict with the same keys.

        Examples
        --------
        Add an overlay layer by name:

        >>> m.add_layer("hybrid.day.vector")
        >>> m.add_layer("hybrid.day.traffic")

        Add GeoJSON or GeoPandas data:

        >>> m.add_layer(geojson_dict, style={"strokeColor": "blue"})
        >>> m.add_layer(geopandas_gdf, style={"fillColor": "red"})

        Highlight a feature while the pointer is over it:

        >>> m.add_layer(geojson_dict, options=LayerOptions(hover_style={"fillColor": "#fbbf24"}))
        """
        # What is given decides which handler takes it. A string comes first: it is a name, not data.
        for kind, add in (
            (str, self._add_overlay_layer_name),
            (Layer, self._add_layer_instance),
            ((MarkerCluster, IML, Heatmap), self._add_provider),
            (Overlay, self._add_image_overlay),
            (TileLayer, self._add_tile_layer),
        ):
            if isinstance(geo_obj, kind):
                return add(geo_obj)
        styling = {
            "style": style,
            "point_style": point_style,
            "style_by": style_by,
            "extrusion": extrusion,
            "tooltip": tooltip,
            "options": options,
        }
        if isinstance(geo_obj, Choropleth):
            return self._add_choropleth(geo_obj, **styling)
        if isinstance(geo_obj, (list, tuple)):
            return self._add_sequence(geo_obj, **styling)
        if isinstance(geo_obj, MapObject):
            raise TypeError(
                f"add_layer does not accept {type(geo_obj).__name__}; use add_object(...) for HERE map objects"
            )
        return self.add_vector(to_geojson(geo_obj), **styling)

    def _add_layer_instance(self, layer: Layer) -> Layer:
        """A ``Layer`` made by hand (``Layer(GeoJSONSource(...), style=...)``): added as it is, once."""
        self._add(layer)
        return layer

    def _add_overlay_layer_name(self, name: str) -> None:
        """A named layer of the SDK (``"hybrid.day.traffic"``), shown over the base layer."""
        if name not in self.overlay_layers:
            self.overlay_layers = [*self.overlay_layers, name]

    def _add_provider(self, provider: "MarkerCluster | IML | Heatmap") -> "MarkerCluster | IML | Heatmap":
        """A provider is added once: giving the same one again changes nothing."""
        provider._map = self
        if isinstance(provider, MarkerCluster):
            self._add_marker_cluster(provider)
        elif isinstance(provider, IML):
            self._add_iml(provider)
        else:
            self._add_heatmap(provider)
        return provider

    def _add_marker_cluster(self, cluster: MarkerCluster) -> None:
        if cluster in self._marker_clusters:
            return
        self._marker_clusters.append(cluster)
        cluster.observe(self._sync_marker_clusters, names=self._MARKER_CLUSTER_TRAITS)
        cluster.observe(self._mark_auto_fit_stale, names=self._MARKER_CLUSTER_TRAITS)
        self._sync_marker_clusters()
        self._auto_fit([(p["lat"], p["lng"]) for p in cluster.data_points])

    def _add_iml(self, iml: IML) -> None:
        if iml in self._iml_providers:
            return
        iml._api_key = self.api_key
        self._iml_providers.append(iml)
        iml.observe(self._sync_iml, names=self._IML_TRAITS)
        iml.observe(self._mark_auto_fit_stale, names=self._IML_TRAITS)
        self._sync_iml()
        self._auto_fit(iml.bbox_points())

    def _add_heatmap(self, heatmap: Heatmap) -> None:
        if heatmap in self._heatmaps:
            return
        self._heatmaps.append(heatmap)
        heatmap.observe(self._sync_heatmaps, names=self._HEATMAP_TRAITS)
        heatmap.observe(self._mark_auto_fit_stale, names=self._HEATMAP_TRAITS)
        self._sync_heatmaps()
        self._auto_fit(heatmap._fit_points())

    def _add_image_overlay(self, overlay: Overlay) -> Overlay:
        overlay._map = self
        if overlay not in self._overlays:
            self._overlays.append(overlay)
            overlay.observe(self._sync_overlays, names=self._OVERLAY_TRAITS)
            self._sync_overlays()
        return overlay

    def _add_tile_layer(self, layer: TileLayer) -> TileLayer:
        layer._map = self
        if layer not in self._tile_layers:
            self._tile_layers.append(layer)
            layer.observe(self._sync_tile_layers, names=self._TILE_LAYER_TRAITS)
            self._sync_tile_layers()
        return layer

    def _add_choropleth(self, choropleth: Choropleth, *, style, point_style, style_by, extrusion, tooltip, options):
        """The choropleth's own style and ``style_by``, under the ones given to ``add_layer``."""
        geo_data, choropleth_style, choropleth_style_by = choropleth.to_vector_params()
        return self.add_vector(
            geo_data,
            style={**(choropleth_style or {}), **(style or {})},
            point_style=point_style,
            style_by={**(choropleth_style_by or {}), **(style_by or {})},
            extrusion=extrusion,
            tooltip=tooltip,
            options=options,
        )

    def _add_sequence(self, items: "list | tuple", **styling) -> "list[Layer]":
        """One layer for each item, all styled the same."""
        if not items:
            return []
        if not all(
            hasattr(obj, "__geo_interface__") or is_polars_frame(obj) or isinstance(obj, Choropleth) for obj in items
        ):
            raise TypeError(
                "add_layer expects a homogeneous sequence of __geo_interface__ objects, polars frames or Choropleth "
                "instances; "
                "use add_objects(...) for HERE map objects"
            )
        return [self.add_layer(obj, **styling) for obj in items]
