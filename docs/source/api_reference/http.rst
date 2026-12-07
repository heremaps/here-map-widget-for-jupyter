HTTPSession
===========

``HTTPSession`` is an async HTTP client that works unmodified in both regular
Python (JupyterLab, classic Notebook) and JupyterLite/Pyodide, where the usual
socket-based clients (e.g. ``aiohttp``) aren't available because the browser
sandbox only allows the JS ``fetch`` API.

It isn't exported from the top-level ``here_map_widget`` package — import it
from the ``http`` submodule:

.. note::
   The examples below use ``await`` at the top level of a cell, which notebooks allow: JupyterLab and Notebook's
   Python kernel, and the Pyodide and xeus-python kernels of JupyterLite. In a Python script, put them in an
   ``async def`` function and run it with ``asyncio.run(...)``.

.. code-block:: python

    from here_map_widget.http import HTTPSession

Quick start with ``fetch()`` helper
-----------------------------------

For most cases, use the convenient ``fetch()`` helper instead:

.. code-block:: python

    from here_map_widget.http import fetch
    import json

    url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_month.geojson"
    earthquakes = json.loads(await fetch(url))

    from here_map_widget import Map
    m = Map(center=(20.0, 0.0), zoom=2)
    m.add_geojson(earthquakes)

See ``examples/geojson_layer.ipynb`` for the complete walkthrough.

How it picks a backend
-----------------------

At import time, ``here_map_widget.http`` picks between two implementations,
both exposing the same ``get``/``post``/``request`` interface:

- **In a browser runtime** (Pyodide/JupyterLite, detected via whether the
  ``js`` module is importable and populated) — a wrapper around ``fetch``
  (native Pyodide ``pyfetch`` when available, a small fallback otherwise).
- **Everywhere else** (plain CPython, JupyterLab, classic Notebook) —
  ``aiohttp.ClientSession`` directly.

``IS_BROWSER_RUNTIME`` (a ``bool``) tells you which one is active:

.. code-block:: python

    from here_map_widget.http import IS_BROWSER_RUNTIME

Usage
-----

Simple text fetching with ``fetch()``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

For fetching text content (JSON, CSV, plain text), use the convenient ``fetch()`` 
helper function:

.. code-block:: python

    from here_map_widget.http import fetch
    import json

    # Fetch and parse JSON
    data = json.loads(await fetch(url))

    # Fetch plain text
    text = await fetch(url)

Advanced usage with ``HTTPSession``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

For more control — custom headers, query parameters, error handling, binary data, 
or reusing connections — use ``HTTPSession`` directly. The interface mirrors the 
subset of ``aiohttp.ClientSession`` most code actually needs — ``async with`` both 
the session and the response, ``get``/``post``/``request``, and 
``json()``/``text()``/``read()`` on the response:

.. code-block:: python

    from here_map_widget.http import HTTPSession
    import json

    # Simple GET
    async with HTTPSession() as session:
        async with session.get(url) as response:
            response.raise_for_status()
            data = await response.json()

    # GET with query parameters
    async with HTTPSession() as session:
        async with session.get(url, params={"q": "restaurant"}) as response:
            response.raise_for_status()
            data = await response.json()

    # POST with JSON data (must serialize to string)
    async with HTTPSession() as session:
        async with session.post(
            url, 
            data=json.dumps({"key": "value"}),
            headers={"Content-Type": "application/json"}
        ) as response:
            response.raise_for_status()
            result = await response.json()

    # POST with form data
    async with HTTPSession() as session:
        async with session.post(
            url,
            data="field=value&other=data",
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        ) as response:
            response.raise_for_status()
            result = await response.text()

    # Binary data (e.g., downloading ZIP files)
    async with HTTPSession() as session:
        async with session.get(url) as response:
            response.raise_for_status()
            data_bytes = await response.read()

``params`` are merged into ``url``'s existing query string rather than
replacing it. When POSTing data, you must serialize it to a string (using 
``json.dumps()`` for JSON, URL encoding for form data) and set the appropriate 
``Content-Type`` header. In CPython environments, ``aiohttp.ClientSession`` 
also supports a ``json`` parameter for automatic JSON encoding. The generic 
``request("GET" | "POST", url, ...)`` method is also available.

Errors
------

Both backends raise the same two exception types, whichever is active:

=======================  =====================================================
Exception                Raised when
=======================  =====================================================
``HTTPConnectionError``  The request itself failed (network/CORS/DNS, etc.)
``HTTPResponseError``    ``response.raise_for_status()`` sees a 4xx/5xx status
=======================  =====================================================
