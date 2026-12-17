Getting started
===============

From nothing to a first map in a notebook.

1. Get a HERE API key
---------------------

Follow `Get an API key <https://docs.here.com/maps-api-for-js/docs/quick-start#get-an-api-key>`_ in the HERE Maps
API for JavaScript quick start. The key is a single string; the map needs nothing else.

2. Install the widget and JupyterLab
------------------------------------

In a Python 3.11 or newer environment, from `PyPI <https://pypi.org/project/here-map-widget-for-jupyter/>`_:

.. code-block:: sh

    pip install 'here-map-widget-for-jupyter[lab]'

or with `uv <https://docs.astral.sh/uv/>`_: ``uv pip install 'here-map-widget-for-jupyter[lab]'``.

The ``lab`` extra brings JupyterLab and ``ipykernel``. Leave it out to use the widget in a Jupyter installation you
already have: it needs no extension install or build step. `Extras`_ lists the other extras.

3. Put the key in a credentials file
------------------------------------

Create ``~/.here/credentials.properties`` with one line:

.. code-block:: text

    here.api.key=YOUR_API_KEY

The widget reads the key from that file, so no notebook ever contains it. :doc:`api_reference/credentials` lists the
other folders the file can be in, and the ``HERE_API_KEY`` environment variable that can replace it.

4. Show a map
-------------

Start JupyterLab with ``jupyter lab``, open a new notebook and run:

.. code-block:: python

    from here_map_widget import Map, Marker

    m = Map(center=(52.5163, 13.3777), zoom=14)
    m.add_object(Marker(lat=52.5163, lng=13.3777, data="Brandenburg Gate"))
    m

.. image:: ../../docs/images/getting_started.jpg
   :alt: The map of the example: the centre of Berlin at zoom 14 on the default HERE basemap, with the marker on
         the Brandenburg Gate
   :width: 50%

The last line displays the map, with the marker on the Brandenburg Gate. The map stays live: a change made in a later
cell, for example ``m.zoom = 16``, applies to it.

If the map area shows "Map: waiting for an API key", the widget found no key; :doc:`troubleshooting` has this
case and others.

Extras
------

Each extra adds the packages of some features or examples, for example
``pip install 'here-map-widget-for-jupyter[lab,contrib]'``:

- ``lab``: JupyterLab and ``ipykernel``.
- ``contrib``: GeoPandas, Shapely and the other packages of the GeoPandas interop of
  :doc:`Map.add_layer <api_reference/geopandas>` and of the example notebooks, such as ``xyzservices`` for external
  basemaps and ``overturemaps``.
- ``hmc``: ``protobuf``, which the ``examples/here_map_content/`` notebooks need to decode HERE Map Content.
- ``migration``: folium, ipyleaflet and Plotly, for the notebooks of the migration guides.

Installation from source
------------------------

.. code-block:: sh

    git clone https://github.com/heremaps/here-map-widget-for-jupyter.git
    cd here-map-widget-for-jupyter
    pip install -e '.[dev,docs,lab,contrib]'

``-e`` installs the package in place: a change to its Python code applies after a kernel restart. ``dev`` brings the
test and build tools, ``docs`` the packages that build this documentation, and ``lab`` and ``contrib`` are as above.
Add ``hmc`` for the HERE Map Content notebooks. With uv: ``uv pip install -e '.[dev,docs,lab,contrib]'``.

Next steps
----------

- The example notebooks in ``examples/`` of the repository, one per feature.
- :doc:`api_reference/map`, then the other pages of the API reference.
- :doc:`migration_3_0_0`, for code written for an earlier version.
