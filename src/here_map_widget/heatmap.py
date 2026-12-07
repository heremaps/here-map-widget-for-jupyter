###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################


"""The `Heatmap` provider: a density or value map of many points."""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import traitlets

try:
    import numpy as np

    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

from .layers import Provider


class Heatmap(Provider):
    """
    Density/value-based heatmap.

    Two input representations are supported:

    Legacy row-oriented representation::

        Heatmap(
            data=[
                {"lat": 52.5, "lng": 13.4, "value": 1.0},
                {"lat": 48.8, "lng": 2.3, "value": 2.0},
            ]
        )

    Binary column-oriented representation::

        Heatmap.from_data(dataframe_or_lazyframe)

    In binary mode, latitude, longitude, and value are stored together in
    ``heatmap_data`` as float32 buffers. The accompanying bounds allow the map
    to auto-fit without reading the coordinate buffers back into Python.
    """

    # Legacy representation.
    data = traitlets.List(default_value=[])

    # Fast binary representation.
    #
    # {
    #     "encoding": "float32",
    #     "length": int,
    #     "lat": bytes,
    #     "lng": bytes,
    #     "value": bytes,
    # }
    heatmap_data = traitlets.Dict(default_value={})

    # Bounds are kept outside the binary payload because Map needs them for
    # auto-fit and they are small JSON-compatible metadata.
    bounds = traitlets.Tuple(
        traitlets.Float(),
        traitlets.Float(),
        traitlets.Float(),
        traitlets.Float(),
        default_value=None,
        allow_none=True,
    )

    colors = traitlets.Dict(default_value={})
    interpolate = traitlets.Bool(False)
    opacity = traitlets.Float(1.0)
    assume_values = traitlets.Bool(False)
    # Options of H.data.heatmap.Provider. "density" adds up the values of the points near each pixel, so many points
    # saturate it; "value" shows their average, which keeps the contrast of values that are already per area (counts
    # of a grid cell, for example).
    type = traitlets.Enum(("density", "value"), default_value="density")
    # How coarse the drawing is, 0 (finest) to 3.
    coarseness = traitlets.Int(1, min=0, max=3)
    # How many levels of detail are computed, 1 to 8: more is sharper when zoomed out, and slower.
    sample_depth = traitlets.Int(4, min=1, max=8)

    def __init__(
        self,
        data: Sequence[dict] | None = None,
        *,
        heatmap_data: dict[str, Any] | None = None,
        bounds: tuple[float, float, float, float] | None = None,
        **kwargs: Any,
    ) -> None:
        if data is not None and heatmap_data is not None:
            raise ValueError("Provide either row-oriented 'data' or binary 'heatmap_data', not both.")

        super().__init__(
            data=[] if data is None else list(data),
            heatmap_data={} if heatmap_data is None else heatmap_data,
            bounds=bounds,
            **kwargs,
        )

    @classmethod
    def from_data(cls, data: Any, **kwargs: Any) -> "Heatmap":
        """
        Build a heatmap from records, Parquet paths, or dataframe-like data.

        Supported inputs include:

        - list[dict]
        - local or S3 Parquet path
        - sequence of Parquet paths
        - Polars DataFrame
        - Polars LazyFrame
        - pandas DataFrame
        - similar objects supporting ``obj[column]``
        """

        # Preserve the legacy list-of-dictionaries API.
        if isinstance(data, list):
            if not data:
                return cls(data=[], **kwargs)

            if isinstance(data[0], dict):
                return cls(data=data, **kwargs)

        # One Parquet path.
        if isinstance(data, (str, Path)):
            return cls.from_parquet(data, **kwargs)

        # Multiple Parquet paths, such as Athena result URIs.
        if isinstance(data, (list, tuple)) and data and all(isinstance(item, (str, Path)) for item in data):
            return cls.from_parquet(data, **kwargs)

        heatmap_data, bounds = cls._heatmap_buffers(data)

        return cls(
            heatmap_data=heatmap_data,
            bounds=bounds,
            **kwargs,
        )

    @classmethod
    def from_parquet(cls, path: Any, **kwargs: Any) -> "Heatmap":
        """
        Lazily scan one or more Parquet files using Polars.

        Polars is imported only when this constructor is used.
        """

        import polars as pl

        lazyframe = pl.scan_parquet(path)
        return cls.from_data(lazyframe, **kwargs)

    @staticmethod
    def _heatmap_buffers(
        obj: Any,
    ) -> tuple[
        dict[str, str | int | bytes],
        tuple[float, float, float, float] | None,
    ]:
        """
        Convert a dataframe-like object into float32 widget buffers.

        Expected columns:

        - ``lat``
        - ``lng``
        - optional ``value``; defaults to 1

        Returns ``(heatmap_data, bounds)``.
        """
        if not HAS_NUMPY:  # numpy is not a dependency of the package; pandas, polars and pyarrow bring it
            raise ImportError("Heatmap.from_data needs numpy: pip install numpy")
        lat, lng, value = Heatmap._columns(obj)
        heatmap_data: dict[str, str | int | bytes] = {
            "encoding": "float32-le",
            "length": len(lat),
            "lat": lat.tobytes(),
            "lng": lng.tobytes(),
            "value": value.tobytes(),
        }
        return heatmap_data, Heatmap._finite_bounds(lat, lng)

    @staticmethod
    def _columns(obj: Any) -> "tuple[np.ndarray, np.ndarray, np.ndarray]":
        """``lat``, ``lng`` and ``value`` (1 where there is none) as contiguous little-endian float32 arrays, the form
        the browser reads, after checking that they are three columns of the same length."""
        # Polars LazyFrame and similarly shaped lazy objects.
        if hasattr(obj, "collect"):
            obj = obj.collect()

        try:
            lat_column = Heatmap._column(obj, "lat")
            lng_column = Heatmap._column(obj, "lng")
        except (KeyError, TypeError, IndexError) as error:
            raise TypeError("Heatmap data must provide 'lat' and 'lng' columns.") from error

        lat = np.asarray(lat_column, dtype=np.float32)
        lng = np.asarray(lng_column, dtype=np.float32)

        if lat.ndim != 1 or lng.ndim != 1:
            raise ValueError("'lat' and 'lng' must be one-dimensional.")

        if len(lat) != len(lng):
            raise ValueError("'lat' and 'lng' must contain the same number of values.")

        try:
            value_column = Heatmap._column(obj, "value")
        except (KeyError, TypeError, IndexError):
            value = np.ones(len(lat), dtype=np.float32)
        else:
            value = np.asarray(value_column, dtype=np.float32)

        if value.ndim != 1:
            raise ValueError("'value' must be one-dimensional.")

        if len(value) != len(lat):
            raise ValueError("'lat', 'lng', and 'value' must have the same length.")

        return tuple(np.ascontiguousarray(column, dtype="<f4") for column in (lat, lng, value))

    @staticmethod
    def _column(obj: Any, name: str) -> Any:
        """``obj[name]``, with a missing column raised as ``KeyError``: polars raises its own ``ColumnNotFoundError``,
        which is not one, so a frame that lists its ``columns`` is checked against them first."""
        columns = getattr(obj, "columns", None)
        if columns is not None and not callable(columns) and name not in columns:
            raise KeyError(name)
        return obj[name]

    def _fit_points(self) -> "list[tuple[float, float]]":
        """The points a map fits its view to: the corners of ``bounds`` when set (a heatmap made by ``from_data``
        holds its points in buffers, not in ``data``), else the points of ``data``."""
        if self.bounds is not None:
            min_lat, min_lng, max_lat, max_lng = self.bounds
            return [(min_lat, min_lng), (max_lat, max_lng)]
        return [(point["lat"], point["lng"]) for point in self.data]

    @staticmethod
    def _finite_bounds(lat: "np.ndarray", lng: "np.ndarray") -> "tuple[float, float, float, float] | None":
        """``(min lat, min lng, max lat, max lng)`` of the points whose position is a number, or None if none is."""
        valid = np.isfinite(lat) & np.isfinite(lng)
        if not valid.any():
            return None
        valid_lat = lat[valid]
        valid_lng = lng[valid]
        return (
            float(valid_lat.min()),
            float(valid_lng.min()),
            float(valid_lat.max()),
            float(valid_lng.max()),
        )
