###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The stateless helpers behind Map: auto-fit bounds maths and the dict sent for one object."""

from types import SimpleNamespace

import pytest

from here_map_widget._geometry import METERS_PER_DEGREE_LAT, circle_bbox_points, expand_bounds
from here_map_widget._serialize import item_dict
from here_map_widget.objects import Circle, Marker


def circle(lat, lng, radius):
    return SimpleNamespace(center=(lat, lng), radius=radius)


def test_a_circle_at_the_equator_spans_one_degree_per_111_32_km():
    (south_west, north_east) = circle_bbox_points(circle(0.0, 10.0, METERS_PER_DEGREE_LAT))
    assert south_west == pytest.approx((-1.0, 9.0))
    assert north_east == pytest.approx((1.0, 11.0))


def test_the_longitude_span_doubles_at_60_degrees_north():
    (south_west, north_east) = circle_bbox_points(circle(60.0, 0.0, METERS_PER_DEGREE_LAT))
    assert north_east[0] - south_west[0] == pytest.approx(2.0)  # latitude: unchanged
    assert north_east[1] - south_west[1] == pytest.approx(4.0)  # longitude: 1 / cos(60 degrees) = 2 degrees each side


def test_the_longitude_span_stays_finite_at_a_pole():
    (_south_west, north_east) = circle_bbox_points(circle(90.0, 0.0, 1113.2))
    assert north_east[1] == pytest.approx(1.0)  # cos is floored at 0.01, so 1113.2 m is 1 degree there


def test_it_takes_a_real_circle_object():
    points = circle_bbox_points(Circle(center=(48.58, 7.75), radius=1000))
    assert len(points) == 2
    assert points[0][0] < 48.58 < points[1][0]
    assert points[0][1] < 7.75 < points[1][1]


def test_the_first_points_make_the_bounds():
    assert expand_bounds(None, [(1.0, 2.0), (3.0, -4.0)]) == (1.0, -4.0, 3.0, 2.0)


def test_bounds_grow_on_every_side_and_never_shrink():
    start = (0.0, 0.0, 5.0, 5.0)
    assert expand_bounds(start, [(6.0, -1.0)]) == (0.0, -1.0, 6.0, 5.0)
    assert expand_bounds(start, [(-2.0, 7.0)]) == (-2.0, 0.0, 5.0, 7.0)
    assert expand_bounds(start, [(1.0, 1.0), (4.0, 4.0)]) == start  # inside: unchanged


def test_no_points_leave_the_bounds_as_they_were():
    start = (0.0, 0.0, 5.0, 5.0)
    assert expand_bounds(start, []) is start
    assert expand_bounds(None, []) is None


def test_item_dict_holds_the_named_traits_and_the_object_identity():
    marker = Marker(lat=48.58, lng=7.75)
    assert item_dict(marker, ("lat", "lng")) == {"lat": 48.58, "lng": 7.75, "id": id(marker)}


def test_two_objects_get_two_ids_and_an_unknown_trait_is_an_error():
    first, second = Marker(lat=1.0, lng=2.0), Marker(lat=1.0, lng=2.0)
    assert item_dict(first, ("lat",))["id"] != item_dict(second, ("lat",))["id"]
    with pytest.raises(AttributeError):
        item_dict(first, ("not_a_trait",))
