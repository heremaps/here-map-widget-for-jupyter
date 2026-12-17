# Migration Guides

These notebooks document **API changes and differences** when migrating from **1.x to 3.0.0**.

Each notebook shows:
- **Before**: How the API worked in 1.x
- **After**: How to do the same thing in 3.0.0
- **References**: Links to working examples in [`../`](../) for full context

These are **migration references**, not complete working examples. For full, runnable examples, see [`../`](../).

## Prerequisites
Before you run the notebooks, put a HERE [API key](https://docs.here.com/maps-api-for-js/docs/quick-start#get-an-api-key)
in [`../credentials.properties.txt`](../credentials.properties.txt), in place of its `...`.

## Notebooks

- [Basemaps](./basemaps.ipynb) - Display various basemaps, including the load-time custom style syntax.
- [Choropleth layer](./choropleth_layer.ipynb) - Add a choropleth layer over map with `style_by` + `build_color_stops` (see `./missing_features/choropleth.ipynb` for removed features).
- [Geometry objects](./geometry.ipynb) - API changes for Circle, Polyline, Polygon constructors.
- [Infobubble](./infobubble.ipynb) - Position as a `Point` or `(lat, lng)`, and `m.bubbles()` as a method (see `./missing_features/infobubble.ipynb` for removed features).
- [Map basics](./map_basics_demo.ipynb) - Geometry constructor API changes (LineString/Polygon) and map setup (see `../demo.ipynb` and `../shapes.ipynb` for working examples, `./missing_features/map_basics_demo.ipynb` for removed features).
- [GeoJSON point style](./geojson_point_style.ipynb) - Point style for Markers in GeoJSON layer.
- [Custom icon](../custom_icon.ipynb) - Add custom SVG and image icons for markers, with explicit dimension control.

These have no migration notebook. Their working examples show the 3.0.0 API:

- [ipywidgets](../ipywidgets.ipynb) - A widget linked to a map trait, a map and widgets in one layout, and a widget inside the map with `WidgetControl`.
- [Group objects](../group_objects.ipynb) - `Group` to add and remove several map objects together, and groups nested in groups.
- [Image overlay](../image_overlay.ipynb) - `Overlay` for georeferenced images on the map.

## Missing Features

For features that are not yet available in 3.0.0, see [`./missing_features/README.md`](./missing_features/README.md).
