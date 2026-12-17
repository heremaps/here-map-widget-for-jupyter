###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The ``_ready`` handshake, from Python's side, and what a view that joins late gets.

A view sends ``{"type": "_ready"}`` once it shows the model's full lists and listens for one-off commands (see
``buildMap`` in ``here_map.mjs``). From then on, a single ``add_object``/``remove_object`` sends a one-off command to
the views that are open, instead of syncing the whole ``_<x>s_data`` list. A view that joins later is built from those
lists, so when it says it is ready, the lists the one-off commands left behind are synced in full, once.
"""

from unittest.mock import MagicMock

import pytest

from here_map_widget import Circle, Map, Marker, Polyline


@pytest.fixture
def map_widget():
    widget = Map(api_key="an_api_key")
    widget.send = MagicMock()
    return widget


def ready(widget):
    widget._handle_frontend_event(widget, {"type": "_ready"}, [])


def test_before_any_view_is_ready_an_added_marker_goes_into_the_list_and_nothing_is_sent(map_widget):
    marker = Marker(lat=48.58, lng=7.75)

    map_widget.add_object(marker)

    assert [m["id"] for m in map_widget._markers_data] == [id(marker)]
    map_widget.send.assert_not_called()


def test_the_ready_message_switches_add_and_remove_to_one_off_commands(map_widget):
    ready(map_widget)
    marker = Marker(lat=48.58, lng=7.75)

    map_widget.add_object(marker)
    map_widget.remove_object(marker)

    assert [call.args[0]["type"] for call in map_widget.send.call_args_list] == ["add_marker", "remove_marker"]
    assert map_widget._markers_data == []


def test_a_second_view_saying_it_is_ready_with_nothing_left_behind_changes_nothing(map_widget):
    ready(map_widget)
    ready(map_widget)
    circle = Circle(center=(48.58, 7.75), radius=100)

    map_widget.add_object(circle)

    map_widget.send.assert_called_once()
    assert map_widget.send.call_args.args[0]["type"] == "add_circle"


def test_a_one_off_add_leaves_the_list_until_a_view_that_joins_later_says_it_is_ready(map_widget):
    early = Marker(lat=48.58, lng=7.75)
    map_widget.add_object(early)
    ready(map_widget)
    late = Marker(lat=48.59, lng=7.76)
    synced = []
    map_widget.observe(lambda change: synced.append(len(change["new"])), names="_markers_data")

    map_widget.add_object(late)
    left_behind = [m["id"] for m in map_widget._markers_data]  # what a view that joins now is built from
    ready(map_widget)  # that view, once built
    ready(map_widget)  # one more: nothing is left behind any more

    assert left_behind == [id(early)]
    assert [m["id"] for m in map_widget._markers_data] == [id(early), id(late)]
    assert synced == [2]  # one full sync, to every view


def test_a_one_off_remove_is_synced_for_a_view_that_joins_later_too(map_widget):
    marker, line = Marker(lat=48.58, lng=7.75), Polyline(points=[(48.58, 7.75), (48.59, 7.76)])
    map_widget.add_object([marker, line])
    ready(map_widget)

    map_widget.remove_object(marker)
    map_widget.remove_object(line)
    assert len(map_widget._markers_data) == len(map_widget._polylines_data) == 1
    ready(map_widget)

    assert map_widget._markers_data == map_widget._polylines_data == []


def test_to_html_exports_what_one_off_commands_added(map_widget):
    ready(map_widget)
    marker = Marker(lat=48.58, lng=7.75)
    map_widget.add_object(marker)

    page = map_widget.to_html()

    assert f'"id": {id(marker)}' in page
    assert [m["id"] for m in map_widget._markers_data] == [id(marker)]


def test_changing_an_object_after_a_one_off_add_syncs_the_full_list_for_late_views(map_widget):
    ready(map_widget)
    marker = Marker(lat=48.58, lng=7.75)
    map_widget.add_object(marker)

    marker.lat = 48.6

    assert [(m["id"], m["lat"]) for m in map_widget._markers_data] == [(id(marker), 48.6)]


def test_adding_several_objects_at_once_after_ready_syncs_the_full_list(map_widget):
    ready(map_widget)
    markers = [Marker(lat=48.58, lng=7.75), Marker(lat=48.59, lng=7.76)]

    map_widget.add_object(markers)

    assert [m["id"] for m in map_widget._markers_data] == [id(m) for m in markers]
    map_widget.send.assert_not_called()
