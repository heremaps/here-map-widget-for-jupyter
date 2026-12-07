###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""``TileLayer``: raster tiles from an XYZ or WMTS server, added over the base layer with ``add_layer``."""

import pytest
import traitlets
import xyzservices.providers as xyz

from here_map_widget import Map, TileLayer

OSM = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
WMTS = (
    "https://services.arcgisonline.com/arcgis/rest/services/Demographics/USA_Population_Density/MapServer/WMTS/"
    "?layer=0&style=default&tilematrixset=EPSG%3A4326&Service=WMTS&Request=GetTile&Version=1.0.0&Format=image%2Fpng"
    "&TileMatrix={z}&TileCol={x}&TileRow={y}"
)


def test_a_url_template_gives_a_layer_with_the_default_zooms_size_and_opacity():
    layer = TileLayer(OSM)
    assert (layer.url, layer.attribution, layer.min_zoom, layer.max_zoom) == (OSM, "", 0.0, 22.0)
    assert (layer.opacity, layer.tile_size) == (1.0, 256)


def test_a_wmts_url_takes_the_same_placeholders_in_its_query():
    assert TileLayer(WMTS, opacity=0.6).url == WMTS


def test_a_dict_and_an_xyzservices_provider_bring_their_attribution_and_zooms():
    layer = TileLayer({"url": OSM, "attribution": "(c) OSM", "min_zoom": 3, "max_zoom": 17})
    assert (layer.attribution, layer.min_zoom, layer.max_zoom) == ("(c) OSM", 3, 17)
    topo = TileLayer(xyz.OpenTopoMap)
    assert topo.url.startswith("https://") and "{z}" in topo.url and "{s}" not in topo.url
    assert "OpenTopoMap" in topo.attribution
    assert topo.max_zoom == xyz.OpenTopoMap["max_zoom"]


@pytest.mark.parametrize(
    "source, message",
    [
        ("", "needs a tile source"),
        ({"attribution": "no url"}, "needs a tile source"),
        ("https://tiles.example.org/tile.png", r"no \{x\}, \{y\}, \{z\} placeholder"),
        ("https://tiles.example.org/{z}/{x}.png", r"no \{y\} placeholder"),
    ],
)
def test_a_source_that_cannot_give_tiles_is_refused(source, message):
    with pytest.raises(ValueError, match=message):
        TileLayer(source)


def test_opacity_and_tile_size_are_checked():
    with pytest.raises(traitlets.TraitError, match="opacity is between 0 and 1"):
        TileLayer(OSM, opacity=1.5)
    layer = TileLayer(OSM)
    with pytest.raises(traitlets.TraitError, match="tile_size"):
        layer.tile_size = 0


def test_add_layer_and_remove_layer_keep_the_map_s_tile_layers_and_follow_their_changes():
    m = Map(api_key="a-key")
    first, second = TileLayer(OSM), TileLayer(WMTS, opacity=0.5)
    assert m.add_layer(first) is first
    m.add_layer(second)
    m.add_layer(first)  # once only
    assert first._map is m
    assert [d["url"] for d in m._tile_layers_data] == [OSM, WMTS]
    assert m._tile_layers_data[1]["opacity"] == 0.5
    assert set(m._tile_layers_data[0]) == {"id", "url", "attribution", "min_zoom", "max_zoom", "opacity", "tile_size"}

    second.opacity = 0.25
    assert m._tile_layers_data[1]["opacity"] == 0.25

    m.remove_layer(first)
    m.remove_layer(first)
    assert [d["url"] for d in m._tile_layers_data] == [WMTS]
    first.opacity = 0.1  # no longer watched
    assert [d["opacity"] for d in m._tile_layers_data] == [0.25]
