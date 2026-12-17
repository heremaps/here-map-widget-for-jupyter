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
- [Choropleth layer](./choropleth_layer.ipynb) - Add a choropleth layer over map with `style_by` + `build_color_stops`.
- [Geometry objects](./geometry.ipynb) - API changes for Circle, Polyline, Polygon constructors.
- [Infobubble](./infobubble.ipynb) - Position as a `Point` or `(lat, lng)`, and `m.bubbles()` as a method.
- [Map basics](./map_basics_demo.ipynb) - Geometry constructor API changes (LineString/Polygon) and map setup (see `../demo.ipynb` and `../shapes.ipynb` for working examples).
- [GeoJSON point style](./geojson_point_style.ipynb) - Point style for Markers in GeoJSON layer.
- [Custom icon](../custom_icon.ipynb) - Add custom SVG and image icons for markers, with explicit dimension control.
- [Extrusion](./extrusion.ipynb) - 3D extrusion of polygons, rectangles and circles: the 1.x code runs in 3.0.0.
- [Distance measurement control](./distance_measurement_control.ipynb) - A measurement workflow built from `Marker`s, a `Polyline` and a small `WidgetControl`; or `MeasurementWorkflow`, which does this for you (see the drawing page of the docs).
- [Map settings control](./map_settings_control.ipynb) - `map_settings_control=True` shows the SDK's switcher of base map styles.
- [Layers control](./layers_control.ipynb) - No `LayersControl`: layers are added with `add_vector` and taken away with `remove_layer`, and `map_settings_control` switches the base map.
- [Marker trace on a line](./marker_trace_on_linestring.ipynb) - A marker moved along a line with a slider.
- [Japan data](./japan_data.ipynb) - The Japan map style, `basemap_style="tko.normal.day"`.
- [DOM marker](./dom_marker.ipynb) - No `DomMarker`/`DomIcon`, and none is planned: a `Marker` with an SVG icon instead.
- [KML](./kml.ipynb) - No `KML` layer, and none is planned: GeoPandas reads the KML, `add_layer` draws it.
- [Geodata layer](./geodata.ipynb) - `GeoData` becomes `add_layer` with a GeoPandas dataframe.
- [ImageTileProvider](./image_tile_layer.ipynb) - `ImageTileProvider` becomes `TileLayer(url)`, for XYZ and WMTS servers.

These have no migration notebook. Their working examples show the 3.0.0 API:

- [ipywidgets](../ipywidgets.ipynb) - A widget linked to a map trait, a map and widgets in one layout, and a widget inside the map with `WidgetControl`.
- [Group objects](../group_objects.ipynb) - `Group` to add and remove several map objects together, and groups nested in groups.
- [Image overlay](../image_overlay.ipynb) - `Overlay` for georeferenced images on the map.

## Removed features

What 1.x had and 3.0.0 does not (`SearchControl`, `SplitMapControl`, bubbles opened by a GeoJSON feature click, `style_callback`)
is listed in the [migration guide](https://heremaps.github.io/here-map-widget-for-jupyter/docs/migration_3_0_0.html).
