###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""``DrawControl``: what Python makes of a shape drawn in the browser, and how the control is kept on the map."""

from unittest.mock import MagicMock

import pytest
import traitlets

from here_map_widget import Circle, DrawControl, Map, Marker, Polygon, Polyline, Rectangle, WidgetControl


@pytest.fixture
def widget():
    m = Map(api_key="a-key")
    m.send = MagicMock()
    return m


def drawn(widget, **content):
    widget._handle_frontend_event(widget, {"type": "draw_created", **content}, [])


def test_the_tools_default_to_all_of_them_and_an_unknown_one_is_refused():
    assert DrawControl().tools == ["marker", "polyline", "polygon", "rectangle", "circle", "edit"]
    assert DrawControl(tools=["polygon"]).tools == ["polygon"]
    with pytest.raises(traitlets.TraitError, match="unknown drawing tool"):
        DrawControl(tools=["polygon", "freehand"])


def test_add_control_shows_it_and_follows_its_changes_and_remove_control_takes_it_away(widget):
    draw = DrawControl(tools=["marker", "polygon"], alignment="TOP_LEFT")
    widget.add_control(draw)
    assert widget._draw_control_data == {
        "id": id(draw),
        "tools": ["marker", "polygon"],
        "style": draw.style,
        "alignment": "TOP_LEFT",
    }
    draw.tools = ["circle"]
    assert widget._draw_control_data["tools"] == ["circle"]
    widget.add_control(draw)  # the same one again: nothing changes
    with pytest.raises(ValueError, match="has a DrawControl already"):
        widget.add_control(DrawControl())
    widget.remove_control(DrawControl())  # not this map's: nothing
    assert widget._draw_control is draw
    widget.remove_control(draw)
    assert widget._draw_control_data == {}
    draw.tools = ["marker"]  # no longer watched
    assert widget._draw_control_data == {}


def test_a_widget_control_and_a_draw_control_live_side_by_side(widget):
    import ipywidgets

    widget.add_control(WidgetControl(widget=ipywidgets.Button()))
    widget.add_control(DrawControl())
    assert len(widget._controls_data) == 1
    assert widget._draw_control_data["tools"]
    with pytest.raises(TypeError, match="WidgetControl or DrawControl"):
        widget.add_control("not a control")


@pytest.mark.parametrize(
    "content, kind, check",
    [
        ({"shape": "marker", "points": [[48.5, 7.7]]}, Marker, lambda s: (s.lat, s.lng) == (48.5, 7.7)),
        ({"shape": "polyline", "points": [[1, 2], [3, 4]]}, Polyline, lambda s: s.points == [[1.0, 2.0], [3.0, 4.0]]),
        ({"shape": "polygon", "points": [[0, 0], [0, 1], [1, 1]]}, Polygon, lambda s: len(s.points) == 3),
        (
            {"shape": "rectangle", "points": [[1, 2], [3, 4]]},
            Rectangle,
            lambda s: [tuple(c) for c in s.bounds] == [(1.0, 2.0), (3.0, 4.0)],
        ),
        (
            {"shape": "circle", "points": [[1, 2]], "radius": 250.5},
            Circle,
            lambda s: tuple(s.center) == (1.0, 2.0) and s.radius == 250.5,
        ),
    ],
)
def test_each_drawn_shape_becomes_a_map_object_on_the_map_and_the_callbacks_get_it(widget, content, kind, check):
    draw = DrawControl(style={"strokeColor": "#ff0000"})
    told = []
    draw.on_draw(lambda **kw: told.append(kw))
    widget.add_control(draw)
    drawn(widget, **content)
    assert len(told) == 1 and told[0]["action"] == "created"
    shape = told[0]["shape"]
    assert isinstance(shape, kind) and check(shape)
    if kind is not Marker:
        assert shape.style == {"strokeColor": "#ff0000"}
    widget.remove_object(shape)  # a map object like any other


def test_a_callback_can_be_taken_off_and_a_shape_drawn_with_no_control_is_ignored(widget):
    draw = DrawControl()
    told = []
    callback = told.append
    draw.on_draw(lambda **kw: callback(kw))
    widget.add_control(draw)
    drawn(widget, shape="marker", points=[[1, 2]])
    assert len(told) == 1 and len(widget._markers) == 1

    later = []
    draw.on_draw(later.append)
    draw.on_draw(later.append, remove=True)
    drawn(widget, shape="marker", points=[[3, 4]])
    assert later == []

    widget.remove_control(draw)
    drawn(widget, shape="marker", points=[[5, 6]])
    assert len(widget._markers) == 2


@pytest.mark.parametrize(
    "content, message",
    [
        ({"shape": "freehand", "points": [[1, 2]]}, "unknown drawn shape"),
        ({"shape": "polygon", "points": [[1, 2], [3, 4]]}, "needs at least 3"),
        ({"shape": "marker", "points": []}, "needs at least 1"),
    ],
)
def test_a_drawn_shape_that_cannot_be_made_is_refused(widget, content, message):
    widget.add_control(DrawControl())
    with pytest.raises(ValueError, match=message):
        drawn(widget, **content)


def _edited(widget, shape, kind, **geometry):
    widget._handle_frontend_event(widget, {"type": "draw_edited", "shape": kind, "id": id(shape), **geometry}, [])


def test_an_edit_sets_the_geometry_of_the_shape_and_tells_the_callbacks(widget):
    draw, events = DrawControl(), []
    draw.on_draw(lambda action, shape: events.append((action, shape)))
    widget.add_control(draw)
    line = Polyline(points=[(0, 0), (1, 1)])
    polygon = Polygon(points=[(0, 0), (0, 1), (1, 1)], holes=[[(0.2, 0.5), (0.3, 0.6), (0.4, 0.5)]])
    rectangle = Rectangle(bounds=((0, 0), (1, 1)))
    circle = Circle(center=(0, 0), radius=10)
    widget.add_object([line, polygon, rectangle, circle])

    _edited(widget, line, "polyline", points=[[0, 0], [2, 3]])
    _edited(widget, polygon, "polygon", points=[[0, 0], [0, 2], [2, 2]])
    _edited(widget, rectangle, "rectangle", bounds=[[-1, -1], [1, 2]])
    _edited(widget, circle, "circle", center=[5, 6], radius=99.5)

    assert line.points == [[0.0, 0.0], [2.0, 3.0]]
    assert polygon.points == [[0.0, 0.0], [0.0, 2.0], [2.0, 2.0]]
    assert polygon.holes == [[[0.2, 0.5], [0.3, 0.6], [0.4, 0.5]]]  # the holes stay
    assert rectangle.bounds == [[-1.0, -1.0], [1.0, 2.0]]
    assert (circle.center, circle.radius) == ([5.0, 6.0], 99.5)
    assert [action for action, _ in events] == ["edited"] * 4
    assert [shape for _, shape in events] == [line, polygon, rectangle, circle]
    assert [p["points"] for p in widget._polylines_data] == [[[0.0, 0.0], [2.0, 3.0]]]  # the frontend follows


def test_a_deletion_removes_the_shape_and_tells_the_callbacks(widget):
    draw, events = DrawControl(), []
    draw.on_draw(lambda action, shape: events.append((action, shape)))
    widget.add_control(draw)
    kept, gone = Circle(center=(0, 0), radius=1), Circle(center=(1, 1), radius=1)
    widget.add_object([kept, gone])
    widget._handle_frontend_event(widget, {"type": "draw_deleted", "shape": "circle", "id": id(gone)}, [])
    assert widget._circles == [kept]
    assert events == [("deleted", gone)]


def test_edits_of_unknown_shapes_or_without_the_toolbar_are_ignored(widget):
    line = Polyline(points=[(0, 0), (1, 1)])
    widget.add_object(line)
    _edited(widget, line, "polyline", points=[[5, 5], [6, 6]])  # no DrawControl on the map
    widget.add_control(DrawControl())
    _edited(widget, line, "marker", points=[[5, 5], [6, 6]])  # markers are not edited this way
    widget._handle_frontend_event(widget, {"type": "draw_deleted", "shape": "polyline", "id": 1}, [])
    assert line.points == [[0.0, 0.0], [1.0, 1.0]]
    assert widget._polylines == [line]


def test_an_edit_that_leaves_too_few_points_is_refused(widget):
    widget.add_control(DrawControl())
    polygon = Polygon(points=[(0, 0), (0, 1), (1, 1)])
    widget.add_object(polygon)
    with pytest.raises(ValueError, match="at least 3 points"):
        _edited(widget, polygon, "polygon", points=[[0, 0], [1, 1]])
    assert polygon.points == [[0.0, 0.0], [0.0, 1.0], [1.0, 1.0]]


def test_an_edit_of_a_moved_polygon_moves_its_holes_too(widget):
    widget.add_control(DrawControl())
    polygon = Polygon(points=[(0, 0), (0, 4), (4, 4)], holes=[[(1, 2), (2, 3), (3, 2)]])
    widget.add_object(polygon)
    _edited(widget, polygon, "polygon", points=[[1, 1], [1, 5], [5, 5]], holes=[[[2, 3], [3, 4], [4, 3]]])
    assert polygon.points == [[1.0, 1.0], [1.0, 5.0], [5.0, 5.0]]
    assert polygon.holes == [[[2.0, 3.0], [3.0, 4.0], [4.0, 3.0]]]
    assert widget._polygons_data[0]["holes"] == [[[2.0, 3.0], [3.0, 4.0], [4.0, 3.0]]]
