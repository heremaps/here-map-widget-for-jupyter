###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The 1.x geometry classes, and the object= and bbox= arguments of the shapes that take them."""

import pytest

from here_map_widget import (
    WKT,
    Bbox,
    GeoMultiPolygon,
    GeoPolygon,
    LineString,
    Map,
    MultiLineString,
    Polygon,
    Polyline,
    Rectangle,
)

pytestmark = pytest.mark.filterwarnings("ignore:.*is deprecated:DeprecationWarning")


@pytest.mark.filterwarnings("default")
@pytest.mark.parametrize(
    ("make", "name"),
    [
        (lambda: LineString([0, 0, 0]), "LineString"),
        (lambda: MultiLineString(), "MultiLineString"),
        (lambda: GeoPolygon(LineString([0, 0, 0])), "GeoPolygon"),
        (lambda: GeoMultiPolygon(), "GeoMultiPolygon"),
    ],
)
def test_geometry_helpers_are_deprecated(make, name):
    """Each helper warns on creation, and the warning points at the caller's line."""
    with pytest.warns(DeprecationWarning, match=f"{name} is deprecated") as caught:
        make()
    assert caught[0].filename == __file__


def test_chloropleth_alias_is_gone():
    import here_map_widget

    assert not hasattr(here_map_widget, "Chloropleth")


def _square(x0, y0, size):
    return LineString([x0, y0, 0, x0, y0 + size, 0, x0 + size, y0 + size, 0])


def test_a_line_string_is_flat_lat_lng_alt_triples_and_push_point_appends_one():
    line = LineString([1, 2, 0, 3, 4, 10])
    line.push_point(5, 6)
    assert line.points == [1.0, 2.0, 0.0, 3.0, 4.0, 10.0, 5.0, 6.0, 0.0]
    assert line.lat_lngs() == [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]]
    with pytest.raises(ValueError, match="triples"):
        LineString([1, 2])


def test_a_polyline_copies_the_points_of_its_object():
    line = LineString([1, 2, 0, 3, 4, 0])
    polyline = Polyline(object=line, style={"lineWidth": 3})
    assert polyline.points == [[1.0, 2.0], [3.0, 4.0]]
    line.push_point(5, 6)
    assert len(polyline.points) == 2  # a copy, made once
    assert Polyline(object=WKT("LINESTRING (2 1, 4 3)")).points == [[1.0, 2.0], [3.0, 4.0]]


def test_a_polygon_copies_the_exterior_and_the_holes_of_its_object():
    polygon = GeoPolygon(_square(0, 0, 4), [_square(1, 1, 1)])
    shape = Polygon(object=polygon)
    assert shape.points == [[0.0, 0.0], [0.0, 4.0], [4.0, 4.0]]
    assert shape.holes == [[[1.0, 1.0], [1.0, 2.0], [2.0, 2.0]]]
    assert Polygon(object=_square(0, 0, 1)).holes == []
    assert Polygon(object=WKT("POLYGON ((0 0, 1 0, 1 1, 0 0))")).points == [[0.0, 0.0], [0.0, 1.0], [1.0, 1.0]]


def test_a_rectangle_takes_a_bbox():
    assert Rectangle(bbox=Bbox(top=2, left=1, bottom=0, right=3)).bounds == [[0.0, 1.0], [2.0, 3.0]]


@pytest.mark.parametrize(
    ("build", "error", "message"),
    [
        (lambda: Polyline(points=[(0, 0), (1, 1)], object=LineString()), TypeError, "either points or object"),
        (lambda: Polygon(points=[(0, 0)], object=_square(0, 0, 1)), TypeError, "either points and holes"),
        (lambda: Rectangle(bounds=((0, 0), (1, 1)), bbox=Bbox(1, 0, 0, 1)), TypeError, "either bounds or bbox"),
        (lambda: Polyline(object=MultiLineString([LineString()])), TypeError, "MultiLineString.to_objects"),
        (lambda: Polygon(object=GeoMultiPolygon()), TypeError, "GeoMultiPolygon.to_objects"),
        (lambda: Polyline(object="LINESTRING (0 0, 1 1)"), TypeError, "expects a geometry, got str"),
        (lambda: Polygon(object=WKT("POINT (1 2)")), ValueError, "exactly one polygon"),
    ],
)
def test_wrong_geometries_are_refused(build, error, message):
    with pytest.raises(error, match=message):
        build()


def test_the_collections_push_add_and_remove_like_before_and_refuse_doubles():
    first, second, third = LineString(), LineString(), LineString()
    lines = MultiLineString([first])
    lines.push_line(second)
    lines.add_lines([third])
    lines.remove_line(second)
    assert lines.lines == [first, third]
    with pytest.raises(ValueError, match="already there"):
        lines.push_line(first)
    with pytest.raises(ValueError, match="not there"):
        lines.remove_line(second)
    with pytest.raises(TypeError, match="LineString instances"):
        lines.push_line(GeoPolygon(first))

    polygon = GeoPolygon(_square(0, 0, 4))
    hole = _square(1, 1, 1)
    polygon.push_hole(hole)
    polygon.remove_hole(hole)
    polygon.add_holes([hole])
    assert polygon.holes == [hole]
    with pytest.raises(TypeError, match="exterior ring"):
        polygon.set_exterior([0, 0, 0])

    polygons = GeoMultiPolygon()
    polygons.push_polygon(polygon)
    polygons.add_polygons([GeoPolygon(_square(5, 5, 1))])
    polygons.remove_polygon(polygon)
    assert len(polygons.polygons) == 1


def test_the_pre_3_keyword_names_work():
    line = LineString(points=[0, 0, 0, 1, 1, 0])
    assert MultiLineString(lines=[line]).lines == [line]
    polygon = GeoPolygon(linestring=_square(0, 0, 1), holes=[])
    assert GeoMultiPolygon(polygons=[polygon]).polygons == [polygon]


def test_multi_geometries_become_one_map_object_each():
    m = Map(api_key="test")
    lines = MultiLineString([LineString([0, 0, 0, 1, 1, 0]), LineString([2, 2, 0, 3, 3, 0])])
    polygons = GeoMultiPolygon([GeoPolygon(_square(0, 0, 1)), GeoPolygon(_square(5, 5, 1), [_square(5.2, 5.2, 0.2)])])
    m.add_object(lines.to_objects(style={"strokeColor": "red"}))
    m.add_object(polygons.to_objects())
    assert [p["points"] for p in m._polylines_data] == [[[0.0, 0.0], [1.0, 1.0]], [[2.0, 2.0], [3.0, 3.0]]]
    assert [p["style"] for p in m._polylines_data] == [{"strokeColor": "red"}] * 2
    assert [len(p["holes"]) for p in m._polygons_data] == [0, 1]
