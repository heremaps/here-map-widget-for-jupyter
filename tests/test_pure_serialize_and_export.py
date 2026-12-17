###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The pure functions moved out of the feature classes, tested with plain stand-ins instead of widgets.

``layer_dict`` and ``overlay_dict`` (``_serialize.py``) build the frontend's entry of a layer and an overlay;
``export_path`` (``export_html.py``) is where ``Map.to_html`` writes its file. The Map tests still cover them through
the widget.
"""

import pathlib
from types import SimpleNamespace

import pytest

from here_map_widget._serialize import layer_dict, overlay_dict
from here_map_widget.export_html import export_path


def _layer(**changes):
    attributes = {
        "point_style": {},
        "style": {"strokeColor": "red"},
        "source": SimpleNamespace(data={"type": "FeatureCollection", "features": []}),
        "hover_style": {},
        "style_by": {},
        "point_style_by": {},
        "tooltip": "",
        "extrusion": 0,
        "elevation": 0,
        "color_by": None,
        "size_by": "",
        "extrusion_by": {},
        "elevation_by": None,
    }
    return SimpleNamespace(**{**attributes, **changes})


def test_an_ordinary_layer_keeps_the_three_key_shape():
    assert layer_dict(_layer()) == {
        "point_style": {},
        "style": {"strokeColor": "red"},
        "data": {"type": "FeatureCollection", "features": []},
    }


def test_the_optional_entries_of_a_layer_are_sent_only_when_set():
    item = layer_dict(_layer(tooltip="{name}", extrusion=12, elevation=0.0, size_by={"property": "n"}))
    assert {key for key in item if key not in ("point_style", "style", "data")} == {"tooltip", "extrusion", "size_by"}


def test_an_overlay_without_bounding_box_has_none_and_its_id():
    overlay = SimpleNamespace(
        bounding_box=None, bitmap="b.png", min=1, max=20, opacity=0.5, visibility=True, volatility=False
    )
    item = overlay_dict(overlay)
    assert item["bounding_box"] is None and item["id"] == id(overlay) and item["opacity"] == 0.5


@pytest.mark.parametrize(
    ("filename", "browser_runtime", "expected"),
    [
        ("map.html", False, "map.html"),
        ("map.html", True, "/drive/map.html"),
        ("drive/map.html", True, "/drive/map.html"),
        ("/tmp/map.html", True, "/tmp/map.html"),
    ],
)
def test_the_export_path_goes_under_drive_only_for_a_relative_path_in_a_browser_runtime(
    filename, browser_runtime, expected
):
    assert export_path(filename, browser_runtime) == pathlib.Path(expected)
