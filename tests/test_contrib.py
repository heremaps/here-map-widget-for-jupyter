###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Tests for optional GeoPandas/Shapely interop (``here_map_widget.contrib``)."""

import pytest

from here_map_widget.contrib import to_geojson


class _FakeGeoInterfaceObject:
    """A minimal stand-in for a Shapely geometry/GeoDataFrame, with no optional dependency.

    Proves ``to_geojson`` only duck-types on ``__geo_interface__``/``crs``/
    ``to_crs`` -- never imports geopandas or shapely -- so this test (unlike
    the ones below) always runs, even without the ``contrib`` extra installed.
    """

    def __init__(self, geo_interface, crs=None, reprojected=None):
        self.__geo_interface__ = geo_interface
        self.crs = crs
        self._reprojected = reprojected

    def to_crs(self, epsg):
        assert epsg == 4326
        return self._reprojected


class _FakeCRS:
    def __init__(self, epsg):
        self._epsg = epsg

    def to_epsg(self):
        return self._epsg


def test_to_geojson_passes_a_geojson_dict_through_unchanged():
    geojson = {"type": "Point", "coordinates": [7.75, 48.58]}
    assert to_geojson(geojson) is geojson


def test_to_geojson_reads_the_geo_interface_protocol():
    fake = _FakeGeoInterfaceObject({"type": "Point", "coordinates": (7.75, 48.58)})
    assert to_geojson(fake) == {"type": "Point", "coordinates": (7.75, 48.58)}


def test_to_geojson_rejects_objects_without_a_geo_interface():
    with pytest.raises(TypeError, match="__geo_interface__"):
        to_geojson(object())


def test_to_geojson_reprojects_a_non_wgs84_crs_first():
    reprojected = _FakeGeoInterfaceObject({"type": "Point", "coordinates": (7.75, 48.58)})
    fake = _FakeGeoInterfaceObject(
        {"type": "Point", "coordinates": (860000.0, 6220000.0)},
        crs=_FakeCRS(3857),
        reprojected=reprojected,
    )
    assert to_geojson(fake) == {"type": "Point", "coordinates": (7.75, 48.58)}


def test_to_geojson_skips_reprojection_when_crs_is_already_wgs84():
    fake = _FakeGeoInterfaceObject(
        {"type": "Point", "coordinates": (7.75, 48.58)},
        crs=_FakeCRS(4326),
        reprojected=_FakeGeoInterfaceObject({"type": "Point", "coordinates": (0.0, 0.0)}),
    )
    assert to_geojson(fake) == {"type": "Point", "coordinates": (7.75, 48.58)}


def test_to_geojson_skips_reprojection_when_there_is_no_crs():
    # A plain Shapely geometry has no crs concept -- to_crs must never be called.
    fake = _FakeGeoInterfaceObject({"type": "Point", "coordinates": (7.75, 48.58)})
    fake.to_crs = lambda epsg: (_ for _ in ()).throw(AssertionError("to_crs should not be called"))
    assert to_geojson(fake) == {"type": "Point", "coordinates": (7.75, 48.58)}


def test_to_geojson_with_a_real_shapely_geometry():
    shapely = pytest.importorskip("shapely")
    point = shapely.geometry.Point(7.75, 48.58)
    assert to_geojson(point) == {"type": "Point", "coordinates": (7.75, 48.58)}


def test_to_geojson_with_a_real_geodataframe():
    gpd = pytest.importorskip("geopandas")
    shapely = pytest.importorskip("shapely")
    gdf = gpd.GeoDataFrame(
        {"name": ["Strasbourg Cathedral"]},
        geometry=[shapely.geometry.Point(7.7510, 48.5818)],
        crs="EPSG:4326",
    )
    geojson = to_geojson(gdf)
    assert geojson["type"] == "FeatureCollection"
    assert len(geojson["features"]) == 1
    assert geojson["features"][0]["geometry"] == {"type": "Point", "coordinates": (7.7510, 48.5818)}
    assert geojson["features"][0]["properties"] == {"name": "Strasbourg Cathedral"}


def test_to_geojson_reprojects_a_real_geodataframe_to_wgs84():
    gpd = pytest.importorskip("geopandas")
    shapely = pytest.importorskip("shapely")
    gdf = gpd.GeoDataFrame(
        {"name": ["origin"]},
        geometry=[shapely.geometry.Point(0.0, 0.0)],
        crs="EPSG:3857",
    )
    geojson = to_geojson(gdf)
    assert geojson["features"][0]["geometry"] == {"type": "Point", "coordinates": (0.0, 0.0)}


def test_to_geojson_gives_a_browser_frame_object_column_labels(monkeypatch):
    """In the xeus kernel, pyarrow-backed column labels break ``__geo_interface__``; see contrib."""
    gpd = pytest.importorskip("geopandas")
    shapely = pytest.importorskip("shapely")
    from here_map_widget import contrib

    gdf = gpd.GeoDataFrame(
        {"name": ["Strasbourg Cathedral"]},
        geometry=[shapely.geometry.Point(7.7510, 48.5818)],
        crs="EPSG:4326",
    )
    seen = {}
    original = gpd.GeoDataFrame.__geo_interface__.fget

    def spy(self):
        seen["label_dtype"] = self.columns.dtype
        return original(self)

    monkeypatch.setattr(gpd.GeoDataFrame, "__geo_interface__", property(spy))
    monkeypatch.setattr(contrib.sys, "platform", "emscripten")

    geojson = to_geojson(gdf)

    assert seen["label_dtype"] == object
    assert geojson["features"][0]["properties"] == {"name": "Strasbourg Cathedral"}
    assert list(gdf.columns) == ["name", "geometry"]  # the caller's frame is untouched


def test_to_geojson_leaves_a_desktop_frame_alone(monkeypatch):
    gpd = pytest.importorskip("geopandas")
    shapely = pytest.importorskip("shapely")
    from here_map_widget import contrib

    gdf = gpd.GeoDataFrame({"name": ["x"]}, geometry=[shapely.geometry.Point(1.0, 2.0)], crs="EPSG:4326")
    monkeypatch.setattr(contrib.sys, "platform", "darwin")
    assert contrib._with_plain_column_labels(gdf) is gdf
    geoseries = gdf.geometry
    assert contrib._with_plain_column_labels(geoseries) is geoseries
