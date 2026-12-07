Layers of GeoJSON data
======================

Objects or layers
-----------------

A map draws shapes in two ways:

- **Map objects** (``Marker``, ``Polyline``, ``Polygon``, ``Rectangle``, ``Circle``, see :doc:`marker` and
  :doc:`objects`): one Python object per shape, added with ``add_object``. Change one of its traits (``lat``,
  ``points``, ``radius``, ``style``) and that shape moves or changes on the map. Use them for a few shapes that you
  edit one by one.
- **Layers**: a dataset, GeoJSON or a GeoPandas ``GeoDataFrame``, drawn as a whole and added with ``add_layer``,
  ``add_vector`` or ``add_geojson``. Its features are styled from their properties, and the data is replaced as a
  whole. Use them for data: many features, or features you style by value.

A layer is two objects: a ``GeoJSONSource`` holds the data, and a ``Layer`` draws it with a style. ``add_vector`` and
``add_geojson`` build both and return the ``Layer``; there is no separate GeoJSON layer class. ``add_layer`` takes a
GeoPandas ``GeoDataFrame``/``GeoSeries``, a Shapely geometry or a polars ``DataFrame`` too, see
:doc:`Map.add_layer <geopandas>`.

``add_layer`` also takes layers of other kinds, each on its own page: a ``TileLayer`` of raster tiles
(:doc:`tile_layer`), a ``MarkerCluster`` or a ``Heatmap`` (:doc:`marker_cluster_heatmap`), an Interactive Map Layer
(:doc:`iml`), an ``Overlay`` image (:doc:`tile_layer`), and the HERE overlay layers by name (:doc:`map`).

A first layer
-------------

.. code-block:: python

    from here_map_widget import Map

    m = Map(center=(52.5200, 13.3880), zoom=14)

    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "Brandenburg Gate"},
                "geometry": {"type": "Point", "coordinates": [13.3777, 52.5163]},
            },
            {
                "type": "Feature",
                "properties": {"name": "From the station"},
                "geometry": {"type": "LineString", "coordinates": [[13.3694, 52.5251], [13.3740, 52.5200], [13.3777, 52.5163]]},
            },
            {
                "type": "Feature",
                "properties": {"name": "Museum Island"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[13.3950, 52.5225], [13.3995, 52.5228], [13.4045, 52.5180], [13.4030, 52.5162], [13.3960, 52.5195], [13.3950, 52.5225]]],
                },
            },
        ],
    }
    layer = m.add_vector(
        data,
        style={"strokeColor": "#1d4ed8", "lineWidth": 4, "fillColor": "rgba(29, 78, 216, 0.2)"},
        point_style={"fillColor": "#dc2626", "radius": 8},
    )
    m

.. image:: ../../../docs/images/docs_layer_first.jpg
   :alt: The example's layer on Berlin: a blue line, a light blue polygon and a red point
   :width: 50%

``add_vector`` draws every geometry type: points as circle markers styled by ``point_style``, lines and polygons
styled by ``style``. ``add_geojson(data, style=...)`` draws every type too, but its ``style`` is for the points, and
its lines and polygons get the default style.

``data`` is often fetched from a remote GeoJSON feed rather than hand-built — see :doc:`HTTPSession <http>` for a
fetch client that works the same way in regular Python and in JupyterLite.

One source, several layers
--------------------------

Build the two objects yourself to draw one dataset in several ways without copying it:

.. code-block:: python

    from here_map_widget import GeoJSONSource, Layer

    source = GeoJSONSource(data=data)
    m.add_layer(Layer(source, style={"strokeColor": "#1d4ed8", "lineWidth": 4}))
    m.add_layer(Layer(source, point_style={"fillColor": "#dc2626", "radius": 8}))

Replacing the source's data redraws every layer built on it, whether the source was built by hand or comes from
``add_vector`` as ``layer.source``:

.. code-block:: python

    source.data = {"type": "FeatureCollection", "features": data["features"][:1]}  # only the point is left

Styles from feature properties
------------------------------

Feature ``properties`` are kept all the way to the browser. ``style`` and ``point_style`` give every feature the same
style; ``style_by`` and ``point_style_by`` set individual keys from a property. Numeric values are mapped with
``range`` or ``stops``, and color stops are interpolated between colors:

.. code-block:: python

    from here_map_widget import LayerOptions

    # buildings: GeoJSON polygons with a "height" property, and points with a "population" property
    layer = m.add_vector(
        buildings,
        style_by={
            "fillColor": {
                "property": "height",
                "stops": [[0, "#dbeafe"], [100, "#1d4ed8"]],
            }
        },
        extrusion={"property": "height", "range": [0, 100]},
        options=LayerOptions(
            point_style_by={
                "radius": {"property": "population", "domain": [0, 1000], "range": [3, 16]}
            },
            hover_style={"fillColor": "#fbbf24", "lineWidth": 3},
        ),
    )

``extrusion`` is a polygon option in meters, a number or a property descriptor. The less common options go in
``options``, a ``LayerOptions`` (or a dict with the same keys) that ``add_geojson``, ``add_vector`` and ``add_layer``
take: ``hover_style``, ``point_style_by``, ``elevation``, ``color_by``, ``size_by``, ``extrusion_by`` and
``elevation_by``. ``color_by``, ``size_by``, ``extrusion_by`` and ``elevation_by`` are shorthand descriptors for
common cases. A ``Layer`` built directly takes all of them as arguments.

Hover and tooltips
------------------

``hover_style`` restyles the feature under the pointer and is undone when the pointer leaves it. It has no effect on
extruded polygons: restyling one would make the map replay its "grow from the ground" animation, so the widget does
not restyle them.

``tooltip`` names a property (for example ``tooltip="height"``) whose value shows in a small popup while the pointer
is over a feature. It works on every feature, extruded polygons included.

When the pointer moves over a feature, ``Map.on_interaction`` gets a ``pointermove`` event with the ``feature``, its
``properties`` and its ``id``. Context menus are set on the :doc:`Map <map>` with
``context_menu``/``long_press_context_menu`` and ``on_context_menu_action``.

Value-driven thematic maps (Choropleth)
---------------------------------------

.. image:: ../../../docs/images/style_by_choropleth.jpg
   :alt: The US states colored by their unemployment rate in October 2012, from light yellow to dark red
   :width: 60%

For a choropleth, give the value of each feature as a property and map it to colors with ``style_by`` and
``build_color_stops``. This works with every layer option (extrusion, elevation, hover styles, tooltips):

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

    m = Map(center=(38.5, -96.5), zoom=4)

.. code-block:: python

    from here_map_widget import LayerOptions, Map, build_color_stops
    from branca.colormap import linear

    # Inject values into feature properties
    for f in geo_json_data["features"]:
        f["properties"]["unemployment"] = unemployment_dict.get(f["id"], 0)

    # Build color stops from a colormap and values
    stops = build_color_stops(linear.YlOrRd_04, unemployment_dict.values())

    layer = m.add_vector(
        geo_json_data,
        style_by={"fillColor": {"property": "unemployment", "stops": stops}},
        extrusion={"property": "unemployment", "range": [0, 500]},  # optional: height by value
        options=LayerOptions(hover_style={"fillColor": "#fbbf24", "lineWidth": 3}),  # optional: hover feedback
        style={"fillOpacity": 0.8}
    )

For code written for 1.x, the ``Choropleth`` class keeps its API:

.. code-block:: python

    from here_map_widget import Map, Choropleth
    from branca.colormap import linear

    # 1.x API still works as-is
    layer = Choropleth(
        geo_data=geo_json_data,
        choro_data={"feature_id1": 10, "feature_id2": 20},  # value per feature
        colormap=linear.YlOrRd_04,  # callable or mapping
        style={"fillOpacity": 0.8}
    )
    m.add_layer(layer)

Both take a callable colormap (Branca's ``linear``, ``step``, etc.) or a mapping (a plain dict of value → color), put
the values into the features' properties, and take another property name with ``value_property``. Use ``style_by``
for new code, and ``Choropleth`` to port 1.x notebooks with few changes.

Removing a layer
----------------

.. code-block:: python

    m.remove_layer(layer)

The layer leaves the map, and its source stops updating the map unless another layer of the map uses it.

Reference
---------

.. autoclass:: here_map_widget.layers.GeoJSONSource
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: here_map_widget.layers.Layer
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: here_map_widget.styling.LayerOptions
   :members: coerce, layer_kwargs

.. autofunction:: here_map_widget.styling.build_color_stops

.. autoclass:: here_map_widget.styling.Choropleth
   :members:
   :undoc-members:
   :show-inheritance:
