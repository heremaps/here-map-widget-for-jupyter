# Copyright (C) 2019-2026 HERE Europe B.V.
# SPDX-License-Identifier: MIT

"""Optional GeoPandas/Shapely interop, used by ``Map.add_layer``.

Neither GeoPandas nor Shapely is a hard dependency of this package -- install
them via the ``contrib`` extra (``pip install here-map-widget-for-jupyter[contrib]``)
only if a project actually needs them. This module never imports either: it
duck-types on ``__geo_interface__`` (https://gist.github.com/sgillies/2217756),
the protocol both libraries (and e.g. fiona) implement on their geometry/
GeoDataFrame/GeoSeries objects, so it works against whatever version of
either happens to be installed without a direct dependency on it.
"""

import sys
from typing import Any

from ._polars import is_polars_frame, polars_to_geojson

_WGS84_EPSG = 4326


def to_geojson(obj: Any) -> dict:
    """A GeoJSON dict for ``obj``.

    ``obj`` is either already a GeoJSON ``Feature``/``FeatureCollection``/
    geometry dict (returned as-is), or anything implementing
    ``__geo_interface__`` -- a GeoPandas ``GeoDataFrame``/``GeoSeries``, a
    Shapely geometry, or similar -- or a polars ``DataFrame``/``LazyFrame``
    with a WKB or WKT geometry column or latitude and longitude columns (see
    ``_polars``). If ``obj`` carries a ``crs`` (GeoPandas)
    that isn't WGS84, it's reprojected first via ``to_crs`` -- GeoJSON (RFC
    7946) and HERE Maps both expect WGS84 lon/lat coordinates.
    """
    if isinstance(obj, dict):
        return obj
    if is_polars_frame(obj):
        return polars_to_geojson(obj)
    obj = _reprojected_to_wgs84(obj)
    obj = _with_plain_column_labels(obj)
    geo_interface = getattr(obj, "__geo_interface__", None)
    if geo_interface is None:
        raise TypeError(
            "expected a GeoJSON dict or an object implementing __geo_interface__ "
            f"(e.g. a GeoDataFrame/GeoSeries or Shapely geometry), got {type(obj).__name__}"
        )
    return geo_interface


def _reprojected_to_wgs84(obj: Any) -> Any:
    """``obj.to_crs(epsg=4326)`` if ``obj`` carries a non-WGS84 ``crs``, else ``obj`` unchanged.

    Duck-typed on GeoPandas' ``crs``/``to_crs`` rather than importing it, so
    plain Shapely geometries (no ``crs`` concept) pass through untouched.
    """
    crs = getattr(obj, "crs", None)
    to_crs = getattr(obj, "to_crs", None)
    if crs is None or not callable(to_crs):
        return obj
    to_epsg = getattr(crs, "to_epsg", None)
    if callable(to_epsg) and to_epsg() == _WGS84_EPSG:
        return obj
    return to_crs(epsg=_WGS84_EPSG)


def _with_plain_column_labels(obj: Any) -> Any:
    """``obj`` with its column labels as a plain object ``Index``, in the browser only.

    pandas 3 stores string labels in pyarrow. In the xeus-python (emscripten) kernel, pyarrow's
    ``take`` reads its 32-bit index array wrongly, so GeoPandas' ``__geo_interface__`` (which
    calls ``columns.drop(<geometry column>)``) fails with ``ArrowIndexError: Index 1913...
    out of bounds``. An object ``Index`` takes the NumPy path instead. Returns a shallow copy,
    so the caller's frame is not modified; anything without string ``columns`` (a GeoSeries,
    a Shapely geometry) is returned unchanged.

    Root cause, reported upstream: https://github.com/apache/arrow/issues/55734
    (``pa.array`` of a numpy int32 array returns int64 on wasm32). Remove this helper once a
    fixed pyarrow reaches the xeus-python environment.
    """
    if sys.platform != "emscripten":
        return obj
    columns = getattr(obj, "columns", None)
    if columns is None or getattr(columns, "dtype", None) in (None, object) or not hasattr(obj, "copy"):
        return obj
    plain = obj.copy(deep=False)
    plain.columns = columns.astype(object)
    return plain
