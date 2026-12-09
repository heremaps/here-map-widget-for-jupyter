What's new in 3.0.0
===================

3.0.0 is a rewrite of the widget on `anywidget <https://anywidget.dev/>`_, on a more recent HERE Maps API for
JavaScript: version 3.2, loaded from HERE's CDN, where earlier versions bundled version 3.1, which HERE has deprecated
(`Migrate from version 3.1 to version 3.2 <https://docs.here.com/maps-api-for-js/docs/migration-guide>`_). Code written
for an earlier version mostly carries over (see :doc:`migration_3_0_0`); this page lists what 3.0.0 can do that earlier
versions could not.

Where it runs
-------------

- JupyterLab, Jupyter Notebook and JupyterLite, with both the Pyodide and the xeus-python kernels, with no
  JupyterLab extension to install or build (see :doc:`ecosystems`).
- Python 3.11 to 3.15.

Credentials
-----------

- :doc:`Credentials <api_reference/credentials>` reads a key from environment variables or a
  ``credentials.properties`` file, and gets OAuth 2.0 tokens from ``here.access.key.id`` and
  ``here.access.key.secret``, refreshed before they expire. Earlier versions took an ``api_key`` only.
- A map shown with no key displays a notice that takes a dropped or picked ``credentials.properties`` file.
- A map on an external ``basemap`` is drawn without a HERE API key (the page still loads the Maps API for
  JavaScript from HERE's servers).

Interaction
-----------

- ``Map.on_interaction`` reports the events of the whole map: ``click``, ``mousedown`` and ``mouseup`` with the mouse
  ``button``, ``pointermove`` with the feature of a layer under the pointer, ``contextmenu``, ``longpress``, the
  ``dragend`` of a marker, and ``viewportchange``. Earlier versions had ``on_click`` and ``on_hover`` per object or
  layer.
- ``MeasurementWorkflow`` measures distances from clicked points, in Python.

View and export
---------------

- ``Map.fit_bounds()``, and ``Map(auto_fit=True)`` to fit the view to everything added.
- ``Map.to_html()`` writes a standalone page that runs the widget's own frontend and never holds the API key: the
  page takes it from ``?apiKey=`` in its URL, or from a dropped credentials file. Earlier versions' ``Map.save``
  wrote the key into the file.
- A map that found no key takes the one in the page address, ``?apiKey=<key>``, in a notebook page too (see
  :doc:`api_reference/credentials`).
- ``Map.to_png()`` saves an image of the map as a view shows it.
- ``fullscreen_position`` puts the fullscreen button in any corner of the map.

Data on the map
---------------

- ``Heatmap.from_data`` (a DataFrame, a LazyFrame or rows) and ``Heatmap.from_parquet`` send the points as compact
  buffers, and ``type``, ``coarseness`` and ``sample_depth`` set how the heat map is drawn (see
  :doc:`api_reference/marker_cluster_heatmap`).
- ``Map.add_layer`` takes a polars ``DataFrame`` or ``LazyFrame``, with a WKB or WKT geometry column or latitude and
  longitude columns (see :doc:`api_reference/geopandas`).
- ``MarkerCluster`` clusters with supercluster by default, so clusters split and merge as you zoom.
- ``DefaultLayerNames.describe()`` lists every basemap style and overlay with a description (see
  :doc:`api_reference/default_layer_names`).
- ``HTTPSession`` is one async HTTP client for regular Python and for JupyterLite (see :doc:`api_reference/http`).

Examples
--------

- The buildings and roads of HERE Map Content drawn in 3D, and lifted on the ground heights of the HERE Raster Tile
  API (see :doc:`here_map_content`).
