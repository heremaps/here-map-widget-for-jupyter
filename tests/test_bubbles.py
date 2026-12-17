###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Standalone information bubbles: Map.add_bubble and Map.remove_bubble."""

import pytest

from here_map_widget import InfoBubble, Map, Point


@pytest.fixture
def m():
    return Map(api_key="test")


def test_an_info_bubble_takes_a_point_or_a_lat_lng_pair():
    assert InfoBubble(Point(lat=1, lng=2), "x").position.lat == 1.0
    bubble = InfoBubble((3, 4), content="y")
    assert (bubble.lat, bubble.lng, bubble.content) == (3.0, 4.0, "y")
    bubble.position = Point(lat=5, lng=6)
    assert (bubble.lat, bubble.lng) == (5.0, 6.0)


def test_add_bubble_shows_it_and_remove_bubble_takes_it_away(m):
    first, second = InfoBubble((1, 2), "a"), InfoBubble((3, 4), "b")
    m.add_bubble(first)
    m.add_bubble(second)
    m.add_bubble(first)  # already shown
    assert m._bubbles_data == [
        {"lat": 1.0, "lng": 2.0, "content": "a", "id": id(first)},
        {"lat": 3.0, "lng": 4.0, "content": "b", "id": id(second)},
    ]
    assert m.bubbles() == [first, second]
    m.remove_bubble(first)
    m.remove_bubble(first)  # no longer shown
    assert [b["id"] for b in m._bubbles_data] == [id(second)]


def test_changing_a_bubble_on_the_map_updates_it_and_a_removed_one_no_longer(m):
    bubble = InfoBubble((1, 2), "a")
    m.add_bubble(bubble)
    bubble.content = "b"
    bubble.position = (5, 6)
    assert m._bubbles_data == [{"lat": 5.0, "lng": 6.0, "content": "b", "id": id(bubble)}]
    m.remove_bubble(bubble)
    bubble.content = "c"
    assert m._bubbles_data == []


def test_add_bubble_refuses_anything_else(m):
    with pytest.raises(TypeError, match="add_bubble expects an InfoBubble instance, got str"):
        m.add_bubble("<b>hello</b>")


def test_closing_a_bubble_with_its_button_takes_it_off_the_map(m):
    kept, closed = InfoBubble((1, 2), "a"), InfoBubble((3, 4), "b")
    m.add_bubble(kept)
    m.add_bubble(closed)
    m._handle_frontend_event(m, {"type": "bubble_closed", "id": id(closed)}, [])
    assert m.bubbles() == [kept]
    m._handle_frontend_event(m, {"type": "bubble_closed", "id": 12345}, [])  # unknown: ignored
    assert m.bubbles() == [kept]


def test_a_bubble_closed_on_the_map_is_not_an_interaction_event(m):
    events = []
    m.on_interaction(lambda **kw: events.append(kw))
    m._handle_frontend_event(m, {"type": "bubble_closed", "id": 1}, [])
    assert events == []
