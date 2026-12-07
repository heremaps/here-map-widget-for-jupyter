Map
===

``Map`` is the main widget class. It renders an interactive HERE map using the
HERE Maps API for JavaScript.

Example
-------

.. code-block:: python

    from IPython.display import display
    from here_map_widget import Map

    m = Map(
        center=(52.5200, 13.4050),
        zoom=12,
        height="500px",
    )
    display(m)

.. image:: ../../../docs/images/map.jpg
   :alt: The map of the example: Berlin at zoom 12 on the default HERE basemap, with the zoom buttons, the
         basemap switcher, the fullscreen button and the scale bar
   :width: 50%

No key is written in the code: the map reads it from ``credentials.properties`` or ``HERE_API_KEY``, see
:doc:`credentials`.
Leave out both ``center`` and ``zoom`` and the map fits the whole world instead of using their own plain defaults
— see the class docstring's ``Notes`` below for the exact range and how to opt out.

.. autoclass:: here_map_widget.map.Map
   :members:
   :undoc-members:
   :show-inheritance:
   :inherited-members: AnyWidget, DOMWidget, Widget, LoggingHasTraits, HasTraits, HasDescriptors
   :exclude-members: comm, log, model_id, send

Custom vector style at load time
---------------------------------

Use ``style=...`` to load a custom HERE vector basemap style at map creation
time:

.. code-block:: python

 from here_map_widget import Map, Style

 m = Map(
     center=(52.51477, 13.39847),
     zoom=13,
     style=Style("https://raw.githubusercontent.com/heremaps/maps-api-for-javascript-examples/refs/heads/master/change-harp-style-at-load/data/night.json"),
 )

``Style(...)`` accepts a HARP style as a URL string, a dict payload, or a JSON string. The YAML styles of the
1.x rendering engine are not supported: the map draws nothing with one, so ``Style`` raises ``ValueError`` for
YAML text and for a URL ending in ``.yaml`` or ``.yml``. Any other URL is passed to the map as it is.

.. autoclass:: here_map_widget.styling.Style
   :members:
   :show-inheritance:

Current limitation: if you switch basemaps through the SDK's built-in
``map_settings_control`` UI (for example to satellite and back to map view), the
SDK restores its own default layer entry and the custom style is not reapplied
automatically.

Layer vs. MapObject
--------------------

The API is intentionally hybrid:

- Use a :doc:`Layer <layer>` for **dataset-backed rendering** — GeoJSON,
  GeoPandas, Shapely, analytical visualization, and large feature sets.
- Use a :doc:`MapObject <objects>` for **live mutable entities** — markers,
  routes, circles, rectangles, and polygons whose traits you expect to mutate
  after adding them.

In practice:

.. code-block:: python

    route = Polyline(points=[...], style={"strokeColor": "blue"})
    m.add_object(route)
    route.points = new_points  # object path: live mutation

.. code-block:: python

    layer = m.add_layer(gdf, style={"strokeColor": "blue"})
    layer.source.data = new_geojson  # layer path: replace/update the dataset

Context menus
-------------

Context-menu entries are declared ahead of time so the HERE SDK can add them
synchronously while opening its menu. The menu opens on a right-click, touch
long-press, or desktop primary-button hold. ``target`` may be ``"map"``,
``"marker"``, ``"circle"``, ``"polyline"``, ``"polygon"``, ``"rectangle"``,
or ``"feature"``; omit it (or use ``"any"``) to match every target. A click
is delivered to Python through ``on_context_menu_action`` with the selected
item id, target metadata, and coordinates.

.. code-block:: python

    m.context_menu = [
        {"id": "center_here", "label": "Center map here", "target": "map"},
        {"id": "remove_circle", "label": "Remove circle", "target": "circle"},
        {"separator": True},
        {"id": "inspect", "label": "Inspect", "target": ["feature", "polygon"]},
    ]

    def handle_context_action(action_id, target, coordinates, **_):
        if action_id == "center_here":
            m.center = coordinates
        elif action_id == "inspect":
            print(target)

    m.on_context_menu_action(handle_context_action)

Use ``long_press_context_menu`` to provide a different menu for a desktop
primary-button hold. It uses the same item schema and callback:

.. code-block:: python

    m.long_press_context_menu = [
        {"id": "inspect_long_press", "label": "Inspect here"},
    ]

Fullscreen
----------

A fullscreen button is rendered on every map, in the corner set by
``fullscreen_position``; ``fullscreen_control=False`` hides it. There's no Python
API to *trigger* fullscreen — browsers only allow ``requestFullscreen()`` from
within a real click, so it isn't something a ``Map`` method could do.

Camera
------

``heading`` and ``tilt`` control the map's 3D camera, on top of
``center``/``zoom``. They're synced both ways: setting them from Python moves the
camera, and rotating/tilting the map interactively (or via touch gestures) updates
them back.

.. image:: ../../../docs/images/camera_heading_tilt.jpg
   :alt: The 3D buildings of Strasbourg seen at headings 0, 90, 180 and 270 with a tilt of 45, then at tilts 0, 20, 40
         and 60 with a heading of 0
   :width: 100%

The buildings of the Grande Île of Strasbourg, from the HERE Map Content example
(``examples/here_map_content/buildings.ipynb``), at zoom 16.5: the first row turns the map, the second tilts it.

.. code-block:: python

    m.heading = 45  # face north-east
    m.tilt = 60  # look at the map from an angle instead of straight down

``bounds`` is the area the map shows, ``[[south, west], [north, east]]``, set by the view after it is drawn and each
time the camera stops moving; it is empty until a view has drawn the map. It reports the view and does not control it:
assigning it from Python moves nothing. To show an area, call ``fit_bounds(((south, west), (north, east)))``.

``heading`` is a compass heading: the direction at the top of the map, 0 for north up (the default), 90 for east up.
(The HERE Maps API for JavaScript counts it half a turn away, its 0 being south up; the widget converts.)

A tilted map needs some height. With SDK 3.2, a tilted map less than about 350 px tall is drawn with the coarsest
tiles only, which looks empty at street level: at 200 px no tilt draws, at 260 px tilts of 50° and more do not, from
350 px all tilts up to 60° do. The default height, ``600px``, is enough.

Basemap styles and overlay layers
---------------------------------

``basemap_style`` and ``add_layer``/``overlay_layers`` accept any dotted path into
the HERE Maps API for JavaScript's ``createDefaultLayers()`` result. See :doc:`default_layer_names` for
the full, described list via ``DefaultLayerNames.describe()``. Common base styles:

- ``"vector.normal.map"`` — vector street map (default)
- ``"vector.normal.topo"`` — vector topographic map
- ``"raster.normal.map"`` — raster street map
- ``"raster.satellite.map"`` — satellite imagery, with labels
- ``"hybrid.day.raster"`` — satellite imagery, tuned for pairing with a vector overlay

Some layers are overlays, not base styles, and only make sense via ``add_layer``:

.. code-block:: python

    m.basemap_style = "hybrid.day.raster"
    m.add_layer("hybrid.day.vector")  # roads and place labels on top of the imagery

``min_zoom`` (default ``1.0``) is enforced on every base and overlay layer, to
avoid the map showing several copies of the Earth side by side when zoomed out.
Requesting a lower ``zoom`` snaps back up to ``min_zoom``, synced back to
Python like any other interactive zoom change:

.. code-block:: python

    m.min_zoom = 0  # allow zooming all the way out, world repetition and all
    m.min_zoom = 5  # or restrict it further than the default

External basemaps: ``basemap``
-------------------------------

``basemap`` replaces ``basemap_style`` as the base layer with an external
raster tile source, for example OpenStreetMap via
`xyzservices <https://xyzservices.readthedocs.io/>`_ (mirroring 1.x's
``Map(basemap=basemaps.OpenStreetMap.Mapnik)``):

.. code-block:: python

    import xyzservices.providers as xyz

    m = Map(basemap=xyz.OpenStreetMap.Mapnik)

A plain ``{x}``/``{y}``/``{z}`` URL template string works too, for a tile
source ``xyzservices`` doesn't have a built-in entry for — though with no
attribution or zoom limits attached:

.. code-block:: python

    m.basemap = "https://tile.opentopomap.org/{z}/{x}/{y}.png"

Pass a dict instead of a bare string to attach those:

.. code-block:: python

    m.basemap = {
        "url": "https://tile.opentopomap.org/{z}/{x}/{y}.png",
        "attribution": "Map data: © OpenStreetMap contributors, SRTM | Map style: © OpenTopoMap (CC-BY-SA)",
        "min_zoom": 1,
        "max_zoom": 19,
    }

Only ``"url"`` is required; ``min_zoom``/``max_zoom``/``attribution`` default
to ``1``/``19``/``""``. ``xyzservices`` is never imported by this package —
``basemap`` duck-types on ``build_url()``/``get()`` instead, so any object
implementing that same informal interface works, not just
``xyzservices.TileProvider``. Assign ``""`` (not ``None``) to fall back to
``basemap_style`` again after construction — see ``Map.basemap``'s docstring
for why ``None`` doesn't work there.

Japan data: ``basemap_style="tko.normal.day"``
------------------------------------------------

The HERE Vector Tile API serves two data variants: ``"base"`` (the
default — comprehensive coverage for most countries, but only basic Japan
data) and ``"core"`` (``"base"`` plus detailed Japan streets/POIs). Every
``basemap_style`` value above resolves to ``"base"`` data. One value is
special-cased to get ``"core"`` data instead:

.. code-block:: python

    m = Map(center=(35.68026, 139.76744), zoom=16, basemap_style="tko.normal.day")  # Tokyo, with Japan detail

.. image:: ../../../docs/images/docs_map_tokyo.jpg
   :alt: Tokyo Station on the tko.normal.day style, with Japanese labels
   :width: 50%

Getting ``"core"`` data means bypassing the SDK's own default-layers helper
for a hand-built vector tile pipeline instead
(``platform.getOMVService({path: "v2/vectortiles/core/mc"})``). That pipeline
is only confirmed to work paired with this one specific
Japan-focused style, so ``"tko.normal.day"`` is not a ``createDefaultLayers()``
path like every other ``basemap_style`` value — it's listed separately, in
:doc:`default_layer_names`'s ``DefaultLayerNames.SPECIAL`` rather than
``describe()``'s catalog — and pairing ``"core"`` data with a different style
is unverified and not currently supported.

Saving an image: ``to_png``
----------------------------

``to_png()`` asks a view of the map for a PNG of what it shows now, made in
the browser by the HERE Maps API for JavaScript, at the size of the view and
with the copyright line. ``controls=True`` includes the map's controls.

The view answers once the cell that called ``to_png`` has finished, because
the kernel reads the answer only then: the image is not returned, it is
written to ``filename``, kept in ``last_png`` and passed to ``callback``, for
a later cell to use.

.. code-block:: python

    m = Map(center=(52.52, 13.405), zoom=14)
    m  # show the map first

.. code-block:: python

    m.to_png("map.png")

.. code-block:: python

    from IPython.display import Image

    Image(m.last_png)

``to_png`` raises ``RuntimeError`` when no view of the map has been shown.
When the browser refuses to read the map's canvas (for example for tiles
from a server that sends no CORS header), the view answers with that error,
reported as a ``UserWarning``. An external ``basemap`` such as
``xyzservices.providers.OpenStreetMap.Mapnik`` is captured.

Exporting a standalone page: ``to_html``
------------------------------------------

``to_html()`` returns the current map state as a self-contained HTML
string — no Python/anywidget/Jupyter runtime needed to view it, just a
browser. It reuses the exact same frontend code the live widget runs, so
the exported page stays fully interactive (pan/zoom/tilt/heading, marker
clicks/drag, popups) — it's a snapshot, though: later changes back in
Python don't update a file already written.

.. code-block:: python

    page = m.to_html("map.html", title="My Map")

Pass ``filename`` to also write the HTML to disk. In a browser runtime
(JupyterLite/Pyodide), a relative ``filename`` is written under ``/drive``
— the mount point JupyterLite's own file browser reads from, unlike the
kernel's plain working directory, which isn't visible there; pass an
absolute path instead to opt out of that rewrite.

The exported page opens at the last ``fit_bounds()`` (and so at what
``auto_fit=True`` fitted), sized to the page's own map. A ``center`` or
``zoom`` set after the fit wins over it, and so does a ``fly_to()``: the
page then opens at the map's ``center`` and ``zoom``.

The API key is never embedded
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``api_key`` is excluded from the exported file — unlike everything else
the map holds, it's a credential, and this HTML is meant to be saved to a
file that could plausibly be published, committed, or shared. The
exported page instead reads its key from ``?apiKey=...`` on its own URL
at load time (works for a local ``file://`` path too), the same way any
static site hands a client-side API key to the browser.

With no key given this way, the exported page shows the same "waiting for
an API key…" notice a live ``Map()`` with no key does — which also
accepts a dropped/selected ``credentials.properties`` file directly, for
viewers with no URL to edit (e.g. JupyterLite's own embedded HTML
preview). Either way, the key only ever lives in that one page's own
memory for as long as it's open — it's never written back to the file on
disk.

A map on an external ``basemap`` can be drawn without an API key
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

With ``basemap`` set to a non-HERE tile source (see "External basemaps" above), a map
that has no key is still drawn, live or exported, without the "waiting for an API key"
notice:

.. code-block:: python

    import xyzservices.providers as xyz

    m = Map(basemap=xyz.OpenStreetMap.Mapnik)
    m.to_html("map.html")  # opens directly, no ?apiKey=... needed

Two things stay the same:

- **The key is still looked up.** ``Map()`` reads a key from a credentials file or an
  environment variable (see :doc:`credentials`) whatever the basemap, and passing
  ``api_key=""`` does not change that: an empty value is treated as "not given". When
  a key is found, the map has it; it is only not needed for the tiles.
- **The page still uses HERE's servers.** The widget draws with the HERE Maps API for
  JavaScript, which the page loads from ``js.api.here.com``; the tiles come from the
  tile server of the basemap (``tile.openstreetmap.org`` for the example above). The
  map is not drawn offline.
