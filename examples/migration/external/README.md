# Migrating from other mapping packages

These notebooks document a **subset** of the API differences when migrating
to `here_map_widget` 3.0.0 from other, non-HERE mapping packages: `folium`,
`plotly`/`plotly.express`, and `ipyleaflet`.

They are **not** complete, exhaustive migrations -- each notebook only
covers the more common features of the source package. See each notebook's
intro cell, and the matching `.rst` guide under `docs/source/`, for exactly
what is (and isn't) covered.

Each notebook shows, cell by cell:
- **Before**: the equivalent code in the source package (commented out).
- **After**: the same result built with `here_map_widget`.

## Prerequisites

Before you run the notebooks make sure you have:
- A HERE developer account, free and available under [HERE Developer Portal](https://developer.here.com)
- An [API key](https://developer.here.com/documentation/identity-access-management/dev_guide/topics/dev-apikey.html) from the [HERE Developer Portal](https://developer.here.com)

## Notebooks

- [From folium](./from_folium.ipynb) - Map/tile setup, markers, lines/rectangles, heatmap, marker clustering, GeoJSON/choropleth styling, and the layer-control/feature-group pattern.
- [From plotly](./from_plotly.ipynb) - `scatter_mapbox`/`Scattermapbox`, basemap styling, `choropleth_mapbox`, and `density_mapbox`.
- [From ipyleaflet](./from_ipyleaflet.ipynb) - Map/basemap setup, markers, lines/polygons, GeoJSON, heatmap, marker clustering, and widget/zoom/scale controls.

## See also

- [`docs/source/migration_from_folium.rst`](../../../docs/source/migration_from_folium.rst)
- [`docs/source/migration_from_plotly.rst`](../../../docs/source/migration_from_plotly.rst)
- [`docs/source/migration_from_ipyleaflet.rst`](../../../docs/source/migration_from_ipyleaflet.rst)
- [`../README.md`](../README.md) - migration guides for the 1.x to 3.0.0 API itself.
