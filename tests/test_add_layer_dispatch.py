###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""``Map.add_layer`` hands what it is given to the handler for its type, and each handler keeps its own rules."""

from unittest.mock import MagicMock

import pytest

from here_map_widget import Circle, GeoJSONSource, Heatmap, Layer, Map, MarkerCluster


class Geo:
    """Anything that has a ``__geo_interface__`` is data for a layer."""

    @property
    def __geo_interface__(self):
        return {"type": "Point", "coordinates": [7.75, 48.58]}


POINT = Geo()


@pytest.fixture
def widget():
    return Map(api_key="an_api_key")


def test_a_name_returns_nothing_and_is_added_once(widget):
    assert widget.add_layer("hybrid.day.traffic") is None
    widget.add_layer("hybrid.day.traffic")
    assert widget.overlay_layers == ["hybrid.day.traffic"]


def test_a_provider_is_returned_and_given_the_map_and_a_second_add_changes_nothing(widget):
    cluster = MarkerCluster(data_points=[{"lat": 48.58, "lng": 7.75}])
    assert widget.add_layer(cluster) is cluster
    assert cluster._map is widget
    widget.add_layer(cluster)
    assert widget._marker_clusters == [cluster]


def test_a_heatmap_is_fitted_by_its_bounds_when_it_has_them_and_by_its_points_when_it_has_not():
    by_points = Map(api_key="an_api_key", auto_fit=True)
    by_points.send = MagicMock()
    by_points.add_layer(Heatmap(data=[{"lat": 1.0, "lng": 2.0}, {"lat": -3.0, "lng": 5.0}]))
    by_points.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[-3.0, 2.0], [1.0, 5.0]]})

    by_bounds = Map(api_key="an_api_key", auto_fit=True)
    by_bounds.send = MagicMock()
    by_bounds.add_layer(Heatmap(data=[{"lat": 1.0, "lng": 2.0}], bounds=(10.0, 20.0, 30.0, 40.0)))
    by_bounds.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[10.0, 20.0], [30.0, 40.0]]})


def test_an_empty_sequence_gives_an_empty_list_and_a_sequence_gives_one_layer_for_each_item(widget):
    assert widget.add_layer([]) == []
    layers = widget.add_layer([POINT, POINT], style={"strokeColor": "blue"})
    assert len(layers) == 2
    assert all(isinstance(layer, Layer) and layer.style == {"strokeColor": "blue"} for layer in layers)


def test_a_sequence_that_holds_a_map_object_is_refused_as_a_whole(widget):
    with pytest.raises(TypeError, match="homogeneous sequence"):
        widget.add_layer([POINT, Circle(center=(1, 2), radius=3)])
    assert widget._layers_data == []


def test_a_map_object_is_refused_and_points_to_add_object(widget):
    with pytest.raises(TypeError, match="use add_object"):
        widget.add_layer(Circle(center=(1, 2), radius=3))


def test_a_layer_made_by_hand_is_added_once_returned_and_removed():
    # Regression: add_layer refused a Layer (TypeError from to_geojson), while the docs added one that way.
    widget = Map(api_key="an_api_key", auto_fit=True)
    widget.send = MagicMock()
    source = GeoJSONSource(
        data={
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "geometry": POINT.__geo_interface__, "properties": {}}],
        }
    )
    layer = Layer(source, point_style={"fillColor": "#ff0000", "radius": 8})

    assert widget.add_layer(layer) is layer
    widget.add_layer(layer)
    assert widget._layers == [layer]
    assert widget._layers_data[0]["point_style"] == {"fillColor": "#ff0000", "radius": 8}
    widget.send.assert_called_with({"type": "fit_bounds", "bounds": [[48.58, 7.75], [48.58, 7.75]]})

    widget.remove_layer(layer)
    assert widget._layers == [] and widget._layers_data == []


def test_a_layer_is_not_a_map_object(widget):
    layer = Layer(GeoJSONSource(data={"type": "FeatureCollection", "features": []}))

    with pytest.raises(TypeError, match="MapObject"):
        widget.add_object(layer)
