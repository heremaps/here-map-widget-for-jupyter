Drawing and editing (DrawControl)
=================================

``DrawControl`` puts a toolbar on the map to draw markers, polylines, polygons, rectangles and circles, and to edit
shapes. Add it with
``Map.add_control(...)`` and take it away with ``Map.remove_control(...)``. A map holds one ``DrawControl`` at most.

.. image:: ../../../docs/images/draw_control.jpg
   :alt: The toolbar on the left of the map. With the polygon tool, three clicks show a dashed line; with the edit
         tool, the selected polygon shows a handle at each vertex and a smaller one in the middle of each side
   :width: 100%

Each shape drawn becomes a real map object (``Marker``, ``Polyline``, ``Polygon``, ``Rectangle`` or ``Circle``), the
same as one added with ``Map.add_object(...)``. Its traits can be read and changed from Python, and
``Map.remove_object(shape)`` takes it away.

.. code-block:: python

    from here_map_widget import DrawControl, Map

    m = Map(center=(52.5190, 13.4000), zoom=14)
    draw = DrawControl(tools=["polygon", "polyline", "marker"])

    shapes = []
    draw.on_draw(lambda action, shape: shapes.append(shape))
    m.add_control(draw)
    m

How to draw, once a tool of the toolbar is picked:

- marker: click where it goes;
- polyline, polygon: click each point, then double-click the last one;
- rectangle: drag from one corner to the other;
- circle: drag from the center outwards.

Escape drops the shape being drawn; a second Escape, or a click on the picked tool, puts the tool down. While a tool
is picked, the map does not pan on drag (rectangle, circle) or zoom on double-click (polyline, polygon).

Editing
-------

The ``"edit"`` tool (✎) reshapes the polylines, polygons, rectangles and circles on the map, drawn or added with
``Map.add_object``. With it picked, a click on a shape selects it and shows its handles:

- a polyline or a polygon: one for each vertex, and a smaller one in the middle of each side (the holes of a
  polygon stay as they are);
- a rectangle: its four corners, the opposite corner staying in place;
- a circle: its center, which moves it, and a point on its edge, which sets the radius.

Dragging a handle reshapes the shape on the map, and dragging the selected shape itself moves it whole (a polygon
with its holes). Dragging the handle in the middle of a side adds a vertex there; a double click on a vertex removes
it, down to two vertices for a polyline and three for a polygon. While the edit tool is picked, a double click does
not zoom the map. On release, its traits (``points``, ``holes``, ``bounds``, ``center``, ``radius``) take the new
geometry. A move shifts the coordinates by the same number of degrees, so a shape moved far north or south keeps its
size in degrees, not on the screen. Delete or Backspace removes the selected shape from the map. Escape, or a click
away from the shapes, lets it go. Markers are moved with ``Marker(draggable=True)`` instead.

Callbacks
---------

The callback given to ``on_draw`` is called with ``action`` and ``shape``: ``"created"`` with the new map object,
``"edited"`` once its traits hold the new geometry, ``"deleted"`` once it is off the map. ``on_draw(callback,
remove=True)`` takes a callback away.

.. code-block:: python

    def on_draw(action, shape):
        if action == "edited":
            print(type(shape).__name__, "now", getattr(shape, "points", None))

    draw.on_draw(on_draw)

.. autoclass:: here_map_widget.DrawControl
   :members:

Measuring distances
-------------------

``MeasurementWorkflow`` measures a path clicked on the map. ``attach()`` starts it: each click adds a draggable point,
a line joins the points, and a panel in the map's corner shows the length of the line, with a button that clears it.
The first point is green, the last one red. Dragging a point updates the length.

.. code-block:: python

    from here_map_widget import Map, MeasurementWorkflow

    m = Map(center=(52.5163, 13.3777), zoom=15)
    measure = MeasurementWorkflow(m)
    measure.attach()
    m

    # in a later cell, after some clicks
    measure.points, measure.distance_m  # [[lat, lng], ...] and the length in meters

``detach()`` stops it and takes its points, line and panel off the map; ``clear()`` only removes the points.
``embed_ui=False`` keeps the panel off the map: ``measure.panel`` is the widget, to show elsewhere. ``ui_alignment``
places the panel, and ``line_color``, ``line_width``, ``start_color``, ``middle_color`` and ``end_color`` style it.
The length is computed in Python, along the great circle between each two points.

.. autoclass:: here_map_widget.MeasurementWorkflow
   :members: attach, detach, clear, points, distance_m
