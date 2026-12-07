###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################


"""The frontend code and the style of the Map widget, read once at import."""

import pathlib

_JS_DIR = pathlib.Path(__file__).parent / "js"

# Third-party code, unchanged, in a wrapper that keeps it out of globalThis; first, so that the rest can use it.
# vendor_supercluster.js: supercluster 8.0.1 with kdbush 4.0.2 (ISC), for MarkerCluster. Its licence is in its header.
_VENDOR_PARTS = ("vendor_supercluster.js",)

# In this order: the three parts of the logic leave their helpers on globalThis, here_map_logic.js puts them together,
# and the modules after it read them from there.
_LOGIC_PARTS = (
    "here_map_logic_core.js",
    "here_map_logic_geo.js",
    "here_map_logic_style.js",
    "here_map_logic.js",
    "credentials_loader_logic.js",
)

# One file for each feature of the view (heatmaps, ...). Each is a plain script with one ``setupX({...})`` function,
# which here_map.mjs calls from ``buildMap``; they come after the logic they use and before the module that calls them.
_FEATURE_PARTS = (
    "here_map_heatmap.js",
    "here_map_markers.js",
    "here_map_shapes.js",
    "here_map_data_layers.js",
    "here_map_events.js",
    "here_map_controls.js",
    "here_map_marker_clusters.js",
    "here_map_clusters_iml.js",
    "here_map_sdk.js",
    "here_map_basemap.js",
    "here_map_view.js",
    "here_map_overlays.js",
    "here_map_tile_layers.js",
    "here_map_draw.js",
    "here_map_edit.js",
    "here_map_bubbles.js",
)


# The assembled text is one ES module, so the top-level functions and constants of the parts stay in its own scope.
# These are the only names it puts on the page's globalThis, where other scripts of the page (other widgets, another
# version of this one) also live: each starts with ``hereMap`` or ``__hereMap``. tests/test_assets.py checks the list
# against the files and against what the module leaves on globalThis when it is evaluated.
_PAGE_GLOBALS = (
    "hereMapLogicCore",  # the parts of the logic, read by here_map_logic.js
    "hereMapLogicGeo",
    "hereMapLogicStyle",
    "hereMapLogic",  # the logic put together, read by here_map.mjs and here_map_basemap.js
    "hereMapCredentialsLogic",  # credentials_loader_logic.js, also in the CredentialsLoader widget
    "__hereMapWidgetSdk",  # the promise of the SDK load, shared by all the maps of the page (here_map_sdk.js)
)

_MAP_ESM = "\n".join(
    [
        *(((_JS_DIR / name).read_text()) for name in (*_VENDOR_PARTS, *_LOGIC_PARTS, *_FEATURE_PARTS)),
        (_JS_DIR / "here_map.mjs").read_text(),
    ]
)

_MAP_CSS = """\
.here-map-container {
    width: 100%;
    min-height: 200px;
    position: relative;
}
.here-map-container:fullscreen {
    width: 100%;
    height: 100%;
    background: #fff;
}
.here-map-fullscreen-btn {
    width: 30px;
    height: 30px;
    padding: 0;
    border: none;
    border-radius: 4px;
    background: #fff;
    box-shadow: 0 1px 4px rgba(0, 0, 0, 0.3);
    color: #333;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
}
.here-map-fullscreen-btn:hover {
    background: #f4f4f4;
}
.here-map-draw {
    display: flex;
    flex-direction: column;
}
.here-map-draw-btn {
    width: 30px;
    height: 30px;
    padding: 0;
    border: none;
    background: #fff;
    color: #333;
    font-size: 16px;
    line-height: 30px;
    cursor: pointer;
}
.here-map-draw-btn:hover {
    background: #f4f4f4;
}
.here-map-draw-btn.here-map-draw-active {
    background: #1d4ed8;
    color: #fff;
}
.here-map-error {
    padding: 8px 12px;
    border: 1px solid #d32f2f;
    border-radius: 4px;
    background: #fdecea;
    color: #b71c1c;
    font-family: monospace;
}
.here-map-notice {
    padding: 8px 12px;
    border: 1px dashed #9c27b0;
    border-radius: 4px;
    background: #fdfaff;
    color: #6a1b9a;
    font-family: monospace;
    cursor: pointer;
    white-space: pre-line;
}
.here-map-container > .here-map-notice {
    box-sizing: border-box;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
}
.here-map-notice:hover {
    background: #f7f0fc;
    border-color: #7b1fa2;
}
.here-map-notice.here-map-notice-error {
    border-color: #ef4444;
    background: #fee2e2;
    color: #b91c1c;
}
"""
