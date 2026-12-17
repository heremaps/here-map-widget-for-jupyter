###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Every notebook of ``examples/`` runs top to bottom on the JupyterLite sites, in the browser, with no server kernel.

The sites are built by ``scripts/lite-build.sh`` (or ``scripts/xeus.sh`` and ``scripts/pyodide.sh`` alone) into
``workspace/public/xeus`` and ``workspace/public/pyodide``; point ``HERE_MAP_LITE_DIR`` at another folder holding them.
A site that has not been built is skipped. Building both takes a long time, which is why this is a test of its own,
like ``test_example_notebooks_playwright.py``.

A notebook is opened on the site, run with Run All, and its model is read back through ``window.jupyterapp`` (the site
is served with ``exposeAppInBrowser`` turned on): every code cell ran, none has an error output, a notebook that makes
a map shows a ready map, and the page logged no script error.

The API key never goes into a URL or a notebook. A kernel in the browser does not see the credentials file of the
repository, so it is put in the kernel's environment (``HERE_API_KEY``), as ``Map`` reads it there.
"""

import functools
import http.server
import json
import os
import sys
import threading
from pathlib import Path

import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, expect

from here_map_widget.auth import Credentials

from .conftest import _find_credentials_file
from .test_example_notebooks_playwright import EXAMPLES, NOT_RUN, NOTEBOOKS, _code, _id

REPO = EXAMPLES.parent
SITES = ("xeus", "pyodide")
LITE_DIR = Path(os.environ.get("HERE_MAP_LITE_DIR", REPO / "workspace" / "public"))

RUN_TIMEOUT_S = 600
OPEN_TIMEOUT_MS = 60_000

# Notebooks that do not run on a lite site, with the reason. A key is a path, or ``site:path`` for one site only.
NOT_RUN_LITE = {
    "pyodide:examples/migration/external/from_folium.ipynb": "folium is not available for Pyodide",
    "examples/geopandas_layer.ipynb": "downloads a Natural Earth zip from naciscdn.org, which sends no CORS header",
    "examples/here_map_content/buildings.ipynb": "needs platform OAuth credentials, and the test gives the kernel only an API key",
    "examples/here_map_content/roads.ipynb": "needs platform OAuth credentials, and the test gives the kernel only an API key",
    "examples/here_map_content/buildings_lifted.ipynb": "needs platform OAuth credentials, and the test gives the kernel only an API key",
}

pytestmark = pytest.mark.example_notebooks


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def lite_server():
    handler = functools.partial(_QuietHandler, directory=str(LITE_DIR))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture
def new_lite_page(browser):
    """Give a page in a browser context of its own. A page that loads a site a second time in the same context is
    served by the service worker the first load installed, which a test cannot change what it answers: a fresh
    context is how a test starts a site from scratch. The contexts are closed when the test ends."""
    contexts = []

    def make():
        context = browser.new_context()
        contexts.append(context)
        return context.new_page()

    yield make
    for context in contexts:
        context.close()


@pytest.fixture(scope="session")
def api_key():
    """The key of the credentials file the other browser tests use."""
    config = Credentials.parse_properties_text(_find_credentials_file(REPO).read_text())
    return config.get("here.api.key") or config.get("apikey")


def _expose_the_app(route):
    """Serve the site's own config with ``exposeAppInBrowser`` on, so that the test can read the notebook model."""
    response = route.fetch()
    config = response.json()
    config.setdefault("jupyter-config-data", {})["exposeAppInBrowser"] = True
    route.fulfill(response=response, body=json.dumps(config))


# The notebook's widget. ``shell.currentWidget`` stays empty until the page has been given focus, so it is looked for.
FIND_NOTEBOOK = """
    const notebook = Array.from(window.jupyterapp.shell.widgets('main'))
        .find((widget) => widget.context && widget.context.path.endsWith('.ipynb'));
"""

# Read from inside the page. A cell's source can be a string or a list of lines.
STATE = (
    "() => {"
    + FIND_NOTEBOOK
    + """
    return notebook.model.toJSON().cells
        .filter((cell) => cell.cell_type === 'code')
        .filter((cell) => (Array.isArray(cell.source) ? cell.source.join('') : cell.source).trim())
        .map((cell) => ({
            count: cell.execution_count,
            error: (cell.outputs || []).filter((o) => o.output_type === 'error').map((o) => `${o.ename}: ${o.evalue}`),
        }));
}"""
)

# The notebooks shipped with some outputs or counts: start from cells that have never run.
RESET = (
    "() => {"
    + FIND_NOTEBOOK
    + """
    for (const cell of notebook.content.widgets) {
        if (cell.model.type === 'code') {
            cell.model.outputs.clear();
            cell.model.executionCount = null;
        }
    }
}"""
)

# Run All acts on the current widget: make the notebook that one.
RUN_ALL = (
    "() => {"
    + FIND_NOTEBOOK
    + """
    window.jupyterapp.shell.activateById(notebook.id);
    return window.jupyterapp.commands.execute('notebook:run-all-cells');
}"""
)

# Run the n-th code cell (counting only code cells) of the notebook.
RUN_CELL = (
    "(n) => {"
    + FIND_NOTEBOOK
    + """
    window.jupyterapp.shell.activateById(notebook.id);
    const code = notebook.content.widgets.filter((cell) => cell.model.type === 'code');
    notebook.content.activeCellIndex = notebook.content.widgets.indexOf(code[n]);
    return window.jupyterapp.commands.execute('notebook:run-cell');
}"""
)

# The kernel reads its key from the environment; the key is an argument here, never part of the script.
SET_KEY = (
    "async (key) => {"
    + FIND_NOTEBOOK
    + """
    await notebook.sessionContext.ready;
    const future = notebook.sessionContext.session.kernel.requestExecute({
        code: `import os\\nos.environ["HERE_API_KEY"] = ${JSON.stringify(key)}`,
        silent: true,
    });
    await future.done;
}"""
)


def _is_the_known_widget_manager_error(error: str) -> bool:
    """The same error the other browser tests ignore (``JupyterLabPage.get_page_errors``): the widget manager of
    JupyterLab asks a view for a child that is not there yet while the notebook is restored."""
    return "reading 'then'" in error and "@jupyter-widgets/jupyterlab-manager" in error


def _open_the_notebook(page, lite_server, site, inside_site):
    """Open a notebook of the site and wait until the page can be read through ``window.jupyterapp``."""
    page.route("**/jupyter-lite.json", _expose_the_app)
    page.goto(f"{lite_server}/{site}/lab/index.html?path={inside_site}", wait_until="networkidle")
    page.wait_for_selector(".jp-Notebook", timeout=OPEN_TIMEOUT_MS)
    page.wait_for_function(
        "() => window.jupyterapp && Array.from(window.jupyterapp.shell.widgets('main')).some((w) => w.context)",
        timeout=OPEN_TIMEOUT_MS,
    )


def _is_a_chunk_load_error(error: str) -> bool:
    """JupyterLite loads its parts as chunks while the page runs; one that does not arrive is a flake of the load, not
    something the notebook did."""
    return "ChunkLoadError" in error or "Loading chunk" in error


def _run_the_notebook(new_lite_page, lite_server, api_key, site, inside_site, errors, init_scripts=lambda attempt: ()):
    """Open the notebook in a page of its own and run it with Run All; return the page, what each of the code cells
    came to, and how many pages it took.

    A page that does not come up, or a chunk of the site that fails to load, spoils the run without being the
    notebook's doing (both seen on a loaded machine). The first time that happens, and when it is the only thing the
    page reported, a new page opens the notebook and runs it once more.
    """
    attempts = 0
    for attempt in range(2):
        attempts += 1
        del errors[:]
        page = new_lite_page()
        page.on("pageerror", lambda error: errors.append(f"{error}\n{getattr(error, 'stack', '')}"))
        for script in init_scripts(attempt):
            page.add_init_script(script)
        try:
            _open_the_notebook(page, lite_server, site, inside_site)
        except PlaywrightTimeoutError:
            # The first load of a site is sometimes too slow to come up. A second load in the same page would be
            # answered by the service worker the first one installed, so it starts again in a page of its own.
            if attempt:
                raise
            continue
        page.evaluate(SET_KEY, api_key)
        page.evaluate(RESET)
        page.evaluate(RUN_ALL)

        cells = []
        for _ in range(RUN_TIMEOUT_S // 2):
            page.wait_for_timeout(2000)
            cells = page.evaluate(STATE)
            if any(cell["error"] for cell in cells) or all(cell["count"] is not None for cell in cells):
                break

        reported = [error for error in errors if not _is_the_known_widget_manager_error(error)]
        if not (reported and all(_is_a_chunk_load_error(error) for error in reported)):
            break
    return page, cells, attempts


@pytest.mark.parametrize("site", SITES)
@pytest.mark.parametrize("path", NOTEBOOKS, ids=_id)
def test_the_notebook_runs_top_to_bottom_on_the_lite_site(new_lite_page, lite_server, api_key, site, path):
    relative = path.relative_to(REPO).as_posix()
    inside_site = path.relative_to(EXAMPLES).as_posix()
    if not (LITE_DIR / site / "files" / inside_site).exists():
        if not (LITE_DIR / site).exists():
            pytest.skip(f"the {site} site is not built in {LITE_DIR}; run scripts/lite-build.sh")
        pytest.skip("this notebook is not in the site's content")
    for skipped, key in ((NOT_RUN, relative), (NOT_RUN_LITE, relative), (NOT_RUN_LITE, f"{site}:{relative}")):
        if key in skipped:
            pytest.skip(skipped[key])
    if not _code(path).strip():
        pytest.skip("no code to run")

    errors = []
    page, cells, _ = _run_the_notebook(new_lite_page, lite_server, api_key, site, inside_site, errors)

    failures = [f"cell {index}: {message}" for index, cell in enumerate(cells) for message in cell["error"]]
    assert not failures, "\n".join(failures)
    not_run = [cell for cell in cells if cell["count"] is None]
    assert not not_run, f"{len(not_run)} of {len(cells)} code cells did not run in {RUN_TIMEOUT_S} s"

    if "Map(" in _code(path):
        expect(page.locator('.here-map-container[data-map-ready="true"]').first).to_be_attached(timeout=60_000)
    errors = [error for error in errors if not _is_the_known_widget_manager_error(error)]
    assert not errors, "\n".join(errors)


# The first download of the SDK's core script fails. The loader first fetches it to patch it: that fetch fails. Then it
# falls back to a script tag: the script is given a type that never runs, and is told it failed. The failed element
# stays in the page with its address, as it does when a request really fails. (A route of Playwright does not see
# these requests: the service worker of the site answers them.)
FAIL_THE_FIRST_SDK_DOWNLOAD = """
(() => {
    const original = Element.prototype.appendChild;
    const originalFetch = window.fetch;
    let fetchFailures = 0;
    window.fetch = function (input, init) {
        if (/mapsjs-core\\.js$/.test(String(input && input.url || input)) && fetchFailures === 0) {
            fetchFailures = 1;
            return Promise.reject(new TypeError('Failed to fetch'));
        }
        return originalFetch.call(this, input, init);
    };
    window.__sdkFailures = 0;
    Element.prototype.appendChild = function (node) {
        if (node && node.tagName === 'SCRIPT' && /mapsjs-core\\.js$/.test(node.src) && window.__sdkFailures === 0) {
            window.__sdkFailures = 1;
            node.type = 'text/plain';
            const result = original.call(this, node);
            setTimeout(() => node.dispatchEvent(new Event('error')), 50);
            return result;
        }
        return original.call(this, node);
    };
})();
"""


@pytest.mark.parametrize("site", SITES)
def test_a_map_made_after_a_failed_sdk_download_is_drawn_on_the_lite_site(page, lite_server, api_key, site):
    """The map that fails shows the error; the same cell run again draws the map (it used to wait for ever)."""
    if not (LITE_DIR / site / "files" / "heatmap.ipynb").exists():
        pytest.skip(f"the {site} site is not built in {LITE_DIR}, or has no heatmap.ipynb; run scripts/lite-build.sh")
    page.add_init_script(FAIL_THE_FIRST_SDK_DOWNLOAD)
    _open_the_notebook(page, lite_server, site, "heatmap.ipynb")
    page.evaluate(SET_KEY, api_key)

    page.evaluate(RUN_CELL, 0)  # the cell that makes the map
    expect(page.locator(".here-map-error", has_text="Failed to load")).to_be_visible(timeout=60_000)
    assert page.evaluate("window.__sdkFailures") == 1

    page.evaluate(RUN_CELL, 0)
    expect(page.locator('.here-map-container[data-map-ready="true"]').first).to_be_attached(timeout=90_000)


# A page that reports a chunk that did not load, as the site does now and then on a busy machine.
REPORT_A_CHUNK_LOAD_ERROR = """
window.addEventListener('load', () => setTimeout(() => {
    const error = new Error('Loading chunk 8068 failed.');
    error.name = 'ChunkLoadError';
    throw error;
}, 3000));
"""


@pytest.mark.parametrize("site", SITES)
def test_a_notebook_is_run_again_when_only_a_chunk_of_the_site_failed_to_load(
    new_lite_page, lite_server, api_key, site
):
    if not (LITE_DIR / site / "files" / "heatmap.ipynb").exists():
        pytest.skip(f"the {site} site is not built in {LITE_DIR}, or has no heatmap.ipynb; run scripts/lite-build.sh")
    errors = []
    _, cells, attempts = _run_the_notebook(
        new_lite_page,
        lite_server,
        api_key,
        site,
        "heatmap.ipynb",
        errors,
        init_scripts=lambda attempt: [REPORT_A_CHUNK_LOAD_ERROR] if attempt == 0 else [],  # only the first page
    )

    assert attempts == 2, "the chunk error did not make the test start again"
    assert [e for e in errors if not _is_the_known_widget_manager_error(e)] == [], "the second run was clean"
    assert cells and all(cell["count"] is not None and not cell["error"] for cell in cells)


def test_only_a_chunk_load_error_is_a_chunk_load_error():
    assert _is_a_chunk_load_error("Loading chunk 8068 failed.\n(error: http://x/build/8068.js)")
    assert _is_a_chunk_load_error("ChunkLoadError: whatever")
    assert not _is_a_chunk_load_error("TypeError: Failed to fetch")


# A page whose app is never exposed, as when the site is too slow to come up.
HIDE_THE_APP = """
Object.defineProperty(window, 'jupyterapp', { get: () => undefined, set: () => {}, configurable: false });
"""


@pytest.mark.parametrize("site", SITES)
def test_a_notebook_is_opened_again_in_a_new_page_when_the_first_one_does_not_come_up(
    new_lite_page, lite_server, api_key, site, monkeypatch
):
    if not (LITE_DIR / site / "files" / "heatmap.ipynb").exists():
        pytest.skip(f"the {site} site is not built in {LITE_DIR}, or has no heatmap.ipynb; run scripts/lite-build.sh")
    monkeypatch.setattr(sys.modules[__name__], "OPEN_TIMEOUT_MS", 8_000)
    _, cells, attempts = _run_the_notebook(
        new_lite_page,
        lite_server,
        api_key,
        site,
        "heatmap.ipynb",
        [],
        init_scripts=lambda attempt: [HIDE_THE_APP] if attempt == 0 else [],
    )

    assert attempts == 2
    assert cells and all(cell["count"] is not None and not cell["error"] for cell in cells)
