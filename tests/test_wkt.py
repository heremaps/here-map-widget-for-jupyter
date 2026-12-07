###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""WKT: the parser, and WKT on a map as a group of markers, polylines and polygons."""

import pytest

from here_map_widget import WKT, Map, Marker, Polygon, Polyline
from here_map_widget._wkt import parse_wkt


@pytest.fixture
def m():
    return Map(api_key="test")


@pytest.mark.parametrize(
    ("text", "parts"),
    [
        ("POINT (7.75 48.58)", [("point", [48.58, 7.75])]),
        ("point(7.75 48.58)", [("point", [48.58, 7.75])]),
        ("POINT Z (7.75 48.58 140)", [("point", [48.58, 7.75])]),
        ("POINT ZM (7.75 48.58 140 1)", [("point", [48.58, 7.75])]),
        ("SRID=4326;POINT (7.75 48.58)", [("point", [48.58, 7.75])]),
        ("LINESTRING (0 0, 1 2)", [("line", [[0.0, 0.0], [2.0, 1.0]])]),
        ("POLYGON ((0 0, 4 0, 4 3, 0 0))", [("polygon", [[[0.0, 0.0], [0.0, 4.0], [3.0, 4.0]]])]),
        (
            "POLYGON ((0 0, 4 0, 4 4, 0 4, 0 0), (1 1, 2 1, 2 2, 1 1))",
            [("polygon", [[[0.0, 0.0], [0.0, 4.0], [4.0, 4.0], [4.0, 0.0]], [[1.0, 1.0], [1.0, 2.0], [2.0, 2.0]]])],
        ),
        ("MULTIPOINT ((1 2), (3 4))", [("point", [2.0, 1.0]), ("point", [4.0, 3.0])]),
        ("MULTIPOINT (1 2, 3 4)", [("point", [2.0, 1.0]), ("point", [4.0, 3.0])]),
        (
            "MULTILINESTRING ((0 0, 1 1), (2 2, 3 3))",
            [("line", [[0.0, 0.0], [1.0, 1.0]]), ("line", [[2.0, 2.0], [3.0, 3.0]])],
        ),
        (
            "MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)), ((5 5, 6 5, 6 6, 5 5)))",
            [("polygon", [[[0.0, 0.0], [0.0, 1.0], [1.0, 1.0]]]), ("polygon", [[[5.0, 5.0], [5.0, 6.0], [6.0, 6.0]]])],
        ),
        (
            "GEOMETRYCOLLECTION (POINT (1 2), LINESTRING (0 0, 1e1 -2.5))",
            [("point", [2.0, 1.0]), ("line", [[0.0, 0.0], [-2.5, 10.0]])],
        ),
        ("POINT EMPTY", []),
        ("GEOMETRYCOLLECTION EMPTY", []),
        ("", []),
    ],
)
def test_parse_wkt(text, parts):
    assert parse_wkt(text) == parts


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("POINT (1)", "a coordinate has 1 numbers"),
        ("POINT (1 2 3 4 5)", "a coordinate has 5 numbers"),
        ("CIRCULARSTRING (0 0, 1 1, 2 0)", "cannot draw: CIRCULARSTRING"),
        ("SRID=3857;POINT (1 2)", "only WGS 84"),
        ("POINT (1 2) POINT (3 4)", "after the geometry"),
        ("POINT (1 2", "expected )"),
        ("POLYGON ((0 0, 1 1, 0 0))", "at least 3 distinct points"),
        ("POINT [1 2]", "unexpected '[1 2]'"),
    ],
)
def test_parse_wkt_refuses(text, message):
    with pytest.raises(ValueError, match=message.replace("(", r"\(").replace(")", r"\)").replace("[", r"\[")):
        parse_wkt(text)


def test_a_wkt_is_the_map_objects_that_draw_it():
    wkt = WKT(
        "GEOMETRYCOLLECTION (POINT (7.75 48.58), LINESTRING (0 0, 1 1), POLYGON ((0 0, 4 0, 4 4, 0 0), (1 1, 2 1, 2 2, 1 1)))",
        style={"lineWidth": 4},
    )
    marker, line, polygon = wkt.objects()
    assert isinstance(marker, Marker) and (marker.lat, marker.lng) == (48.58, 7.75)
    assert isinstance(line, Polyline) and line.style == {"lineWidth": 4}
    assert isinstance(polygon, Polygon)
    assert polygon.holes == [[[1.0, 1.0], [1.0, 2.0], [2.0, 2.0]]]
    assert polygon.style == {"lineWidth": 4}


def test_a_bad_wkt_is_refused_and_leaves_the_old_geometry():
    wkt = WKT("POINT (1 2)")
    with pytest.raises(ValueError):
        wkt.data = "POINT (1"
    assert wkt.data == "POINT (1 2)"
    assert len(wkt.objects()) == 1


def test_add_and_remove_a_wkt(m):
    wkt = WKT("MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)), ((5 5, 6 5, 6 6, 5 5)))")
    m.add_object(wkt)
    assert [p["points"] for p in m._polygons_data] == [
        [[0.0, 0.0], [0.0, 1.0], [1.0, 1.0]],
        [[5.0, 5.0], [5.0, 6.0], [6.0, 6.0]],
    ]
    m.remove_object(wkt)
    assert m._polygons_data == []


def test_changing_data_or_style_redraws_a_wkt_on_the_map(m):
    wkt = WKT("POINT (1 2)")
    m.add_object(wkt)
    assert len(m._markers_data) == 1
    wkt.data = "LINESTRING (0 0, 1 1)"
    assert m._markers_data == []
    assert [p["points"] for p in m._polylines_data] == [[[0.0, 0.0], [1.0, 1.0]]]
    wkt.style = {"strokeColor": "red"}
    assert [p["style"] for p in m._polylines_data] == [{"strokeColor": "red"}]
    m.remove_object(wkt)
    assert m._polylines_data == []


def test_a_wkt_on_the_map_fits_it_when_auto_fit_is_on():
    m = Map(api_key="test", auto_fit=True)
    m.add_object(WKT("LINESTRING (7.7 48.5, 7.8 48.6)"))
    assert m._auto_fit_bounds == (48.5, 7.7, 48.6, 7.8)
