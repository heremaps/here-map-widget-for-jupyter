GeoPandas, Shapely and polars
=============================

``Map.add_layer(geo_obj, style=..., point_style=...)`` accepts a GeoJSON dict (same
as :doc:`Map.add_vector <map>`), or a GeoPandas ``GeoDataFrame``/
``GeoSeries``, or a Shapely geometry:

.. code-block:: python

    import geopandas
    from here_map_widget import Map

    # The rivers of Natural Earth (public domain): LineString/MultiLineString features
    rivers = geopandas.read_file("https://naciscdn.org/naturalearth/10m/physical/ne_10m_rivers_lake_centerlines.zip")

    m = Map(center=(51.5, 12.0), zoom=5)
    layer = m.add_layer(rivers, style={"strokeColor": "rgba(128,0,128,1)", "lineWidth": 3})

.. image:: ../../../docs/images/docs_geopandas_rivers.jpg
   :alt: The rivers of Natural Earth drawn in purple over central Europe
   :width: 50%

Neither GeoPandas nor Shapely is a hard dependency of this package — install
them via the ``contrib`` extra:

.. code-block:: shell

    pip install 'here-map-widget-for-jupyter[contrib]'

``add_layer`` never imports either library itself. It duck-types on
`the __geo_interface__ protocol <https://gist.github.com/sgillies/2217756>`_
(``here_map_widget.contrib.to_geojson``), which both — and plain
``dict``-based GeoJSON — satisfy, then delegates to ``add_vector``. A
``GeoDataFrame``/``GeoSeries`` carrying a non-WGS84 ``crs`` is reprojected via
``to_crs`` first, since GeoJSON (RFC 7946) and HERE Maps both expect WGS84
lon/lat coordinates.

Every geometry type renders (see :doc:`GeoJSONSource & Layer <layer>`):
``Point``/``MultiPoint`` features as circle markers, styled via
``point_style``; ``LineString``/``MultiLineString``/``Polygon``/
``MultiPolygon`` features as lines/polygons, styled via ``style``. A
``GeoDataFrame`` mixing geometry types applies both style dicts, each to
whichever features it's relevant for. The inner rings of a polygon are drawn
as holes, as the ``holes`` of a native ``Polygon`` are.

DataFrame columns are retained as GeoJSON feature properties.  The returned
layer can therefore use ``style_by`` for continuous color mappings,
``extrusion`` for height-driven polygons, and, in ``options=LayerOptions(...)``,
``point_style_by`` for size mappings and ``hover_style`` for per-feature hover
feedback.

.. code-block:: python

    import geopandas
    from here_map_widget import Map

    places = geopandas.GeoDataFrame(
        {"name": ["Brandenburg Gate"]},
        geometry=geopandas.points_from_xy([13.3777], [52.5163]),
        crs="EPSG:4326",
    )
    layer = m.add_layer(places, point_style={"fillColor": "#ff0000", "radius": 8})

Polars
------

``add_layer`` also takes a `polars <https://pola.rs/>`_ ``DataFrame`` or ``LazyFrame`` (a LazyFrame is collected
first). The geometry comes from one column, found by its name:

- ``geometry``, ``geom``, ``wkb`` or ``wkt``: WKB bytes (a ``Binary`` column, as GeoParquet stores it) or WKT text (a
  ``String`` column). EWKB is read too; a Z or M coordinate is dropped, and an SRID other than 4326 is refused.
- Otherwise a latitude column (``lat`` or ``latitude``) and a longitude column (``lng``, ``lon`` or ``longitude``):
  one point per row.

Another name is renamed with ``frame.rename(...)``. The other columns become the feature properties, so ``tooltip``
and ``style_by`` read them, and a row without a geometry is left out. Only polars is needed: the WKB and WKT are read
by this package, without GeoPandas or Shapely.

The restaurants of central Strasbourg, from the public `Overture Maps <https://overturemaps.org/>`_ GeoParquet
files, read by polars with no account:

.. code-block:: python

    import polars as pl
    from here_map_widget import Map

    places = (
        pl.scan_parquet(
            "s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*.parquet",
            storage_options={"aws_region": "us-west-2", "skip_signature": "true"},
        )
        .filter(
            pl.col("bbox").struct.field("xmin").is_between(7.73, 7.77)
            & pl.col("bbox").struct.field("ymin").is_between(48.57, 48.59)
            & (pl.col("basic_category") == "restaurant")
        )
        .select(pl.col("names").struct.field("primary").alias("name"), "geometry")
    )
    m = Map(center=(48.58, 7.75), zoom=14)
    m.add_layer(places, point_style={"fillColor": "#e11d48", "radius": 5}, tooltip="name")

The filter runs before the data is read, so only the row groups of the box are downloaded. Overture keeps a few
releases online: take the current one from `its release list <https://docs.overturemaps.org/release/latest/>`_.

Each feature is a map object in the browser, so a layer stays fluid up to a few thousand points. For more points,
use a ``Heatmap`` (``Heatmap.from_data`` takes a polars frame too) or a ``MarkerCluster``.

``here_map_widget.to_geojson`` is also exported directly, for building a
``GeoJSONSource``/``Layer`` pair explicitly instead of going through ``add_layer``:

.. autofunction:: here_map_widget.contrib.to_geojson

.. code-block:: python

    from here_map_widget import GeoJSONSource, Layer, to_geojson

    source = GeoJSONSource(data=to_geojson(rivers))
    layer = Layer(source, style={"strokeColor": "rgba(128,0,128,1)"})
    m.add_layer(layer)
