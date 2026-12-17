HERE Map Content in 3D
======================

Three example notebooks, in ``examples/here_map_content/``, read
`HERE Map Content <https://docs.here.com/map-content/docs/introduction>`_
(the catalog `rib-2 <https://platform.here.com/data/hrn:here:data::olp-here:rib-2>`_)
and draw its heights on a ``Map``:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Notebook
     - What it draws
   * - ``buildings.ipynb``
     - The buildings of a box, as blocks: one extruded polygon per cross section of the ``buildings`` layer, with its
       ``height`` and its ``base`` (how far above the ground it starts).
   * - ``roads.ipynb``
     - The roads too, as ribbons lifted to their elevation (``topology-geometry``, ``adas-attributes``,
       ``topology-attributes``), next to the buildings.
   * - ``buildings_lifted.ipynb``
     - The buildings of four boxes (Izmir, Porto, San Francisco, Strasbourg), each block lifted by the height of the
       ground under it.

.. image:: ../../docs/images/here_map_content.jpg
   :alt: The three notebooks: the buildings of Strasbourg as blue blocks, its roads lifted and colored by elevation, and
         the buildings of Izmir lifted onto the ground and colored by its height
   :width: 100%

What they need
--------------

- The ``hmc`` extra, for ``protobuf``: ``pip install 'here-map-widget-for-jupyter[hmc]'``.
- A credentials file with ``here.access.key.id`` and ``here.access.key.secret``, for an app that can read ``rib-2``: the
  platform APIs take an OAuth token, not an API key (see :doc:`api_reference/credentials`).
- For the map tiles and the ground heights, ``here.api.key`` in the same file. From ``examples/here_map_content/``,
  the credentials lookup finds ``examples/credentials.properties.txt`` (a parent folder): fill in its ``...``, or put
  the values in ``~/.here/credentials.properties``.
- To run in ``examples/here_map_content/``, as the notebooks do: the modules below are imported from that folder
  (``from cities import CITIES``). From another folder, add it to ``sys.path`` first.

The modules next to the notebooks
---------------------------------

They are plain Python, with no SDK of the HERE platform: the requests go through this package's
:doc:`HTTPSession <api_reference/http>`, and the partitions are decoded with ``protobuf`` from the schema the layer
publishes.

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Module
     - Content
   * - ``rib2.py``
     - ``HereMapContent``: the layers of the catalog, read with the OAuth token, and the level-12 tiles that meet a box
       (one tile is about 9 km wide).
   * - ``sections.py``
     - ``buildings(bbox)``: the cross sections of the box, as GeoJSON with ``height`` and ``base`` in meters, and
       ``building_height``, the top of the whole building, to color a building in one color.
   * - ``ribbons.py``
     - ``roads(bbox, exaggeration=..., lanes=..., lane_width=...)``: the roads as GeoJSON ribbons with their
       ``elevation`` in meters. A ribbon is as wide as its lanes (3 m each; 2 lanes where the catalog has no count).
   * - ``ground.py``
     - ``ground(points)`` and ``on_terrain(sections)``: the height of the ground, from the ``dem`` style of the
       `Raster Tile API <https://docs.here.com/map-rendering/docs/styles-raster-tile-api>`_.
   * - ``cities.py``
     - ``CITIES``: the boxes of the notebooks, and the camera each is seen from.

The blocks are drawn with the extrusion options of :doc:`api_reference/layer`, which read each feature's own value
from a property (``await`` works at the top level of a notebook cell; in a script, run it in an ``async def`` function
with ``asyncio.run(...)``):

.. code-block:: python

    from here_map_widget import Map
    from cities import CITIES
    from sections import buildings

    sections = await buildings(CITIES["strasbourg"][0])
    m = Map(center=(48.5815, 7.75), zoom=16.5, tilt=55, heading=20, basemap_style="raster.normal.map")
    m.add_layer(sections, style={"strokeColor": "rgba(0, 0, 0, 0)"}, extrusion="height", options={"elevation": "base"})
    m

Ground heights
--------------

The HERE Maps API for JavaScript has no terrain: the map is flat. ``buildings_lifted.ipynb`` lifts each block by the
ground at its center instead, above the lowest ground of the box. ``ground.py`` reads the ``dem`` tiles at zoom 14
(about 10 m per pixel), as in `Visualize terrain in 3D <https://docs.here.com/map-rendering/docs/example-dem>`_: the
color of a pixel encodes a height above the geoid, ``-10000 + (R * 256 * 256 + G * 256 + B) * 0.1`` meters.

Limits
------

- The basemap stays flat: on a hillside, the blocks stand above its streets by the height of the ground, and a hill
  does not hide what is behind it.
- The roads of ``roads.ipynb`` climb in flat steps: a ``Map`` extrudes a polygon into a prism with a flat top, so a
  ribbon cannot slope.
- Add such layers before the map is shown. Added to a map already on screen, thousands of extruded polygons can come
  out patchy.
- To tilt and turn the map, Alt-drag it, as in any map of the HERE Maps API for JavaScript.
