# Contributing to HERE Map Widget for Jupyter

Thank you for taking the time to contribute.

The following is a set of guidelines for contributing to this package.
These are mostly guidelines, not rules. Use your best judgement and feel free to propose
changes to this document in a pull request.

Where things are, the size rules and how to check a change are in [`AGENTS.md`](AGENTS.md). It is written for
coding agents as well as for people.

## Git hooks

`notebooks/credentials.properties.txt` is tracked as a template and must only ever
contain placeholder (`...`) values — never a real API key/secret. Enable the
repo's git hooks once per clone to have this checked automatically before every
commit:

```bash
git config core.hooksPath .githooks
```

CI also runs this same check (see `scripts/check_credentials_placeholder.sh`) as
a backstop for commits made without the hook enabled.

## Coding Guidelines

### Lint your code contributions as per [pep8 guidelines](https://www.python.org/dev/peps/pep-0008/).

This project uses [ruff](https://docs.astral.sh/ruff/) for formatting, linting, and import sorting.

Autoformat code:

```bash
ruff format src tests scripts
```

Check for linting errors:

```bash
ruff check src tests scripts
```

Make sure `ruff` is installed beforehand, e.g. via `pip install -e '.[dev]'`.

### Run the test suite

```bash
pytest
```

This runs both the Python tests (`tests/test_map.py` etc.) *and* the plain
node scripts under `tests/js/*.test.mjs` that test `here_map_logic.js`'s pure
helpers — `tests/test_js_suites.py` discovers and runs each one as a
subprocess, failing the pytest test if the node script exits non-zero.
There's no separate `npm test`/`node tests/js/...` step to remember: `pytest`
alone runs everything. (It skips the JS suites gracefully if `node` isn't on
`PATH`.)

## Design Philosophy: Objects vs. Layers

This widget follows HERE's native JavaScript API philosophy: **direct support for
both objects and layers, each solving a different problem.**

### Objects: Interactive Entity Model

Use `map.add_marker(marker)`, `map.add_polyline(polyline)`, `map.add_polygon(polygon)`,
etc. for:

- Interactive editing and manipulation (dragging, resizing, coordinate updates)
- Individual identity and event handling (click, hover, context menu)
- Mutable state (`marker.location = new_location`)
- Lifecycle tracking (remove, show, hide, group membership)

**Why:** Objects have identity. A marker has a persistent identity across 
edits. A collection of waypoints should be individually manipulatable. These
are fundamentally interactive entities, not just data visualizations.

Examples: route waypoints, draggable customer locations, selected points,
user-drawn annotations, interactive overlays.

### Layers: Data-Driven Rendering

Use `map.add_layer(gdf)`, `map.add_layer(geojson)` for:

- Large datasets (hundreds to millions of features)
- Statistical/analytical visualization (heatmaps, choropleths, proportional symbols)
- Data that changes as a unit (replace the whole dataset, not edit individual features)
- Style-driven rendering (style changes apply without data mutations)
- Vector tiles and raster overlays

**Why:** Layers scale. HERE's JS SDK treats layers as a separate rendering
pipeline from objects (vector tiles ≠ markers ≠ DOM markers). A dataset-backed
layer with 100k features is fundamentally different from a collection of 100k
individually-mutable marker objects — different rendering costs, interaction patterns,
and use cases.

Examples: census tracts choropleth, weather radar overlay, 100k GPS traces
from a tracking dataset, HERE traffic flow layer, building footprints.

### Decision Rule

- **Is this a small, persistent, mutable entity with identity?** → Use an object
  (`add_marker`, `add_polyline`, `add_polygon`).
- **Is this a dataset-driven visualization?** → Use a layer (`add_layer`).

The distinction mirrors HERE's own platform architecture: separate rendering
pipelines for objects and layers because they serve fundamentally different
interaction patterns and scale characteristics.

## Notebooks

Example notebooks are provided in [/examples](./examples).

## Edit documentation

Source of documentaion is available in [/docs](./docs).

Following command builds documentation

```bash
sphinx-build -b html docs/source docs/build/html
```

## Signing each Commit

When you file a pull request, we ask that you sign off the
[Developer Certificate of Origin](https://developercertificate.org/) (DCO) in each commit.
Any Pull Request with commits that are not signed off will be rejected by the
[DCO check](https://probot.github.io/apps/dco/).

A DCO is a lightweight way to confirm that a contributor wrote or otherwise has the right
to submit code or documentation to a project. Simply add `Signed-off-by` as shown in the example below
to indicate that you agree with the DCO.

The git flag `-s` can be used to sign a commit:

```bash
git commit -s -m 'README.md: Fix minor spelling mistake'
```

The result is a signed commit message:

```
README.md: Fix minor spelling mistake

Signed-off-by: John Doe <john.doe@example.com>
```

## Test with Playwright

```bash
playwright install
```