# Copyright (C) 2019-2024 HERE Europe B.V.
# SPDX-License-Identifier: MIT

"""Styling helpers for data-driven layer rendering."""

import dataclasses
import json
import urllib.parse
from collections.abc import Iterable, Mapping
from numbers import Real
from typing import Any


def build_color_stops(scale: Any, values: Iterable[Real]) -> list[list[Any]]:
    """Build ``style_by`` color stops from a scale and numeric sample values.

    Parameters
    ----------
    scale : callable or mapping
        A callable ``scale(value) -> color`` (for example a Branca colormap),
        or a mapping from numeric values to color strings.
    values : iterable of numbers
        Values to convert into stops.

    Returns
    -------
    list[list[Any]]
        ``[[value, color], ...]`` suitable for ``style_by["..."]["stops"]``.
    """
    unique_values = sorted(set(values))

    if callable(scale):
        return [[value, str(scale(value))] for value in unique_values]

    if isinstance(scale, Mapping):
        return [[value, str(scale[value])] for value in unique_values]

    raise TypeError("scale expects a callable or mapping of value -> color")


class Choropleth:
    """Lightweight compatibility class for choropleth mapping.

    Converts legacy Choropleth usage (geo_data + choro_data + colormap) into
    the current style_by API, suitable for Map.add_layer() or Map.add_vector().

    Parameters
    ----------
    geo_data : dict
        GeoJSON FeatureCollection or Feature dict with geometry.
    choro_data : mapping
        Dictionary mapping feature IDs to numeric values.
    colormap : callable or mapping
        A callable (e.g., Branca colormap) or mapping from value -> color string.
    style : dict, optional
        Base style dict (e.g., {"fillOpacity": 0.8, "strokeColor": "#fff"}).
    value_property : str, optional
        Property key to store choro values in feature properties.
        Defaults to "value".
    """

    def __init__(
        self,
        geo_data: dict,
        choro_data: Mapping[str, Any],
        colormap: Any,
        style: dict | None = None,
        value_property: str = "value",
    ):
        """Initialize Choropleth with geo_data, choro_data, and colormap."""
        self.geo_data = geo_data
        self.choro_data = choro_data
        self.colormap = colormap
        self.style = style or {}
        self.value_property = value_property

    def to_vector_params(self) -> tuple[dict, dict, dict]:
        """Convert to parameters suitable for Map.add_vector.

        Returns
        -------
        tuple
            (geo_data_with_properties, style, style_by)
        """
        # Copy geo_data to avoid mutating the original
        geo_data_copy = _deep_copy_geojson(self.geo_data)

        # Inject choro values into feature properties
        if geo_data_copy.get("type") == "FeatureCollection":
            features = geo_data_copy.get("features", [])
        else:
            # Single Feature
            features = [geo_data_copy]

        for feature in features:
            if isinstance(feature, dict):
                if "properties" not in feature:
                    feature["properties"] = {}
                feature_id = feature.get("id")
                feature["properties"][self.value_property] = self.choro_data.get(feature_id, 0)

        # Build color stops from colormap and values
        stops = build_color_stops(self.colormap, self.choro_data.values())

        # Construct style_by for fillColor
        style_by = {
            "fillColor": {
                "property": self.value_property,
                "stops": stops,
            }
        }

        return geo_data_copy, self.style, style_by


def _deep_copy_geojson(obj: Any) -> Any:
    """Recursively copy a GeoJSON structure."""
    if isinstance(obj, dict):
        return {k: _deep_copy_geojson(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_deep_copy_geojson(item) for item in obj]
    return obj


@dataclasses.dataclass(frozen=True)
class LayerOptions:
    """The less common options of a data layer, for ``Map.add_layer``, ``add_vector`` and ``add_geojson``.

    Pass it as ``options=LayerOptions(...)``, or as a plain dict with the same keys. Every field is optional and has
    the default a ``Layer`` has, so ``options=None``, ``options={}`` and ``LayerOptions()`` all mean the same.
    The common ones (``style``, ``point_style``, ``style_by``, ``extrusion``, ``tooltip``) are arguments of those
    methods; a ``Layer`` built directly takes all of them as arguments.

    Parameters
    ----------
    hover_style : dict
        Style overrides applied while the pointer is over a feature. The feature's normal (including
        property-driven) style is restored on pointer leave.
    point_style_by : dict
        Property-driven overrides for point markers, using the ``style_by`` descriptor syntax (for example,
        ``{"radius": {"property": "population", "range": [3, 18]}}``).
    elevation : number or dict
        Base elevation of polygons in meters: a number, or a property descriptor using the ``style_by`` syntax.
    color_by, size_by : str or dict
        Convenience property descriptors. ``color_by`` drives ``fillColor`` and ``size_by`` drives point
        ``radius``; use ``style_by``/``point_style_by`` for other style keys.
    extrusion_by, elevation_by : str or dict
        Convenience property descriptors for polygon height and base elevation.
    """

    hover_style: dict | None = None
    point_style_by: dict | None = None
    elevation: Any = 0
    color_by: Any = None
    size_by: Any = None
    extrusion_by: Any = None
    elevation_by: Any = None

    @classmethod
    def coerce(cls, options: "LayerOptions | Mapping[str, Any] | None") -> "LayerOptions":
        """``options`` as a ``LayerOptions``: ``None`` gives the defaults and a mapping is unpacked."""
        if options is None:
            return cls()
        if isinstance(options, cls):
            return options
        if isinstance(options, Mapping):
            valid = {field.name for field in dataclasses.fields(cls)}
            if unknown := set(options) - valid:
                raise TypeError(f"unknown layer option(s) {sorted(unknown)}; the options are {sorted(valid)}")
            return cls(**options)
        raise TypeError(f"options must be a LayerOptions, a dict or None, not {type(options).__name__}")

    def layer_kwargs(self) -> dict[str, Any]:
        """The ``Layer`` arguments these options stand for."""
        return {
            "hover_style": self.hover_style or {},
            "point_style_by": self.point_style_by or {},
            "elevation": self.elevation,
            "color_by": self.color_by,
            "size_by": self.size_by,
            "extrusion_by": self.extrusion_by,
            "elevation_by": self.elevation_by,
        }


class Style:
    """Compatibility wrapper for legacy load-time style config: a HARP style as a URL, a JSON string or a dict.

    The YAML styles of the legacy rendering engine are not supported: YAML text, or a URL whose path ends in ``.yaml``
    or ``.yml``, raises ``ValueError``. Other URLs are passed to the map as they are; their content is not checked.
    """

    def __init__(self, config: str | Mapping[str, Any]):
        self.config = _normalize_style_config(config)


def _normalize_style_config(config: str | Mapping[str, Any]) -> dict[str, Any]:
    if isinstance(config, str):
        text = config.strip()
        if not text:
            raise ValueError("Style.config expects a non-empty URL, JSON string, or mapping")
        if text.startswith(("http://", "https://")):
            # The HARP engine draws nothing with a YAML style (an empty map, no error): refuse it here instead.
            if urllib.parse.urlparse(text).path.lower().endswith((".yaml", ".yml")):
                raise ValueError(
                    "Style.config expects a HARP style (JSON): YAML styles (the legacy rendering engine's) are not "
                    "supported"
                )
            return {"url": text}

        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            raise ValueError(
                "Style.config expects a URL, a JSON string or a mapping: YAML styles (the legacy rendering engine's) "
                "are not supported"
            ) from None
        if not isinstance(parsed, dict):
            raise TypeError("Style JSON payload expects an object at the top level")
        return parsed
    if isinstance(config, Mapping):
        return json.loads(json.dumps(config))
    raise TypeError("Style.config expects a string or mapping")
