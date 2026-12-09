Troubleshooting
===============

"Map: waiting for an API key"
-----------------------------

The map area shows this notice instead of a map: the widget found no key. Check, in the notebook:

.. code-block:: python

    from here_map_widget import Credentials

    Credentials().api_key is not None  # do not print the key itself

``False`` means that no credentials file in the searched folders holds a ``here.api.key``, and that ``HERE_API_KEY``,
``API_KEY`` and ``LS_API_KEY`` are not set in the environment the kernel started in. A value left as ``...``, as in
the template ``examples/credentials.properties.txt``, counts as no value. :doc:`api_reference/credentials` lists the
folders and the file names.

An environment variable set after Jupyter started is not seen by its kernels: set it, then restart Jupyter.

On a page exported with ``Map.to_html()``, the key is never in the file: add ``?apiKey=<key>`` to the page address,
or click the notice, or drop a ``credentials.properties`` file on it.

The map controls show, but no basemap
-------------------------------------

The zoom buttons, the scale bar and the HERE logo are drawn, and the map area stays empty: the key was found and HERE
refused it. The browser's developer console shows the refused tile requests, with status ``401``.

Check that the key is the one of your HERE app, complete and without spaces, and that it is still enabled.

Reporting a problem
-------------------

Include the versions of the widget, Python and Jupyter, the browser, and what the browser's developer console shows.
Remove the key first: the console shows it in the addresses of the tile requests.
