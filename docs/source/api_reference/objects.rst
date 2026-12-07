Polyline, Polygon, Rectangle & Circle
======================================

These are the object-model side of the hybrid architecture: plain,
individually-added shapes for the small-N interactive case, the same
reconciler pattern as ``Marker`` (not a data-driven ``Layer``). On their own
they are not editable on the map: with a :doc:`DrawControl <draw>` that has the
``"edit"`` tool, a click selects one and its handles reshape or move it, and its
traits follow (see "Editing" there).

Map objects or layers
---------------------

Use these classes for shapes you keep as Python objects and change one by one (``points``, ``bounds``, ``center``,
``radius``, ``style``), the map following each change. For a dataset drawn as a whole, see "Objects or layers" in
:doc:`layer`.

The primary object API is the generic object dispatchers
``add_object`` and ``remove_object``.

Example
-------

.. code-block:: python

    from IPython.display import display
    from here_map_widget import Circle, Map, Polygon, Polyline, Rectangle

    m = Map(center=(52.52, 13.405), zoom=12)

    route = Polyline(
        points=[(52.5134, 13.4071), (52.5220, 13.4005), (52.54, 13.42)],
        style={"strokeColor": "blue", "lineWidth": 3},
    )
    m.add_object(route)

    park = Polygon(
        points=[(52.522, 13.400), (52.523, 13.402), (52.521, 13.403)],
        style={"fillColor": "green", "fillOpacity": 0.3, "strokeColor": "green"},
    )
    m.add_object(park)

    zone = Rectangle(
        bounds=[(52.51, 13.39), (52.53, 13.41)],
        style={"strokeColor": "red", "fillOpacity": 0},
    )
    m.add_object(zone)

    reach = Circle(center=(52.5200, 13.4000), radius=500, style={"fillColor": "orange", "fillOpacity": 0.2})
    m.add_object(reach)

    display(m)

.. image:: ../../../docs/images/docs_objects.jpg
   :alt: The example's polyline, polygon, rectangle and circle over the centre of Berlin
   :width: 50%

Updating any trait moves/restyles the shape, the same way moving a ``Marker``
does:

.. code-block:: python

    reach.radius = 1000  # grow the circle
    zone.bounds = [(52.52, 13.40), (52.54, 13.42)]  # move the rectangle

Remove the same shapes through the generic object API:

.. code-block:: python

    m.remove_object(route)
    m.remove_object([park, zone, reach])

Adding many at once
--------------------

How the shapes reach the map depends on when they are added and how:

- Before the map is displayed, each ``add_object`` call updates the list of that shape type that the map is built
  from.
- Once the map is displayed, ``add_object`` with one shape sends only that shape to the map. The list is brought up to
  date once, later: when another view of the map opens, and before ``to_html()``.
- ``add_object`` with a list of shapes sends the whole list of that shape type at once, displayed or not.

``remove_object`` works the same way. Before the map is displayed, adding a few hundred shapes one by one, for
example GeoJSON country polygons, rebuilds that list a few hundred times; pass them as a list to ``add_object``
instead:

.. code-block:: python

    polygons = [Polygon(points=country_points(f), style=style) for f in countries_geojson["features"]]
    m.add_object(polygons)  # one sync, not one per polygon

With :doc:`Map <map>`'s ``auto_fit=True``, every ``add_object`` call above
also re-fits the viewport to the combined bounding box of *everything*
currently on the map — objects added earlier included, not just the latest
call — so you don't need an explicit ``fit_bounds`` call after loading e.g. a
batch of country polygons.

``points``/ring note
---------------------

For ``Polygon``, ``points`` may be an open ring (no repeated closing vertex) or
a closed one (GeoJSON's ``coordinates[0]`` for a ``Polygon`` geometry always
repeats the first point as the last) — the frontend detects and drops a
duplicated closing point automatically, since ``H.map.Polygon`` closes the
ring itself and rejects one that's already closed.

.. autoclass:: here_map_widget.objects.Polyline
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: here_map_widget.objects.Polygon
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: here_map_widget.objects.Rectangle
   :members:
   :undoc-members:
   :show-inheritance:

.. rubric:: 3D blocks

``Polygon``, ``Rectangle`` and ``Circle`` take ``extrusion`` (the height of the block) and ``elevation`` (how far
above the ground it stands), in meters, as in 1.x. Each is 0 or more, and together at most 2047 m, the limit of
the HERE Maps API for JavaScript. The block shows best on a tilted map:

.. code-block:: python

    tower = Polygon(points=[(52.5200, 13.4084), (52.5200, 13.4104), (52.5212, 13.4104)], extrusion=300)
    m.add_object(tower)
    tower.elevation = 50  # lifted off the ground

.. autoclass:: here_map_widget.objects.Circle
   :members:
   :undoc-members:
   :show-inheritance:

A WKT geometry string can be drawn too, as a ``WKT``: see :doc:`wkt`.

Group
-----

A ``Group`` holds map objects that are added to and removed from a map together; a ``WKT`` is one.
A group is on one map at a time.

.. code-block:: python

    from here_map_widget import Group, Marker

    stops = Group()
    stops.add_object([Marker(lat=52.5163, lng=13.3777), Marker(lat=52.5219, lng=13.4132)])
    m.add_object(stops)
    m.remove_object(stops)  # both markers go

.. autoclass:: here_map_widget.objects.Group
   :members:
   :undoc-members:
   :show-inheritance:


Deprecated geometries
---------------------

``LineString``, ``MultiLineString``, ``GeoPolygon`` and ``GeoMultiPolygon`` are kept so that older notebooks keep
working. They are deprecated and raise a ``DeprecationWarning`` when created: new code gives ``Polyline`` and
``Polygon`` their ``points`` (and ``holes``) directly. They hold coordinates only. ``Polyline(object=...)`` and ``Polygon(object=...)`` copy their coordinates when
the map object is made, and ``to_objects(style=...)`` turns a multi geometry into one map object per part.

.. code-block:: python

    from here_map_widget import GeoPolygon, LineString, Polygon

    ring = LineString([52, 13, 0, 48, 2, 0, 48, 16, 0])  # lat, lng, alt triples
    hole = LineString([50, 10, 0, 49, 8, 0, 49, 12, 0])
    m.add_object(Polygon(object=GeoPolygon(ring, [hole]), style={"fillColor": "rgba(0, 0, 200, 0.3)"}))

.. automodule:: here_map_widget.geometry
   :members: LineString, MultiLineString, GeoPolygon, GeoMultiPolygon
