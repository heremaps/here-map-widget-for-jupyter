# AGENTS.md

For people and coding agents working in this repository. It says where things are, what the size rules are, and how to
check a change. `CONTRIBUTING.md` has the design philosophy (objects and layers) and the lint setup; this file does not
repeat them.

## What this is

`here_map_widget` is an [anywidget](https://anywidget.dev/) for Jupyter: a Python `Map` (traitlets, synced to the
browser) and a JavaScript frontend that draws it with the HERE Maps API for JavaScript. It also runs in JupyterLite
(xeus-python and Pyodide), where there is no server kernel.

## Rules

Small units are the point: a unit that fits in a reader's head (or an agent's context) can be changed safely.

| What | Limit |
|---|---|
| A module (Python or JavaScript) | 400 source lines |
| A function | 60 source lines |
| A JavaScript `setupX` function (the container of one feature) | 200 source lines, and each function inside it 60 |
| Arguments of a function | 7 |
| Complexity of a function | 10 |

Source lines are the lines that are not blank and not only a comment (a function: from its signature to its end,
without its docstring).

Before you push, run `python scripts/function_sizes.py --strict` for the functions and `ruff` for the arguments and
the complexity:

```bash
ruff check src --select C901,PLR0911,PLR0912,PLR0913,PLR0915 \
  --config 'lint.mccabe.max-complexity=10' --config 'lint.pylint.max-args=7'
```

When a module is over its limit, split it in its own commit first, with no other change, so that the move is easy to
review. A new feature gets a new file, not more lines in a big one.

Public methods take what is common as arguments and the rest as an options object (`add_layer(..., options=LayerOptions(...))`),
which is how `add_geojson`, `add_vector` and `add_layer` stay under the argument limit.

## Python modules (`src/here_map_widget/`)

| File | What it holds |
|---|---|
| `map.py` | `Map`: the synced traits and the public docstrings. It is built from the feature classes below. |
| `_objects.py` | `ObjectsFeature`: add, update and remove markers, shapes and groups. |
| `_vector.py` | `VectorFeature`: `add_geojson`, `add_vector`, `add_layer`. |
| `_layer_state.py` | `LayerStateFeature`: layers, providers and controls, and pushing them to the frontend. |
| `_view.py` | `ViewFeature`: center, bounds, flying, auto-fit, HTML export. |
| `_events.py` | `EventsFeature`: the callbacks for interaction and context-menu events. |
| `_assets.py` | The frontend text (the JavaScript files joined in order) and the CSS, read once at import. |
| `_geometry.py`, `_serialize.py` | Stateless helpers: latitude/longitude arithmetic, the dict a map object becomes. |
| `objects.py` | The map object classes: `Marker`, `Polyline`, `Polygon`, `Rectangle`, `Circle`, ... |
| `layers.py`, `heatmap.py` | `Layer`, `IML`, `MarkerCluster`, `Overlay`, `WidgetControl`; `Heatmap`. |
| `styling.py` | `LayerOptions`, `build_color_stops`, `Choropleth`, the style helpers. |
| `auth.py`, `credentials.py` | API key and OAuth token resolution; the credentials file loader widget. |
| `lite.py`, `http.py`, `contrib.py` | The HTTP session for browsers, its choice at runtime, the GeoPandas/Shapely interop. |
| `basemap.py`, `configs.py`, `export_html.py`, `measurement.py`, `geojson_utils.py` | External basemaps, constants, the standalone page, the measurement workflow, GeoJSON position helpers. |

`Map` is a set of feature classes, not one big class: each feature declares, as class-level annotations, the names it
uses from the others, and `tests/test_feature_contracts.py` fails when a feature uses something it did not declare.
When you add a method to a feature, declare what it needs; do not reach into another feature silently.

## JavaScript (`src/here_map_widget/js/`)

There is no bundler. The files are plain scripts that `_assets.py` joins, in this order, into one module that the
browser loads:

1. `here_map_logic_core.js`, `here_map_logic_geo.js`, `here_map_logic_style.js` (pure helpers, no DOM) and
   `here_map_logic.js` (puts them on `globalThis.hereMapLogic`), then `credentials_loader_logic.js`.
2. One file per feature, listed in `_FEATURE_PARTS`: `here_map_markers.js`, `_shapes`, `_data_layers`, `_heatmap`,
   `_clusters_iml`, `_overlays`, `_view`, `_events`, `_controls`, `_basemap`, `_sdk`. Each defines one
   `setupX({ H, map, model, logic, ... })` that returns what the rest needs (`sync`, `dispose`, ...).
3. `here_map.mjs`: `buildMap` creates the map and calls the `setupX` functions; `render` is the entry point.

Rules that come from the files sharing one scope:

- A name must be unique across all the files. A feature file reads `logic` only inside functions: `logic` is declared
  in `here_map.mjs`, after the feature files, so at the top of a feature file use `globalThis.hereMapLogic`.
- A new feature file goes in `_FEATURE_PARTS` (`tests/test_assets.py` fails if it is on disk and not listed).
- The logic files are also loaded by node for the tests, so they use no ES module syntax.

## Checking a change

```bash
pip install -e '.[dev,docs,lab,contrib]'                   # once, as in README.md and getting_started.rst
ruff format src tests scripts && ruff check src tests scripts
pytest --ignore=tests/browser        # Python tests, and the node tests (tests/js, tests/test_js_features.py)
npm run test:js                      # the node tests alone
python scripts/function_sizes.py --strict   # the functions over the limit (exits 1 if any)
sphinx-build -b html docs/source docs/build/html
```

Browser tests (Playwright, a real JupyterLab; they need a real API key in `examples/credentials.properties.txt`, see
`tests/browser/README.md`):

```bash
pytest tests/browser -m "not example_notebooks"           # a few minutes
pytest tests/browser/test_example_notebooks_playwright.py -n 2   # every example notebook, about 12 minutes
scripts/lite-build.sh && pytest tests/browser/test_lite_notebooks_playwright.py -n 2   # the same on the JupyterLite sites
```

What a change to the frontend needs:

- A **node test** with a fake SDK in `tests/test_js_features.py`: it runs one feature file against a fake `H` and checks
  what it did. Fast, and it fails when a function is moved or broken.
- A **browser test** when the behavior is what the user sees (a map drawn, a drag, a tooltip): the node test cannot
  tell that the SDK accepts what the code gives it.
- A **mutation check**: break the code on purpose (comment out the call you are testing) and see the test fail. A test
  that cannot fail proves nothing. Say in the merge request that you did it.

Say what you did not check. "Tests pass" is not the same as "I looked at the map".

## Things that go wrong

- A notebook that fails in JupyterLite and not in JupyterLab: a browser kernel has no filesystem like yours, no
  credentials file (the key comes from `?apiKey=` or a dropped file), and a cross-origin request needs a CORS header.
  `tests/browser/test_lite_notebooks_playwright.py` shows each of these.
- `examples/` is copied into the JupyterLite sites when they are built: rebuild after changing a notebook.
- A Playwright `route` does not see requests the JupyterLite service worker answers.
- `ruff format` reflows long lines in the tests that hold JavaScript in Python strings; run it before committing.

## Credentials and the public copy

- Never commit a real key or secret. `examples/credentials.properties.txt` holds placeholders only; enable the hook
  once with `git config core.hooksPath .githooks` (see `CONTRIBUTING.md`).
- Do not put a person's name in a file, commit message or merge request.
- Do not write test data or API examples from memory: run them first.
