# Missing Features in HERE Map Widget 3.0.0

These notebooks document features that were available in 1.x but are not yet available (or only partially available) in 3.0.0.

## Overview

The notebooks in this directory were migrated as far as possible, but they still depend on APIs or integrations that are not available in >=3.0.0. Some features are:
- **Kept, with changes** (e.g., `LineString`: it still works, but a `Polyline` copies its points when it is made)
- **Moved to different API** (e.g., measurement workflows, DOM events)

## Notebooks

### Removed 1.x Features

These notebooks document features that existed in 1.x and are not yet available in 3.0.0:

- [Choropleth removed features](./choropleth.ipynb) - Documents `style_callback` and `value_min`/`value_max`. Use `style_by` + `build_color_stops` in 3.0.0 instead.
- [Infobubble removed features](./infobubble.ipynb) - Documents bubbles opened from a GeoJSON feature click. `add_bubble()`, `remove_bubble()` and `Point` positions work in 3.0.0 again (see [`../../infobubble.ipynb`](../../infobubble.ipynb)).
- [Map basics](./map_basics_demo.ipynb) - What became of `LineString`, `MultiLineString`, `TileLayer` with `XYZ`, `GeoJSON(url=...)` and the `HeatMap` provider of 1.x: `LineString` and `MultiLineString` still work, `TileLayer` and `Heatmap` have a 3.0.0 form, and `XYZ` and `GeoJSON(url=...)` are gone.

### Legacy Integrations & Workarounds

These are use cases from 1.x that require workarounds or have no 3.0.0 replacement yet:

- [Distance measurement control](./distance_measurement_control.ipynb) - Rebuild the measurement workflow from clickable/draggable `Marker`s, a `Polyline`, and a small `WidgetControl`; or use `MeasurementWorkflow`, which does this for you (see the drawing page of the docs).
- [DOM marker](./dom_marker.ipynb) - No `DomMarker`/`DomIcon`, and none is planned: a `Marker` with an SVG icon instead.
- [Extrusion](./extrusion.ipynb) - 3D extrusion of polygons, rectangles and circles: runs in 3.0.0.
- [Geodata layer](./geodata.ipynb) - Add Geopandas dataframe as layer over map.
- [ImageTileProvider](./image_tile_layer.ipynb) - Visualise data from WMTS tile servers.
- [KML](./kml.ipynb) - No `KML` layer, and none is planned: GeoPandas reads the KML, `add_layer` draws it.
- [Japan data](./japan_data.ipynb) - Visualise japan specific data over map.
- [LayersControl](./layers_control.ipynb) - Use the built-in `map_settings_control` switcher instead of a separate `LayersControl` class.
- [Map settings control](./map_settings_control.ipynb) - Enable and disable various layers on the map.
- [Search control](./search_control.ipynb) - Search Addresses using search control on the map.
- [Split map control](./splitmap_control.ipynb) - No 3.0.0 replacement yet for the legacy split-screen compare control.

## Related Support Files

Support files that are only used by notebooks in this directory are kept here as well.

