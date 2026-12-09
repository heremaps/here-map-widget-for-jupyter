###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""What ``add_object``, ``remove_object`` and ``remove_layer`` keep, send and refuse, before and after the first render."""

from unittest.mock import MagicMock

import pytest

from here_map_widget import IML, Circle, Group, Heatmap, Layer, Map, Marker, MarkerCluster, Overlay, Polyline
from here_map_widget.layers import GeoJSONSource


@pytest.fixture
def widget():
    m = Map(api_key="a-key")
    m.send = MagicMock()
    return m


def sent_types(widget):
    return [call.args[0]["type"] for call in widget.send.call_args_list]


def test_before_the_first_render_an_object_is_synced_and_after_it_a_one_off_command_is_sent(widget):
    first, second = Marker(lat=1, lng=2), Marker(lat=3, lng=4)
    widget.add_object(first)
    assert [m["lat"] for m in widget._markers_data] == [1]
    assert sent_types(widget) == []

    widget._rendered = True
    widget.add_object(second)
    widget.add_object(second)  # once only
    widget.remove_object(first)
    widget.remove_object(first)  # not there any more: nothing
    assert sent_types(widget) == ["add_marker", "remove_marker"]
    assert widget._markers == [second]


def test_a_sequence_is_added_and_removed_as_a_batch_with_one_sync_and_no_one_off_command(widget):
    widget._rendered = True
    line = Polyline(points=[(0, 0), (1, 1)])
    markers = [Marker(lat=1, lng=2), Marker(lat=3, lng=4)]
    widget.add_object([*markers, line])
    assert len(widget._markers_data) == 2
    assert len(widget._polylines_data) == 1
    assert sent_types(widget) == []
    widget.remove_object([markers[0], line])
    assert len(widget._markers_data) == 1
    assert widget._polylines_data == []
    assert sent_types(widget) == []


def test_a_group_gives_its_objects_to_the_map_and_takes_them_back(widget):
    circle = Circle(center=(1, 2), radius=3)
    group = Group()
    group.add_object(circle)
    group.add_object(Marker(lat=5, lng=6))
    widget.add_object(group)
    assert group._map is widget
    assert len(widget._circles) == 1 and len(widget._markers) == 1
    widget.remove_object(group)
    assert group._map is None
    assert widget._circles == [] and widget._markers == []

    widget.add_object([group])
    assert group._map is widget and len(widget._circles) == 1
    widget.remove_object([group])
    assert group._map is None and widget._circles == []


def test_a_sequence_with_something_that_is_not_a_map_object_is_refused_before_anything_is_added(widget):
    with pytest.raises(TypeError, match="add_object expects a MapObject instance, got str"):
        widget.add_object([Marker(lat=1, lng=2), "not an object"])
    assert widget._markers == []
    with pytest.raises(TypeError, match="remove_object expects a MapObject instance, got int"):
        widget.remove_object(42)
    with pytest.raises(TypeError, match="add_object expects a MapObject instance, got Layer"):
        widget.add_object(Layer(GeoJSONSource()))


@pytest.mark.parametrize(
    "make, container, data",
    [
        (lambda: Layer(GeoJSONSource()), "_layers", "_layers_data"),
        (lambda: Overlay(bitmap="x.png"), "_overlays", "_overlays_data"),
        (lambda: MarkerCluster(data_points=[{"lat": 1.0, "lng": 2.0}]), "_marker_clusters", "_marker_clusters_data"),
        (lambda: IML("hrn:here:data::catalog/1", "layer"), "_iml_providers", "_iml_data"),
        (lambda: Heatmap(data=[{"lat": 1.0, "lng": 2.0}]), "_heatmaps", "_heatmaps_data"),
    ],
)
def test_remove_layer_takes_each_kind_out_and_a_second_remove_is_nothing(widget, make, container, data):
    layer = make()
    # A Layer object goes in through _add (add_layer takes data and makes the Layer); the others through add_layer.
    widget._add(layer) if isinstance(layer, Layer) else widget.add_layer(layer)
    assert getattr(widget, container) == [layer]
    widget.remove_layer(layer)
    widget.remove_layer(layer)
    assert getattr(widget, container) == []
    assert getattr(widget, data) == []
    layer._map = None


def test_remove_layer_takes_a_name_out_and_refuses_what_is_not_a_layer(widget):
    widget.add_layer("hybrid.day.traffic")
    widget.remove_layer("hybrid.day.traffic")
    widget.remove_layer("hybrid.day.traffic")
    assert widget.overlay_layers == []
    with pytest.raises(
        TypeError, match="remove_layer expects a Layer, Overlay, TileLayer, MarkerCluster, IML, or Heatmap"
    ):
        widget.remove_layer(Marker(lat=1, lng=2))


def test_removing_a_layer_with_auto_fit_fits_what_is_left():
    m = Map(api_key="a-key", auto_fit=True)
    m.send = MagicMock()
    near, far = (
        MarkerCluster(data_points=[{"lat": 1.0, "lng": 2.0}]),
        MarkerCluster(data_points=[{"lat": 50.0, "lng": 60.0}]),
    )
    m.add_layer(near)
    m.add_layer(far)
    m.send.reset_mock()
    m.remove_layer(far)
    assert m._auto_fit_bounds == (1.0, 2.0, 1.0, 2.0)


def test_a_group_is_on_one_map_at_a_time():
    from here_map_widget import Group, Map, Marker

    group = Group()
    group.add_object(Marker(lat=1.0, lng=2.0))
    first, second = Map(api_key="a-key"), Map(api_key="a-key")
    first.add_object(group)
    first.add_object(group)  # the same map again: nothing
    with pytest.raises(ValueError, match="another map"):
        second.add_object(group)
    first.remove_object(group)
    second.add_object(group)  # once off the first map, it can go on another one
    assert len(second._markers) == 1


POINT = {"type": "Feature", "properties": {}, "geometry": {"type": "Point", "coordinates": [7.7, 48.5]}}


def _observers(source):
    return [getattr(h, "__name__", h) for h in source._trait_notifiers.get("data", {}).get("change", [])]


def test_remove_layer_stops_observing_the_source_as_remove_geo_does(widget):
    layer = widget.add_vector({"type": "FeatureCollection", "features": [POINT]})
    widget.remove_layer(layer)
    assert widget._layers == []
    assert _observers(layer.source) == []
    calls = []
    widget.observe(lambda change: calls.append(change), names="_layers_data")
    layer.source.data = {"type": "FeatureCollection", "features": [POINT, POINT]}
    assert calls == []  # a removed layer's data no longer syncs the map


def test_remove_layer_keeps_observing_a_source_another_layer_still_uses(widget):
    source = GeoJSONSource(data={"type": "FeatureCollection", "features": [POINT]})
    first, second = Layer(source), Layer(source, style={"strokeColor": "red"})
    widget.add_layer(first)
    widget.add_layer(second)
    widget.remove_layer(first)
    assert widget._layers == [second]
    assert "_sync_layers" in _observers(source)
