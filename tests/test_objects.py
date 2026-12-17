###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Tests for map object classes (Icon, Marker, Polyline, Polygon, Rectangle, Circle, WKT)."""

import base64
from pathlib import Path

import pytest
import traitlets

from here_map_widget import WKT, Circle, Icon, Map, Marker, Polygon, Polyline, Rectangle


@pytest.fixture
def map_widget():
    return Map(api_key="an_api_key")


@pytest.fixture
def marker():
    return Marker(lat=48.5818, lng=7.7510)


# Icon


def test_icon_accepts_height_and_width():
    icon = Icon("http://x/pin.png", height=30, width=30)
    assert icon.bitmap == "http://x/pin.png"
    assert icon.height == 30
    assert icon.width == 30


def test_icon_accepts_anchor():
    anchor = {"x": 10, "y": 20}
    icon = Icon("http://x/pin.png", anchor=anchor)
    assert icon.anchor == anchor


def test_icon_accepts_pathlike_and_embeds_file(tmp_path):
    image_path = tmp_path / "marker.png"
    image_bytes = b"\x89PNG\r\n\x1a\npng-bytes"
    image_path.write_bytes(image_bytes)
    icon = Icon(image_path, height=30, width=30)
    assert icon.bitmap == f"data:image/png;base64,{base64.b64encode(image_bytes).decode('ascii')}"
    assert icon.height == 30
    assert icon.width == 30


def test_icon_from_file_embeds_file(tmp_path):
    image_path = tmp_path / "marker.svg"
    image_bytes = b"<svg xmlns='http://www.w3.org/2000/svg'></svg>"
    image_path.write_bytes(image_bytes)
    icon = Icon.from_file(Path(image_path), anchor={"x": 1, "y": 2})
    assert icon.bitmap == f"data:image/svg+xml;base64,{base64.b64encode(image_bytes).decode('ascii')}"
    assert icon.anchor == {"x": 1, "y": 2}


def test_icon_keeps_nonexistent_relative_string_as_string():
    icon = Icon("marker_image.png")
    assert icon.bitmap == "marker_image.png"


def test_icon_keeps_existing_relative_string_as_string(tmp_path, monkeypatch):
    image_path = tmp_path / "marker.png"
    image_path.write_bytes(b"\x89PNG\r\n\x1a\npng-bytes")
    monkeypatch.chdir(tmp_path)
    icon = Icon("marker.png")
    assert icon.bitmap == "marker.png"


# Marker


def test_marker_defaults():
    m = Marker()
    assert (m.lat, m.lng, m.data, m.draggable, m.icon) == (0.0, 0.0, "", False, "")
    assert m.icon_height is None
    assert m.icon_width is None
    assert (m.info, m.evt_type, m.show_bubble) == ("", "tap", False)


def test_marker_accepts_kwargs():
    m = Marker(lat=48.5818, lng=7.7510, data="Cathedral", draggable=True, icon="http://x/pin.png")
    assert m.lat == 48.5818
    assert m.lng == 7.7510
    assert m.data == "Cathedral"
    assert m.draggable is True
    assert m.icon == "http://x/pin.png"


def test_marker_accepts_legacy_icon_value_object():
    m = Marker(icon=Icon("http://x/pin.png"))
    assert m.icon == "http://x/pin.png"


def test_marker_extracts_icon_dimensions():
    icon = Icon("http://x/pin.png", height=40, width=50, anchor={"x": 5, "y": 10})
    m = Marker(icon=icon)
    assert m.icon == "http://x/pin.png"
    assert m.icon_height == 40
    assert m.icon_width == 50
    assert m.icon_anchor == {"x": 5, "y": 10}


def test_marker_accepts_info_bubble_kwargs():
    m = Marker(info="<b>hi</b>", evt_type="pointerenter", show_bubble=True)
    assert m.info == "<b>hi</b>"
    assert m.evt_type == "pointerenter"
    assert m.show_bubble is True


def test_add_marker_rejects_non_marker(map_widget):
    with pytest.raises(TypeError):
        map_widget.add_object([48.5818, 7.7510])


def test_add_marker_populates_markers_data(map_widget, marker):
    map_widget.add_object(marker)
    assert map_widget._markers_data == [
        {
            "lat": 48.5818,
            "lng": 7.7510,
            "data": "",
            "draggable": False,
            "icon": "",
            "icon_height": None,
            "icon_width": None,
            "icon_anchor": None,
            "info": "",
            "evt_type": "tap",
            "show_bubble": False,
            "id": id(marker),
        }
    ]


def test_marker_unspecified_icon_dimensions_remain_unset_in_marker_data(map_widget):
    marker = Marker(icon=Icon("http://x/pin.png"))
    map_widget.add_object(marker)
    assert map_widget._markers_data[0]["icon_height"] is None
    assert map_widget._markers_data[0]["icon_width"] is None


def test_add_marker_is_idempotent(map_widget, marker):
    map_widget.add_object(marker)
    map_widget.add_object(marker)
    assert len(map_widget._markers_data) == 1


def test_add_marker_supports_multiple_markers(map_widget):
    a = Marker(lat=1.0, lng=1.0)
    b = Marker(lat=2.0, lng=2.0)
    map_widget.add_object(a)
    map_widget.add_object(b)
    assert [d["lat"] for d in map_widget._markers_data] == [1.0, 2.0]


def test_remove_marker(map_widget, marker):
    map_widget.add_object(marker)
    map_widget.remove_object(marker)
    assert map_widget._markers_data == []


def test_remove_marker_never_added_is_a_noop(map_widget, marker):
    map_widget.remove_object(marker)
    assert map_widget._markers_data == []


def test_moving_a_marker_resyncs_markers_data(map_widget, marker):
    map_widget.add_object(marker)
    marker.lat = 45.75049
    marker.lng = 4.84418
    assert map_widget._markers_data == [
        {
            "lat": 45.75049,
            "lng": 4.84418,
            "data": "",
            "draggable": False,
            "icon": "",
            "icon_height": None,
            "icon_width": None,
            "icon_anchor": None,
            "info": "",
            "evt_type": "tap",
            "show_bubble": False,
            "id": id(marker),
        }
    ]


def test_setting_marker_icon_resyncs_markers_data(map_widget, marker):
    map_widget.add_object(marker)
    marker.icon = "http://x/pin.png"
    assert map_widget._markers_data[0]["icon"] == "http://x/pin.png"


def test_removed_marker_no_longer_resyncs_markers_data(map_widget, marker):
    map_widget.add_object(marker)
    map_widget.remove_object(marker)
    marker.lat = 12.0
    assert map_widget._markers_data == []


# Polyline


def test_polyline_defaults():
    p = Polyline()
    assert p.points == []
    assert p.style == {}


def test_polyline_accepts_points_and_style():
    p = Polyline(points=[(48.58, 7.75), (45.75, 4.84)], style={"strokeColor": "red"})
    assert p.points == [[48.58, 7.75], [45.75, 4.84]]
    assert p.style == {"strokeColor": "red"}


def test_add_polyline_rejects_non_polyline(map_widget):
    with pytest.raises(TypeError):
        map_widget.add_object([[48.58, 7.75], [45.75, 4.84]])


def test_add_polyline_populates_polylines_data(map_widget):
    p = Polyline(points=[(48.58, 7.75), (45.75, 4.84)])
    map_widget.add_object(p)
    assert map_widget._polylines_data == [{"points": [[48.58, 7.75], [45.75, 4.84]], "style": {}, "id": id(p)}]


def test_add_polyline_is_idempotent(map_widget):
    p = Polyline()
    map_widget.add_object(p)
    map_widget.add_object(p)
    assert len(map_widget._polylines_data) == 1


def test_remove_polyline(map_widget):
    p = Polyline()
    map_widget.add_object(p)
    map_widget.remove_object(p)
    assert map_widget._polylines_data == []


def test_remove_polyline_never_added_is_a_noop(map_widget):
    map_widget.remove_object(Polyline())
    assert map_widget._polylines_data == []


def test_changing_polyline_points_resyncs_polylines_data(map_widget):
    p = Polyline(points=[(48.58, 7.75)])
    map_widget.add_object(p)
    p.points = [[0.0, 0.0]]
    assert map_widget._polylines_data == [{"points": [[0.0, 0.0]], "style": {}, "id": id(p)}]


def test_removed_polyline_no_longer_resyncs_polylines_data(map_widget):
    p = Polyline()
    map_widget.add_object(p)
    map_widget.remove_object(p)
    p.points = [(0.0, 0.0)]
    assert map_widget._polylines_data == []


# Polygon


def test_polygon_defaults():
    p = Polygon()
    assert p.points == []
    assert p.style == {}


def test_add_polygon_rejects_non_polygon(map_widget):
    with pytest.raises(TypeError):
        map_widget.add_object([[48.58, 7.75], [45.75, 4.84], [52.5, 13.4]])


def test_add_polygon_populates_polygons_data(map_widget):
    p = Polygon(points=[(48.58, 7.75), (45.75, 4.84), (52.5, 13.4)], style={"fillColor": "blue"})
    map_widget.add_object(p)
    assert map_widget._polygons_data == [
        {
            "points": [[48.58, 7.75], [45.75, 4.84], [52.5, 13.4]],
            "holes": [],
            "style": {"fillColor": "blue"},
            "extrusion": 0.0,
            "elevation": 0.0,
            "id": id(p),
        }
    ]


def test_add_polygon_is_idempotent(map_widget):
    p = Polygon()
    map_widget.add_object(p)
    map_widget.add_object(p)
    assert len(map_widget._polygons_data) == 1


def test_remove_polygon(map_widget):
    p = Polygon()
    map_widget.add_object(p)
    map_widget.remove_object(p)
    assert map_widget._polygons_data == []


def test_remove_polygon_never_added_is_a_noop(map_widget):
    map_widget.remove_object(Polygon())
    assert map_widget._polygons_data == []


def test_changing_polygon_style_resyncs_polygons_data(map_widget):
    p = Polygon()
    map_widget.add_object(p)
    p.style = {"fillColor": "green"}
    assert map_widget._polygons_data == [
        {"points": [], "holes": [], "style": {"fillColor": "green"}, "extrusion": 0.0, "elevation": 0.0, "id": id(p)}
    ]


# Rectangle


def test_rectangle_defaults():
    r = Rectangle()
    assert r.bounds == []
    assert r.style == {}


def test_rectangle_accepts_bounds():
    r = Rectangle(bounds=[(45.0, 4.0), (48.0, 8.0)])
    assert r.bounds == [[45.0, 4.0], [48.0, 8.0]]


def test_add_rectangle_rejects_non_rectangle(map_widget):
    with pytest.raises(TypeError):
        map_widget.add_object([(45.0, 4.0), (48.0, 8.0)])


def test_add_rectangle_populates_rectangles_data(map_widget):
    r = Rectangle(bounds=[(45.0, 4.0), (48.0, 8.0)], style={"strokeColor": "black"})
    map_widget.add_object(r)
    assert map_widget._rectangles_data == [
        {
            "bounds": [[45.0, 4.0], [48.0, 8.0]],
            "style": {"strokeColor": "black"},
            "extrusion": 0.0,
            "elevation": 0.0,
            "id": id(r),
        }
    ]


def test_add_rectangle_is_idempotent(map_widget):
    r = Rectangle()
    map_widget.add_object(r)
    map_widget.add_object(r)
    assert len(map_widget._rectangles_data) == 1


def test_remove_rectangle(map_widget):
    r = Rectangle()
    map_widget.add_object(r)
    map_widget.remove_object(r)
    assert map_widget._rectangles_data == []


def test_remove_rectangle_never_added_is_a_noop(map_widget):
    map_widget.remove_object(Rectangle())
    assert map_widget._rectangles_data == []


def test_changing_rectangle_bounds_resyncs_rectangles_data(map_widget):
    r = Rectangle(bounds=[(45.0, 4.0), (48.0, 8.0)])
    map_widget.add_object(r)
    r.bounds = [[0.0, 0.0], [1.0, 1.0]]
    assert map_widget._rectangles_data == [
        {"bounds": [[0.0, 0.0], [1.0, 1.0]], "style": {}, "extrusion": 0.0, "elevation": 0.0, "id": id(r)}
    ]


# Circle


def test_circle_defaults():
    c = Circle()
    assert c.center == [0.0, 0.0]
    assert c.radius == 1000.0
    assert c.style == {}


def test_circle_accepts_center_and_radius():
    c = Circle(center=(48.58, 7.75), radius=500.0, style={"fillColor": "red"})
    assert c.center == [48.58, 7.75]
    assert c.radius == 500.0
    assert c.style == {"fillColor": "red"}


def test_add_circle_rejects_non_circle(map_widget):
    with pytest.raises(TypeError):
        map_widget.add_object((48.58, 7.75))


def test_add_circle_populates_circles_data(map_widget):
    c = Circle(center=(48.58, 7.75), radius=500.0)
    map_widget.add_object(c)
    assert map_widget._circles_data == [
        {"center": [48.58, 7.75], "radius": 500.0, "style": {}, "extrusion": 0.0, "elevation": 0.0, "id": id(c)}
    ]


def test_add_circle_is_idempotent(map_widget):
    c = Circle()
    map_widget.add_object(c)
    map_widget.add_object(c)
    assert len(map_widget._circles_data) == 1


def test_remove_circle(map_widget):
    c = Circle()
    map_widget.add_object(c)
    map_widget.remove_object(c)
    assert map_widget._circles_data == []


def test_remove_circle_never_added_is_a_noop(map_widget):
    map_widget.remove_object(Circle())
    assert map_widget._circles_data == []


def test_changing_circle_radius_resyncs_circles_data(map_widget):
    c = Circle(center=(48.58, 7.75), radius=500.0)
    map_widget.add_object(c)
    c.radius = 1000.0
    assert map_widget._circles_data == [
        {"center": [48.58, 7.75], "radius": 1000.0, "style": {}, "extrusion": 0.0, "elevation": 0.0, "id": id(c)}
    ]


def test_wkt_defaults():
    wkt = WKT()
    assert wkt.data == ""


def test_wkt_accepts_data():
    wkt = WKT(data="POINT (72.8777 19.0760)")
    assert wkt.data == "POINT (72.8777 19.0760)"


def test_wkt_accepts_different_geometry_types():
    # Test various WKT geometry types
    geometries = [
        "POINT (72.8777 19.0760)",
        "LINESTRING (0 0, 1 1, 2 0)",
        "POLYGON ((0 0, 4 0, 4 3, 0 3, 0 0))",
        "MULTIPOINT ((0 0), (1 1))",
        "MULTILINESTRING ((0 0, 1 1), (2 2, 3 3))",
        "MULTIPOLYGON (((0 0, 1 0, 1 1, 0 1, 0 0)))",
    ]
    for geom in geometries:
        wkt = WKT(data=geom)
        assert wkt.data == geom


def test_point_initialization():
    from here_map_widget import Point

    point = Point(lat=48.5818, lng=7.7510)
    assert point.lat == 48.5818
    assert point.lng == 7.7510


def test_point_repr():
    from here_map_widget import Point

    point = Point(lat=10.0, lng=20.0)
    assert repr(point) == "Point(lat=10.0, lng=20.0)"


def test_infobubble_initialization():
    from here_map_widget import InfoBubble, Point

    bubble = InfoBubble(
        position=Point(lat=48.5818, lng=7.7510),
        content="<b>Test Bubble</b>",
    )
    assert bubble.position.lat == 48.5818
    assert bubble.position.lng == 7.7510
    assert bubble.content == "<b>Test Bubble</b>"


def test_infobubble_with_marker():
    from here_map_widget import InfoBubble, Marker, Point

    bubble = InfoBubble(
        position=Point(lat=48.5818, lng=7.7510),
        content="<b>Marker Info</b>",
    )
    marker = Marker(
        lat=48.5818,
        lng=7.7510,
        info=bubble,
        show_bubble=True,
    )
    assert marker.info == "<b>Marker Info</b>"
    assert marker.show_bubble is True


def test_marker_string_info_compatibility():
    from here_map_widget import Marker

    marker = Marker(
        lat=48.5818,
        lng=7.7510,
        info="<b>String Info</b>",
        show_bubble=True,
    )
    assert marker.info == "<b>String Info</b>"
    assert marker.show_bubble is True


@pytest.mark.parametrize(
    "make",
    [
        lambda **kw: Polygon(points=[(0, 0), (0, 1), (1, 1)], **kw),
        lambda **kw: Rectangle(bounds=((0, 0), (1, 1)), **kw),
        lambda **kw: Circle(center=(0, 0), radius=10, **kw),
    ],
    ids=["polygon", "rectangle", "circle"],
)
def test_solid_shapes_take_an_extrusion_and_an_elevation_within_the_sdk_limit(map_widget, make):
    shape = make(extrusion=300, elevation=50)
    map_widget.add_object(shape)
    kind = type(shape).__name__.lower()
    data = getattr(map_widget, f"_{kind}s_data")[0]
    assert (data["extrusion"], data["elevation"]) == (300.0, 50.0)
    shape.extrusion = 1997  # 1997 + 50 is the limit
    assert getattr(map_widget, f"_{kind}s_data")[0]["extrusion"] == 1997.0
    with pytest.raises(traitlets.TraitError, match="at most 2047"):
        shape.elevation = 51
    with pytest.raises(traitlets.TraitError, match="0 or more"):
        make(extrusion=-1)
    assert shape.elevation == 50.0


def test_a_polyline_has_no_extrusion():
    assert not Polyline().has_trait("extrusion")


@pytest.mark.parametrize(
    ("make", "name", "good", "bad"),
    [
        (lambda: Polyline(points=[(1, 2), (3, 4)]), "points", [(5, 6), ("7", 8)], [(1, 2, 3)]),
        (lambda: Polygon(points=[(1, 2), (3, 4), (5, 6)]), "points", [(5, 6), (7, 8), (9, 1)], [(1,)]),
        (lambda: Polygon(points=[(1, 2), (3, 4), (5, 6)]), "holes", [[(2, 3), (3, 3), (3, 4)]], [[(2, "x")]]),
        (lambda: Rectangle(bounds=((1, 2), (3, 4))), "bounds", [(5, 6), (7, 8)], [(1, 2)]),
    ],
)
def test_coordinates_set_after_construction_are_checked_and_made_floats_as_in_the_constructor(make, name, good, bad):
    shape = make()
    setattr(shape, name, good)
    value = getattr(shape, name)
    flat = [p for ring in value for p in ring] if name == "holes" else value
    assert all(isinstance(c, float) for p in flat for c in p)
    with pytest.raises(traitlets.TraitError):
        setattr(shape, name, bad)
    assert getattr(shape, name) == value  # a refused value leaves the trait as it was


def test_icon_from_file_embeds_a_path_given_as_a_string(tmp_path, monkeypatch):
    from here_map_widget import Icon

    (tmp_path / "pin.png").write_bytes(b"\x89PNG\r\n\x1a\nnot really")
    monkeypatch.chdir(tmp_path)
    assert Icon.from_file("pin.png").bitmap == Icon.from_file(tmp_path / "pin.png").bitmap
    assert Icon.from_file("pin.png").bitmap.startswith("data:image/png;base64,")
    assert Icon("https://example.com/pin.png").bitmap == "https://example.com/pin.png"  # a str for Icon is a URL


def test_an_object_added_twice_to_a_group_is_in_it_once():
    from here_map_widget import Group, Map, Marker

    group, marker = Group(), Marker(lat=1, lng=1)
    group.add_object(marker)
    group.add_object([marker, marker])
    assert group.objects() == [marker]
    m = Map(api_key="a-key")
    m.add_object(group)
    group.remove_object(marker)
    assert group.objects() == [] and m._markers == []


def test_removing_a_group_from_another_map_leaves_it_on_its_own_map():
    from here_map_widget import Group, Map, Marker

    first, second = Map(api_key="a-key"), Map(api_key="a-key")
    group, marker = Group(), Marker(lat=1, lng=1)
    group.add_object(marker)
    first.add_object(group)
    second.remove_object(group)
    second.remove_object([group])
    assert group._map is first and first._markers == [marker]
    later = Marker(lat=2, lng=2)
    group.add_object(later)
    assert first._markers == [marker, later]
    first.remove_object(group)
    assert group._map is None and first._markers == []


def test_icon_pin_is_a_41_px_svg_with_its_tip_on_the_location():
    from here_map_widget import Icon

    pin = Icon.pin()
    assert (pin.width, pin.height, pin.anchor) == (41, 41, {"x": 12, "y": 41})
    assert pin.bitmap.startswith("<svg") and 'fill="#2a81cb"' in pin.bitmap
    assert 'fill="rgba(200, 0, 0, 0.8)"' in Icon.pin(" rgba(200, 0, 0, 0.8) ").bitmap


@pytest.mark.parametrize("color", ['red" onload="x', "url(#b)", "<script>", "", 12])
def test_icon_pin_takes_only_a_color(color):
    from here_map_widget import Icon

    with pytest.raises(ValueError, match="pin color"):
        Icon.pin(color)


def test_a_marker_takes_a_pin():
    from here_map_widget import Icon

    m = Map(api_key="a-key")
    m.add_object(Marker(lat=48.58, lng=7.75, icon=Icon.pin("darkred")))
    marker = m._markers[0]
    assert marker.icon.startswith("<svg") and (marker.icon_width, marker.icon_anchor) == (41, {"x": 12, "y": 41})
