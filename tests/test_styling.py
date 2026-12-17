###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Tests for styling helpers and Choropleth compatibility."""

import pytest

from here_map_widget import Choropleth, Style, build_color_stops


class TestBuildColorStops:
    """Tests for build_color_stops function."""

    def test_build_color_stops_with_callable_scale(self):
        """Test build_color_stops with a callable scale."""

        def scale(value):
            return f"#{value:02x}0000"

        values = [10, 20, 30]
        stops = build_color_stops(scale, values)

        assert len(stops) == 3
        assert stops[0] == [10, "#0a0000"]
        assert stops[1] == [20, "#140000"]
        assert stops[2] == [30, "#1e0000"]

    def test_build_color_stops_with_mapping_scale(self):
        """Test build_color_stops with a mapping scale."""
        colormap = {10: "#fff7bc", 20: "#fec44f", 30: "#fe9929"}
        values = [10, 20, 30]
        stops = build_color_stops(colormap, values)

        assert len(stops) == 3
        assert stops[0] == [10, "#fff7bc"]
        assert stops[1] == [20, "#fec44f"]
        assert stops[2] == [30, "#fe9929"]

    def test_build_color_stops_with_duplicates(self):
        """Test build_color_stops removes duplicate values."""
        colormap = {10: "#ff0000"}
        values = [10, 10, 10]
        stops = build_color_stops(colormap, values)

        assert len(stops) == 1
        assert stops[0] == [10, "#ff0000"]

    def test_build_color_stops_sorts_values(self):
        """Test build_color_stops sorts values in ascending order."""
        colormap = {10: "#ff0000", 20: "#00ff00", 5: "#0000ff"}
        values = [20, 5, 10]
        stops = build_color_stops(colormap, values)

        assert len(stops) == 3
        assert stops[0][0] == 5
        assert stops[1][0] == 10
        assert stops[2][0] == 20

    def test_build_color_stops_with_invalid_scale(self):
        """Test build_color_stops raises TypeError for invalid scale."""
        values = [10, 20]
        with pytest.raises(TypeError, match="scale expects a callable or mapping"):
            build_color_stops("not_a_scale", values)


class TestChoropleth:
    """Tests for Choropleth class."""

    @pytest.fixture
    def sample_geojson(self):
        """Provide sample GeoJSON data for testing."""
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "id": "region1",
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                    "properties": {},
                },
                {
                    "id": "region2",
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [1, 1]},
                    "properties": {},
                },
            ],
        }

    @pytest.fixture
    def sample_choro_data(self):
        """Provide sample choropleth data."""
        return {"region1": 10, "region2": 20}

    @pytest.fixture
    def sample_colormap(self):
        """Provide sample colormap."""
        return {10: "#fff7bc", 20: "#fec44f"}

    def test_choropleth_initialization(self, sample_geojson, sample_choro_data, sample_colormap):
        """Test Choropleth initialization."""
        choro = Choropleth(sample_geojson, sample_choro_data, sample_colormap, style={"fillOpacity": 0.8})

        assert choro.geo_data == sample_geojson
        assert choro.choro_data == sample_choro_data
        assert choro.colormap == sample_colormap
        assert choro.style == {"fillOpacity": 0.8}
        assert choro.value_property == "value"

    def test_choropleth_with_custom_value_property(self, sample_geojson, sample_choro_data, sample_colormap):
        """Test Choropleth with custom value_property."""
        choro = Choropleth(
            sample_geojson,
            sample_choro_data,
            sample_colormap,
            value_property="unemployment",
        )

        assert choro.value_property == "unemployment"

    def test_choropleth_converts_to_vector_params(self, sample_geojson, sample_choro_data, sample_colormap):
        """Test Choropleth.to_vector_params conversion."""
        choro = Choropleth(
            sample_geojson,
            sample_choro_data,
            sample_colormap,
            style={"fillOpacity": 0.8},
        )
        geo_data, style, style_by = choro.to_vector_params()

        # Check style
        assert style == {"fillOpacity": 0.8}

        # Check style_by structure
        assert "fillColor" in style_by
        assert style_by["fillColor"]["property"] == "value"
        assert len(style_by["fillColor"]["stops"]) == 2

        # Check geo_data values are injected
        assert geo_data["features"][0]["properties"]["value"] == 10
        assert geo_data["features"][1]["properties"]["value"] == 20

    def test_choropleth_does_not_mutate_original(self, sample_geojson, sample_choro_data, sample_colormap):
        """Test Choropleth does not mutate the original geo_data."""
        choro = Choropleth(sample_geojson, sample_choro_data, sample_colormap)
        choro.to_vector_params()

        # Original should be unchanged
        assert "value" not in sample_geojson["features"][0]["properties"]

    def test_choropleth_with_callable_colormap(self, sample_geojson, sample_choro_data):
        """Test Choropleth with callable colormap."""

        def colormap(value):
            return f"#{value:02x}0000"

        choro = Choropleth(sample_geojson, sample_choro_data, colormap)
        _geo_data, _, style_by = choro.to_vector_params()

        # Check stops were created from callable
        stops = style_by["fillColor"]["stops"]
        assert len(stops) == 2
        assert stops[0][1] == "#0a0000"  # 10
        assert stops[1][1] == "#140000"  # 20

    def test_choropleth_with_single_feature(self):
        """Test Choropleth with a single Feature (not FeatureCollection)."""
        geo_data = {
            "type": "Feature",
            "id": "region1",
            "geometry": {"type": "Point", "coordinates": [0, 0]},
            "properties": {},
        }
        choro_data = {"region1": 15}
        colormap = {15: "#ff0000"}

        choro = Choropleth(geo_data, choro_data, colormap)
        geo_copy, _, _ = choro.to_vector_params()

        # Single feature should be handled
        assert geo_copy["properties"]["value"] == 15

    def test_choropleth_with_missing_feature_ids(self, sample_geojson, sample_colormap):
        """Test Choropleth handles missing feature IDs gracefully."""
        choro_data = {"region1": 10}  # region2 is missing

        choro = Choropleth(sample_geojson, choro_data, sample_colormap)
        geo_data, _, _ = choro.to_vector_params()

        # Missing IDs should default to 0
        assert geo_data["features"][0]["properties"]["value"] == 10
        assert geo_data["features"][1]["properties"]["value"] == 0

    def test_choropleth_with_custom_value_property_in_params(self, sample_geojson, sample_choro_data, sample_colormap):
        """Test custom value_property appears in converted params."""
        choro = Choropleth(
            sample_geojson,
            sample_choro_data,
            sample_colormap,
            value_property="unemployment",
        )
        geo_data, _, style_by = choro.to_vector_params()

        assert geo_data["features"][0]["properties"]["unemployment"] == 10
        assert style_by["fillColor"]["property"] == "unemployment"

    def test_choropleth_default_style_is_empty(self, sample_geojson, sample_choro_data, sample_colormap):
        """Test Choropleth default style is empty dict."""
        choro = Choropleth(sample_geojson, sample_choro_data, sample_colormap)
        _, style, _ = choro.to_vector_params()

        assert style == {}


class TestStyle:
    def test_style_wraps_url_string(self):
        style = Style("https://example.com/style.json")
        assert style.config == {"url": "https://example.com/style.json"}

    def test_style_parses_json_string_payload(self):
        style = Style('{"base": {"style": "oslo", "scheme": "normal.night"}}')
        assert style.config == {"base": {"style": "oslo", "scheme": "normal.night"}}

    def test_style_refuses_a_yaml_string(self):
        with pytest.raises(ValueError, match="YAML styles .* are not supported"):
            Style("layers:\n  - foo")

    def test_style_copies_mapping(self):
        payload = {"url": "https://example.com/style.json", "theme": {"base": "dark"}}
        style = Style(payload)
        assert style.config == payload
        assert style.config is not payload


@pytest.mark.parametrize(
    "url",
    [
        "https://js.api.here.com/v3/3.1/styles/omv/oslo/japan/normal.day.yaml",
        "https://example.test/style.YML?v=2",
    ],
)
def test_a_yaml_style_url_is_refused_because_the_map_draws_nothing_with_it(url):
    # Checked in a browser: Map(style=Style(<the first URL>)) drew an empty map, with no error.
    with pytest.raises(ValueError, match="YAML"):
        Style(url)


def test_a_json_style_url_is_kept_as_it_is():
    url = "https://example.test/night.json?v=2"
    assert Style(url).config == {"url": url}
