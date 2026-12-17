###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""`TileLayer`: raster tiles from any XYZ or WMTS server, drawn over the base layer."""

from typing import TYPE_CHECKING, Any

import traitlets

from .basemap import resolve_external_basemap

if TYPE_CHECKING:
    from .map import Map

PLACEHOLDERS = ("{x}", "{y}", "{z}")


class TileLayer(traitlets.HasTraits):
    """Raster tiles from an XYZ or WMTS tile server, drawn over the base layer.

    Add it with ``map.add_layer(layer)`` and take it away with ``map.remove_layer(layer)``. To replace the base layer
    itself with such tiles, set ``Map.basemap`` instead.

    Parameters
    ----------
    source : str, dict or xyzservices.TileProvider
        Where the tiles come from, in any form ``Map.basemap`` takes: a URL template with ``{x}``, ``{y}`` and ``{z}``
        placeholders; a dict with a ``"url"`` and optionally ``"attribution"``, ``"min_zoom"`` and ``"max_zoom"``; or
        an ``xyzservices`` provider, whose attribution and zoom limits are used. A WMTS server takes the same template,
        with the placeholders in its query (``TileMatrix={z}&TileCol={x}&TileRow={y}``).
    opacity : float
        From 0 (transparent) to 1 (opaque, the default).
    tile_size : int
        The size of a tile in pixels, 256 by default.

    Examples
    --------
    >>> m.add_layer(TileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", opacity=0.5))
    >>> import xyzservices.providers as xyz
    >>> m.add_layer(TileLayer(xyz.OpenTopoMap))
    """

    url = traitlets.Unicode("")
    attribution = traitlets.Unicode("")
    min_zoom = traitlets.Float(0.0)
    max_zoom = traitlets.Float(22.0)
    opacity = traitlets.Float(1.0)
    tile_size = traitlets.Int(256)

    def __init__(self, source: Any, *, opacity: float = 1.0, tile_size: int = 256, **kwargs: Any) -> None:
        resolved = resolve_external_basemap(source)
        if not resolved or not resolved.get("url"):
            raise ValueError("TileLayer needs a tile source: a URL template, a dict with a 'url', or a TileProvider")
        missing = [placeholder for placeholder in PLACEHOLDERS if placeholder not in resolved["url"]]
        if missing:
            raise ValueError(f"the tile URL has no {', '.join(missing)} placeholder: {resolved['url']}")
        super().__init__(
            url=resolved["url"],
            attribution=resolved.get("attribution", ""),
            min_zoom=resolved.get("min_zoom", 0),
            max_zoom=resolved.get("max_zoom", 22),
            opacity=opacity,
            tile_size=tile_size,
            **kwargs,
        )
        self._map: Map | None = None

    @traitlets.validate("opacity")
    def _validate_opacity(self, proposal: dict) -> float:
        value = proposal["value"]
        if not 0.0 <= value <= 1.0:
            raise traitlets.TraitError(f"opacity is between 0 and 1, got {value}")
        return value

    @traitlets.validate("tile_size")
    def _validate_tile_size(self, proposal: dict) -> int:
        value = proposal["value"]
        if value <= 0:
            raise traitlets.TraitError(f"tile_size is a number of pixels above 0, got {value}")
        return value
