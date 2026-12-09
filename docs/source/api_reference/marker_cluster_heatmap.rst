MarkerCluster & Heatmap
========================

Two HERE-specific rendering modes for many point observations, both plain
state objects reconciled into a real HERE layer the same way
:doc:`Marker <marker>`/:doc:`Layer <layer>`/etc. already are.

MarkerCluster
-------------

Groups many point markers into aggregated circles as you zoom, instead of
rendering each one individually — useful once a dataset has too many points
to render as separate ``Marker``\ s without cluttering the map. Add it to a
``Map`` with ``map.add_layer(cluster)``.

.. image:: ../../../docs/images/marker_cluster_heatmap.jpg
   :alt: The same points of Great Britain clustered with eps 32 and 16, then two heatmaps of Berlin: the colors of
         the heatmap notebook, and a finer one whose lowest color is transparent
   :width: 100%

.. autoclass:: here_map_widget.layers.MarkerCluster
   :members:
   :undoc-members:
   :show-inheritance:

.. code-block:: python

    from IPython.display import display
    from here_map_widget import Map, MarkerCluster

    m = Map(center=(52.52, 13.405), zoom=10)

    cluster = MarkerCluster(
        data_points=[
            {"lat": 52.5163, "lng": 13.3777, "data": "Brandenburg Gate"},
            {"lat": 52.5219, "lng": 13.4132, "weight": 3, "data": "Alexanderplatz"},
        ],
        eps=32,
        min_weight=2,
        show_bubble=True,
    )
    m.add_layer(cluster)
    display(m)

Remove it the same way as any other ``add_layer``:

.. code-block:: python

    m.remove_layer(cluster)

A cluster is labelled with the sum of the ``weight`` of its points (1 when not given), and with ``show_bubble=True``
clicking it shows that sum as "<sum> points": the number of points only when every weight is 1. Above, the cluster
of the two points shows 4. Clicking a single (non-clustered) point shows its own ``data``.

Heatmap
-------

A density/value-based heat map layer, for visualizing the concentration or
magnitude of many point observations rather than each one individually. Add
it to a ``Map`` with ``map.add_layer(heatmap)``.

.. autoclass:: here_map_widget.heatmap.Heatmap
   :members:
   :undoc-members:
   :show-inheritance:

.. code-block:: python

    from IPython.display import display
    from here_map_widget import Heatmap, Map

    m = Map(center=(52.52, 13.405), zoom=10)

    heatmap = Heatmap(
        data=[
            {"lat": 52.5163, "lng": 13.3777, "value": 5},
            {"lat": 52.5219, "lng": 13.4132, "value": 2},
        ],
        colors={"0": "blue", "0.5": "yellow", "1": "red"},
        interpolate=True,
        opacity=0.6,
    )
    m.add_layer(heatmap)
    display(m)

By default (``type="density"``) the heatmap adds up the values of the points
around each pixel, so a dense data set turns the whole map to the top
color. For values that are already per area, such as the counts of a grid,
``type="value"`` shows their average instead. ``coarseness`` (0, finest, to 3)
and ``sample_depth`` (1 to 8, sharpest) set how detailed it is drawn; the
defaults, 1 and 4, are those of the HERE SDK. A palette whose lowest color
is transparent keeps the basemap visible where there is little data:

.. code-block:: python

    Heatmap.from_data(
        cells,  # lat, lng and value columns: value is the percentile rank of a cell's count
        type="value",
        coarseness=0,
        sample_depth=8,
        colors={"0": "rgba(0, 0, 255, 0)", "0.5": "rgba(0, 0, 255, 0.6)", "0.7": "cyan", "0.85": "yellow", "1": "red"},
        interpolate=True,
    )

Reassigning ``data`` replaces the whole point set (it's a full snapshot, the
same convention every other state object in this package uses — e.g.
``Layer.source.data``/``Polyline.points`` — not an accumulate-then-clear
buffer):

.. code-block:: python

    heatmap.data = [{"lat": 48.60, "lng": 7.78, "value": 4}]

Remove it the same way as any other ``add_layer``:

.. code-block:: python

    m.remove_layer(heatmap)

Notes
-----

- Neither class has a plural ``add_<x>s``/post-render one-off incremental
  command — a map typically has a handful of clustering/heatmap layers (each
  already covering many points internally), not hundreds of them, the same
  reasoning ``Layer``/:doc:`WidgetControl <widget_control>` already opt out of
  that machinery for.
- ``MarkerCluster`` renders via ``H.map.layer.ObjectLayer``; ``Heatmap`` via
  ``H.map.layer.TileLayer`` — matching what each underlying HERE provider
  actually is (an object provider vs. a raster tile provider), per the
  vendored SDK's own documentation examples.
