Migration guide: plotly to 3.0.0
=================================

This guide covers moving a plotly (https://plotly.com/python/) /
``plotly.express`` Mapbox-based notebook (``scatter_mapbox``,
``choropleth_mapbox``, ``density_mapbox``, ``Scattermapbox``) onto
``here_map_widget``.

This is not a complete, exhaustive migration guide -- it covers a common
subset of plotly's Mapbox-related features. Other plotly chart types, and
less common Mapbox options, are not covered here.

plotly's Mapbox traces render through Mapbox GL (or, for the newer ``*_map``
variants, MapLibre); ``here_map_widget`` renders through the HERE Maps API
for JavaScript instead. The general shape of the code, one map with one or
more data-driven layers on top of it, carries over directly, but plotly's
declarative figure-plus-traces model becomes explicit ``Map``/``Layer`` calls.

API mapping
-----------

.. list-table::
   :header-rows: 1
   :widths: 32 32 36

   * - plotly / plotly.express
     - 3.0.0
     - Notes
   * - ``px.scatter_mapbox(df, lat=, lon=, color=, size=, hover_name=)``
     - ``Map.add_vector(data, options=LayerOptions(point_style_by=...), tooltip=...)``
     - Build a GeoJSON Point FeatureCollection from the DataFrame, or pass a GeoPandas GeoDataFrame to ``Map.add_layer`` -- see :doc:`api_reference/geopandas`. See :doc:`api_reference/layer`.
   * - ``go.Scattermapbox(lat=, lon=, marker=dict(color=, size=))``
     - Same as above, or individual ``Marker`` objects for a small, independently-interactive point set
     - Use :doc:`api_reference/objects` instead of a ``Layer`` if you need to drag/mutate individual points afterwards.
   * - ``fig.update_layout(mapbox_style="open-street-map")``
     - ``Map(basemap=xyz.OpenStreetMap.Mapnik)``
     - Matches the same OpenStreetMap tiles via ``xyzservices``; see :doc:`api_reference/map` "External basemaps".
   * - ``fig.update_layout(mapbox_style="carto-positron"/"carto-darkmatter"/"stamen-terrain")``
     - ``Map(basemap_style="vector.normal.map")``, or another ``xyzservices`` provider in ``basemap``
     - CARTO's tiles need an account; a HERE style, or OpenStreetMap as above, needs none from another vendor.
   * - ``fig.update_layout(mapbox_style="basic"/"streets"/"satellite")`` (Mapbox-hosted styles)
     - ``Map(basemap_style="vector.normal.map")`` / ``"raster.satellite.map"`` / etc.
     - No Mapbox account/token needed; pick a HERE style instead. See :doc:`api_reference/map` "Basemap styles and overlay layers".
   * - ``px.choropleth_mapbox(df, geojson=, locations=, color=, color_continuous_scale=)``
     - ``Choropleth(geo_data=, choro_data=, colormap=)`` or ``style_by`` plus ``build_color_stops``
     - See :doc:`api_reference/layer` "Value-driven thematic maps".
   * - ``px.density_mapbox(df, lat=, lon=, z=, radius=)``
     - ``Heatmap(data=[{"lat": ..., "lng": ..., "value": ...}, ...])``
     - An approximation, not a like-for-like port: HERE's heatmap renderer and Mapbox's KDE-based density layer use different aggregation/kernel models, so ``z`` and ``radius`` values do not port. ``Heatmap`` has no ``radius``: tune ``colors``, ``opacity``, ``type`` (``"density"`` or ``"value"``), ``coarseness`` and ``sample_depth`` visually instead. See :doc:`api_reference/marker_cluster_heatmap`.
   * - ``fig.update_traces(hovertemplate=...)`` / ``hover_name=``
     - ``tooltip="<property name>"`` (per-feature, single property) or ``options=LayerOptions(hover_style={...})`` (restyle on hover)
     - No arbitrary multi-field hover template; expose the fields you need as separate feature properties. See :doc:`api_reference/layer`.
   * - ``fig.update_layout(mapbox_zoom=, mapbox_center=)``
     - ``Map(zoom=, center=)``
     - Bidirectionally synced; see :doc:`api_reference/map`.

Removed, with no 3.0.0 replacement
-----------------------------------

- Plotly's built-in legend and trace visibility toggles (click a legend entry to hide a trace) -- no equivalent widget; each ``add_vector``/``add_layer`` call is either on the map or removed via ``remove_layer``, there's no automatic legend UI. Build one from ``ipywidgets`` and ``WidgetControl``/``map.add_control(...)`` if needed, see :doc:`api_reference/widget_control`.
- Animation frames (``animation_frame=`` in ``px.scatter_mapbox``) -- no built-in timeline/play control; drive it yourself, e.g. an ``ipywidgets.Play``/slider that reassigns ``layer.source.data`` or ``heatmap.data`` per frame.
- Faceting (``facet_col=``/``facet_row=``) -- one ``Map`` per facet, laid out with regular ipywidgets containers (``HBox``/``GridBox``), rather than a single figure with subplots.

Rewriting a scatter_mapbox dashboard
---------------------------------------

.. code-block:: python

    # plotly
    # import plotly.express as px
    # fig = px.scatter_mapbox(
    #     df, lat="lat", lon="lon", color="category", size="weight",
    #     hover_name="name", mapbox_style="carto-positron", zoom=13,
    # )
    # fig.show()

    # 3.0.0
    import pandas as pd
    import xyzservices.providers as xyz
    from here_map_widget import LayerOptions, Map

    df = pd.DataFrame(
        {
            "name": ["Brandenburg Gate", "Alexanderplatz", "Potsdamer Platz", "Hauptbahnhof"],
            "lat": [52.5163, 52.5219, 52.5096, 52.5251],
            "lon": [13.3777, 13.4132, 13.3760, 13.3694],
            "category": ["a", "b", "a", "b"],
            "weight": [80, 60, 40, 20],
        }
    )

    m = Map(center=(df["lat"].mean(), df["lon"].mean()), zoom=13, basemap=xyz.OpenStreetMap.Mapnik)

    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [row.lon, row.lat]},
                "properties": {"name": row.name, "category": row.category, "weight": row.weight},
            }
            for row in df.itertuples(name="Row", index=False)
        ],
    }

    m.add_vector(
        geojson,
        options=LayerOptions(
            point_style_by={
                "fillColor": {"property": "category", "map": {"a": "#1d4ed8", "b": "#dc2626"}},  # a color per category
                "radius": {"property": "weight", "domain": [0, 100], "range": [3, 16]},
            },
        ),
        tooltip="name",
    )

.. image:: ../../docs/images/docs_plotly_scatter.jpg
   :alt: The example's four Berlin places as circles sized by weight, blue for category a and red for category b
   :width: 50%

Rewriting choropleth_mapbox
------------------------------

.. image:: ../../docs/images/migration_plotly.jpg
   :alt: The US states colored by their unemployment rate: on the left with Plotly's choropleth_map, on the right with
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

    m = Map(center=(38.5, -96.5), zoom=4)

.. code-block:: python

    # plotly
    # fig = px.choropleth_mapbox(
    #     df, geojson=geo_json_data, locations="id", color="unemployment",
    #     color_continuous_scale="YlOrRd", mapbox_style="carto-positron",
    # )

    # 3.0.0
    from here_map_widget import LayerOptions, Map, build_color_stops
    from branca.colormap import linear

    for f in geo_json_data["features"]:
        f["properties"]["unemployment"] = unemployment_dict.get(f["id"], 0)

    stops = build_color_stops(linear.YlOrRd_04, unemployment_dict.values())
    m.add_vector(
        geo_json_data,
        style_by={"fillColor": {"property": "unemployment", "stops": stops}},
        options=LayerOptions(hover_style={"fillColor": "#fbbf24", "lineWidth": 3}),
    )

Common migration gotchas
--------------------------

- plotly figures are static once built, except via ``FigureWidget``; a ``here_map_widget.Map`` is always live -- prefer mutating ``layer.source.data``/object traits over rebuilding the whole map on every update.
- ``px.*`` functions build the GeoJSON/DataFrame wiring for you; with ``add_vector``/``add_layer`` you build (or already have, via GeoPandas) the FeatureCollection yourself -- see :doc:`api_reference/geopandas` if a GeoDataFrame is already in hand.
- There's no Mapbox/MapLibre access token to manage at all -- HERE styles use the HERE API key the map reads from ``credentials.properties`` or the environment (see :doc:`api_reference/credentials`).

See also
--------

- :doc:`migration_3_0_0`
- :doc:`api_reference/map`
- :doc:`api_reference/layer`
- :doc:`api_reference/geopandas`
- :doc:`api_reference/marker_cluster_heatmap`
