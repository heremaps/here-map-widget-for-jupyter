[![Python package][4]][5][![PY cov][codecov-py]][codecov-url][![JS cov][codecov-js]][codecov-url]

[![jupyterLite-badge][jupyterLite-badge]][2][![Docs][8]][1]

[![PyPI][pypi-badge]][pypi-url][![Python versions][pyversions-badge]][pypi-url][![License][license-badge]][pypi-url]

# HERE Map Widget for Jupyter

Python widgets based on [HERE Maps API for JavaScript][hmaj] 3.2 for rendering HERE maps and shapes in notebooks (Jupyter or marimo).

![Six maps made with the widget](https://raw.githubusercontent.com/heremaps/here-map-widget-for-jupyter/v3.0.0/docs/images/index.jpg)

Package version: `3.0.2`

## Usage

`Map` renders an interactive HERE basemap and `Marker` places pins on it. The map reads your HERE API key from a
`credentials.properties` file, for example in `~/.here/`, or from the `HERE_API_KEY` environment variable; see the
[Credentials page][credentials]. No key is written in the notebook.

```python
from here_map_widget import Map, Marker

here_map = Map(
    center=(52.5200, 13.4050),  # Berlin
    zoom=12,
    height="500px",
)
here_map  # the last expression of a notebook cell displays the map
```

The map then follows the changes made in the next cells:

```python
gate = Marker(lat=52.5163, lng=13.3777, data="Brandenburg Gate")
here_map.add_object(gate)

# move it
gate.lat = 52.5165
gate.lng = 13.3775

# remove it
here_map.remove_object(gate)
```

`center` and `zoom` sync both ways with the frontend, `bounds` reports the area the map shows,
and `on_interaction` reports clicks, hover, dragged markers, and viewport changes
back to Python. Skip `center`/`zoom` entirely and `Map()` defaults to a
populated-world view instead of an arbitrary center/zoom pair.

### Features

- **Basemaps and camera**: vector, raster, satellite, hybrid, traffic & 3rd party tiles, plus a 3D-tilted, rotated view.
- **Shapes as live Python objects**: `Marker`, `Polyline`, `Polygon`,
  `Rectangle`, `Circle`
- **Richer interaction events**: `"click"`, `"mousedown"`, `"mouseup"`, `"pointermove"`, `"contextmenu"`, `"longpress"`, `"dragend"`, `"viewportchange"`.
- **Context menus**: right-click/touch `context_menu` and desktop primary-button `long_press_context_menu`
- **GeoJSON layers**
- **GeoPandas/Shapely interop**, and **polars** DataFrames and LazyFrames as layer data
- **Per-feature styling**
- **Interactive Map Layer (IML)** via `IML.from_hrn(...)`, with cached statistics bounds and `auto_fit`
- **`MarkerCluster` and `Heatmap`**; clusters split and merge as you zoom (supercluster), or use the SDK clusterer with `clusterer="sdk"`
- **Fullscreen control** and **`WidgetControl`** for embedding an arbitrary `ipywidgets` inside the map
- **Standard SDK controls** `zoom_control`, `scale_bar`, `map_settings_control`, `zoom_rectangle`
- **Automatic credential resolution**
- **Async HTTP client** that works unmodified in both regular Python and JupyterLite.
- Runs in JupyterLab, Jupyter Notebook, and JupyterLite (both the pyodide and xeus-python kernels).

See [examples/](https://github.com/heremaps/here-map-widget-for-jupyter/tree/master/examples/) for a complete walkthrough of each:

| Notebook | Covers |
| --- | --- |
| [`demo.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/demo.ipynb) | The basics: a HERE basemap driven from Python, plus `Marker` dragging/info bubbles and `on_interaction`'s click/hover/viewport events |
| [`basemaps.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/basemaps.ipynb) | Switching `basemap_style` dynamically, plus external (non-HERE) tile sources via `basemap` |
| [`tile_layer.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/tile_layer.ipynb) | `TileLayer`: raster tiles from an XYZ or WMTS server over the HERE base layer |
| [`image_overlay.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/image_overlay.ipynb) | `Overlay`: an image laid over a rectangle of the map |
| [`camera_controls.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/camera_controls.ipynb) | `tilt`/`heading` via `ipywidgets` sliders, HERE's own 3D buildings at street level, and animated jumps via `fly_to` |
| [`ipywidgets.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/ipywidgets.ipynb) | Combining `ipywidgets` with a `Map`: a linked slider in its own cell, both grouped in a `VBox`, and one embedded inside the map via `WidgetControl` |
| [`custom_icon.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/custom_icon.ipynb) | `Marker.icon` (image URL or inline SVG) |
| [`shapes.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/shapes.ipynb) | `Polyline`/`Polygon`/`Rectangle`/`Circle`, bulk-adding, and `auto_fit` |
| [`drawing.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/drawing.ipynb) | `DrawControl`: drawing markers, lines, polygons, rectangles and circles with the mouse, and editing shapes |
| [`group_objects.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/group_objects.ipynb) | `Group`: adding, removing and nesting several map objects together |
| [`wkt.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/wkt.ipynb) | `WKT` geometries drawn with `add_object`, polygon holes included |
| [`infobubble.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/infobubble.ipynb) | Bubbles on markers, and standalone ones with `add_bubble` |
| [`geojson_layer.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/geojson_layer.ipynb) | `add_geojson`, the explicit `GeoJSONSource`/`Layer` API, and fetching live data with `HTTPSession` |
| [`data_driven_styling.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/data_driven_styling.ipynb) | Styling each feature of a layer from its own properties: color, size, extrusion |
| [`choropleth.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/choropleth.ipynb) | A choropleth of the US states with `style_by` and `build_color_stops`, and the `Choropleth` class |
| [`http_session.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/http_session.ipynb) | HTTP GET and POST requests using `HTTPSession` and the `fetch()` helper; demonstrates query parameters, JSON data, and form data |
| [`geopandas_layer.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/geopandas_layer.ipynb) | `Map.add_layer(gdf)` — GeoPandas/Shapely interop via the `contrib` extra, including a `LineString` (rivers) dataset |
| [`overture_maps.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/overture_maps.ipynb) | Fetching an [Overture Maps](https://overturemaps.org/) GeoParquet extract (via `overturemaps`), with property-driven color and 3D building extrusion |
| [`here_map_content/buildings.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/here_map_content/buildings.ipynb) | 3D buildings from HERE Map Content (catalog `rib-2`): stacked cross sections drawn with `extrusion` and `elevation`, read with the `hmc` extra and platform OAuth credentials |
| [`here_map_content/roads.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/here_map_content/roads.ipynb) | HERE Map Content roads drawn as ribbons that follow their elevation, next to the 3D buildings; same `hmc` extra and OAuth credentials |
| [`here_map_content/buildings_lifted.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/here_map_content/buildings_lifted.ipynb) | The HERE Map Content buildings of four cities (Izmir, Porto, San Francisco, Strasbourg), lifted onto the ground of the HERE `dem` tiles with `extrusion` and `elevation` and colored by it; same `hmc` extra and OAuth credentials, and an API key |
| [`context_menu.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/context_menu.ipynb) | Context menus on right-click/touch long-press and desktop primary-button hold, with target-aware actions reported back to Python |
| [`marker_cluster.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/marker_cluster.ipynb) | `MarkerCluster` for aggregating many points into clustered circles as you zoom |
| [`heatmap.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/heatmap.ipynb) | `Heatmap` for visualizing point density/magnitude as a continuous color gradient |
| [`interactive_map_layer.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/interactive_map_layer.ipynb) | `IML.from_hrn(...)` and `Map(auto_fit=True)` over a HERE interactive map layer |
| [`map_controls.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/map_controls.ipynb) | Toggling the SDK's standard zoom/scale-bar/basemap-switcher/zoom-rectangle controls, and positioning the fullscreen button |
| [`widget_control.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/widget_control.ipynb) | Embedding an arbitrary ipywidget inside the map's own UI chrome via `WidgetControl` |
| [`to_html_export.ipynb`](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/examples/to_html_export.ipynb) | `Map.to_html()` — exporting a standalone, credential-free map; the API key is supplied via `?apiKey=...` on the exported page's URL, or by dropping/clicking a `credentials.properties` file on the page itself |


## Prerequisites

To install this package and run the example notebooks, you need:

- A Python 3.11+ setup with `pip` or `uv` tools
- A HERE [API key](https://docs.here.com/maps-api-for-js/docs/quick-start#get-an-api-key)

## Installation

Install HERE Map Widget for Jupyter from [PyPI](https://pypi.org/project/here-map-widget-for-jupyter/) using the below command:

```shell
uv pip install 'here-map-widget-for-jupyter[contrib,lab]'
```

Create a ipykernel for the package:
```shell
prefix=$(python -c "import sys; print(sys.prefix)")
python -m ipykernel install --prefix $prefix --name here_map_widget --display-name "here-map-widget"
```

### Installation from source

For a development installation, git clone from the repository and do:

```shell
uv pip install -e '.[dev,docs,lab,contrib]'
```

`dev` brings the test and build tools, `docs` what builds the documentation, `lab` JupyterLab, and `contrib`
GeoPandas, Shapely and the other packages of the example notebooks. Add `hmc` for `protobuf`, which the
`examples/here_map_content/` notebooks need to decode HERE Map Content. The same command is in the
[getting started][getting-started] page of the documentation.

Create a ipykernel for the package:
```shell
prefix=$(python -c "import sys; print(sys.prefix)")
python -m ipykernel install --prefix $prefix --name here_map_widget --display-name "here-map-widget"
```

## Documentation

Documentation is available [here][1]. See the ["Ecosystem" page][3] for how this package relates to the surrounding mapping/Jupyter ecosystem.

## License

Copyright (C) 2019-2026 HERE Europe B.V.

Unless otherwise noted in `LICENSE` files for specific directories, the [LICENSE](https://github.com/heremaps/here-map-widget-for-jupyter/raw/master/LICENSE) in the root applies to all content in this repository.

`src/here_map_widget/js/vendor_supercluster.js` is [supercluster](https://github.com/mapbox/supercluster) with
[kdbush](https://github.com/mourner/kdbush), unchanged, under the ISC license written in its header.

[1]: https://heremaps.github.io/here-map-widget-for-jupyter/docs/index.html
[credentials]: https://heremaps.github.io/here-map-widget-for-jupyter/docs/api_reference/credentials.html
[getting-started]: https://heremaps.github.io/here-map-widget-for-jupyter/docs/getting_started.html#installation-from-source
<!-- readthedocs (pre-3.0 docs, kept for the later rebuild): [1]: https://here-map-widget-for-jupyter.readthedocs.io/en/latest/ -->
[2]: https://heremaps.github.io/here-map-widget-for-jupyter/xeus/lab/index.html
[3]: https://heremaps.github.io/here-map-widget-for-jupyter/docs/ecosystems.html
<!-- readthedocs (pre-3.0 docs, kept for the later rebuild): [3]: https://here-map-widget-for-jupyter.readthedocs.io/en/latest/ecosystems.html -->
[4]: https://github.com/heremaps/here-map-widget-for-jupyter/actions/workflows/main.yml/badge.svg
[5]: https://github.com/heremaps/here-map-widget-for-jupyter/actions
[codecov-py]: https://img.shields.io/codecov/c/github/heremaps/here-map-widget-for-jupyter?flag=python&label=py%20cov
[codecov-js]: https://img.shields.io/codecov/c/github/heremaps/here-map-widget-for-jupyter?flag=js&label=js%20cov
[codecov-url]: https://codecov.io/gh/heremaps/here-map-widget-for-jupyter
[8]: https://img.shields.io/badge/docs-github%20pages-blue
[pypi-badge]: https://img.shields.io/pypi/v/here-map-widget-for-jupyter.svg?logo=pypi
[pyversions-badge]: https://img.shields.io/pypi/pyversions/here-map-widget-for-jupyter
[license-badge]: https://img.shields.io/pypi/l/here-map-widget-for-jupyter
[pypi-url]: https://pypi.org/project/here-map-widget-for-jupyter/
<!-- readthedocs (pre-3.0 docs, kept for the later rebuild): [8]: https://readthedocs.org/projects/here-map-widget-for-jupyter/badge/?version=latest -->
[hmaj]: https://docs.here.com/maps-api-for-js/docs/introduction-maps-api-for-javascript
[jupyter]: https://jupyter.org/
[micromamba]: https://mamba.readthedocs.io/en/latest/index.html
[jupyterLite-badge]: https://jupyterlite.rtfd.io/en/latest/_static/badge.svg
