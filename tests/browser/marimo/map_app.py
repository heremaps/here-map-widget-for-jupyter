###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""A marimo app for tests/browser/test_marimo_playwright.py: one map, and marimo UI elements whose cells change it from
Python (zoom, center, a marker, a GeoJSON square and a heatmap). The last cell shows what Python reads back."""

import marimo

app = marimo.App()


@app.cell
def _():
    import random

    import marimo as mo

    from here_map_widget import Heatmap, Map, Marker

    CITIES = {"Strasbourg": [48.5744, 7.7155], "Paris": [48.8566, 2.3522]}
    random.seed(1)
    points = [
        {"lat": 48.5744 + random.gauss(0, 0.004), "lng": 7.7155 + random.gauss(0, 0.006), "value": 1.0}
        for _ in range(400)
    ]
    square = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": "square",
                "properties": {"name": "square"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [[7.7125, 48.5724], [7.7185, 48.5724], [7.7185, 48.5764], [7.7125, 48.5764], [7.7125, 48.5724]]
                    ],
                },
            }
        ],
    }
    return CITIES, Heatmap, Map, Marker, mo, points, square


@app.cell
def _(CITIES, Heatmap, Map, Marker, mo, points):
    here_map = Map(
        center=CITIES["Strasbourg"], zoom=12, height="400px", auto_fit=False, basemap_style="raster.normal.map"
    )
    marker = Marker(lat=48.5744, lng=7.7155)
    heatmap = Heatmap(data=points, colors={"0": "#ff00ff", "1": "#ff00ff"})
    added = {}  # the layers the cells below put on the map, by name, so that they can take them off again
    widget = mo.ui.anywidget(here_map)
    widget
    return added, heatmap, here_map, marker, widget


@app.cell
def _(mo):
    zoom = mo.ui.slider(2, 16, value=12, label="zoom")
    city = mo.ui.dropdown(["Strasbourg", "Paris"], value="Strasbourg", label="city")
    show_marker = mo.ui.checkbox(value=False, label="marker")
    show_square = mo.ui.checkbox(value=False, label="square")
    show_heatmap = mo.ui.checkbox(value=False, label="heatmap")
    mo.hstack([zoom, city, show_marker, show_square, show_heatmap])
    return city, show_heatmap, show_marker, show_square, zoom


@app.cell
def _(here_map, zoom):
    here_map.zoom = zoom.value
    return


@app.cell
def _(CITIES, city, here_map):
    here_map.center = CITIES[city.value]
    return


@app.cell
def _(here_map, marker, show_marker):
    here_map.remove_object(marker)  # a no-op when it is not on the map
    if show_marker.value:
        here_map.add_object(marker)
    return


@app.cell
def _(added, here_map, show_square, square):
    if "square" in added:
        here_map.remove_layer(added.pop("square"))
    if show_square.value:
        added["square"] = here_map.add_vector(square, style={"fillColor": "#3182bd", "fillOpacity": 0.8})
    return


@app.cell
def _(added, heatmap, here_map, show_heatmap):
    if "heatmap" in added:
        here_map.remove_layer(added.pop("heatmap"))
    if show_heatmap.value:
        here_map.add_layer(heatmap)
        added["heatmap"] = heatmap
    return


@app.cell
def _(mo, widget):
    # widget.value["center"], not widget.center: marimo's UIElement has a center() method of its own (from Html).
    mo.md(f"python: center={widget.value['center']} zoom={widget.value['zoom']}")
    return


if __name__ == "__main__":
    app.run()
