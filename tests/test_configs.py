###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Tests for the default layer name constants and their descriptions."""

from here_map_widget import DefaultLayerNames


def test_describe_returns_a_description_for_every_constant_path():
    described = DefaultLayerNames.describe()

    def check(node):
        for value in vars(node).values():
            if isinstance(value, str):
                assert value in described, f"{value!r} has no description"
                assert isinstance(described[value], str) and described[value]
            else:
                check(value)

    check(DefaultLayerNames.vector)
    check(DefaultLayerNames.raster)
    check(DefaultLayerNames.hybrid)


def test_describe_keys_are_usable_as_basemap_style_or_add_layer_paths():
    described = DefaultLayerNames.describe()
    assert "raster.satellite.map" in described and described["raster.satellite.map"] == "Satellite imagery with labels"
    assert DefaultLayerNames.hybrid.day.raster in described
    assert described[DefaultLayerNames.hybrid.day.vector] == "Hybrid day road/place-label overlay (add via add_layer)"


def test_describe_returns_a_copy():
    described = DefaultLayerNames.describe()
    described["made.up.path"] = "should not persist"
    assert "made.up.path" not in DefaultLayerNames.describe()


def test_special_lists_tko_normal_day_but_describe_does_not():
    assert "tko.normal.day" in DefaultLayerNames.SPECIAL
    assert isinstance(DefaultLayerNames.SPECIAL["tko.normal.day"], str) and DefaultLayerNames.SPECIAL["tko.normal.day"]
    assert "tko.normal.day" not in DefaultLayerNames.describe()
