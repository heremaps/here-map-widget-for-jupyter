Features
========

- Interactive HERE Map in Jupyter notebooks
- Bidirectional sync of center, zoom, and bounds
- Click/pointer/hover/viewport-change interaction callbacks
- Draggable ``Marker``\ s, with popups via ``show_bubble``/``info``
- Credential loading from environment variables or properties files
- HERE vector, raster, satellite, and hybrid basemap styles, plus overlay layers
  (traffic, road/place labels) via ``add_layer``
- ``basemap_style="tko.normal.day"`` switches to detailed Japan streets/POIs
- ``basemap`` for external raster basemaps (``xyzservices`` or a plain URL
  template), replacing the HERE basemap entirely
- Custom marker icons (image URL or inline SVG)
- ``GeoJSONSource`` + ``Layer`` for rendering GeoJSON of any geometry type via
  ``add_geojson``/``add_vector`` (points as circle markers, lines/polygons styled too)
- ``Map.add_layer`` for optional GeoPandas/Shapely interop (``contrib`` extra), and for polars DataFrames and
  LazyFrames
- Per-feature property-driven color/size, polygon extrusion/elevation, and
  ``Layer.hover_style`` while retaining flat style dictionaries
- ``Choropleth`` class for value-driven thematic maps with 1.x API compatibility
- ``Polyline``, ``Polygon``, ``Rectangle``, and ``Circle`` shapes
- ``Polygon``, ``Rectangle`` and ``Circle`` extruded into 3D with ``extrusion`` and ``elevation``
- ``DrawControl`` to draw shapes, and to reshape, move or delete them on the map
- ``MarkerCluster`` (point clustering, with supercluster by default) and ``Heatmap``
  (density/value heat maps, from rows or from a DataFrame)
- Fullscreen button, zoom buttons, scale bar, basemap-style/layer switcher,
  distance measurement and drag-a-box-to-zoom, each independently show/hide-able
- ``Map.to_html()``: a standalone page of the map, with no API key in the file,
  and ``Map.to_png()``: an image of the map as a view shows it
- Example notebooks that draw the buildings and roads of HERE Map Content in 3D
  (see :doc:`here_map_content`)
- ``HTTPSession``: one async HTTP client for fetching web content, working
  unmodified in both regular Python and JupyterLite/Pyodide
- Interactive Map Layer (IML) provider for HERE vector tiles, with caching of statistics bounds for auto-fitting the viewport
