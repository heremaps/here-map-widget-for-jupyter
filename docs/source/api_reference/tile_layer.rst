Tile layers and image overlays
==============================

``TileLayer`` draws raster tiles from any XYZ or WMTS tile server over the HERE base layer. Add it with
``Map.add_layer(...)`` and take it away with ``Map.remove_layer(...)``. To replace the base layer itself with such
tiles, set ``Map.basemap`` instead (see :doc:`map`).

Its source takes the same forms as ``Map.basemap``:

- a URL template with ``{x}``, ``{y}`` and ``{z}`` placeholders;
- a dict with a ``"url"``, and optionally ``"attribution"``, ``"min_zoom"`` and ``"max_zoom"``;
- an `xyzservices <https://xyzservices.readthedocs.io/>`_ provider, which brings its own attribution and zoom limits.

``opacity`` (0 to 1) and ``tile_size`` (in pixels, 256 by default) can be given too. Changing a trait of a layer on
the map updates the map.

XYZ
---

.. code-block:: python

    import xyzservices.providers as xyz

    from here_map_widget import Map, TileLayer

    m = Map(center=(43.295, 5.36), zoom=14)
    m.add_layer(TileLayer(xyz.OpenSeaMap))  # sea marks, made to go over another map
    m

.. image:: ../../../docs/images/docs_tile_seamap.jpg
   :alt: The port of Marseille with the sea marks of OpenSeaMap over the HERE basemap
   :width: 50%

WMTS
----

A WMTS server takes the same template, with the placeholders in its ``GetTile`` query. It must offer the Web Mercator
tile matrix set (often called ``PM`` or ``GoogleMapsCompatible``), the projection of the map. Here, the land parcels
of the French cadastre: the tiles draw parcel lines and numbers and building footprints, and are transparent elsewhere.

.. code-block:: python

    parcels = TileLayer(
        {
            "url": (
                "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
                "&LAYER=CADASTRALPARCELS.PARCELLAIRE_EXPRESS&STYLE=PCI%20vecteur&TILEMATRIXSET=PM&FORMAT=image/png"
                "&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}"
            ),
            "attribution": "© IGN Géoplateforme",
            "min_zoom": 13,
            "max_zoom": 19,
        },
        opacity=0.7,
    )
    m = Map(center=(48.5818, 7.7495), zoom=17)
    m.add_layer(parcels)
    m

.. image:: ../../../docs/images/docs_tile_parcels.jpg
   :alt: The centre of Strasbourg with the cadastral parcels of IGN over the HERE basemap
   :width: 50%

The browser fetches the tiles itself, as anonymous cross-origin images (the SDK's default), so the server must send a
CORS header, in JupyterLab as in JupyterLite. Both servers above do.

.. autoclass:: here_map_widget.TileLayer
   :members:

Image overlays
--------------

``Overlay`` lays one image over a rectangle of the map, given as a ``Bbox`` of ``top``, ``left``, ``bottom`` and
``right`` (latitudes and longitudes). Add it with ``Map.add_layer(...)`` and take it away with
``Map.remove_layer(...)``:

.. code-block:: python

    from here_map_widget import Bbox, Map, Overlay

    m = Map(center=(53.1, 13.1), zoom=3)
    overlay = Overlay(
        bounding_box=Bbox(top=70.72849, left=-24.08568, bottom=29.56966, right=44.21645),
        bitmap="https://heremaps.github.io/maps-api-for-javascript-examples/image-overlay/data/0.png",
    )
    m.add_layer(overlay)
    m

.. image:: ../../../docs/images/docs_overlay.jpg
   :alt: The example's weather image laid over Europe
   :width: 50%

``bitmap`` is an image URL; ``set_bitmap(url)`` replaces it, to show another image in the same place. ``opacity`` (0
to 1), ``visibility``, and ``min`` and ``max`` (the zoom levels it shows at) are passed to the SDK's overlay. As for
tiles, the browser fetches the image itself, so its server must send a CORS header.

.. autoclass:: here_map_widget.Overlay
   :members: set_bitmap

.. autoclass:: here_map_widget.Bbox
