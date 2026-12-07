###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################


"""The view of a Map: centre, bounds, flying, auto-fit and the standalone HTML export."""

import base64
import pathlib
import warnings
from collections.abc import Sequence
from typing import TYPE_CHECKING

from ._assets import _MAP_CSS, _MAP_ESM
from ._geometry import circle_bbox_points, expand_bounds
from ._protocol import FIT_BOUNDS, FLY_TO, TO_PNG
from .export_html import export_path, standalone_html
from .geojson_utils import geojson_latlngs
from .http import IS_BROWSER_RUNTIME
from .objects import Circle
from .types import LatLng

if TYPE_CHECKING:
    from collections.abc import Callable

    from .heatmap import Heatmap
    from .layers import IML, Layer, MarkerCluster
    from .objects import Marker, Polygon, Polyline, Rectangle


class ViewFeature:
    """The view of a Map: centre, bounds, flying, auto-fit and the standalone HTML export."""

    # What this feature needs from Map. Map declares each of them; tests/test_feature_contracts.py checks
    # that every `self.x` used below is listed here, and that Map really has it.
    _auto_fit_bounds: "tuple[float, float, float, float] | None"
    _auto_fit_stale: bool
    _circles: "list[Circle]"
    _fit_bounds_on_render: list
    _heatmaps: "list[Heatmap]"
    _iml_providers: "list[IML]"
    _layers: "list[Layer]"
    _marker_clusters: "list[MarkerCluster]"
    _markers: "list[Marker]"
    _polygons: "list[Polygon]"
    _polylines: "list[Polyline]"
    _png_count: int
    _png_requests: dict
    last_png: "bytes | None"
    _rectangles: "list[Rectangle]"
    _rendered: bool
    _view_starting: bool
    _sync_unsynced: "Callable[[], None]"  # defined by ObjectsFeature
    auto_fit: bool
    center: list[float]
    send: "Callable[..., None]"

    def set_center(self, latlon: LatLng) -> None:
        """Recentre the map on ``(latitude, longitude)``."""
        self.center = [float(latlon[0]), float(latlon[1])]

    def fit_bounds(self, bounds: tuple[LatLng, LatLng]) -> None:
        """Zoom and pan so that ``((south, west), (north, east))`` is visible."""
        (south, west), (north, east) = bounds
        rectangle = [[south, west], [north, east]]
        self._fit_bounds_on_render = rectangle  # for a view that renders later, and for to_html
        self.send({"type": FIT_BOUNDS, "bounds": rectangle})

    def _on_camera_changed(self, _change=None) -> None:
        """``center`` or ``zoom`` changed: a view that is still starting only reports the camera the fit gave it."""
        if not self._view_starting:
            self._forget_fit_bounds()

    def _forget_fit_bounds(self, _change=None) -> None:
        """A view set after the fit wins over it: ``center`` or ``zoom`` set, from Python or by the map, or ``fly_to``."""
        self._fit_bounds_on_render = []

    def fly_to(self, center: LatLng, zoom: float | None = None, speed: float | None = None) -> None:
        """Animate the camera to ``(latitude, longitude)`` (and optionally ``zoom``).

        Unlike ``set_center``/``zoom = ...`` (an instant jump), this eases into
        the new view via a single ``setLookAtData({position, zoom}, animate)``
        call, which only ever touches position/zoom, never ``setLookAtData``'s
        ``heading``/``tilt`` fields -- see the ``Notes`` on calling
        ``setLookAtData`` at all.

        ``speed`` is a positive multiplier on the SDK's own default animation
        speed (e.g. ``2`` flies twice as fast, ``0.5`` half as fast); omit it
        (or pass ``None``) to use that default. There's no equivalent knob for
        how far the camera zooms out mid-flight -- that's computed entirely
        inside the SDK's own flight-path animation, with no exposed option to
        cap it.
        """
        lat, lng = center
        self._forget_fit_bounds()
        self.send({"type": FLY_TO, "center": [float(lat), float(lng)], "zoom": zoom, "speed": speed})

    def _auto_fit(self, new_points: Sequence[LatLng]) -> None:
        """If ``auto_fit``, grow the running bbox with ``new_points`` and fit the viewport to it.

        Grows a running ``(min_lat, min_lng, max_lat, max_lng)`` incrementally, in
        O(len(new_points)), instead of rescanning every object/layer on the map on
        every call -- the latter is O(n) per call and O(n^2) overall for n
        additions, the same class of bug that should be avoided. The running
        bbox can only grow, so ``remove_<x>``/``remove_<x>s`` call
        ``_recompute_auto_fit_bounds`` instead, which is an O(n) full rescan --
        acceptable since removal isn't the hot path bulk-loading is.
        """
        if self._auto_fit_stale:  # something on the map moved since the box was made
            self._recompute_auto_fit_bounds()
        self._expand_auto_fit_bounds(new_points)
        if not self.auto_fit or self._auto_fit_bounds is None:
            return
        min_lat, min_lng, max_lat, max_lng = self._auto_fit_bounds
        self.fit_bounds(((min_lat, min_lng), (max_lat, max_lng)))

    def _expand_auto_fit_bounds(self, points: Sequence[LatLng]) -> None:
        """Grow the running auto-fit bbox to include ``points``, without shrinking."""
        self._auto_fit_bounds = expand_bounds(self._auto_fit_bounds, points)

    def _recompute_auto_fit_bounds(self) -> None:
        """Fully rescan every object/layer on the map to rebuild the running auto-fit bbox.

        Needed after a removal: ``_expand_auto_fit_bounds`` only grows the bbox,
        so a shrinking change has to start over from scratch.
        """
        self._auto_fit_bounds = None
        self._auto_fit_stale = False
        self._expand_auto_fit_bounds(self._auto_fit_points())

    def _mark_auto_fit_stale(self, _change: dict) -> None:
        """A trait of something on the map changed, which may move it: the running box is made again, from what is on
        the map, at the next fit (not now: a batch of changes costs one rescan)."""
        self._auto_fit_stale = True

    def _auto_fit_points(self) -> list[LatLng]:
        """Every point of every object/layer currently on the map, for ``_recompute_auto_fit_bounds``."""
        points: list[LatLng] = []
        points += [(m.lat, m.lng) for m in self._markers]
        points += [p for polyline in self._polylines for p in polyline.points]
        points += [p for polygon in self._polygons for p in polygon.points]
        points += [p for rectangle in self._rectangles for p in rectangle.bounds]
        points += [p for circle in self._circles for p in circle_bbox_points(circle)]
        points += [p for layer in self._layers for p in geojson_latlngs(layer.source.data)]
        points += [(p["lat"], p["lng"]) for c in self._marker_clusters for p in c.data_points]
        points += [p for h in self._heatmaps for p in h._fit_points()]
        points += [p for provider in self._iml_providers for p in provider.bbox_points()]
        return points

    def to_png(
        self,
        filename: str | pathlib.Path | None = None,
        *,
        controls: bool = False,
        callback: "Callable[[bytes], None] | None" = None,
    ) -> None:
        """Ask a view of the map, as it shows now, for a PNG image of it.

        The image is made in the browser by the HERE Maps API for JavaScript (``H.Map.capture``), at the size of the
        view, with the copyright line; ``controls=True`` adds the zoom buttons, scale bar and other controls.

        The view answers once the cell that called ``to_png`` has finished: the kernel reads the answer only then.
        So the image is not returned. It is written to ``filename`` (under ``/drive`` for a relative name in
        JupyterLite, as for ``to_html``), kept in ``last_png`` and passed to ``callback``, all of which a later cell
        can use. When several views of the map are open, the first one to answer gives the image.

        Raises ``RuntimeError`` if no view of the map has been shown yet. A view that cannot make the image (the
        browser refuses to read a canvas that holds tiles of a server with no CORS header) answers with an error,
        reported as a ``UserWarning``.
        """
        if not self._rendered:
            raise RuntimeError("to_png needs a view of the map: show the map first, then call to_png in another cell")
        self._png_count += 1
        request = self._png_count
        self._png_requests[request] = (filename, callback)
        self.send({"type": TO_PNG, "request": request, "controls": bool(controls)})

    def _on_png(self, content: dict) -> None:
        """The answer of a view to ``to_png``; the first one of a request is used, the others are ignored."""
        pending = self._png_requests.pop(content.get("request"), None)
        if pending is None:
            return
        filename, callback = pending
        if content.get("error") or not content.get("data"):
            warnings.warn(f"to_png: the view made no image: {content.get('error') or 'no data'}", stacklevel=2)
            return
        png = base64.b64decode(content["data"])
        self.last_png = png
        if filename is not None:
            export_path(filename, IS_BROWSER_RUNTIME).write_bytes(png)
        if callback is not None:
            callback(png)

    def to_html(self, filename: str | pathlib.Path | None = None, *, title: str = "HERE Map") -> str:
        """Export the current map state as a standalone HTML string.

        A snapshot, not a live view: it reflects every synced trait's value
        *now* (``center``/``zoom``/``basemap``/every ``Marker``/``Layer``/...
        currently added), but has no ongoing link back to this Python object
        -- later changes here don't update a file already written. The
        exported page still renders a fully interactive map (pan, zoom, tilt,
        heading, marker clicks/drag, popups) since none of that depends on a
        live Python backend, only *reporting* it back would.

        ``api_key`` is never embedded in the returned HTML -- this is meant to
        be saved to a file, which could end up published/committed/shared, and
        must not carry a credential. Open the exported page with
        ``?apiKey=...`` appended to its URL instead (works for a local
        ``file://`` path too); with none given, it shows the same "waiting for
        an API key..." notice a live ``Map()`` with no key does -- which also
        accepts a dropped/selected ``credentials.properties`` file directly,
        for viewers with no URL to edit (e.g. JupyterLite's own embedded HTML
        preview).

        If ``filename`` is given, also writes the HTML to that path. In a
        browser runtime (JupyterLite/Pyodide), a relative ``filename`` is
        written under ``/drive`` -- the mount point JupyterLite's own file
        browser reads from -- instead of the kernel's plain working
        directory, which isn't visible there. Pass an absolute path instead
        to opt out.
        """
        # class_own_traits, not traits(sync=True) -- the latter also picks up
        # ipywidgets/anywidget's own synced base-class traits (layout, tabbable,
        # ...), infrastructure our JS never reads and which isn't all plain-JSON
        # (layout is a Widget instance).
        from .map import Map  # here, not at the top: map.py imports this module

        self._sync_unsynced()  # the objects added or removed by one-off commands are in the lists
        state = {name: getattr(self, name) for name in Map.class_own_traits(sync=True)}
        page = standalone_html(state, title, map_esm=_MAP_ESM, map_css=_MAP_CSS)
        if filename is not None:
            export_path(filename, IS_BROWSER_RUNTIME).write_text(page, encoding="utf-8")
        return page
