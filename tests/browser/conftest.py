###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import pytest
from playwright.sync_api import Error, Page

from here_map_widget.auth import Credentials

from . import offline_network


def pytest_addoption(parser):
    parser.addoption(
        "--show-map",
        action="store_true",
        default=False,
        help="Print inline map screenshots from browser tests for debugging.",
    )


def pytest_configure(config):
    os.environ["PYTEST_SHOW_MAP"] = "1" if config.getoption("--show-map") else "0"


def pytest_collection_modifyitems(config, items):
    """In offline mode, tests that need HERE's live services or real data are skipped (see OFFLINE_BROWSER_TESTS).

    In a CI job split into parallel jobs (``CI_NODE_INDEX`` of ``CI_NODE_TOTAL``), each job keeps one share of the tests
    that run, dealt in turn in the order of their ids; the skipped ones are listed by the first job only.
    """
    if offline_network.mode() == "offline":
        skip = pytest.mark.skip(reason="needs the network (BROWSER_TEST_MODE=offline)")
        for item in items:
            if item.get_closest_marker("online") or item.get_closest_marker("example_notebooks"):
                item.add_marker(skip)
    total, index = int(os.environ.get("CI_NODE_TOTAL", "1")), int(os.environ.get("CI_NODE_INDEX", "1"))
    if total <= 1:
        return
    runnable = sorted((item for item in items if not item.get_closest_marker("skip")), key=lambda item: item.nodeid)
    mine = {item.nodeid for item in runnable[index - 1 :: total]}
    keep = [item for item in items if item.nodeid in mine or (index == 1 and item.get_closest_marker("skip"))]
    config.hook.pytest_deselected(items=[item for item in items if item not in keep])
    items[:] = keep


class JupyterLabPage:
    """Helper for interacting with JupyterLab notebooks via Playwright."""

    def __init__(self, page: Page, base_url: str, root_dir: Path):
        self.page = page
        self.base_url = base_url
        self.root_dir = root_dir
        self.current_notebook_name = None
        self._errors = []
        self._console_errors = []

    def setup_error_tracking(self) -> None:
        """Enable error tracking on page and console."""

        def on_page_error(exc):
            error_str = str(exc)
            stack = getattr(exc, "stack", "")
            self._errors.append((error_str, stack))

        self.page.on("pageerror", on_page_error)
        self.page.on(
            "console",
            lambda msg: self._console_errors.append(msg.text) if msg.type == "error" else None,
        )

    def open_notebook(self, notebook_path: str) -> None:
        """Open a notebook file in JupyterLab."""
        relative_path = Path(notebook_path)
        notebook_name = Path(notebook_path).name
        if not relative_path.is_absolute():
            relative_path = (self.root_dir / relative_path).resolve().relative_to(self.root_dir)
        self.page.wait_for_selector(".jp-LabShell", timeout=30000)
        matching_tab = None
        tabs = self.page.get_by_role("tab", name=notebook_name, exact=True)
        for index in range(tabs.count()):
            candidate = tabs.nth(index)
            candidate.hover()
            tooltip = self.page.locator('[role="tooltip"]').filter(has_text=f"Path: {relative_path.as_posix()}")
            if tooltip.count() > 0:
                matching_tab = candidate
                break
        if matching_tab is not None:
            if "jp-mod-current" not in (matching_tab.get_attribute("class") or ""):
                matching_tab.click()
            self.dismiss_blocking_dialogs()
            self.page.wait_for_selector(".jp-Notebook:visible", timeout=30000)
            self.current_notebook_name = notebook_name
            return

        notebook_url = self.base_url.replace("/lab?token=", f"/lab/tree/{relative_path.as_posix()}?token=")
        self.page.goto(notebook_url, wait_until="networkidle")
        tab = self.page.get_by_role("tab", name=notebook_name, exact=True)
        tab.wait_for(timeout=30000)
        self.dismiss_blocking_dialogs()
        if "jp-mod-current" not in (tab.get_attribute("class") or ""):
            tab.click(force=True)
        self.page.wait_for_selector(".jp-Notebook:visible", timeout=30000)
        self.current_notebook_name = notebook_name

    def activate_current_notebook_tab(self) -> None:
        """Activate the notebook tab tracked by the helper."""
        if not self.current_notebook_name:
            return
        tab = self.page.get_by_role("tab", name=self.current_notebook_name, exact=True)
        if tab.count() == 0:
            return
        if "jp-mod-current" not in (tab.first.get_attribute("class") or ""):
            tab.first.click(force=True)
            self.page.wait_for_timeout(250)

    def select_kernel(self, kernel_display_name: str) -> None:
        """Select the requested kernel if JupyterLab is prompting for one."""
        self.activate_current_notebook_tab()
        kernel_prompt = self.page.get_by_role("dialog").filter(has_text="Select Kernel")
        # Right after JupyterLab starts, the prompt can come a moment after the notebook (seen in CI): wait for it a little.
        try:
            kernel_prompt.wait_for(timeout=3000)
        except Error:
            return
        combobox = kernel_prompt.get_by_role("combobox")
        if combobox.count() > 0:
            combobox.first.select_option(label=kernel_display_name)
            kernel_prompt.get_by_role("button", name="Select Kernel", exact=True).click()
        else:
            kernel_prompt.get_by_role("button", name=kernel_display_name, exact=True).click()
        self.page.wait_for_timeout(500)

    def dismiss_blocking_dialogs(self) -> None:
        """Dismiss common JupyterLab dialogs that block notebook interaction."""
        while self.page.get_by_role("dialog").count() > 0:
            dialog = self.page.get_by_role("dialog").last
            handled = False
            for button_name in (
                getattr(self, "kernel_display_name", ""),
                "Select Kernel",
                "Select",
                "Trust",
                "OK",
                "Cancel",
            ):
                if not button_name:
                    continue
                button = dialog.get_by_role("button", name=button_name, exact=True)
                if button.count() > 0:
                    button.first.click()
                    self.page.wait_for_timeout(250)
                    handled = True
                    break
            if not handled:
                break

    def take_kernel_requests(self) -> list[str]:
        """The hosts the kernel tried to reach since the test started or the last call (offline mode; else empty)."""
        log = getattr(self, "kernel_log", None)
        if log is None:
            return []
        with log.open("rb") as file:
            file.seek(self.kernel_log_start)
            text = file.read()
        self.kernel_log_start += len(text)
        return text.decode("utf-8").split()

    def run_all_cells(self) -> None:
        """Execute all notebook cells."""
        if hasattr(self, "kernel_display_name"):
            self.select_kernel(self.kernel_display_name)
        self.page.get_by_role("menuitem", name="Run", exact=True).click()
        self.page.locator('[data-command="runmenu:run-all"]').click()

    def wait_for_idle(self, timeout: int = 120000) -> None:
        """Wait for kernel to return to idle state."""
        self.page.wait_for_function(
            """
            () => {
                const indicators = Array.from(
                    document.querySelectorAll('[title^="Kernel"], [aria-label*="kernel" i], [data-status]')
                );
                return indicators.some((indicator) => {
                    const title = indicator.getAttribute("title") ?? "";
                    const ariaLabel = indicator.getAttribute("aria-label") ?? "";
                    const status = indicator.getAttribute("data-status") ?? "";
                    return [title, ariaLabel, status].some((value) => /idle/i.test(value));
                });
            }
            """,
            timeout=timeout,
        )

    def get_notebook_panel(self):
        """Get the visible notebook element."""
        self.activate_current_notebook_tab()
        panel = (
            self.page.get_by_role("tabpanel")
            .filter(has=self.page.get_by_role("toolbar", name="main area toolbar"))
            .last
        )
        panel.wait_for(timeout=30000)
        return panel

    def activate_cell(self, index: int) -> None:
        """Activate a visible code cell in the notebook feed.

        JupyterLab can re-render the cell feed between locating a cell and acting on
        it (``Element is not attached to the DOM``); re-locate and retry a few times.
        """
        self.dismiss_blocking_dialogs()
        for attempt in range(3):
            cell = self.get_cell(index)
            try:
                cell.scroll_into_view_if_needed()
                cell.click(force=True)
                return
            except Error as exc:
                if "not attached to the DOM" not in str(exc) or attempt == 2:
                    raise
                self.page.wait_for_timeout(250)

    def get_visible_code_inputs(self):
        """Get visible code-cell input areas in the active notebook."""
        return self.get_cell_feed().locator("[role='textbox']")

    def get_cell_feed(self):
        """Get the notebook cell feed in the active tab panel."""
        panel = self.get_notebook_panel()
        feed = panel.get_by_role("feed", name="Cells")
        feed.wait_for(timeout=30000)
        return feed

    def get_cell(self, index: int):
        """Get the nth visible code cell container."""
        feed = self.get_cell_feed()
        cell = feed.locator(".jp-Cell.jp-CodeCell:visible").nth(index)
        cell.wait_for(timeout=30000)
        return cell

    def run_cell(self, index: int) -> None:
        """Run a specific visible code cell by index."""
        self.activate_current_notebook_tab()
        self.activate_cell(index)
        self.dismiss_blocking_dialogs()
        self.activate_current_notebook_tab()
        self.page.keyboard.press("Shift+Enter")
        self.wait_for_execution_finished(index)

    def wait_for_map_not_white(self, locator, timeout: int = 30000) -> None:
        """Wait until the map screenshot contains at least one non-white pixel."""
        locator.wait_for(timeout=timeout)
        deadline = time.time() + (timeout / 1000)
        while time.time() < deadline:
            screenshot = locator.screenshot()
            if b"\xff\xff\xff" not in screenshot:
                return
            self.page.wait_for_timeout(500)
        raise AssertionError("Map output remained visually white")

    def wait_for_execution_started(self, index: int, timeout: int = 10000) -> None:
        """Wait for a cell to start executing."""
        cell = self.get_cell(index)
        # Wait a bit for execution to actually start
        self.page.wait_for_timeout(100)

        try:
            self.page.wait_for_function(
                """
                cell => {
                    return cell.classList.contains('jp-mod-running')
                        || cell.querySelector('[data-execution-state="busy"]')
                        || cell.textContent.includes('[*]');
                }
                """,
                arg=cell.element_handle(),
                timeout=timeout,
            )
        except Error:
            # Cell may execute too quickly to catch the "running" state
            pass

    def wait_for_execution_finished(self, index: int, timeout: int = 120000) -> None:
        """Wait for a cell to finish executing (return to done state)."""
        cell = self.get_cell(index)
        self.page.wait_for_function(
            """
            cell => {
                // Check if execution is complete by looking for execution count or no busy state
                const hasExecutionNumber = cell.querySelector('.jp-InputPrompt');
                const isBusy = cell.classList.contains('jp-mod-running')
                    || cell.querySelector('[data-execution-state="busy"]')
                    || cell.textContent.includes('[*]');
                return !isBusy;
            }
            """,
            arg=cell.element_handle(),
            timeout=timeout,
        )

    def wait_for_cell_output_selector(self, cell_index: int, selector: str, timeout: int = 30000) -> None:
        """Wait for a selector to appear in a specific cell's output."""
        cell = self.get_cell(cell_index)
        cell.locator(selector).wait_for(timeout=timeout)

    def get_page_errors(self, filter_known: bool = True) -> list[str]:
        """Get recorded page errors, optionally filtering known unrelated errors."""
        if not filter_known:
            return [error_str for error_str, _ in self._errors]

        result = []
        for error_str, stack in self._errors:
            # Filter out known widget-manager error during notebook restoration
            if (
                "Cannot read properties of undefined (reading 'then')" in error_str
                and "@jupyter-widgets/jupyterlab-manager" in stack
            ):
                continue
            if "Canceled future for debug_request message before replies were done" in error_str:
                continue
            # JupyterLab's own loader (static/lab/) when a federated extension's remoteEntry does not load: the
            # jupyterlite-xeus build dependency installs labextensions/@jupyterlite/xeus, which JupyterLab asks for as
            # @jupyterlite/xeus-extension and gets a 404. It fires at JupyterLab start, usually before the tracking
            # above begins; a slower start (routed requests) lets it be seen. Not widget code.
            if "Cannot read properties of undefined (reading 'get')" in error_str and "/static/lab/" in stack:
                continue
            result.append(error_str)
        return result

    def get_console_errors(self, filter_here_map: bool = True) -> list[str]:
        """Get recorded console errors, optionally filtering to only map-related ones."""
        if not filter_here_map:
            return self._console_errors
        return [msg for msg in self._console_errors if "here_map" in msg or "here-map" in msg]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_http(url: str, timeout: float = 60.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url) as response:
                if response.status < 500:
                    return
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
            time.sleep(0.5)
    raise RuntimeError(f"Timed out waiting for JupyterLab at {url}")


# Kernelspec names the example notebooks request in their metadata. The test
# kernel is registered under every one of these so a notebook resolves to the
KERNEL_DISPLAY_NAME = "here-map-widget-browser-tests"


def _worker_id() -> str:
    """pytest-xdist worker id (``gw0``, ``gw1``, ...), or ``main`` when not under xdist."""
    return os.environ.get("PYTEST_XDIST_WORKER", "main")


# Put on the test kernel's PYTHONPATH in offline mode: its sitecustomize.py refuses connections outside the machine.
OFFLINE_KERNEL_DIR = Path(__file__).resolve().parent / "offline_kernel"


def _install_test_kernel(data_dir: Path, env: dict | None = None) -> tuple[str, str]:
    """Install a worker-unique browser-test ipykernel into an isolated JUPYTER_DATA_DIR.

    The kernel name is unique per xdist worker (and run), so parallel workers
    never share a kernelspec; the display name stays stable. It points at the
    current interpreter (``sys.executable``, the venv that has the widget), and
    the launched JupyterLab searches only ``data_dir`` -- so it can never fall
    back to a user-level kernelspec that lacks here_map_widget. Notebooks are
    rewritten to request this exact name (see _stage_notebooks), so JupyterLab
    resolves it directly without the interactive kernel chooser.
    """
    kernel_name = f"here_map_widget_bt_{_worker_id()}_{uuid.uuid4().hex[:8]}"
    kernel_dir = data_dir / "kernels" / kernel_name
    kernel_dir.mkdir(parents=True, exist_ok=True)
    spec = {
        "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
        "display_name": KERNEL_DISPLAY_NAME,
        "language": "python",
        "metadata": {"debugger": True},
    }
    if env:
        spec["env"] = env  # added to the server's environment, for the kernel only
    (kernel_dir / "kernel.json").write_text(json.dumps(spec, indent=1))
    return kernel_name, KERNEL_DISPLAY_NAME


# Subtrees of the repo the browser tests open notebooks from. Each is copied
# into the worker-private root so concurrent workers never share notebook files
# (JupyterLab writes checkpoints/autosaves into the tree it serves).
_NOTEBOOK_SUBTREES = ("examples", "tests/browser/notebooks")


def _stage_notebooks(repo_root: Path, dest_root: Path, kernel_name: str) -> None:
    """Copy the notebook subtrees into a worker-private root and pin their kernel.

    Every copied notebook's ``metadata.kernelspec.name`` is rewritten to
    ``kernel_name`` so the server resolves the worker-unique test kernel
    directly, with no reliance on a shared/fixed kernel name.
    """
    for subtree in _NOTEBOOK_SUBTREES:
        src = repo_root / subtree
        if not src.is_dir():
            continue
        dst = dest_root / subtree
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".ipynb_checkpoints"))
        for nb_path in dst.rglob("*.ipynb"):
            try:
                nb = json.loads(nb_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            kernelspec = nb.setdefault("metadata", {}).setdefault("kernelspec", {})
            kernelspec["name"] = kernel_name
            kernelspec["display_name"] = KERNEL_DISPLAY_NAME
            nb_path.write_text(json.dumps(nb, indent=1), encoding="utf-8")


def _find_credentials_file(root: Path) -> Path:
    filenames = ("credentials.properties", "credentials.properties.txt", ".credentials.properties")
    search_dirs = [root, root / "examples", Path.home(), Path.home() / ".here"]
    search_dirs.extend(root.parents[:2])
    for directory in search_dirs:
        for filename in filenames:
            candidate = directory / filename
            if not candidate.exists():
                continue
            config = Credentials.parse_properties_text(candidate.read_text())
            if not Credentials.is_unset_value(config.get("here.api.key") or config.get("apikey")):
                return candidate
    raise RuntimeError("No valid credentials.properties file found for browser tests")


def server_environment(repo_root: Path) -> dict:
    """The environment of a server the tests start (JupyterLab, marimo), with the API key in it.

    The kernel gets the key through HERE_API_KEY only (the Credentials class reads the environment first): a fake one
    offline, the one already in the environment, LS_API_KEY (the masked CI variable, named as the GitHub secret), or
    the one of a credentials file.
    """
    env = os.environ.copy()
    if offline_network.mode() == "offline":
        env["HERE_API_KEY"] = "offline-test-key"  # no request reaches HERE, so no key is checked
    elif env.get("LS_API_KEY") and not env.get("HERE_API_KEY"):
        env["HERE_API_KEY"] = env["LS_API_KEY"]
    elif not env.get("HERE_API_KEY"):
        credentials_source = _find_credentials_file(repo_root)
        credentials_config = Credentials.parse_properties_text(credentials_source.read_text())
        env["HERE_API_KEY"] = credentials_config.get("here.api.key") or credentials_config.get("apikey") or ""
    return env


@pytest.fixture(scope="session")
def jupyter_lab_server():
    repo_root = Path(__file__).resolve().parents[2]
    port = _free_port()
    token = "playwright-test-token"

    env = server_environment(repo_root)
    jupyter_config_dir = tempfile.mkdtemp(prefix="here-map-widget-jupyter-config-")
    env["JUPYTER_CONFIG_DIR"] = jupyter_config_dir
    env["JUPYTERLAB_WORKSPACES_DIR"] = str(Path(jupyter_config_dir) / "lab" / "workspaces")
    env["JUPYTERLAB_SETTINGS_DIR"] = str(Path(jupyter_config_dir) / "lab" / "user-settings")

    # Isolate the kernelspec search path so the server only sees the test
    # kernel we install below -- not the user-level kernelspecs (a user-level
    # "python3" may point at an unrelated venv without here_map_widget).
    jupyter_data_dir = tempfile.mkdtemp(prefix="here-map-widget-jupyter-data-")
    env["JUPYTER_DATA_DIR"] = jupyter_data_dir
    # Offline, the kernel may reach only the machine itself; what it tried is listed in kernel_log (see
    # offline_kernel/sitecustomize.py), and the test that tried fails at teardown.
    kernel_log = Path(jupyter_data_dir) / "offline-kernel-requests.log"
    kernel_env = None
    if offline_network.mode() == "offline":
        kernel_log.touch()
        python_path = os.pathsep.join(p for p in (str(OFFLINE_KERNEL_DIR), env.get("PYTHONPATH", "")) if p)
        kernel_env = {"PYTHONPATH": python_path, "HERE_MAP_OFFLINE_KERNEL_LOG": str(kernel_log)}
    kernel_name, kernel_display_name = _install_test_kernel(Path(jupyter_data_dir), kernel_env)

    # Serve notebooks from a worker-private copy of the repo subtrees, with each
    # notebook's kernelspec pinned to the worker-unique kernel. Keeps concurrent
    # xdist workers from sharing notebook files (checkpoints/autosaves) and makes
    # kernel resolution explicit rather than relying on a shared fixed name.
    notebook_root = tempfile.mkdtemp(prefix="here-map-widget-notebooks-")
    _stage_notebooks(repo_root, Path(notebook_root), kernel_name)
    root = Path(notebook_root)

    # Suppress the "official Jupyter news" announcement popup, which otherwise
    # overlays the notebook UI and blocks the map container in browser tests.
    # It is served by the apputils-extension announcements plugin; disabling the
    # plugin at launch keeps it from ever rendering (no DOM-timing race).
    page_config_dir = Path(jupyter_config_dir) / "labconfig"
    page_config_dir.mkdir(parents=True, exist_ok=True)
    (page_config_dir / "page_config.json").write_text(
        json.dumps({"disabledExtensions": {"@jupyterlab/apputils-extension:announcements": True}})
    )
    base_url = f"http://127.0.0.1:{port}/lab"
    reset_url = f"{base_url}?reset&token={token}"
    print(f"\nStarting JupyterLab at {reset_url}")
    # What JupyterLab prints, shown when it does not come up; the file goes with the config directory.
    log_path = Path(jupyter_config_dir) / "jupyterlab.log"
    with log_path.open("w", encoding="utf-8") as server_log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "jupyterlab",
                "--no-browser",
                f"--ServerApp.port={port}",
                "--ServerApp.port_retries=0",
                "--ServerApp.open_browser=False",
                f"--ServerApp.root_dir={root}",
                f"--ServerApp.token={token}",
                "--IdentityProvider.token=" + token,
                # CI containers run as root, and Jupyter Server refuses to start as root without it.
                *(["--ServerApp.allow_root=True"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []),
            ],
            cwd=root,
            env=env,
            stdout=server_log,
            stderr=subprocess.STDOUT,
        )
        try:
            try:
                _wait_for_http(base_url)
            except RuntimeError as error:
                server_log.flush()
                tail = log_path.read_text(encoding="utf-8", errors="replace")[-3000:]
                raise RuntimeError(f"{error}\nJupyterLab said:\n{tail}") from None
            print("JupyterLab is ready")
            yield {
                "base_url": f"{base_url}?token={token}",
                "reset_url": reset_url,
                "kernel_display_name": kernel_display_name,
                "kernel_name": kernel_name,
                "root": root,
                "repo_root": repo_root,
                "kernel_log": kernel_log if kernel_env else None,
            }
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
            shutil.rmtree(jupyter_config_dir, ignore_errors=True)
            shutil.rmtree(jupyter_data_dir, ignore_errors=True)
            shutil.rmtree(notebook_root, ignore_errors=True)


@pytest.fixture
def jupyter_lab_page(page, jupyter_lab_server):
    """Fixture that provides a JupyterLabPage helper for browser tests.

    ``BROWSER_TEST_MODE`` sets the page's network (see ``offline_network``). In offline mode, a test that asked for a
    URL outside ``127.0.0.1`` that the cache cannot serve fails at teardown with the list of those URLs, and so does a
    test whose kernel tried to reach a host outside the machine (``lab_page.take_kernel_requests()`` takes the ones a
    test expects).
    """
    misses: list[str] = []
    offline_network.install(page.context, misses)
    page.goto(jupyter_lab_server["reset_url"], wait_until="networkidle")
    lab_page = JupyterLabPage(page, jupyter_lab_server["base_url"], jupyter_lab_server["root"])
    lab_page.setup_error_tracking()

    # Store kernel info on the lab_page for use in tests
    lab_page.kernel_display_name = jupyter_lab_server["kernel_display_name"]
    lab_page.kernel_log = jupyter_lab_server["kernel_log"]
    lab_page.kernel_log_start = lab_page.kernel_log.stat().st_size if lab_page.kernel_log else 0
    yield lab_page
    if offline_network.mode() == "record":
        page.wait_for_timeout(5000)  # style assets the map asks for late (sprites, icons) are still recorded
    misses += [f"kernel: {host}" for host in lab_page.take_kernel_requests()]
    if misses:
        listed = "\n".join(sorted(set(misses))[:20])
        pytest.fail(f"offline test asked for {len(misses)} URLs that are not served locally:\n{listed}")


def show(locator):
    if os.getenv("PYTEST_SHOW_MAP") != "1":
        return
    print(
        f"\n\033]1337;File=inline=1:{base64.b64encode(locator.screenshot()).decode()}\a",
        flush=True,
    )
