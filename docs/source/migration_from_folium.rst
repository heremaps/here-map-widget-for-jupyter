Migration guide: folium to 3.0.0
=================================

This guide covers moving a folium (https://python-visualization.github.io/folium/)
notebook onto ``here_map_widget``.

This is not a complete, exhaustive migration guide -- it covers a common
subset of folium features: basic ``Map``/``Marker``/``PolyLine``/``Rectangle``,
``plugins.HeatMap``/``MarkerCluster``, ``GeoJson``/``Choropleth``, and
``LayerControl``/``FeatureGroup``. Less common folium plugins and options are
not covered here.

folium has no native HERE support, so folium-based HERE notebooks typically
work around it with a hand-built tile URL and an ``apiKey`` query parameter:

.. code-block:: python

    # folium, working around the lack of native HERE support
    import folium

    tiles = (
        "https://maps.hereapi.com/v3/base/mc/{z}/{x}/{y}/png8?"
        "style=explore.day&apiKey=" + api_key
    )
    m = folium.Map(location=[52.52, 13.405], zoom_start=13, tiles=tiles, attr="HERE")

``here_map_widget`` talks to the HERE Maps API for JavaScript directly, so
this hack disappears entirely: the map reads the key from a ``credentials.properties`` file or the
environment (see :doc:`api_reference/credentials`), and a ``basemap_style`` replaces the tile URL built by hand.

API mapping
-----------

.. list-table::
   :header-rows: 1
   :widths: 30 32 38

   * - folium
     - 3.0.0
     - Notes
   * - ``folium.Map(location=, zoom_start=, tiles=<HERE tile URL hack>)``
     - ``Map(center=, zoom=)``
     - No manual tile URL/``apiKey`` query param; see :doc:`api_reference/map` basemap styles.
   * - ``folium.Marker(location=, popup=, tooltip=)``
     - ``Marker(lat=, lng=, info=..., show_bubble=True)``
     - ``map.add_object(marker)``. See :doc:`api_reference/marker`.
   * - ``folium.PolyLine(locations=)`` / ``folium.Rectangle(bounds=)``
     - ``Polyline(points=[(lat, lng), ...])`` / ``Rectangle(bounds=[(south, west), (north, east)])``
     - ``map.add_object(...)``. See :doc:`api_reference/objects`.
   * - ``folium.plugins.HeatMap(data=[[lat, lng, weight], ...])``
     - ``Heatmap(data=[{"lat": ..., "lng": ..., "value": ...}, ...])``
     - ``map.add_layer(heatmap)``. See :doc:`api_reference/marker_cluster_heatmap`.
   * - ``folium.plugins.MarkerCluster()`` plus individual markers
     - ``MarkerCluster(data_points=[{"lat": ..., "lng": ..., "data": ...}, ...])``
     - ``map.add_layer(cluster)``. See :doc:`api_reference/marker_cluster_heatmap`.
   * - ``folium.GeoJson(data, style_function=)``
     - ``Map.add_vector(data, style_by=..., options=LayerOptions(hover_style=...))``
     - Feature-property-driven styling instead of a Python callback re-run per feature. See :doc:`api_reference/layer`.
   * - ``folium.Choropleth(geo_data=, data=, columns=, key_on=)``
     - ``Choropleth(geo_data=, choro_data={feature_id: value}, colormap=...)``
     - Compatibility class; build ``choro_data`` as a plain id-to-value mapping instead of ``data``/``columns``/``key_on``. See :doc:`api_reference/layer` "Value-driven thematic maps", and consider ``style_by`` plus ``build_color_stops`` for new code.
   * - ``folium.LayerControl()``
     - ``Map(map_settings_control=True)``
     - A basemap/style switcher, not an arbitrary layer toggle list; see "Rewriting LayerControl and FeatureGroup" below.
   * - ``folium.FeatureGroup()`` plus ``.add_to(m)``
     - No direct equivalent
     - See "Rewriting LayerControl and FeatureGroup" below.
   * - ``m.save("map.html")``
     - ``m.to_html("map.html")``
     - Stays fully interactive (pan/zoom/tilt, marker popups) in the exported file; see :doc:`api_reference/map` "Exporting a standalone page" for how the API key is (or isn't) embedded.

Removed, with no 3.0.0 replacement
-----------------------------------

- ``folium.plugins.Draw`` -- ``DrawControl`` draws markers, polylines, polygons, rectangles and circles, hands each one to Python as a map object, and edits or deletes shapes on the map; exporting to a file is not supported. See :doc:`api_reference/draw`.
- ``folium.plugins.MeasureControl`` -- ``Map(distance_measurement_control=True)`` shows the SDK's own measurement button; for a distance in Python, rebuild from ``Marker``/``Polyline`` and callbacks, per :doc:`migration_3_0_0` "Common migration gotchas".
- ``folium.plugins.Fullscreen`` -- not needed: a fullscreen button is rendered by default (``fullscreen_control``), see ``fullscreen_position`` in :doc:`api_reference/map`.
- ``folium.raster_layers.WmsTileLayer`` -- no WMS. An XYZ or WMTS source can be drawn over the base layer with ``TileLayer``; see :doc:`api_reference/tile_layer`.

Rewriting map creation and the tile URL hack
----------------------------------------------

.. code-block:: python

    # folium
    # import folium
    # tiles = f"https://maps.hereapi.com/v3/base/mc/{{z}}/{{x}}/{{y}}/png8?style=explore.day&apiKey={api_key}"
    # m = folium.Map(location=[52.52, 13.405], zoom_start=13, tiles=tiles, attr="HERE")

    # 3.0.0
    from here_map_widget import Map

    m = Map(center=(52.52, 13.405), zoom=13)  # api_key resolved from env/credentials.properties

An external, non-HERE basemap works the same way it always did, just via
``xyzservices`` instead of a bespoke tile URL, and its tiles need no HERE API key:

.. code-block:: python

    # folium
    # m = folium.Map(location=[52.52, 13.405], zoom_start=13, tiles="OpenStreetMap")

    # 3.0.0
    import xyzservices.providers as xyz
    from here_map_widget import Map

    m = Map(center=(52.52, 13.405), zoom=13, basemap=xyz.OpenStreetMap.Mapnik)

Rewriting GeoJson and Choropleth
-----------------------------------

.. image:: ../../docs/images/migration_folium.jpg
   :alt: The US states colored by their unemployment rate: on the left with folium's Choropleth, on the right with
         3.0.0's add_vector and style_by
   :width: 100%


.. code-block:: python

    # The data of the examples below: the US states, and their unemployment rate in October 2012
    import csv
    import io
    import json
    import urllib.request

    from here_map_widget import Map

    DATA = "https://raw.githubusercontent.com/python-visualization/folium-example-data/main/"
    geo_json_data = json.load(urllib.request.urlopen(DATA + "us_states.json"))
    with urllib.request.urlopen(DATA + "us_unemployment_oct_2012.csv") as f:
        unemployment_dict = {row["State"]: float(row["Unemployment"]) for row in csv.DictReader(io.TextIOWrapper(f))}

    import pandas

    df = pandas.DataFrame({"id": list(unemployment_dict), "unemployment": list(unemployment_dict.values())})

    m = Map(center=(38.5, -96.5), zoom=4)

.. code-block:: python

    # given GeoJSON features with a "height" property, for example buildings
    # folium
    # folium.GeoJson(
    #     geo_json_data,
    #     style_function=lambda feature: {
    #         "fillColor": "#1d4ed8" if feature["properties"]["height"] > 100 else "#dbeafe",
    #     },
    # ).add_to(m)

    # 3.0.0
    m.add_vector(
        geo_json_data,
        style_by={
            "fillColor": {"property": "height", "stops": [[0, "#dbeafe"], [100, "#1d4ed8"]]},
        },
    )

.. code-block:: python

    # folium
    # folium.Choropleth(
    #     geo_data=geo_json_data,
    #     data=df,
    #     columns=["id", "unemployment"],
    #     key_on="feature.id",
    #     fill_color="YlOrRd",
    # ).add_to(m)

    # 3.0.0, minimal-diff compatibility class
    from here_map_widget import Choropleth
    from branca.colormap import linear

    layer = Choropleth(
        geo_data=geo_json_data,
        choro_data=dict(zip(df["id"], df["unemployment"])),
        colormap=linear.YlOrRd_04,
    )
    m.add_layer(layer)

Rewriting LayerControl and FeatureGroup
------------------------------------------

``folium.LayerControl()`` is most often used just to switch between base
layers/tile styles; that case maps directly onto the built-in switcher:

.. code-block:: python

    # folium
    # folium.TileLayer("OpenStreetMap").add_to(m)
    # folium.TileLayer("CartoDB positron").add_to(m)
    # folium.LayerControl().add_to(m)

    # 3.0.0
    from here_map_widget import Map

    m = Map(center=(52.52, 13.405), zoom=13, map_settings_control=True)

``folium.FeatureGroup()`` is a different pattern: grouping several objects,
for example a batch of route ``PolyLine``s, under one named, independently
toggleable layer, alongside ``LayerControl()``:

.. code-block:: python

    # folium
    # fg = folium.FeatureGroup(name="Routes")
    # for coords in routes:
    #     folium.PolyLine(coords).add_to(fg)
    # fg.add_to(m)
    # folium.LayerControl().add_to(m)

There is no direct 3.0.0 equivalent for a named, user-toggleable group of
arbitrary objects -- ``map_settings_control`` only switches the base
layer/style, not custom groups. The closest available options are:

- Add every route as its own ``Polyline`` via ``map.add_object([...])`` (one batched call, see :doc:`api_reference/objects` "Adding many at once"), and manage show/hide yourself, e.g. with an ``ipywidgets`` checkbox that reassigns ``map.remove_object(...)``/``map.add_object(...)``.
- Model the routes as one dataset-backed :doc:`Layer <api_reference/layer>` (GeoJSON ``LineString`` features) instead of individual objects, if you don't need to mutate each route independently.

Common migration gotchas
--------------------------

- Dropping the manual tile URL hack also drops any custom HERE style/API parameters baked into it (for example ``style=explore.day``) -- port those to ``basemap_style`` (see :doc:`api_reference/map` "Basemap styles and overlay layers") or a load-time ``Style(...)`` for a fully custom vector style.
- folium's ``key_on``/``columns`` choropleth wiring has no equivalent trait; build the id-to-value mapping yourself before constructing ``Choropleth``/calling ``build_color_stops``.
- ``folium.Icon``/``folium.DivIcon`` map onto ``Marker(icon=...)`` with an image URL or inline SVG, not an icon-font name -- see :doc:`api_reference/marker`.

See also
--------

- :doc:`migration_3_0_0`
- :doc:`api_reference/map`
- :doc:`api_reference/layer`
- :doc:`api_reference/objects`
- :doc:`api_reference/marker_cluster_heatmap`
