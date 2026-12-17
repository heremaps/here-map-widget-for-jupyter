Interactive Map Layer (IML)
===========================

``IML`` is a provider for HERE Platform Interactive Map Layer data. It loads a
catalog/layer pair from HERE using an HRN and exposes the result as a map layer
that can be added with ``Map.add_layer(...)``.

Example
-------

.. note::
   These examples use ``await`` at the top level of a cell, which notebooks allow: JupyterLab and Notebook's
   Python kernel, and the Pyodide and xeus-python kernels of JupyterLite. In a Python script, put them in an
   ``async def`` function and run it with ``asyncio.run(...)``.

.. code-block:: python

    import asyncio
    from here_map_widget import IML, Map

    iml = await IML.from_hrn(
        "hrn:here:data::olp-here:here-geojson-samples",
        "berlin-interactivemap",
    )

    m = Map(auto_fit=True)
    m.add_layer(iml)
    m

``IML.from_hrn(...)`` fetches cached statistics bounds for the layer. When you
create the map with ``auto_fit=True``, the viewport is automatically fit to the
layer bounds once the provider is added.

.. autoclass:: here_map_widget.layers.IML
   :members:
   :undoc-members:
   :show-inheritance:

.. note::
   ``IML``'s own docstring doesn't document its constructor arguments or
   ``from_hrn``/``statistics_bbox`` yet, so the tables below fill that gap
   until those get proper docstrings in ``here_map_widget/layers.py``.

Attributes
----------

=================  ======  ===
Attribute          Type    Description
=================  ======  ===
catalog_hrn        str     HERE Resource Name of the catalog
layer_id           str     Layer identifier within the catalog
stats_bbox         list    Cached statistics bounding box as ``[[south, west], [north, east]]``
=================  ======  ===

Methods
-------

from_hrn
^^^^^^^^

Create an ``IML`` provider from a catalog HRN and layer id.

.. code-block:: python

    iml = await IML.from_hrn("hrn:here:data::olp-here:here-geojson-samples", "berlin-interactivemap")

statistics_bbox
^^^^^^^^^^^^^^^

Cached statistics bounds returned by HERE's statistics API.

.. code-block:: python

    iml.statistics_bbox

See also
--------

- :doc:`../migration_3_0_0` for the migration note that maps 1.x
  interactive map layer workflows to ``IML.from_hrn(...)``.
- :doc:`./layer` for the general layer and provider model.
