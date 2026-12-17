WidgetControl
=============

``WidgetControl`` embeds an arbitrary ipywidget (or another ``anywidget``)
inside the map's own UI chrome, alongside the zoom/scale/layer-switcher
controls. Add it to a ``Map`` with ``map.add_control(control)``.

Unlike ``Marker``/``Polyline``/``Layer``/etc. — plain state reconciled into
HERE-native map objects — the wrapped ``widget`` is an independently
rendered widget with its own live view and no HERE-native equivalent to
reconcile it into. It's the one class from the 1.x API's ``Control``
family that genuinely needs real widget composition rather than the usual
reconciler pattern; everything else in that family (``ZoomControl``,
``ScaleBar``, ...) is a config-object concern.

.. autoclass:: here_map_widget.layers.WidgetControl
   :members:
   :undoc-members:
   :show-inheritance:

Example
-------

.. code-block:: python

    import ipywidgets
    from IPython.display import display
    from here_map_widget import Map, WidgetControl

    m = Map(center=(52.52, 13.405), zoom=13)

    slider = ipywidgets.IntSlider(description="Zoom", min=1, max=20, value=13)
    ipywidgets.link((slider, "value"), (m, "zoom"))

    control = WidgetControl(widget=slider, alignment="TOP_LEFT")
    m.add_control(control)
    display(m)

Remove it the same way as any other ``add_<x>``:

.. code-block:: python

    m.remove_control(control)

``widget`` can be left unset at construction and assigned later — the
control re-renders whenever it changes:

.. code-block:: python

    control = WidgetControl(alignment="BOTTOM_RIGHT")
    m.add_control(control)
    control.widget = ipywidgets.HTML("<b>Hello, map!</b>")

Notes
-----

- No plural ``add_controls``/one-off incremental command exists — controls
  are a handful of UI elements added rarely, not bulk data, so there's
  nothing to batch (see ``Layer``'s ``add_geojson`` for the same reasoning).
- ``Map.to_html()`` never embeds a control's widget reference — it's a live
  ``"anywidget:<model_id>"`` pointer resolved via a real kernel/widget
  manager, meaningless in a static export with neither.
