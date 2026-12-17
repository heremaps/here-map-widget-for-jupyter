Ecosystem
=========

How ``here-map-widget-for-jupyter`` works with other tools in the Python/Jupyter mapping
ecosystem.

Jupyter
-------

Works directly in JupyterLab and classic Jupyter Notebook, with no build step or extension
install required.

JupyterLite, Pyodide & xeus
----------------------------

The widget also runs entirely in the browser under `JupyterLite
<https://jupyterlite.readthedocs.io/>`_, built and tested against both:

- `pyodide <https://github.com/jupyterlite/pyodide-kernel>`_
- `jupyterlite-xeus <https://github.com/jupyterlite/xeus>`_.

marimo
------

In a `marimo <https://marimo.io/>`_ notebook, wrap the map in ``mo.ui.anywidget``:

.. code-block:: python

   import marimo as mo
   from here_map_widget import Map

   here_map = Map(center=[48.5744, 7.7155], zoom=12)
   widget = mo.ui.anywidget(here_map)
   widget

A cell that changes the map, such as ``here_map.zoom = 14``, ``here_map.center = [48.8566, 2.3522]`` or
``here_map.add_object(marker)``, updates the map that is shown. When the view is panned or zoomed in the browser,
``widget.value`` holds the new values, and a cell that reads it runs again.

Read the center as ``widget.value["center"]`` or ``here_map.center``, not as ``widget.center``: marimo's wrapper has a
``center()`` method of its own, which hides the map's ``center``. The same holds for ``style``.

Checked with marimo 0.26.1, in ``marimo run`` and ``marimo edit``, in Chromium.

.. warning::

   ``marimo export html`` writes the API key into the HTML file: the export runs the notebook and keeps the state of
   each widget, and the key is part of the map's state. Do not publish or share such a file. To share a map, export it
   with ``Map.to_html()``, which leaves the key out (see `Static HTML export`_). With marimo 0.26.1, the key was not in
   the files of ``marimo export ipynb --include-outputs``, ``marimo export html-wasm``, ``marimo export script``, nor
   in marimo's ``__marimo__`` folder.

GeoPandas
---------

``Map.add_layer(gdf)`` (``contrib.to_geojson``) converts any ``__geo_interface__``-implementing
object — a `GeoPandas <https://geopandas.org/>`_ GeoDataFrame, a GeoSeries, or a Shapely
geometry — to GeoJSON, reprojecting to WGS84 first if needed. This is an optional extra:
``pip install 'here-map-widget-for-jupyter[contrib]'``. See
``examples/geopandas_layer.ipynb``.

Polars
------

``Map.add_layer(frame)`` takes a `polars <https://pola.rs/>`_ ``DataFrame`` or ``LazyFrame`` with a WKB or WKT
geometry column, or latitude and longitude columns, with no GeoPandas or Shapely. See
:doc:`api_reference/geopandas`.

GeoParquet
----------

``examples/overture_maps.ipynb`` reads a real `Overture Maps <https://overturemaps.org/>`_
GeoParquet extract (via the ``overturemaps`` and ``pyarrow`` packages) into a GeoDataFrame and
renders it through the same ``Map.add_layer`` GeoPandas path above.
In JupyterLite, where ``overturemaps`` cannot be imported, it uses ``examples/overture_http.py``, which reads
the same files over HTTPS.

Static HTML export
------------------

``to_html``'s exported file never embeds the API key: since the exported HTML could
plausibly be published, committed, or shared, unlike the live widget, the key is instead read
from ``?apiKey=...`` on the exported page's own URL at load time.
