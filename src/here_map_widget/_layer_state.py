###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################


"""Keeping the layers, providers and controls of a Map, and pushing them to the frontend."""

from typing import TYPE_CHECKING, Any

from ._serialize import item_dict, layer_dict, overlay_dict
from .draw import DrawControl
from .geojson_utils import geojson_latlngs
from .heatmap import Heatmap
from .layers import IML, Layer, MarkerCluster, Overlay, WidgetControl
from .objects import MapObject
from .tile_layer import TileLayer

if TYPE_CHECKING:
    from collections.abc import Callable

    from .objects import Circle, Polygon, Polyline, Rectangle


class LayerStateFeature:
    """Keeping the layers, providers and controls of a Map, and pushing them to the frontend."""

    # What this feature needs from Map. Map declares each of them; tests/test_feature_contracts.py checks
    # that every `self.x` used below is listed here, and that Map really has it.
    _CIRCLE_TRAITS: tuple[str, ...]
    _CONTROL_TRAITS: tuple[str, ...]
    _HEATMAP_TRAITS: tuple[str, ...]
    _IML_TRAITS: tuple[str, ...]
    _LAYER_TRAITS: tuple[str, ...]
    _MARKER_CLUSTER_TRAITS: tuple[str, ...]
    _OVERLAY_TRAITS: tuple[str, ...]
    _TILE_LAYER_TRAITS: tuple[str, ...]
    _POLYGON_TRAITS: tuple[str, ...]
    _POLYLINE_TRAITS: tuple[str, ...]
    _RECTANGLE_TRAITS: tuple[str, ...]
    _circles: "list[Circle]"
    _circles_data: list
    _controls: "list[WidgetControl]"
    _controls_data: list
    _DRAW_CONTROL_TRAITS: tuple[str, ...]
    _draw_control: "DrawControl | None"
    _draw_control_data: dict
    _heatmaps: "list[Heatmap]"
    _heatmaps_data: list
    _iml_data: list
    _iml_providers: "list[IML]"
    _layers: "list[Layer]"
    _layers_data: list
    _marker_clusters: "list[MarkerCluster]"
    _marker_clusters_data: list
    _overlays: "list[Overlay]"
    _overlays_data: list
    _tile_layers: "list[TileLayer]"
    _tile_layers_data: list
    _polygons: "list[Polygon]"
    _polygons_data: list
    _polylines: "list[Polyline]"
    _polylines_data: list
    _rectangles: "list[Rectangle]"
    _rectangles_data: list
    auto_fit: bool
    overlay_layers: list[str]
    _auto_fit: "Callable[..., Any]"  # defined by ViewFeature
    _recompute_auto_fit_bounds: "Callable[..., Any]"  # defined by ViewFeature
    _mark_auto_fit_stale: "Callable[..., Any]"  # defined by ViewFeature
    remove_object: "Callable[..., Any]"  # defined by ObjectsFeature

    def _add(self, layer: "Layer") -> None:
        """Internal: attach a Layer instance to the map."""
        if not isinstance(layer, Layer):
            raise TypeError(f"_add expects a Layer instance, got {type(layer).__name__}")
        if layer not in self._layers:
            # traitlets dedups `source.observe(self._sync_layers, ...)` calls that
            # share the same bound method, so observing a source already observed
            # by another layer would be a no-op registration, and unobserving it
            # later (when only one of the two layers is removed) would wrongly
            # drop it for the other. Only (un)observe a source on its first/last use.
            if not any(existing.source is layer.source for existing in self._layers):
                layer.source.observe(self._sync_layers, names=("data",))
                layer.source.observe(self._mark_auto_fit_stale, names=("data",))
            self._layers.append(layer)
            layer.observe(self._sync_layers, names=self._LAYER_TRAITS)
            layer.observe(self._on_layer_source_replaced, names=("source",))
            self._sync_layers()
            self._auto_fit(geojson_latlngs(layer.source.data))

    def _on_layer_source_replaced(self, change: Any) -> None:
        """``layer.source = ...``: follow the data of the new source instead of the old one's."""
        layer, old, new = change["owner"], change["old"], change["new"]
        # `layer.source` is the new source by now, so the old one is in use only if another layer still has it.
        if not any(existing.source is old for existing in self._layers):
            old.unobserve(self._sync_layers, names=("data",))
            old.unobserve(self._mark_auto_fit_stale, names=("data",))
        if not any(existing is not layer and existing.source is new for existing in self._layers):
            new.observe(self._sync_layers, names=("data",))
            new.observe(self._mark_auto_fit_stale, names=("data",))
        self._sync_layers()
        self._recompute_auto_fit_bounds()
        self._auto_fit(geojson_latlngs(new.data))

    def _remove(self, layer: "Layer") -> None:
        """Internal: detach a Layer instance from the map."""
        if layer in self._layers:
            self._layers.remove(layer)
            layer.unobserve(self._sync_layers, names=self._LAYER_TRAITS)
            layer.unobserve(self._on_layer_source_replaced, names=("source",))
            if not any(existing.source is layer.source for existing in self._layers):
                layer.source.unobserve(self._sync_layers, names=("data",))
                layer.source.unobserve(self._mark_auto_fit_stale, names=("data",))
            self._sync_layers()
            self._recompute_auto_fit_bounds()

    def remove_geo(self, geo_obj: Any) -> None:
        """Remove a previously added layer, shape, or sequence of them."""
        if isinstance(geo_obj, (list, tuple)):
            for obj in geo_obj:
                self.remove_geo(obj)
            return
        if isinstance(geo_obj, (Layer, str)):
            self._remove(geo_obj)
            return
        if isinstance(geo_obj, MapObject):
            self.remove_object(geo_obj)
            return
        raise TypeError(f"remove_geo expects a layer, shape, or sequence, got {type(geo_obj).__name__}")

    def _sync_layers(self, _change: dict | None = None) -> None:
        # Assigned once, as a whole list: traitlets syncs on assignment, not on a later in-place `.append()`.
        self._layers_data = [layer_dict(layer) for layer in self._layers]

    def _sync_polylines(self, _change: dict | None = None) -> None:
        self._polylines_data = [item_dict(p, self._POLYLINE_TRAITS) for p in self._polylines]

    def _sync_polygons(self, _change: dict | None = None) -> None:
        self._polygons_data = [item_dict(p, self._POLYGON_TRAITS) for p in self._polygons]

    def _sync_rectangles(self, _change: dict | None = None) -> None:
        self._rectangles_data = [item_dict(r, self._RECTANGLE_TRAITS) for r in self._rectangles]

    def _sync_circles(self, _change: dict | None = None) -> None:
        self._circles_data = [item_dict(c, self._CIRCLE_TRAITS) for c in self._circles]

    def _sync_overlays(self, _change: dict | None = None) -> None:
        self._overlays_data = [overlay_dict(o) for o in self._overlays]

    def _sync_tile_layers(self, _change: dict | None = None) -> None:
        self._tile_layers_data = [item_dict(layer, self._TILE_LAYER_TRAITS) for layer in self._tile_layers]

    def _sync_iml(self, _change: dict | None = None) -> None:
        self._iml_data = [item_dict(provider, self._IML_TRAITS) for provider in self._iml_providers]
        if self.auto_fit:
            self._recompute_auto_fit_bounds()

    def remove_layer(self, layer: "str | Layer | Overlay | TileLayer | MarkerCluster | IML | Heatmap") -> None:
        """Remove a previously added Layer, Overlay, TileLayer, overlay layer, or Provider from the map.

        Parameters
        ----------
        layer : str | Layer | Overlay | TileLayer | MarkerCluster | IML | Heatmap
            The layer, overlay layer name, overlay instance, or provider instance to remove.
            For overlay layers, pass the dotted path string (e.g., "hybrid.day.vector").

        Examples
        --------
        >>> m.remove_layer("hybrid.day.traffic")
        >>> m.remove_layer(my_layer)
        >>> m.remove_layer(my_overlay)
        """
        if isinstance(layer, str):
            if layer in self.overlay_layers:
                self.overlay_layers = [n for n in self.overlay_layers if n != layer]
            return
        if isinstance(layer, Layer):  # also stops observing its source, unless another layer shares it
            self._remove(layer)
            return
        for kind, container, sync, traits, refit in self._removable_layers():
            if isinstance(layer, kind):
                if layer in container:
                    container.remove(layer)
                    layer.unobserve(sync, names=traits)
                    if isinstance(layer, (MarkerCluster, Heatmap, IML)):  # the kinds _vector.py observes for auto-fit
                        layer.unobserve(self._mark_auto_fit_stale, names=traits)
                    sync()
                    if refit:
                        self._recompute_auto_fit_bounds()
                return
        raise TypeError(
            f"remove_layer expects a Layer, Overlay, TileLayer, MarkerCluster, IML, or Heatmap instance, "
            f"got {type(layer).__name__}"
        )

    def _removable_layers(self) -> tuple:
        """``(kind, the list it is kept in, its sync, its traits, whether the auto-fit is computed again)`` for each
        kind of layer other than ``Layer`` that ``remove_layer`` takes, in the order they are looked for."""
        return (
            (Overlay, self._overlays, self._sync_overlays, self._OVERLAY_TRAITS, False),
            (TileLayer, self._tile_layers, self._sync_tile_layers, self._TILE_LAYER_TRAITS, False),
            (MarkerCluster, self._marker_clusters, self._sync_marker_clusters, self._MARKER_CLUSTER_TRAITS, True),
            (IML, self._iml_providers, self._sync_iml, self._IML_TRAITS, False),
            (Heatmap, self._heatmaps, self._sync_heatmaps, self._HEATMAP_TRAITS, True),
        )

    def add_control(self, control: "WidgetControl | DrawControl") -> None:
        """Embed a WidgetControl (an arbitrary ipywidget) or a DrawControl (the drawing toolbar) into the map's UI.

        Unlike every other ``add_<x>``, this has no plural ``add_controls`` and no
        post-render one-off incremental command -- controls are a handful of
        UI elements added rarely, not bulk data, the same reasoning
        ``Layer``/``add_geojson`` already opt out of that machinery for. A map has one DrawControl at most.
        """
        if isinstance(control, DrawControl):
            self._set_draw_control(control)
            return
        if not isinstance(control, WidgetControl):
            raise TypeError(
                f"add_control expects a WidgetControl or DrawControl instance, got {type(control).__name__}"
            )
        if control not in self._controls:
            self._controls.append(control)
            control.observe(self._sync_controls, names=self._CONTROL_TRAITS)
            self._sync_controls()

    def remove_control(self, control: "WidgetControl | DrawControl") -> None:
        """Remove a previously added WidgetControl or DrawControl from the map."""
        if isinstance(control, DrawControl):
            if control is self._draw_control:
                self._set_draw_control(None)
            return
        if control in self._controls:
            self._controls.remove(control)
            control.unobserve(self._sync_controls, names=self._CONTROL_TRAITS)
            self._sync_controls()

    def _set_draw_control(self, control: "DrawControl | None") -> None:
        if control is not None and self._draw_control not in (None, control):
            raise ValueError("this map has a DrawControl already: remove_control(...) it first")
        if self._draw_control is not None:
            self._draw_control.unobserve(self._sync_draw_control, names=self._DRAW_CONTROL_TRAITS)
        self._draw_control = control
        if control is not None:
            control.observe(self._sync_draw_control, names=self._DRAW_CONTROL_TRAITS)
        self._sync_draw_control()

    def _sync_draw_control(self, _change: dict | None = None) -> None:
        self._draw_control_data = self._draw_control._data() if self._draw_control is not None else {}

    def _sync_controls(self, _change: dict | None = None) -> None:
        # WidgetControl.widget is an anywidget.WidgetTrait, not a plain JSON-able value --
        # reuse its own declared `to_json` (the same hook `.tag(sync=True)` would invoke)
        # to turn the live child widget into a wire-transmissible "anywidget:<model_id>"
        # reference, rather than reimplementing that lookup here.
        widget_to_json = WidgetControl.class_traits()["widget"].metadata["to_json"]
        self._controls_data = [
            {
                "id": id(c),
                "alignment": c.alignment,
                "transparent_bg": c.transparent_bg,
                "widget": widget_to_json(c.widget, c),
            }
            for c in self._controls
        ]

    def _sync_marker_clusters(self, _change: dict | None = None) -> None:
        self._marker_clusters_data = [item_dict(c, self._MARKER_CLUSTER_TRAITS) for c in self._marker_clusters]

    def _sync_heatmaps(self, _change: dict | None = None) -> None:
        self._heatmaps_data = [item_dict(h, self._HEATMAP_TRAITS) for h in self._heatmaps]
