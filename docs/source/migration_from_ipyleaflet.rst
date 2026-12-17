Migration guide: ipyleaflet to 3.0.0
======================================

This guide covers moving an ipyleaflet (https://ipyleaflet.readthedocs.io/)
notebook onto ``here_map_widget``.

This is not a complete, exhaustive migration guide -- it covers a common
subset of ipyleaflet features: ``Map``, ``Marker``, ``Polyline``/``Polygon``,
``GeoJSON``, ``Heatmap``, ``MarkerCluster``, and the common control classes.
ipyleaflet's full API surface is broader than what's covered here, so
double-check any class you rely on heavily against your own notebook rather
than assuming full parity.

ipyleaflet is, like this package, an anywidget-style map widget with
bidirectionally-synced ``center``/``zoom`` and a similar object-vs-layer
split, so most of the porting is renaming rather than restructuring.

API mapping
-----------

.. list-table::
   :header-rows: 1
   :widths: 32 32 36

   * - ipyleaflet
     - 3.0.0
     - Notes
   * - ``Map(center=, zoom=, basemap=basemaps.OpenStreetMap.Mapnik)``
     - ``Map(center=, zoom=, basemap=xyz.OpenStreetMap.Mapnik)``
     - ipyleaflet's own ``basemaps`` module is gone; import ``xyzservices.providers`` directly instead, same provider catalog. See :doc:`api_reference/map` "External basemaps".
   * - ``basemap_to_tiles(basemaps.X)`` plus ``Map(layers=(tile_layer,))``
     - ``Map(basemap=xyz.X)``
     - No separate tile-layer object to construct; pass the provider straight to ``basemap``.
   * - ``Marker(location=(lat, lng), draggable=)``
     - ``Marker(lat=, lng=, draggable=)``
     - ``map.add_object(marker)``. ``icon=Icon.pin()`` draws it as ipyleaflet does, with its shadow. See
       :doc:`api_reference/marker`.
   * - ``AwesomeIcon(name=, marker_color=)`` / ``DivIcon(html=)``
     - ``Marker(icon=<image URL, inline SVG, or Icon(...)>)``
     - No icon-font (``AwesomeIcon``) or arbitrary-DOM (``DivIcon``) marker; render the icon as SVG/an image instead. See :doc:`api_reference/marker`.
   * - ``Polyline(locations=)`` / ``Polygon(locations=)``
     - ``Polyline(points=[(lat, lng), ...])`` / ``Polygon(points=...)``
     - ``map.add_object(...)``. See :doc:`api_reference/objects`.
   * - ``GeoJSON(data=, style=, hover_style=)``
     - ``Map.add_geojson(data, style=...)`` / ``Map.add_vector(data, style=..., options=LayerOptions(hover_style=...))``
     - ``add_geojson`` for Point features only; ``add_vector`` for every geometry type. See :doc:`api_reference/layer`.
   * - ``Heatmap(locations=[[lat, lng, weight], ...])``
     - ``Heatmap(data=[{"lat": ..., "lng": ..., "value": ...}, ...])``
     - ``map.add_layer(heatmap)``. See :doc:`api_reference/marker_cluster_heatmap`.
   * - ``MarkerCluster(markers=(...))``
     - ``MarkerCluster(data_points=[{"lat": ..., "lng": ..., "data": ...}, ...])``
     - Plain data points instead of pre-built ``Marker`` objects. See :doc:`api_reference/marker_cluster_heatmap`.
   * - ``WidgetControl(widget=, position="topright")``
     - ``WidgetControl(widget=, alignment="TOP_RIGHT")``
     - Same idea, different position-name casing/format. ``map.add_control(...)``. See :doc:`api_reference/widget_control`.
   * - ``ZoomControl()`` / ``ScaleControl()`` / ``FullScreenControl()``
     - ``Map(zoom_control=True)`` / ``Map(scale_bar=True)`` / ``Map(fullscreen_control=True)`` (the default)
     - Built-in boolean toggles on ``Map``, not separate control objects to add/remove. See :doc:`api_reference/map`.
   * - ``LayersControl()``
     - ``Map(map_settings_control=True)``
     - HERE's own basemap/style switcher; not a generic per-layer checkbox list. See :doc:`migration_3_0_0`'s note on the same mapping.
   * - ``AttributionControl()``
     - No separate control
     - Attribution is handled automatically per basemap/tile source.
   * - ``ImageOverlay(url=, bounds=((south, west), (north, east)))``
     - ``Overlay(bitmap=url, bounding_box=Bbox(top=north, left=west, bottom=south, right=east))``, then ``m.add_layer(overlay)``
     - An image drawn over the map in a box, on top of the basemap; ``overlay.set_bitmap(url)`` changes the image.
       See ``examples/image_overlay.ipynb``.
   * - ``m.save("map.html")`` (via a manual export, e.g. ipywidgets embed)
     - ``m.to_html("map.html")``
     - Produces a standalone, still-interactive HTML file. See :doc:`api_reference/map` "Exporting a standalone page".

Removed, with no 3.0.0 replacement
-----------------------------------

- ``SplitMapControl`` -- no side-by-side map comparison control; see :doc:`migration_3_0_0`'s same-named entry.
- ``DrawControl`` / ``GeomanDrawControl`` cutting and rotating -- not supported. Drawing, editing vertices, moving whole shapes and deleting are: see :doc:`api_reference/draw`. Its ``on_draw`` callback gets ``action`` (``"created"``, ``"edited"``, ``"deleted"``) and the map object as ``shape``, where ipyleaflet's gets ``target``, ``action`` and a GeoJSON ``geo_json``.
- ``VideoOverlay`` -- no video overlay. An image overlay is ``Overlay`` (see the table above).
- ``VelocityLayer`` -- no built-in vector-field/wind-style animated layer.

Rewriting basemap setup
--------------------------

.. code-block:: python

    # ipyleaflet
    # from ipyleaflet import Map, basemap_to_tiles, basemaps
    # m = Map(center=(52.52, 13.405), zoom=13)
    # m.add(basemap_to_tiles(basemaps.OpenStreetMap.Mapnik))

    # 3.0.0
    import xyzservices.providers as xyz
    from here_map_widget import Map

    m = Map(center=(52.52, 13.405), zoom=13, basemap=xyz.OpenStreetMap.Mapnik)

Or, to use a HERE basemap instead, with no ``xyzservices``/external tiles needed:

.. code-block:: python

    from here_map_widget import Map

    m = Map(center=(52.52, 13.405), zoom=13, basemap_style="vector.normal.map")

Rewriting markers, routes, and controls
------------------------------------------

.. image:: ../../docs/images/migration_ipyleaflet.jpg
   :alt: A draggable marker and a route in Berlin: on the left with ipyleaflet, on the right with 3.0.0
   :width: 100%


.. code-block:: python

    # ipyleaflet
    # from ipyleaflet import Map, Marker, Polyline, WidgetControl, ZoomControl
    # import ipywidgets
    #
    # m = Map(center=(52.52, 13.405), zoom=13)
    # marker = Marker(location=(52.5163, 13.3777), draggable=True)
    # m.add(marker)
    # m.add(Polyline(locations=route_points, color="blue"))
    # slider = ipywidgets.IntSlider(description="Zoom", min=1, max=20)
    # m.add(WidgetControl(widget=slider, position="topleft"))

    # 3.0.0
    import ipywidgets
    from here_map_widget import Map, Marker, Polyline, WidgetControl

    m = Map(center=(52.52, 13.405), zoom=13)  # zoom_control/scale_bar are on by default

    marker = Marker(lat=52.5163, lng=13.3777, draggable=True)
    m.add_object(marker)

    route_points = [(52.5163, 13.3777), (52.5177, 13.3960), (52.5185, 13.4083)]  # along Unter den Linden
    m.add_object(Polyline(points=route_points, style={"strokeColor": "blue"}))

    slider = ipywidgets.IntSlider(description="Zoom", min=1, max=20)
    ipywidgets.link((slider, "value"), (m, "zoom"))
    m.add_control(WidgetControl(widget=slider, alignment="TOP_LEFT"))

Common migration gotchas
--------------------------

- ``location=(lat, lng)`` tuples on ipyleaflet objects become separate ``lat``/``lng`` (or ``points=[(lat, lng), ...]``) traits here -- there is no ``location``/``locations`` trait name to fall back on.
- ipyleaflet's ``position``/``"topright"``-style strings for controls become ``alignment="TOP_RIGHT"``-style enums; check each control's docstring for its exact accepted values rather than assuming a 1:1 string port.
- Anything unrelated to rendering -- API calls, coordinate processing, unit conversions, or other business logic in your notebook -- is untouched by this migration; only the ``Map``/``Marker``/``Polyline``/layer calls that render the result need to change.

See also
--------

- :doc:`migration_3_0_0`
- :doc:`api_reference/map`
- :doc:`api_reference/layer`
- :doc:`api_reference/objects`
- :doc:`api_reference/widget_control`
