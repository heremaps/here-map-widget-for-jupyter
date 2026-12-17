DefaultLayerNames
=================

``DefaultLayerNames`` holds the dotted paths accepted by ``Map.basemap_style`` and
``Map.add_layer``/``Map.remove_layer``, mirroring the shape of the HERE Maps API for
JavaScript's ``platform.createDefaultLayers()`` result (``vector.*``, ``raster.*``, ``hybrid.*``).

.. image:: ../../../docs/images/basemaps.jpg
   :alt: Berlin with five HERE basemap styles and OpenStreetMap as an external basemap
   :width: 100%

Example
-------

.. code-block:: python

    from here_map_widget import DefaultLayerNames

    DefaultLayerNames.raster.satellite.map  # "raster.satellite.map"
    DefaultLayerNames.hybrid.day.vector     # "hybrid.day.vector"

.. autoclass:: here_map_widget.configs.DefaultLayerNames
   :members:
   :undoc-members:
   :show-inheritance:

Discovering layers
-------------------

``describe()`` returns ``{dotted_path: description}`` for every known layer, so you
don't need to read the SDK source to know what each path provides:

.. code-block:: python

    import json
    from here_map_widget import DefaultLayerNames

    print(json.dumps(DefaultLayerNames.describe(), indent=2))

Layer families
---------------

- ``vector.normal.*`` — Vector Tile API v2 base styles (``map``, ``mapnight``, ``lite``,
  ``litenight``, ``topo``, ``toponight``, ``logistics``, ``logisticsnight``,
  ``roadnetwork``, ``roadnetworknight``).
- ``vector.traffic.*`` — traffic overlays, added via ``add_layer`` on top of a matching
  ``vector.normal.*`` base style.
- ``raster.normal.*`` / ``raster.satellite.*`` / ``raster.terrain.*`` — Raster Tile API v3
  base styles (``map``, with labels) and ``base``/``labels`` pairs for compositing your own
  overlay.
- ``hybrid.<variant>.{raster,vector,traffic}`` — satellite imagery (``raster``, usable as
  ``basemap_style``) plus matching road/place-label (``vector``) and traffic (``traffic``)
  overlays, added via ``add_layer``. ``<variant>`` is one of ``day``, ``night``, ``liteday``,
  ``litenight``, ``logistics``, ``logisticsnight``.

Special basemap styles
-----------------------

``DefaultLayerNames.SPECIAL`` lists ``Map.basemap_style`` values that aren't
``createDefaultLayers()`` paths, so they're absent from ``describe()`` and
the ``vector``/``raster``/``hybrid`` namespaces above — and, unlike every
path above, not usable via ``add_layer``:

.. code-block:: python

    DefaultLayerNames.SPECIAL  # {"tko.normal.day": "..."}

``"tko.normal.day"`` switches to detailed Japan streets/POIs via a separate,
hand-built vector tile pipeline (see :doc:`map`'s "Japan data" section).
