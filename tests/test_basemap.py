###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""External basemaps: what a URL, a dict or an xyzservices TileProvider becomes."""


def test_a_dict_and_a_tile_provider_with_both_attributions_give_the_same_one():
    from here_map_widget.basemap import resolve_external_basemap

    both = {
        "url": "https://t.test/{z}/{x}/{y}.png",
        "attribution": "(C) OSM",
        "html_attribution": "&copy; <a href='#'>OSM</a>",
    }

    class Provider(dict):
        def build_url(self):
            return self["url"]

    assert resolve_external_basemap(both)["attribution"] == resolve_external_basemap(Provider(both))["attribution"]
    assert resolve_external_basemap(both)["attribution"] == both["html_attribution"]
