HERE Map Widget for Jupyter
===========================

Interactive HERE maps in a Jupyter notebook, driven from Python: markers, shapes, GeoJSON, heatmaps, choropleths and
3D buildings on the HERE basemaps, with the map staying in sync with the notebook.

.. image:: ../../docs/images/index.jpg
   :alt: Six maps made with the widget: a tilted and rotated vector tile map with 3D buildings, marker clusters, a
         heatmap, a choropleth of the US states, a polygon being edited with the drawing toolbar and the Japan map
         style in Tokyo
   :width: 100%

Quick start
-----------

.. code-block:: sh

    pip install 'here-map-widget-for-jupyter[lab]'

Put a HERE API key in ``~/.here/credentials.properties`` as ``here.api.key=YOUR_API_KEY``, start ``jupyter lab`` and run
in a notebook:

.. code-block:: python

    from here_map_widget import Map, Marker

    m = Map(center=(52.5163, 13.3777), zoom=14)
    m.add_object(Marker(lat=52.5163, lng=13.3777, data="Brandenburg Gate"))
    m

The map stays live: a later cell that runs ``m.zoom = 16`` changes the map already on screen.

:doc:`getting_started` explains each step, including where to get the key.

What it offers
--------------

- HERE basemaps (vector, raster, satellite, hybrid) with traffic and label overlays.
- Markers, polylines, polygons, rectangles and circles, with popups and click and hover callbacks.
- GeoJSON and GeoPandas data, with per-feature colors, sizes and 3D extrusion.
- Heatmaps, marker clusters and choropleths.
- A drawing toolbar to draw, reshape and delete shapes.
- ``Map.to_html()`` and ``Map.to_png()`` to share a map.

The full list is on :doc:`features`. Code written for folium, ipyleaflet or Plotly can be moved over with the
:doc:`migration guides <migration_from_folium>`.

The widget is built on `anywidget <https://anywidget.dev/>`_ and works in JupyterLab,
classic Notebook, and JupyterLite (both the pyodide and xeus-python kernels — see
:doc:`ecosystems`) without any build step or extension install.

.. toctree::
   :caption: Getting Started
   :maxdepth: 1

   getting_started
   features
   troubleshooting

.. toctree::
   :caption: API Reference
   :maxdepth: 1

   api_reference/credentials
   api_reference/map
   api_reference/marker
   api_reference/layer
   api_reference/marker_cluster_heatmap
   api_reference/widget_control
   api_reference/objects
   api_reference/default_layer_names
   api_reference/http
   api_reference/geopandas
   api_reference/iml
   api_reference/tile_layer
   api_reference/draw
   api_reference/wkt

.. toctree::
   :caption: Reference Guide
   :maxdepth: 1

   whats_new_3_0_0
   ecosystems
   here_map_content
   migration_3_0_0
   migration_from_folium
   migration_from_plotly
   migration_from_ipyleaflet
   changelog

