Marker & Icon
=============

``Marker`` is a point on the map, drawn with an icon. Add it to a ``Map`` with ``map.add_object(marker)``. ``Icon``
sets the image of a marker, its size and the point of the image that is on the location.

Markers
-------

.. code-block:: python

    from IPython.display import display
    from here_map_widget import Map, Marker

    m = Map(center=(52.52, 13.405), zoom=13)

    gate = Marker(lat=52.5163, lng=13.3777, data="Brandenburg Gate")
    m.add_object(gate)
    display(m)

.. image:: ../../../docs/images/docs_marker.jpg
   :alt: The example's marker on the Brandenburg Gate, the default HERE marker
   :width: 50%

Updating a marker's position moves it on the map:

.. code-block:: python

    gate.lat = 52.5165
    gate.lng = 13.3775

Remove a marker:

.. code-block:: python

    m.remove_object(gate)

To add many markers, pass them as a list: they reach the map together (see "Adding many at once" in
:doc:`objects`):

.. code-block:: python

    places = [("Brandenburg Gate", 52.5163, 13.3777), ("Alexanderplatz", 52.5219, 13.4132)]
    markers = [Marker(lat=lat, lng=lng, data=name) for name, lat, lng in places]
    m.add_object(markers)

Dragging
--------

A ``draggable`` marker's dropped position is applied to ``lat``/``lng`` —
observable the same way as any other assignment (only the final position,
not every point along the drag, see :doc:`Map.on_interaction <map>`'s
``"dragend"`` event for why):

.. code-block:: python

    movable = Marker(lat=52.5185, lng=13.4083, draggable=True)
    m.add_object(movable)
    movable.observe(lambda change: print(movable.lat, movable.lng), names=["lat", "lng"])

.. autoclass:: here_map_widget.objects.Marker
   :members:
   :undoc-members:
   :show-inheritance:

Info bubbles
------------

``show_bubble``/``info`` open a popup bound to the marker's position on
``evt_type`` (``"tap"`` by default, or e.g. ``"pointerenter"`` for hover) —
mirroring 1.x's ``Marker(info=..., evt_type=..., show_bubble=True)``,
simplified to plain HTML content instead of a separate ``InfoBubble`` widget.
Opening a new one closes whichever popup this ``Map`` last opened:

.. code-block:: python

    city_hall = Marker(
        lat=52.5185,
        lng=13.4083,
        info="<b>Berlin City Hall (Rotes Rathaus)</b>",
        show_bubble=True,
    )
    m.add_object(city_hall)

A bubble can also stand on its own, at any place: ``Map.add_bubble(InfoBubble(position, content))`` shows it and
``Map.remove_bubble(bubble)`` takes it away. Any number of them stay open, ``Map.bubbles()`` lists them, and changing
``content`` or ``position`` of a bubble on the map updates it. Closing one with its close button takes it off the map
in Python too. For example, a bubble where the map is clicked:

.. code-block:: python

    from here_map_widget import InfoBubble

    def on_click(type, coordinates=None, **kwargs):
        if type == "click":
            m.add_bubble(InfoBubble(coordinates, f"{coordinates[0]:.4f}, {coordinates[1]:.4f}"))

    m.on_interaction(on_click)

.. autoclass:: here_map_widget.InfoBubble
   :members:

``InfoBubble(position=...)`` takes a ``(lat, lng)`` pair or a ``Point``, kept from 1.x code; ``bubble.position``
gives a ``Point``.

.. autoclass:: here_map_widget.objects.Point
   :members:

Icons
-----

Without ``icon``, a marker is the default HERE marker. ``icon`` takes the image directly, as an image URL or inline
SVG markup, drawn at its own size with its bottom centre on the location:

.. code-block:: python

    svg_markup = (
        '<svg width="24" height="24" xmlns="http://www.w3.org/2000/svg">'
        '<rect stroke="white" fill="#1b468d" x="1" y="1" width="22" height="22" />'
        '</svg>'
    )
    m.add_object(Marker(lat=52.5163, lng=13.3777, icon=svg_markup))

An ``Icon`` also sets the size of the image, and which point of it is on the location. ``bitmap`` is inline SVG
markup, a ``data:`` URL, or an absolute or servable URL:

.. code-block:: python

    from here_map_widget import Icon, Map, Marker

    m = Map(center=(19.1663, 72.8526), zoom=13)

    # SVG icon with custom dimensions
    red_dot = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<circle cx="50" cy="50" r="40" fill="red"/>'
        '</svg>'
    )

    icon = Icon(bitmap=red_dot, height=40, width=40)
    marker = Marker(lat=19.1663, lng=72.8526, icon=icon)
    m.add_object(marker)

.. image:: ../../../docs/images/docs_icon_svg.jpg
   :alt: The example's red dot of 40 x 40 pixels on Mumbai
   :width: 50%

A pin like Leaflet's
~~~~~~~~~~~~~~~~~~~~

``Icon.pin()`` is a pin with its shadow, of the size and shape of the markers of Leaflet and ipyleaflet, its tip on
the location. ``color`` fills it; Leaflet's blue is the default. It is an inline SVG, so it needs no network:

.. code-block:: python

    from here_map_widget import Icon, Map, Marker

    m = Map(center=(52.5163, 13.3777), zoom=16)
    m.add_object(Marker(lat=52.5163, lng=13.3742))  # the default HERE marker
    m.add_object(Marker(lat=52.5163, lng=13.3777, icon=Icon.pin()))
    m.add_object(Marker(lat=52.5163, lng=13.3812, icon=Icon.pin("darkred")))

.. image:: ../../../docs/images/icon_pin.jpg
   :alt: From west to east, the default HERE marker, a blue pin and a dark red pin, each pin with its shadow
   :width: 50%

Local image files
~~~~~~~~~~~~~~~~~

A relative path given as a string is used as a URL, which the browser resolves against the page, not the notebook's
folder. ``Icon.from_file`` (or a ``pathlib.Path``) embeds the file as a ``data:`` URL on the Python side instead, so
the same notebook works in JupyterLab and in JupyterLite:

.. code-block:: python

    from pathlib import Path
    from here_map_widget import Icon

    icon = Icon.from_file("marker.svg", height=41, width=25)  # examples/marker.svg, next to the notebooks
    icon = Icon(Path("marker.svg"), height=41, width=25)  # the same

Size and anchor
~~~~~~~~~~~~~~~

By default, the bottom-center of the icon marks the marker's location. ``anchor`` is the point of the image, in
pixels from its top-left corner, that is on the location instead:

.. code-block:: python

    # Small icon with custom anchor (top-left corner)
    icon = Icon(bitmap=red_dot, height=30, width=30, anchor={"x": 0, "y": 0})

    # Anchor at icon center
    icon = Icon(bitmap=red_dot, height=30, width=30, anchor={"x": 15, "y": 15})  # center (30/2, 30/2)

.. autoclass:: here_map_widget.icon.Icon
   :members:
   :undoc-members:
   :show-inheritance:
