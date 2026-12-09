# Copyright (C) 2019-2024 HERE Europe B.V.
# SPDX-License-Identifier: MIT

"""
This module defines all the constants, which will be used as configuration parameters
for HERE Location Services or basemaps.
"""

from argparse import Namespace
from collections.abc import Iterable
from typing import ClassVar

# Single source of truth: dotted path (as returned by the SDK's
# `platform.createDefaultLayers()`) -> human-readable description of what it provides.
# `DefaultLayerNames` (nested Namespace constants) and `DefaultLayerNames.describe()`
# are both generated from this dict, so they can never drift apart.
# Deliberately excluded: "tko.normal.day" (see `_SPECIAL_STYLES`/`DefaultLayerNames.SPECIAL`
# below) -- also a valid `Map.basemap_style` value, but not a `createDefaultLayers()` path,
# and unlike every entry above it, not usable via `add_layer`.
_DEFAULT_LAYERS: dict[str, str] = {
    # Vector Tile API v2 base layers, usable as `Map.basemap_style`.
    "vector.normal.map": "Vector street map, day style (default)",
    "vector.normal.mapnight": "Vector street map, night style",
    "vector.normal.lite": "Vector street map, day style, simplified/reduced detail",
    "vector.normal.litenight": "Vector street map, night style, simplified/reduced detail",
    "vector.normal.topo": "Vector topographic map, day style (contours, hillshade)",
    "vector.normal.toponight": "Vector topographic map, night style",
    "vector.normal.logistics": "Vector map with advanced roads/POIs for logistics, day style",
    "vector.normal.logisticsnight": "Vector map with advanced roads/POIs for logistics, night style",
    "vector.normal.roadnetwork": "Vector road-network-only map, day style",
    "vector.normal.roadnetworknight": "Vector road-network-only map, night style",
    # Vector traffic overlays, added on top of a `vector.normal.*` base layer via `add_layer`.
    "vector.traffic.map": "Traffic overlay for vector.normal.map (add via add_layer)",
    "vector.traffic.mapnight": "Traffic overlay for vector.normal.mapnight (add via add_layer)",
    "vector.traffic.lite": "Traffic overlay for vector.normal.lite (add via add_layer)",
    "vector.traffic.litenight": "Traffic overlay for vector.normal.litenight (add via add_layer)",
    "vector.traffic.topo": "Traffic overlay for vector.normal.topo (add via add_layer)",
    "vector.traffic.toponight": "Traffic overlay for vector.normal.toponight (add via add_layer)",
    "vector.traffic.logistics": "Traffic overlay for vector.normal.logistics (add via add_layer)",
    "vector.traffic.logisticsnight": "Traffic overlay for vector.normal.logisticsnight (add via add_layer)",
    # Raster Tile API v3 normal map, usable as `Map.basemap_style`.
    "raster.normal.map": "Raster map tiles with labels, day style",
    "raster.normal.mapnight": "Raster map tiles with labels, night style",
    "raster.normal.base": "Raster base tiles, day style, no labels (pair with raster.normal.labels)",
    "raster.normal.basenight": "Raster base tiles, night style, no labels (pair with raster.normal.labels)",
    "raster.normal.labels": "Raster labels-only overlay, day style (add via add_layer)",
    # Raster Tile API v3 satellite imagery, usable as `Map.basemap_style`.
    "raster.satellite.map": "Satellite imagery with labels",
    "raster.satellite.xbase": "Satellite imagery base tiles (alternate style), no labels",
    "raster.satellite.base": "Satellite imagery base tiles, no labels (pair with raster.satellite.labels)",
    "raster.satellite.labels": "Satellite labels-only overlay (add via add_layer)",
    # Raster Tile API v3 terrain/topographic map, usable as `Map.basemap_style`.
    "raster.terrain.map": "Terrain/topographic raster tiles with labels",
    "raster.terrain.base": "Terrain/topographic raster base tiles, no labels (pair with raster.terrain.labels)",
    "raster.terrain.labels": "Terrain labels-only overlay (add via add_layer)",
}

_HYBRID_VARIANTS: dict[str, str] = {
    "day": "day",
    "night": "night",
    "liteday": "simplified day",
    "litenight": "simplified night",
    "logistics": "logistics day",
    "logisticsnight": "logistics night",
}

for _variant, _label in _HYBRID_VARIANTS.items():
    _DEFAULT_LAYERS[f"hybrid.{_variant}.raster"] = f"Hybrid {_label} satellite raster base layer (use as basemap_style)"
    _DEFAULT_LAYERS[f"hybrid.{_variant}.vector"] = f"Hybrid {_label} road/place-label overlay (add via add_layer)"
    _DEFAULT_LAYERS[f"hybrid.{_variant}.traffic"] = f"Hybrid {_label} traffic overlay (add via add_layer)"

# `Map.basemap_style` values that aren't `createDefaultLayers()` paths, so they're kept out
# of `_DEFAULT_LAYERS`/`DefaultLayerNames`'s nested namespace (which mirrors that catalog's
# shape) -- but still worth surfacing via `DefaultLayerNames.SPECIAL` for discoverability,
# since `Map.basemap_style` users shouldn't need to know which SDK helper backs a given value.
# Basemap-style only: not usable via `add_layer` like `_DEFAULT_LAYERS` entries are.
_SPECIAL_STYLES: dict[str, str] = {
    "tko.normal.day": (
        "Detailed Japan streets/POIs (Vector Tile API 'core' data variant), via a "
        "hand-built vector tile pipeline -- basemap_style only, not usable via add_layer"
    ),
}


def _build_namespace(paths: Iterable[str]) -> Namespace:
    """Build a nested Namespace tree from dotted paths, each leaf set to the path itself."""
    root = Namespace()
    for path in paths:
        *parents, leaf = path.split(".")
        node = root
        for part in parents:
            if not hasattr(node, part):
                setattr(node, part, Namespace())
            node = getattr(node, part)
        setattr(node, leaf, path)
    return root


_layers_root = _build_namespace(_DEFAULT_LAYERS)


class DefaultLayerNames:
    """This class defines pre-configured set of HERE layers for convenient use with the map."""

    vector = _layers_root.vector
    raster = _layers_root.raster
    hybrid = _layers_root.hybrid
    SPECIAL: ClassVar[dict[str, str]] = dict(_SPECIAL_STYLES)

    @staticmethod
    def describe() -> dict[str, str]:
        """Return ``{dotted_path: description}`` for every known default layer.

        ``dotted_path`` is what ``Map.basemap_style``/``Map.add_layer`` accept, e.g.
        ``"raster.satellite.map"`` or ``"hybrid.day.vector"``. Doesn't include
        ``DefaultLayerNames.SPECIAL``'s entries -- valid ``Map.basemap_style`` values that
        aren't backed by the SDK's own default-layers catalog, so unlike every path here,
        not usable via ``Map.add_layer``.
        """
        return dict(_DEFAULT_LAYERS)


class ServiceNames:
    """This class implements configurations for Here Location Services."""

    routing = "routing"
    omv = "omv"
    geocoding = "geocoding"
    maptile = "maptile"
    traffic = "traffic"
    xyz = "xyz"


class URL:
    """This is base class for all urls of the services."""

    scheme = "scheme"
    host = "host"
    path = "path"


class OMVUrl(URL):
    """This class implements configurations OMV service url."""


class MapTileUrl(URL):
    """This class implements configurations for MapTile service url."""


class XYZUrl(URL):
    """This class implements configurations for XYZ service url."""
