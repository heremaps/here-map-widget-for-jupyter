WKT
===

A ``WKT`` draws a `Well-Known Text <https://en.wikipedia.org/wiki/Well-known_text_representation_of_geometry>`_
geometry on the map. Add it with ``Map.add_object(...)`` and take it away with ``Map.remove_object(...)``.

.. code-block:: python

    from here_map_widget import WKT, Map

    m = Map(center=(52.52, 13.405), zoom=13)
    m.add_object(
        WKT(
            "POLYGON ((13.37 52.50, 13.43 52.50, 13.43 52.54, 13.37 52.54, 13.37 52.50),"
            " (13.391 52.514, 13.409 52.514, 13.409 52.526, 13.391 52.526, 13.391 52.514))",
            style={"fillColor": "rgba(200, 0, 0, 0.4)"},
        )
    )
    m

.. image:: ../../../docs/images/docs_wkt.jpg
   :alt: The example's WKT polygon in red over Berlin, the basemap showing through its hole
   :width: 50%

The geometry becomes the map objects that draw it: a ``Marker`` for each point, a ``Polyline`` for each line and a
``Polygon`` for each polygon, holes included. A ``WKT`` is a ``Group`` of them, so ``objects()`` returns them and
``Map.remove_object(wkt)`` takes them all away. Setting ``data`` or ``style`` of a ``WKT`` on the map redraws it, and
``auto_fit`` fits it like any other object.

What is read:

- ``POINT``, ``LINESTRING``, ``POLYGON``, ``MULTIPOINT``, ``MULTILINESTRING``, ``MULTIPOLYGON`` and
  ``GEOMETRYCOLLECTION``, and ``EMPTY`` geometries, which draw nothing;
- coordinates in longitude, latitude order, as WKT has them. Z and M values are ignored;
- an EWKT ``SRID=4326;`` prefix. The map draws WGS 84 coordinates only, so another SRID is refused.

Anything else (curves, a malformed string) raises ``ValueError``, and the ``WKT`` keeps its previous geometry. The
string is read in Python, with no dependency: Shapely is not needed. For many geometries, a GeoJSON
:doc:`Layer <layer>` is faster than one map object per geometry; Shapely and GeoPandas export GeoJSON through
``__geo_interface__``.

.. autoclass:: here_map_widget.WKT
   :members:
   :show-inheritance:

See also
--------

- :doc:`objects` for ``Marker``, ``Polyline``, ``Polygon``, ``Rectangle``, ``Circle`` and ``Group``.
- :doc:`layer` for GeoJSON-based rendering of larger geometry sets.
