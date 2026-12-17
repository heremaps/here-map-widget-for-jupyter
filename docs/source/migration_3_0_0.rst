Migration guide: 1.x to 3.0.0
=========================================================

This guide is for code written against the 1.x releases (up to 1.1.3). It covers the main differences when moving to the 3.0.0 API.

The short version: the new release keeps the same HERE Maps backend, but the
widget architecture is different. Most notebook code becomes simpler and more
explicit, but some 1.x concepts no longer exist as-is, and a handful have
no 3.0.0 replacement yet.

What 3.0.0 adds, with no 1.x equivalent, is in :doc:`whats_new_3_0_0`.

API mapping
-----------

.. list-table::
   :header-rows: 1
   :widths: 28 32 40

   * - 1.x
     - 3.0.0
     - Notes
   * - ``Map(api_key, ...)``
     - ``Map(...)``
     - Remove the key from the code: the map reads it from a ``credentials.properties`` file or the
       ``HERE_API_KEY`` environment variable. See :doc:`api_reference/credentials`.
   * - ``Point`` object for coordinates
     - Direct ``(lat, lng)`` tuple/list
     - Used everywhere a position was a ``Point`` before: ``Circle.center``,
       marker construction. ``InfoBubble.position`` takes either.
   * - ``LineString``/``MultiLineString`` + ``push_point()``/``push_line()``
     - Plain ``points=[(lat, lng), ...]`` on ``Polyline``/``Polygon``
     - The classes still work but are deprecated and warn when created.
       ``Polyline(object=line_string)`` copies the points once:
       after ``push_point()``, set ``polyline.points = line_string.lat_lngs()``.
       A ``MultiLineString`` becomes polylines with ``to_objects(style=...)``.
   * - ``WKT`` passed via ``object=`` to ``Marker``/``Polyline``/``Polygon``
     - ``Map.add_object(WKT(data, style=...))``
     - The ``WKT`` draws itself as markers, polylines and polygons. See
       :doc:`api_reference/wkt`.
   * - ``GeoPolygon`` with holes, ``GeoMultiPolygon``
     - ``Polygon(points, holes=[...])``
     - Each hole is a list of ``(lat, lng)`` like ``points``. The classes still work
       with ``Polygon(object=geo_polygon)`` but are deprecated and warn when created. A
       ``GeoMultiPolygon`` becomes polygons with ``to_objects(style=...)``.
   * - ``Chloropleth``
     - ``Choropleth``
     - The misspelled name is removed.
   * - ``Rectangle(bbox=Bbox(...))``
     - The same, or ``Rectangle(bounds=[(south, west), (north, east)])``
     - ``bounds`` takes the two corners directly; ``bbox=`` is kept for older code.
   * - ``add_object(...)`` / ``remove_object(...)``
     - ``Map.add_object(...)`` / ``Map.remove_object(...)``
     - Explicit HERE map objects (``Marker``, ``Polyline``, ``Polygon``,
       ``Rectangle``, ``Circle``); accepts single objects or sequences.
   * - ``add_bubble()`` / ``remove_bubble()`` / ``m.bubbles``
     - ``Map.add_bubble()`` / ``Map.remove_bubble()`` / ``Map.bubbles()``
     - ``bubbles()`` is a method that returns a copy; remove bubbles one by
       one rather than assigning ``[]``. A bubble bound to a marker is
       ``Marker(info=..., show_bubble=True)``. See :doc:`api_reference/marker`.
   * - ``GeoData`` / ``GeoJSON(url=...)`` layers
     - ``Map.add_geojson(...)`` / ``Map.add_vector(...)`` /
       ``Map.add_layer(...)``, or ``GeoJSONSource`` + ``Layer`` directly
     - Data is passed as ``data=...`` (a dict, GeoPandas, or Shapely object);
       fetching from a URL is now the caller's job, e.g. via
       :doc:`api_reference/http`. See :doc:`api_reference/layer` and
       :doc:`api_reference/geopandas`.
   * - ``HeatMap`` provider + ``add_data()``
     - ``Heatmap(data=[...])``
     - Full point list passed at once (or reassigned later), not accumulated
       incrementally. See :doc:`api_reference/marker_cluster_heatmap`.
   * - ``TileLayer(provider=ImageTileProvider(url=..., attribution=...))``
     - ``TileLayer({"url": ..., "attribution": ...})``, or ``TileLayer(url)`` or ``TileLayer(xyzservices provider)``
     - One class, no provider object; added with ``Map.add_layer(...)`` over the base layer, XYZ and WMTS alike. See
       :doc:`api_reference/tile_layer`.
   * - Interactive Map Layer workflows
     - ``IML.from_hrn(...)`` + ``Map(auto_fit=True)``
     - Caches statistics bounds, so the viewport can auto-fit once the
       provider is added. See :doc:`api_reference/iml`.
   * - Layer-wide ``style``
     - ``style_by`` / ``point_style_by`` (data-driven)
     - Per-feature styling, extrusion/elevation, hover styles, and tooltips.
       See :doc:`api_reference/layer`.
   * - ``Style(config=...)`` at load time
     - ``Map(style=...)`` (``Style(...)``, dict, or mapping)
     - Same vector styling capability, now a plain constructor argument.
   * - Per-object callbacks
     - ``Map.on_interaction(...)`` / ``Map.on_context_menu_action(...)``
     - Interaction and context-menu events flow through the map, not
       per-object callbacks.
   * - ``LayersControl`` / ``MapSettingsControl``
     - ``Map(map_settings_control=True)``
     - Both 1.x classes collapse into one built-in HERE basemap/layer
       switcher; it is not a separately configurable layer list anymore.
   * - ``MeasurementControl``
     - ``Map(distance_measurement_control=True)``
     - The same SDK control (``H.ui.DistanceMeasurement``), as a built-in
       switch. The distance stays in the browser; see "Common migration
       gotchas" below for a distance in Python.
   * - ``SplitMapControl``
     - No replacement
     - —

Removed, with no 3.0.0 replacement
-----------------------------------

These 1.x features have no equivalent yet, not even a differently-shaped
one — code relying on them needs a different approach entirely, not just a
rename:

- ``KML`` — no KML layer, and none is planned. GeoPandas reads KML:
  ``m.add_layer(geopandas.read_file("states.kml"))`` (the ``contrib`` extra).
- ``DomMarker`` / ``DomIcon`` — no HTML marker, and none is planned. A ``Marker``
  takes an SVG icon, and its clicks and drags reach ``Map.on_interaction``.
- ``SearchControl`` — no built-in address search UI.
- Bubbles opened by a click on a GeoJSON feature (``GeoJSON.on_click``) — a layer has no click handler.
  ``Map.on_interaction`` reports a click with its coordinates, and ``Map.add_bubble`` opens a bubble there.

Rewriting object-by-object code
--------------------------------

If your code used the 1.x generic object/geometry model, rewrite it to use
the explicit shape classes:

.. code-block:: python

    # 1.x: a generic object/geometry model
    # obj = Point([52.52, 13.405], data="marker")
    # obj.draggable = True
    # map.add_object(obj)

    # 3.0.0: explicit widget classes with the same convenience add path
    from here_map_widget import Map, Marker

    m = Map()
    marker = Marker(lat=48.58, lng=7.75, data="marker", draggable=True)
    m.add_object(marker)

    # or, for a collection of objects, pass them as a list in one call:
    # m.add_object(shapes)

``LineString`` still works with ``Polyline(object=...)`` but is deprecated, and the polyline copies
its points when it is made, so ``push_point()`` alone no longer moves the line on
the map. The shorter way is the full coordinate list, reassigned (rather than
appended) for later updates:

.. code-block:: python

    # 1.x:
    # ls = LineString(points=[53.3477, -6.2597, 0, 51.5008, -0.1224, 0])
    # polyline = Polyline(object=ls, style=style)

    # 3.0.0:
    from here_map_widget import Polyline

    polyline = Polyline(points=[(53.3477, -6.2597), (51.5008, -0.1224)], style=style)
    # polyline.points = [*polyline.points, (48.8567, 2.3508)]  # instead of ls.push_point(...)

.. image:: ../../docs/images/migration_3_0_0.jpg
   :alt: The same line from Dublin to London and Paris and the same marker: on the left with the 1.x widget
         (version 1.1.3, Maps API for JavaScript 3.1), on the right with 3.0.0 (3.2)
   :width: 100%

Rewriting layer-wide styling
-----------------------------

If your code applied one style to every feature in a layer, move to feature
properties and data-driven styling instead:

.. code-block:: python

    layer = m.add_vector(
        geojson,
        style_by={"fillColor": {"property": "height", "stops": [[0, "#dbeafe"], [100, "#1d4ed8"]]}},
        extrusion={"property": "height", "range": [0, 100]},
    )

This also covers 1.x choropleth/thematic-map code (including the removed
``style_callback``/``value_min``/``value_max`` traits): build stops with
``build_color_stops`` and pass them to ``style_by``, or keep using the
backward-compatible ``Choropleth`` class for a smaller diff. See
:doc:`api_reference/layer`'s "Value-driven thematic maps" section for both
approaches in full.

Grouped layer options
---------------------

``add_geojson``, ``add_vector`` and ``add_layer`` take the seven less-used
styling keywords (``hover_style``, ``point_style_by``, ``elevation``,
``color_by``, ``size_by``, ``extrusion_by``, ``elevation_by``) through one
``options`` argument. Passing them directly now raises ``TypeError``.

.. code-block:: python

    # before:
    m.add_vector(data, hover_style={"fillColor": "#f00"})

    # now:
    from here_map_widget import LayerOptions

    m.add_vector(data, options=LayerOptions(hover_style={"fillColor": "#f00"}))
    m.add_vector(data, options={"hover_style": {"fillColor": "#f00"}})  # dict also works

Rewriting context-menu actions
--------------------------------

If your code relied on 1.x per-object context-menu actions, declare the
menu entries up front on the map and handle the click in Python:

.. code-block:: python

    m.context_menu = [{"id": "inspect", "label": "Inspect"}]
    m.on_context_menu_action(lambda action_id, **_: print(action_id))

Right-click/touch context menus (``context_menu``) and desktop long-press
menus (``long_press_context_menu``) are separate declarations — see
:doc:`api_reference/map`'s "Context menus" section.

Common migration gotchas
------------------------

- Adding something already on the map, or removing something that is not on it, does nothing. In 1.x,
  ``add_object``, ``add_layer``, ``remove_object``, ``remove_layer`` (and their plural forms) raised
  ``Exception("object already on map: ...")`` or ``"... not on map: ..."``. ``Map`` has no public list of what
  is on it, so code that relied on the exception to find out keeps its own record of what it added.

- Legacy ``MeasurementControl`` is ``Map(distance_measurement_control=True)``:
  the SDK's own measurement button, which shows each leg and the total on the
  map. Its distance does not reach Python. When Python needs it, build the
  measurement from clickable/draggable ``Marker``\ s, a ``Polyline`` and
  callbacks, or use ``MeasurementWorkflow``; the migrated
  ``distance_measurement_control.ipynb`` notebook shows the pattern.

See also
--------

- :doc:`api_reference/map`
- :doc:`api_reference/layer`
- :doc:`api_reference/objects`
- :doc:`ecosystems`
