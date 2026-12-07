Credentials
===========

A map needs a HERE API key. The widget reads it, and the platform credentials the HERE Map Content examples use, from
a credentials file or from environment variables, so that no credential is written in a notebook:

.. code-block:: python

    from here_map_widget import Map

    m = Map(center=(52.52, 13.405), zoom=12)  # the key comes from the credentials file
    m

.. warning::
   Do not write a key or a secret in code, for example as ``Map(api_key="...")``. A notebook is shared, committed and
   exported with its code and its outputs, and the credential goes with it. Keep credentials in the file or the
   environment variables below, and keep that file out of version control.

The credentials file
--------------------

The file holds one ``key=value`` pair per line; give the ones you have:

.. code-block:: text

    here.api.key=YOUR_API_KEY
    here.access.key.id=YOUR_ACCESS_KEY_ID
    here.access.key.secret=YOUR_ACCESS_KEY_SECRET
    here.token.endpoint.url=https://account.api.here.com/oauth2/token

``here.api.key`` is all a map needs. The other three come from a HERE platform app and are used only for the platform
APIs, such as HERE Map Content in the ``examples/here_map_content/`` notebooks; without
``here.token.endpoint.url``, the endpoint above is used. A value left as ``...``, as in the template
``examples/credentials.properties.txt``, counts as no value.

The file is named ``credentials.properties`` (``credentials.properties.txt`` and ``.credentials.properties`` are read
too) and is looked for in these folders, in this order:

- ``/drive``, in JupyterLite;
- the folder the notebook runs in;
- your home directory;
- ``~/.here/``, which keeps the file out of every project (the usual place);
- the two parent folders of the folder the notebook runs in.

In a project folder, add the file name to ``.gitignore``.

Environment variables
---------------------

Without a file, the API key comes from ``HERE_API_KEY`` (``API_KEY`` and ``LS_API_KEY`` are read too), and the OAuth
credentials from ``HERE_ACCESS_KEY_ID`` and ``HERE_ACCESS_KEY_SECRET``. Set them before Jupyter starts: a kernel does
not see a variable set after.

Which values are used
---------------------

The API key and the OAuth credentials are looked up separately:

- **API key** (``api_key``, what ``Map`` uses): the first file with a real ``here.api.key``; without one, the first
  set of ``HERE_API_KEY``, ``API_KEY`` and ``LS_API_KEY``, in that order.
- **OAuth credentials** (``token`` / ``atoken``, for the platform APIs): the first file with a real
  ``here.access.key.id`` and ``here.access.key.secret``, a value missing from that file being taken from
  ``HERE_ACCESS_KEY_ID`` or ``HERE_ACCESS_KEY_SECRET``; without such a file, those two variables. They never give an
  API key.

In the page address
-------------------

A map that found no key takes the one in the address of the page it is shown in, as ``?apiKey=<key>`` (or
``&apiKey=<key>`` after other parameters), for example ``http://localhost:8888/lab/tree/demo.ipynb?apiKey=<key>`` in
JupyterLab, the address of a marimo app, or that of a page written by ``Map.to_html()``. The key then reaches Python
as ``Map.api_key``, as when a credentials file is dropped on the map; Python sees it once the cell that is running has
finished. A map that has a key keeps it. The address is kept in the browser's history, so prefer this for your own
pages, not for links you share.

In JupyterLite
--------------

The files are those of the browser: put ``credentials.properties`` in the file browser, where it is read from
``/drive``. A map that is waiting for a key also takes the file clicked or dropped on it, or the key in the page
address (see above): ``.../lab/index.html?path=demo.ipynb&apiKey=<key>``, with the Pyodide and the xeus-python
kernels. JupyterLite drops ``path=`` from the address once the notebook is open and keeps ``apiKey=``, so a map
created later in the same tab takes the key too.

``CredentialsLoader`` is a small widget for the same thing in a notebook: a drop zone that takes a
``credentials.properties`` file, dropped on it or picked with a click. The file is read in the browser and kept in its
storage; its values reach Python as ``active_config``, a dict with the same four keys as the file:

.. code-block:: python

    from here_map_widget import CredentialsLoader

    loader = CredentialsLoader()
    loader  # drop or pick the file on it

    # in a later cell, once the file is given
    loader.active_config["here.api.key"] is not None

A file is taken when it has an API key, with or without the OAuth values; ``active_config`` stays empty, and the drop
zone flashes red, for any other file. ``apply_active_config(loader.active_config)`` of a ``Credentials`` makes
those values the ones it uses.

.. autoclass:: here_map_widget.CredentialsLoader

The Credentials class
---------------------

``Credentials`` is the class that does this lookup. ``Map`` uses it by itself; construct one only to check what was
found:

.. code-block:: python

    from here_map_widget import Credentials

    Credentials().api_key is not None  # True when a key was found; do not print the key itself

.. autoclass:: here_map_widget.auth.Credentials
   :members:
   :undoc-members:
   :show-inheritance:
