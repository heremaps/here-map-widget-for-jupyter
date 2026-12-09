###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The less common layer options travel as one ``options`` argument of add_geojson, add_vector and add_layer."""

import dataclasses
from types import SimpleNamespace

import pytest

import here_map_widget
from here_map_widget import Choropleth, GeoJSONSource, Layer, LayerOptions, Map

SEVEN = ("hover_style", "point_style_by", "elevation", "color_by", "size_by", "extrusion_by", "elevation_by")

FULL = {
    "hover_style": {"fillColor": "#fbbf24"},
    "point_style_by": {"radius": {"property": "pop", "range": [3, 18]}},
    "elevation": 5,
    "color_by": "pop",
    "size_by": "pop",
    "extrusion_by": "height",
    "elevation_by": "base",
}

DATA = {
    "type": "FeatureCollection",
    "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [7.75, 48.58]}, "properties": {"pop": 1}},
    ],
}


@pytest.fixture
def widget():
    return Map(api_key="an_api_key")


def values(layer):
    return {name: getattr(layer, name) for name in SEVEN}


def test_the_defaults_are_the_defaults_of_a_layer():
    bare = Layer(GeoJSONSource(data=DATA))
    assert LayerOptions().layer_kwargs() == values(bare)


def test_it_is_exported_and_immutable():
    assert here_map_widget.LayerOptions is LayerOptions
    with pytest.raises(dataclasses.FrozenInstanceError):
        LayerOptions().color_by = "x"


@pytest.mark.parametrize("options", [None, {}, LayerOptions()], ids=["none", "empty dict", "defaults"])
def test_no_options_leave_every_value_at_its_default(widget, options):
    layer = widget.add_vector(DATA, options=options)
    assert values(layer) == values(Layer(GeoJSONSource(data=DATA)))


@pytest.mark.parametrize("form", ["object", "dict"])
@pytest.mark.parametrize("method", ["add_geojson", "add_vector", "add_layer"])
def test_each_method_passes_all_seven_options_to_the_layer(widget, method, form):
    options = LayerOptions(**FULL) if form == "object" else dict(FULL)
    layer = getattr(widget, method)(DATA, options=options)
    assert values(layer) == FULL


def test_add_layer_forwards_the_options_for_a_sequence_and_for_a_choropleth(widget):
    geo = SimpleNamespace(__geo_interface__=DATA)  # what GeoPandas and Shapely objects offer
    first, second = widget.add_layer([geo, geo], options=LayerOptions(color_by="pop", elevation=3))
    assert (first.color_by, first.elevation, second.color_by, second.elevation) == ("pop", 3, "pop", 3)

    geo_json = {
        "type": "FeatureCollection",
        "features": [{"id": "a", "geometry": {"type": "Point", "coordinates": [0, 0]}, "properties": {}}],
    }
    choropleth = Choropleth(geo_json, {"a": 10}, {10: "#fff7bc"})
    layer = widget.add_layer(choropleth, options={"hover_style": {"lineWidth": 3}, "size_by": "value"})
    assert layer.hover_style == {"lineWidth": 3}
    assert layer.size_by == "value"


def test_the_arguments_that_stayed_are_still_arguments(widget):
    layer = widget.add_vector(
        DATA,
        style={"strokeColor": "red"},
        point_style={"radius": 4},
        style_by={"fillColor": "x"},
        extrusion=7,
        tooltip="pop",
    )
    assert (layer.style, layer.point_style, layer.style_by, layer.extrusion, layer.tooltip) == (
        {"strokeColor": "red"},
        {"radius": 4},
        {"fillColor": "x"},
        7,
        "pop",
    )


def test_an_unknown_option_is_named_in_the_error(widget):
    with pytest.raises(TypeError, match="colour_by"):
        widget.add_vector(DATA, options={"colour_by": "pop"})


def test_options_that_are_not_options_are_refused(widget):
    with pytest.raises(TypeError, match="LayerOptions, a dict or None"):
        widget.add_vector(DATA, options="color_by")


@pytest.mark.parametrize("method", ["add_geojson", "add_vector", "add_layer"])
@pytest.mark.parametrize("name", SEVEN)
def test_the_seven_are_no_longer_arguments_of_the_methods(widget, method, name):
    with pytest.raises(TypeError, match=name):
        getattr(widget, method)(DATA, **{name: FULL[name]})
