# Copyright (C) 2019-2024 HERE Europe B.V.
# SPDX-License-Identifier: MIT

from collections.abc import Callable

import anywidget
import traitlets

from ._assets import _MAP_CSS, _MAP_ESM
from ._bubbles import BubblesFeature
from ._events import EventsFeature
from ._geometry import circle_bbox_points
from ._layer_state import LayerStateFeature
from ._objects import ObjectsFeature
from ._protocol import add_type, remove_type
from ._vector import VectorFeature
from ._view import ViewFeature
from .auth import Credentials
from .basemap import resolve_external_basemap
from .draw import DrawControl
from .heatmap import Heatmap
from .layers import IML, Layer, MarkerCluster, Overlay, WidgetControl
from .objects import Circle, InfoBubble, Marker, Polygon, Polyline, Rectangle
from .styling import Style
from .tile_layer import TileLayer


def _one_off(kind: str) -> tuple[str, str]:
    """The one-off add and remove commands of ``kind``, one of ``_protocol.INCREMENTAL_KINDS``."""
    return add_type(kind), remove_type(kind)


class Map(
    ObjectsFeature, VectorFeature, LayerStateFeature, ViewFeature, EventsFeature, BubblesFeature, anywidget.AnyWidget
):
    """A HERE Maps widget backed by anywidget.

    Parameters
    ----------
    api_key : str, optional
        HERE API key. Leave it out: it is then read by ``Credentials()`` from a
        credentials file or an environment variable (see the Credentials page),
        and falls back to an empty string (map not rendered until a key is set)
        if that finds nothing either. Do not write a key here in code: the
        notebook would carry it.
    center : list, optional
        Initial ``[latitude, longitude]``. When neither ``center`` nor ``zoom``
        is given, the map fits the whole world instead of using ``center``'s/
        ``zoom``'s own default values (see ``Notes``).
    zoom : float, optional
        Initial zoom level. See ``center`` above.
    auto_fit : bool
        When ``True``, every ``add_<x>``/``add_<x>s`` call (``Marker``,
        ``Polyline``, ``Polygon``, ``Rectangle``, ``Circle``, ``Layer``/
        ``add_geojson``/``add_vector``/``add_layer``) re-fits the viewport to the combined bounding box of
        *everything* currently on the map -- previously added objects/layers
        included, not just what was just added -- via ``fit_bounds``. Default
        ``False``.
    min_zoom : float
        Minimum zoom level enforced on every base and overlay layer, to avoid the
        world repeating side by side across the viewport while zooming out. See
        https://docs.here.com/here-kb/docs/avoid-showing-the-map-too-many-times-while-zooming-out.
    basemap_style : str
        Dotted path into the SDK's default layers, e.g.
        ``"vector.normal.map"`` or ``"raster.satellite.map"`` (see
        ``DefaultLayerNames.describe()``), plus one value listed separately in
        ``DefaultLayerNames.SPECIAL``: ``"tko.normal.day"`` switches to
        detailed Japan streets/POIs (the Vector Tile API's ``"core"`` data
        variant instead of the default ``"base"``), via a hand-built vector
        tile pipeline that bypasses the SDK's default-layers helper entirely
        -- per the one official example this is based on
        (https://docs.here.com/maps-api-for-js/docs/get-started-japan), which
        only confirms that specific data-variant/style pairing. Kept out of
        ``describe()``'s catalog because it isn't a ``createDefaultLayers()``
        path like every other value there, and unlike them, isn't usable via
        ``add_layer``.
    basemap : str, dict, or xyzservices.TileProvider, optional
        An external raster tile basemap, replacing ``basemap_style`` as the
        base layer when set -- e.g. ``basemap=xyzservices.providers.OpenStreetMap.Mapnik``
        (mirroring legacy's ``Map(basemap=basemaps.OpenStreetMap.Mapnik)``),
        a plain ``{x}``/``{y}``/``{z}`` URL template string, or a dict
        (``{"url": ..., "attribution": ..., "min_zoom": ..., "max_zoom": ...}``,
        only ``"url"`` required) for a URL template with attribution/zoom
        limits attached but no ``xyzservices.providers`` entry to pull them
        from. ``xyzservices`` isn't a dependency of this package -- this
        duck-types on ``build_url()``/``get()`` instead of importing it.
        Assign ``""``
        (not ``None``) to fall back to ``basemap_style`` again after
        construction -- traitlets skips custom validation for a bare
        ``None`` assignment (though not at construction time, where
        ``basemap=None`` does resolve to "disabled" correctly).
    heading : float
        Compass direction at the top of the map, in degrees (0-360, wraps around): 0 is north up (the
        default), 90 east up, 180 south up, 270 west up. Rotating the map with the mouse updates it.
    tilt : float
        Camera angle away from straight down, in degrees (0-90).
        This property represents the angle between the look-at vector and normal to the surface along z-axis.
        The range is from 0 to 90, but it can be restricted by the render engine capabilities.
        0 - looks down; 90 - looks straight.
    height : str
        CSS height of the map container.
    language : str
        Language code passed to ``createDefaultLayers``.
    overlay_layers : list of str
        Dotted paths into the SDK's default layers added on top of the base
        layer, e.g. ``["hybrid.day.vector"]`` for hybrid road/place labels
        over a ``"hybrid.day.raster"`` or ``"raster.satellite.map"`` basemap.
    fullscreen_control : bool
        Whether the fullscreen button is shown (default ``True``). The button is the only way into fullscreen:
        browsers allow it from a click only, so Python cannot enter fullscreen itself.
    fullscreen_position : str
        Corner the fullscreen button is placed in: ``"top-right"`` (default),
        ``"top-left"``, ``"bottom-right"``, or ``"bottom-left"``.
    zoom_control : bool
        Whether the SDK's own zoom in/out buttons are shown (default ``True``).
    scale_bar : bool
        Whether the SDK's own scale bar is shown (default ``True``).
    map_settings_control : bool
        Whether the SDK's own basemap-style/layer switcher is shown (default
        ``True``). Has no effect without an ``api_key``/HERE basemap -- it
        needs the SDK's own default layers catalog to build its entries from,
        which an external-only ``basemap`` doesn't provide.
    zoom_rectangle : bool
        Whether a drag-a-box-to-zoom button is shown (default ``False`` --
        unlike ``zoom_control``/``scale_bar``, this one is opt-in, matching
        legacy's own ``ZoomRectangle``, which wasn't shown by default either).
    distance_measurement_control : bool
        Whether the SDK's own distance measurement button is shown (default ``False``, as legacy's
        ``DistanceMeasurementControl`` had to be added). Pressed, it puts a point at each click on the map and shows
        the length of each leg and the total; pressed again, it clears them. The distance stays in the browser: for a
        distance in Python, see ``MeasurementWorkflow``.
    context_menu : list of dict
        Predeclared context-menu items. Each item has ``id`` and ``label`` and
        may optionally have ``target`` (``"map"``, ``"marker"``, ``"circle"``,
        ``"polyline"``, ``"polygon"``, ``"rectangle"``, or ``"feature"``),
        ``disabled``, or ``separator=True``. Items are available synchronously
        when the HERE menu opens; register an ``on_context_menu_action`` callback
        to handle clicks in Python.
    long_press_context_menu : list of dict
        Separate menu items shown by a desktop primary-button hold. Defaults
        to an empty list, so desktop long-presses do not open a menu unless
        explicitly configured.

    Notes
    -----
    Setting ``heading`` or ``tilt`` away from 0 invokes the SDK's view-model
    camera API (``setLookAtData``); a plain map that never touches them never
    calls it. The SDK counts headings half a turn away (its 0 is south up); the
    frontend converts them, so ``heading`` is always a compass heading.

    A tilted map needs some height: the SDK draws a tilted view of a map less
    than about 350 px tall with its coarsest tiles only, which at street level
    looks empty (measured with SDK 3.2: at 200 px no tilt draws, at 260 px tilts
    of 50° and more do not, from 350 px all tilts up to 60° do).

    ``Map()`` with neither ``center`` nor ``zoom`` fits latitudes -58 to 70
    (excludes Antarctica and the sparsely-populated far north), computed
    directly rather than via the SDK's own bounds-fit -- that forces a much
    lower zoom just to fit whichever edge is closer to a pole, overshooting
    badly on the *other* edge too. Some repetition (or cropping, for a very
    narrow/tall container) versus a full 360° of longitude is still possible,
    since only the latitude range is fitted exactly. Passing either
    ``center`` or ``zoom`` opts back into plain ``center``/``zoom`` traits,
    with their own default values.

    Once at least one frontend view has rendered, singular ``add_<x>``/
    ``remove_<x>`` (``Marker``/``Polyline``/``Polygon``/``Rectangle``/
    ``Circle``) send a one-off incremental command instead of resyncing the
    whole ``_<x>s_data`` list, so that adding many objects one at a time does
    not send the whole list each time. A view shown after that point is built
    from the lists: when it says it is ready, the lists those commands left
    behind are synced in full, once, to every view, and ``to_html()`` does the
    same before it exports. ``fit_bounds``
    (and so ``auto_fit``) is kept as synced state too, so a late view and
    ``to_html()`` open fitted, unless ``center`` or ``zoom`` was set after it.
    """

    _esm = _MAP_ESM
    _css = _MAP_CSS

    api_key = traitlets.Unicode("").tag(sync=True)
    center = traitlets.List(traitlets.Float(), default_value=[0.0, 0.0], minlen=2, maxlen=2).tag(sync=True)
    zoom = traitlets.Float(3).tag(sync=True)
    auto_fit = traitlets.Bool(False).tag(sync=True)
    _fit_world_on_render = traitlets.Bool(False).tag(sync=True)
    # The last fit_bounds, as [[south, west], [north, east]], applied when a view renders (to_html, a late view), and
    # forgotten when center or zoom is set after it; empty when there is none.
    _fit_bounds_on_render = traitlets.List(default_value=[]).tag(sync=True)
    min_zoom = traitlets.Float(1.0).tag(sync=True)
    bounds = traitlets.List(default_value=[]).tag(sync=True)
    basemap_style = traitlets.Unicode("vector.normal.map").tag(sync=True)
    style = traitlets.Dict(default_value={}).tag(sync=True)
    basemap = traitlets.Any(default_value={}).tag(sync=True)
    heading = traitlets.Float(0.0).tag(sync=True)
    tilt = traitlets.Float(0.0).tag(sync=True)
    height = traitlets.Unicode("600px").tag(sync=True)
    language = traitlets.Unicode("en").tag(sync=True)
    overlay_layers = traitlets.List(traitlets.Unicode(), default_value=[]).tag(sync=True)
    fullscreen_control = traitlets.Bool(True).tag(sync=True)
    fullscreen_position = traitlets.Unicode("top-right").tag(sync=True)
    zoom_control = traitlets.Bool(True).tag(sync=True)
    scale_bar = traitlets.Bool(True).tag(sync=True)
    map_settings_control = traitlets.Bool(True).tag(sync=True)
    zoom_rectangle = traitlets.Bool(False).tag(sync=True)
    distance_measurement_control = traitlets.Bool(False).tag(sync=True)
    context_menu = traitlets.List(traitlets.Dict(), default_value=[]).tag(sync=True)
    long_press_context_menu = traitlets.List(traitlets.Dict(), default_value=[]).tag(sync=True)
    _markers_data = traitlets.List(default_value=[]).tag(sync=True)
    _MARKER_TRAITS = (
        "lat",
        "lng",
        "data",
        "draggable",
        "icon",
        "icon_height",
        "icon_width",
        "icon_anchor",
        "info",
        "evt_type",
        "show_bubble",
    )
    _layers_data = traitlets.List(default_value=[]).tag(sync=True)
    _LAYER_TRAITS = (
        "point_style",
        "style",
        "hover_style",
        "style_by",
        "point_style_by",
        "extrusion",
        "elevation",
        "color_by",
        "size_by",
        "extrusion_by",
        "elevation_by",
        "tooltip",
    )
    _polylines_data = traitlets.List(default_value=[]).tag(sync=True)
    _POLYLINE_TRAITS = ("points", "style")
    _polygons_data = traitlets.List(default_value=[]).tag(sync=True)
    _POLYGON_TRAITS = ("points", "holes", "style", "extrusion", "elevation")
    _rectangles_data = traitlets.List(default_value=[]).tag(sync=True)
    _RECTANGLE_TRAITS = ("bounds", "style", "extrusion", "elevation")
    _circles_data = traitlets.List(default_value=[]).tag(sync=True)
    _CIRCLE_TRAITS = ("center", "radius", "style", "extrusion", "elevation")
    _overlays_data = traitlets.List(default_value=[]).tag(sync=True)
    _tile_layers_data = traitlets.List(default_value=[]).tag(sync=True)
    _TILE_LAYER_TRAITS = ("url", "attribution", "min_zoom", "max_zoom", "opacity", "tile_size")
    _OVERLAY_TRAITS = ("bounding_box", "bitmap", "min", "max", "opacity", "visibility", "volatility")
    _bubbles_data = traitlets.List(default_value=[]).tag(sync=True)
    _BUBBLE_TRAITS = ("lat", "lng", "content")
    _controls_data = traitlets.List(default_value=[]).tag(sync=True)
    _draw_control_data = traitlets.Dict(default_value={}).tag(sync=True)
    _DRAW_CONTROL_TRAITS = ("tools", "style", "alignment")
    _CONTROL_TRAITS = ("alignment", "transparent_bg", "widget")
    _marker_clusters_data = traitlets.List(default_value=[]).tag(sync=True)
    _MARKER_CLUSTER_TRAITS = (
        "data_points",
        "eps",
        "min_weight",
        "min_zoom",
        "max_zoom",
        "show_bubble",
        "evt_type",
        "clusterer",
        "strategy",
    )
    _iml_data = traitlets.List(default_value=[]).tag(sync=True)
    _IML_TRAITS = ("catalog_hrn", "layer_id", "stats_bbox")
    _heatmaps_data = traitlets.List(default_value=[]).tag(sync=True)
    _HEATMAP_TRAITS = (
        "data",
        "heatmap_data",
        "bounds",
        "colors",
        "interpolate",
        "opacity",
        "assume_values",
        "type",
        "coarseness",
        "sample_depth",
    )

    def _give_imls_the_key(self, change: dict) -> None:
        """An IML fetches its statistics with the map's key: a new key is theirs too."""
        for provider in self._iml_providers:
            provider._api_key = change["new"]

    def _stop_fitting_the_world(self, _change: dict) -> None:
        self._fit_world_on_render = False

    def __init__(self, api_key: str = "", **kwargs) -> None:
        if not api_key:
            api_key = Credentials().api_key or ""
        kwargs["_fit_world_on_render"] = "center" not in kwargs and "zoom" not in kwargs
        style = kwargs.pop("style", None)
        if isinstance(style, Style):
            kwargs["style"] = style.config
        elif style is not None:
            kwargs["style"] = style
        center = kwargs.pop("center", None)
        if center is not None:
            kwargs["center"] = [float(center[0]), float(center[1])]
        super().__init__(api_key=api_key, **kwargs)
        self.observe(self._give_imls_the_key, names=["api_key"])
        # The world fit is for a map nobody placed yet: a center or zoom set later, by code or by panning the view
        # (which syncs them back), is the view a later render or to_html() opens at.
        self.observe(self._stop_fitting_the_world, names=["center", "zoom"])
        self._interaction_handlers: list[Callable[..., None]] = []
        self._context_menu_handlers: list[Callable[..., None]] = []
        self._markers: list[Marker] = []
        self._layers: list[Layer] = []
        self._overlays: list[Overlay] = []
        self._tile_layers: list[TileLayer] = []
        self._polylines: list[Polyline] = []
        self._polygons: list[Polygon] = []
        self._rectangles: list[Rectangle] = []
        self._circles: list[Circle] = []
        self._controls: list[WidgetControl] = []
        self._draw_control: DrawControl | None = None
        self._bubbles: list[InfoBubble] = []
        self._marker_clusters: list[MarkerCluster] = []
        self._iml_providers: list[IML] = []
        self._heatmaps: list[Heatmap] = []
        self._auto_fit_bounds: tuple[float, float, float, float] | None = None
        self._auto_fit_stale = False
        self._rendered = False
        self._view_starting = False  # a view is publishing its first center and zoom, see _on_view_starting
        self._unsynced: set[Callable[[], None]] = set()  # the syncs of the lists one-off commands left behind
        self._png_count = 0  # the to_png requests made so far, which number them
        self._png_requests: dict[int, tuple] = {}  # to_png requests a view has not answered yet
        self.last_png: bytes | None = None  # the last image a view sent for to_png
        self.on_msg(self._handle_frontend_event)
        self.observe(self._on_camera_changed, names=("center", "zoom"))

        # Type registry: maps object type to sync method name and point extractor
        self._type_info = {
            Marker: ("_sync_markers", "_MARKER_TRAITS", *_one_off("marker"), lambda m: [(m.lat, m.lng)]),
            Polyline: ("_sync_polylines", "_POLYLINE_TRAITS", *_one_off("polyline"), lambda p: p.points),
            Polygon: ("_sync_polygons", "_POLYGON_TRAITS", *_one_off("polygon"), lambda p: p.points),
            Rectangle: ("_sync_rectangles", "_RECTANGLE_TRAITS", *_one_off("rectangle"), lambda r: r.bounds),
            Circle: ("_sync_circles", "_CIRCLE_TRAITS", *_one_off("circle"), circle_bbox_points),
            # The frontend has no one-off command for an IML: it is always synced in full.
            IML: ("_sync_iml", "_IML_TRAITS", None, None, lambda p: p.bbox_points()),
        }

        # Container maps for lookup by type
        self._containers = {
            Marker: self._markers,
            Polyline: self._polylines,
            Polygon: self._polygons,
            Rectangle: self._rectangles,
            Circle: self._circles,
            IML: self._iml_providers,
        }

    @traitlets.validate("basemap")
    def _validate_basemap(self, proposal: dict) -> dict:
        return resolve_external_basemap(proposal["value"])
