# Browser Tests for HERE Map Widget for Jupyter

Browser-driven integration tests using Playwright and pytest for testing widget behavior in live JupyterLab.

## Directory Structure

```
tests/browser/
├── conftest.py                      # Fixtures: jupyter_lab_server, jupyter_lab_page
├── test_basemaps_playwright.py      # Demo smoke tests (examples/ notebooks)
├── test_properties_sync.py          # Property sync (with semantic markers TODO)
├── test_behavioral_anywidgets.py    # Comprehensive behavioral tests
├── test_example_notebooks_playwright.py  # Runs every notebook of examples/ (slow, marker example_notebooks)
├── test_lite_notebooks_playwright.py     # The same on the JupyterLite sites (slow, built sites needed)
├── test_marimo_playwright.py        # The map in a marimo app (marimo run), see 1d
├── marimo/map_app.py                # The marimo app of test_marimo_playwright.py
└── README.md                        # This file

tests/browser/notebooks/
├── properties_sync.ipynb            # Test property binding
├── multiple_views.ipynb             # Test same model in multiple views
├── sizing.ipynb                     # Test width/height properties
└── events.ipynb                     # Test event handling
```

## Test Categories

### 1. Demo Smoke Tests (`test_basemaps_playwright.py`)

High-level regression tests using actual example notebooks from `examples/`:
- `test_basemaps_demo_runs` - Verify basemaps.ipynb executes without errors
- `test_camera_controls_demo_runs` - Verify camera_controls.ipynb executes

**Run with:**
```bash
pytest tests/browser/test_basemaps_playwright.py -v
```

### 1b. Every example notebook (`test_example_notebooks_playwright.py`)

Opens each notebook of `examples/` in JupyterLab, runs it with Run All, saves it, and checks the saved file: every
code cell ran and none has an error output; a notebook that makes a map must also show a ready map; the page must not
have logged a script error. It takes about 12 minutes with two workers (the Overture notebook alone takes 8).

```bash
pytest tests/browser/test_example_notebooks_playwright.py -n 2          # all of them
pytest tests/browser -m "not example_notebooks"                        # everything but them
pytest tests/browser/test_example_notebooks_playwright.py -k heatmap   # one
```

`NOT_RUN` in the test file lists the notebooks that cannot run, each with its reason. A notebook with no code to run
(only markdown, or code that is all commented out) is skipped.

### 1c. Every example notebook on the JupyterLite sites (`test_lite_notebooks_playwright.py`)

The same check on the xeus-python and Pyodide sites, in the browser with no server kernel. It runs the notebooks of the
built sites, so build them first (`scripts/lite-build.sh`, or `scripts/xeus.sh` and `scripts/pyodide.sh --keep`); a site
that is not in `workspace/public` (or `HERE_MAP_LITE_DIR`) is skipped. The test serves the site itself, reads the
notebook back through `window.jupyterapp`, and gives the kernel the API key of your credentials file through its
environment, never through a URL or a notebook. About 19 minutes for both sites with two workers.

```bash
pytest tests/browser/test_lite_notebooks_playwright.py -n 2
pytest tests/browser/test_lite_notebooks_playwright.py -k "heatmap and pyodide"
```

### 1d. marimo (`test_marimo_playwright.py`)

Starts `marimo run tests/browser/marimo/map_app.py` on a free port of `127.0.0.1`, with the key the JupyterLab tests
use, and drives the app's UI elements: their cells change the zoom and the center, and add and remove a marker, a
GeoJSON square and a heatmap. What the browser shows is read from the SDK's `H.Map` and from the pixels of the map; a
pan must reach Python. marimo draws each widget inside a shadow root, and the first test checks that the SDK's controls
are styled there. It needs `marimo` (the `lab` extra) and is skipped without it. Offline, the marimo server gets the
guard of the offline kernel. Edit mode (`marimo edit`) is not covered: it opens with its cells not run.

```bash
pytest tests/browser/test_marimo_playwright.py
```

### 2. Behavioral Tests (`test_behavioral_anywidgets.py`)

Purpose-built tests for specific widget features using simplified test notebooks:
- **Property Sync** - Python trait changes propagate to JavaScript
- **Multiple Views** - Same model can be displayed multiple ways, all stay in sync
- **Widget Sizing** - Width/height properties apply correctly
- **Event Handling** - Map events are captured and handled
- **Offline Mode** - Tests work with mocked network (no HERE API calls)

**Run with:**
```bash
# Single worker (default)
pytest tests/browser/test_behavioral_anywidgets.py -v

# Parallel execution (4+ workers)
pytest tests/browser/test_behavioral_anywidgets.py -n auto

# Verbose output
pytest tests/browser/test_behavioral_anywidgets.py -vv -s
```

### 3. Integration Tests (`test_properties_sync.py`)

Scaffolding for advanced property synchronization testing (semantic markers not yet added to widget).

## Running Tests

### Prerequisites

```bash
pip install pytest pytest-playwright pytest-xdist
playwright install chromium
```

### Basic Usage

```bash
# Run all browser tests
pytest tests/browser -v

# Run specific test file
pytest tests/browser/test_behavioral_anywidgets.py -v

# Run specific test class
pytest tests/browser/test_behavioral_anywidgets.py::TestPropertySync -v

# Run specific test
pytest tests/browser/test_behavioral_anywidgets.py::TestPropertySync::test_basestyle_property_updates_dom -v
```

### Parallel Execution with pytest-xdist

pytest-xdist automatically distributes tests across multiple workers. Each worker gets its own browser page, but they all connect to the same JupyterLab server.

```bash
# Auto-detect CPU count and run in parallel
pytest tests/browser -n auto

# Run with specific number of workers
pytest tests/browser -n 4

# Show which worker ran which test
pytest tests/browser -n auto -v
```

**Why parallel execution works:**
- `jupyter_lab_server` = session-scoped (one instance)
- `jupyter_lab_page` = function-scoped (new browser page per test)
- Workers share the server, each gets own page

### Offline mode

`BROWSER_TEST_MODE=offline` runs the browser tests with no network beyond `127.0.0.1` and no API key. It needs a cache
of the HERE SDK files, their style assets and what test notebooks download, recorded once by a run with network
and a key:

```bash
# Once, online: saves what the pages load from outside, but map tiles (no API key is written to the cache)
BROWSER_TEST_MODE=record pytest tests/browser -m "not example_notebooks"

# Then, offline
BROWSER_TEST_MODE=offline pytest tests/browser
```

The cache holds HERE files and stays out of the repository: `HERE_MAP_OFFLINE_CACHE`, or
`~/.cache/here-map-widget/offline` by default.

In offline mode (`offline_network.py`):

- recorded requests (the SDK, its style, test downloads) are answered from the cache;
- HERE map tiles (`vector.hereapi.com`, `maps.hereapi.com`) are empty: maps build and become ready, with no basemap;
- the kernel gets the key `offline-test-key`;
- tests marked `online` (they check HERE's own tiles) and `example_notebooks` are skipped;
- any other request outside `127.0.0.1` is aborted, and the test fails at teardown with the list of those URLs;
- the kernel may reach only the machine itself: `offline_kernel/sitecustomize.py`, on its `PYTHONPATH` in this mode
  only, refuses a connection or a name lookup for another host (`ConnectionRefusedError`) and lists it, and the test
  fails at teardown with `kernel: <host>:<port>`. A test that expects such a request takes it with
  `jupyter_lab_page.take_kernel_requests()`. ZeroMQ, in C, and the JupyterLab server are not guarded.

A test can still serve its own hosts with `page.route` (as the tile layer and external basemap tests do for
`*.example.test`): Playwright runs the route registered last first.

### CI pipeline examples

**Offline (no credentials, no network):**
```bash
BROWSER_TEST_MODE=offline pytest tests/browser -n auto --tb=short
```

**Full integration tests (credentials required):**
```bash
# Run all tests with real network access
pytest tests/browser -v
```

## JupyterLabPage Helper API

All tests use the `JupyterLabPage` fixture, which wraps Playwright's Page with JupyterLab-specific operations:

```python
def test_example(jupyter_lab_page):
    lab = jupyter_lab_page

    # Open a notebook
    lab.open_notebook("examples/basemaps.ipynb")

    # Select kernel if prompted
    lab.select_kernel(lab.kernel_display_name)

    # Execute all cells
    lab.run_all_cells()

    # Or run specific cell
    lab.run_cell(0)

    # Wait for kernel to become idle
    lab.wait_for_idle()

    # Get cell as Playwright Locator
    cell = lab.get_cell(0)
    map_container = cell.locator(".here-map-container")

    # Wait for output element
    lab.wait_for_cell_output_selector(0, ".here-map-container")

    # Use Playwright expect() for assertions (auto-waits)
    from playwright.sync_api import expect

    expect(map_container).to_be_visible(timeout=30_000)

    # Check for errors
    errors = lab.get_page_errors(filter_known=True)
    console_errors = lab.get_console_errors(filter_here_map=True)
    assert not errors
    assert not console_errors
```

## Future Enhancements

### Event Recording

Use pytest-recording to record/replay network interactions for faster CI:

```bash
# Record mode (real network, saves cassettes)
pytest tests/browser --record-mode=once

# Playback mode (offline, uses cassettes)
pytest tests/browser --record-mode=none
```

## Troubleshooting

### Test hangs on "wait_for_idle"

The kernel idle detection looks for "idle" in kernel status indicators. If it's timing out:
- Check that kernel is actually installed (`jupyter kernelspec list`)
- Run with `--headed` to see what's happening: `pytest tests/browser -v --headed`
- Use `--slowmo=500` to slow down execution for debugging

### "Cannot find notebook" errors

Notebooks are resolved relative to JupyterLab's root directory (repo root). Verify paths:
```bash
# These paths are correct:
lab.open_notebook("examples/basemaps.ipynb")
lab.open_notebook("tests/browser/notebooks/properties_sync.ipynb")
```

### Playwright browser not found

```bash
# Install Chromium
playwright install chromium

# Or install all browsers
playwright install
```

## Performance Tips

- Use offline mode (`BROWSER_TEST_MODE=offline`) for faster tests
- Run in parallel with pytest-xdist: `pytest tests/browser -n auto`
- Use `--headed=False` (default) for headless testing (faster)
- Use specific test selectors instead of running full suite during development
- Set shorter timeouts for CI where network is reliable: `timeout=5000` vs `timeout=30000`

## References

- [Playwright Python Documentation](https://playwright.dev/python/)
- [pytest-playwright Plugin](https://github.com/Microsoft/pytest-playwright)
- [pytest-xdist Documentation](https://pytest-xdist.readthedocs.io/)
- JupyterLabPage API: See `tests/browser/conftest.py`
