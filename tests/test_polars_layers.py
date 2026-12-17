###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""A polars frame is layer data: WKB, WKT or latitude and longitude columns become features, the other columns their
properties, and the result matches the one of the same data as a GeoDataFrame."""

import geopandas as gpd
import polars as pl
import pytest
import shapely
from shapely.geometry import mapping

from here_map_widget import Map
from here_map_widget._polars import polars_to_geojson, wkb_to_geojson, wkt_to_geojson

SHAPES = [
    "POINT (7.7 48.5)",
    "LINESTRING (7.7 48.5, 7.8 48.6, 7.9 48.55)",
    "POLYGON ((7.7 48.5, 7.8 48.5, 7.8 48.6, 7.7 48.6, 7.7 48.5), (7.72 48.52, 7.74 48.52, 7.74 48.54, 7.72 48.52))",
    "MULTIPOINT ((7.7 48.5), (7.8 48.6))",
    "MULTILINESTRING ((7.7 48.5, 7.8 48.6), (7.9 48.5, 7.95 48.55))",
    "MULTIPOLYGON (((7.7 48.5, 7.8 48.5, 7.8 48.6, 7.7 48.5)), ((8 49, 8.1 49, 8.1 49.1, 8 49)))",
    "GEOMETRYCOLLECTION (POINT (7.7 48.5), LINESTRING (7.7 48.5, 7.8 48.6))",
]


def as_lists(value):
    """GeoJSON with tuples as lists, so shapely's ``mapping`` compares to ours."""
    if isinstance(value, dict):
        return {key: as_lists(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [as_lists(item) for item in value]
    return value


@pytest.mark.parametrize("wkt", SHAPES, ids=lambda wkt: wkt.split()[0])
@pytest.mark.parametrize("byte_order", ["little", "big"])
def test_wkb_is_read_as_shapely_reads_it(wkt, byte_order):
    geometry = shapely.from_wkt(wkt)
    wkb = shapely.to_wkb(geometry, byte_order=0 if byte_order == "big" else 1)
    assert wkb_to_geojson(wkb) == as_lists(mapping(geometry))


@pytest.mark.parametrize("flavor", ["iso", "extended"])
def test_a_z_coordinate_is_dropped_and_an_srid_4326_is_accepted(flavor):
    geometry = shapely.from_wkt("LINESTRING Z (7.7 48.5 10, 7.8 48.6 20)")
    if flavor == "extended":
        wkb = shapely.to_wkb(shapely.set_srid(geometry, 4326), flavor="extended", include_srid=True)
    else:
        wkb = shapely.to_wkb(geometry, flavor="iso")
    assert wkb_to_geojson(wkb) == {"type": "LineString", "coordinates": [[7.7, 48.5], [7.8, 48.6]]}


def test_wkb_in_another_srid_or_cut_short_is_refused():
    geometry = shapely.set_srid(shapely.from_wkt("POINT (1 2)"), 3857)
    with pytest.raises(ValueError, match="SRID=3857"):
        wkb_to_geojson(shapely.to_wkb(geometry, flavor="extended", include_srid=True))
    with pytest.raises(ValueError, match="ends inside"):
        wkb_to_geojson(shapely.to_wkb(shapely.from_wkt(SHAPES[1]))[:-4])


@pytest.mark.parametrize("wkt", SHAPES, ids=lambda wkt: wkt.split()[0])
def test_wkt_is_read_as_shapely_reads_it(wkt):
    assert wkt_to_geojson(wkt) == as_lists(mapping(shapely.from_wkt(wkt)))


@pytest.mark.parametrize("encode", [shapely.to_wkb, shapely.to_wkt], ids=["wkb", "wkt"])
@pytest.mark.parametrize("lazy", [False, True], ids=["frame", "lazy"])
def test_a_frame_gives_the_features_of_the_same_geodataframe(encode, lazy):
    geometries = [shapely.from_wkt(wkt) for wkt in SHAPES[:6]]
    names = [f"shape {i}" for i in range(len(geometries))]
    frame = pl.DataFrame({"name": names, "rank": list(range(len(geometries))), "geometry": encode(geometries)})
    expected = gpd.GeoDataFrame({"name": names, "rank": list(range(len(geometries)))}, geometry=geometries)
    expected_features = [
        {"type": "Feature", "properties": f["properties"], "geometry": as_lists(f["geometry"])}
        for f in expected.__geo_interface__["features"]
    ]
    collection = polars_to_geojson(frame.lazy() if lazy else frame)
    assert collection["type"] == "FeatureCollection"
    if encode is shapely.to_wkt:  # WKT text rounds the coordinates the way shapely writes them
        for ours, theirs in zip(collection["features"], expected_features, strict=True):
            assert ours["properties"] == theirs["properties"]
            assert shapely.equals_exact(
                shapely.geometry.shape(ours["geometry"]), shapely.geometry.shape(theirs["geometry"]), 1e-9
            )
    else:
        assert collection["features"] == expected_features


@pytest.mark.parametrize(
    "lat, lng", [("lat", "lng"), ("latitude", "longitude"), ("lat", "lon")], ids=["lat-lng", "long-names", "lat-lon"]
)
def test_latitude_and_longitude_columns_give_points_and_null_rows_are_left_out(lat, lng):
    frame = pl.DataFrame({lat: [48.5, None, 48.6], lng: [7.7, 7.8, 7.9], "count": [3, 4, 5]})
    collection = polars_to_geojson(frame)
    assert collection["features"] == [
        {"type": "Feature", "properties": {"count": 3}, "geometry": {"type": "Point", "coordinates": [7.7, 48.5]}},
        {"type": "Feature", "properties": {"count": 5}, "geometry": {"type": "Point", "coordinates": [7.9, 48.6]}},
    ]


def test_a_geometry_column_wins_over_latitude_and_longitude_and_a_null_geometry_is_left_out():
    frame = pl.DataFrame({"lat": [1.0, 2.0], "lng": [3.0, 4.0], "wkt": ["POINT (7.7 48.5)", None]})
    assert polars_to_geojson(frame)["features"] == [
        {
            "type": "Feature",
            "properties": {"lat": 1.0, "lng": 3.0},
            "geometry": {"type": "Point", "coordinates": [7.7, 48.5]},
        }
    ]


def test_a_frame_without_a_known_column_is_refused_with_the_names_it_takes():
    with pytest.raises(TypeError, match=r"named one of geometry, geom, wkb, wkt .* it has x, y\. Rename"):
        polars_to_geojson(pl.DataFrame({"x": [1.0], "y": [2.0]}))
    with pytest.raises(TypeError, match="must hold WKB bytes or WKT text, not int"):
        polars_to_geojson(pl.DataFrame({"geometry": [1]}))


def test_add_layer_draws_a_polars_frame_and_a_list_of_frames():
    m = Map(api_key="test")
    frame = pl.DataFrame({"lat": [48.5, 48.6], "lng": [7.7, 7.8], "name": ["a", "b"]})
    layer = m.add_layer(frame, tooltip="name")
    data = layer.source.data
    assert [f["properties"]["name"] for f in data["features"]] == ["a", "b"]
    layers = m.add_layer([frame, frame.lazy()])
    assert len(layers) == 2
