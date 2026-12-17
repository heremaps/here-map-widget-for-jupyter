###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

import json
import re
import time
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import expect

from .offline_network import SDK_HOST

BASEMAPS = Path(__file__).resolve().parents[2] / "examples" / "basemaps.ipynb"


class SdkRequests:
    """The requests of a page to the HERE SDK host (its scripts, styles and style assets), to wait until none is left."""

    def __init__(self, page):
        self.page = page
        self.pending = set()
        self.last = time.monotonic()
        page.on("request", self._start)
        page.on("requestfinished", self._end)
        page.on("requestfailed", self._end)

    def _start(self, request):
        if urlparse(request.url).hostname == SDK_HOST:
            self.pending.add(request)
            self.last = time.monotonic()

    def _end(self, request):
        if request in self.pending:
            self.pending.discard(request)
            self.last = time.monotonic()

    def wait_until_quiet(self, quiet: float = 1.5, timeout: float = 30) -> None:
        """Waits until no SDK request is in flight and none started for ``quiet`` seconds."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not self.pending and time.monotonic() - self.last >= quiet:
                return
            self.page.wait_for_timeout(100)
        left = sorted(request.url for request in self.pending)[:5]
        raise AssertionError(f"requests to {SDK_HOST} still in flight after {timeout} s: {left}")


def test_basemaps_demo_runs(jupyter_lab_page):
    """Demo smoke test: verify basemaps.ipynb notebook runs without errors.

    The cells run one at a time, each after the map has loaded what the previous one asked for. Run all at once, a
    style can be replaced before the SDK asks for it, or not, depending on timing: the record run and the offline run
    then ask for different files, and the offline one misses some.
    """
    code_cells = sum(cell["cell_type"] == "code" for cell in json.loads(BASEMAPS.read_text())["cells"])
    sdk = SdkRequests(jupyter_lab_page.page)
    jupyter_lab_page.open_notebook("examples/basemaps.ipynb")
    jupyter_lab_page.select_kernel(jupyter_lab_page.kernel_display_name)
    for index in range(code_cells):
        jupyter_lab_page.run_cell(index)
        sdk.wait_until_quiet()

    map_container = jupyter_lab_page.page.locator('.here-map-container[data-map-ready="true"]').first
    expect(map_container).to_be_visible(timeout=30000)

    # Verify no notebook execution errors
    error_text = jupyter_lab_page.page.locator(".jp-OutputArea-output .jp-RenderedText >> text=Error")
    expect(error_text).to_have_count(0)

    # Verify no relevant page/console errors
    assert not jupyter_lab_page.get_page_errors(), "\n".join(jupyter_lab_page.get_page_errors(filter_known=False))
    assert not jupyter_lab_page.get_console_errors(), "\n".join(
        jupyter_lab_page.get_console_errors(filter_here_map=False)
    )


def test_camera_controls_demo_runs(jupyter_lab_page):
    """Demo smoke test: verify camera_controls.ipynb notebook runs without errors."""
    jupyter_lab_page.open_notebook("examples/camera_controls.ipynb")
    jupyter_lab_page.select_kernel(jupyter_lab_page.kernel_display_name)
    jupyter_lab_page.run_all_cells()
    jupyter_lab_page.wait_for_idle()

    map_container = jupyter_lab_page.page.locator('.here-map-container[data-map-ready="true"]').first
    expect(map_container).to_be_visible(timeout=30000)

    # Verify no notebook execution errors
    error_text = jupyter_lab_page.page.locator(".jp-OutputArea-output .jp-RenderedText >> text=Error")
    expect(error_text).to_have_count(0)

    # Verify no relevant page/console errors
    assert not jupyter_lab_page.get_page_errors(), "\n".join(jupyter_lab_page.get_page_errors(filter_known=False))
    assert not jupyter_lab_page.get_console_errors(), "\n".join(
        jupyter_lab_page.get_console_errors(filter_here_map=False)
    )


def test_remove_layer_takes_the_overlay_off_the_map(jupyter_lab_page):
    """add_layer then remove_layer must take the overlay off the map again, and the basemap must stay switchable.

    Regression: remove_layer left the overlay on the map, so going back to the default vector
    style rendered a dark map.
    """
    p = jupyter_lab_page
    p.open_notebook("examples/basemaps.ipynb")
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    map_container = p.page.locator(".here-map-container").first

    # Code-cell ordinals in basemaps.ipynb: 0 creates the map, 5 adds the hybrid overlay,
    # 6 removes it, 7 goes back to vector.normal.map.
    p.run_cell(0)
    expect(map_container).to_have_attribute("data-map-ready", "true", timeout=60000)
    expect(map_container).to_have_attribute("data-layer-count", re.compile(r"^\d+$"), timeout=30000)
    base = int(map_container.get_attribute("data-layer-count"))
    p.run_cell(5)
    p.activate_cell(0)
    expect(map_container).to_have_attribute("data-layer-count", str(base + 1), timeout=30000)
    p.run_cell(6)
    p.activate_cell(0)
    expect(map_container).to_have_attribute("data-layer-count", str(base), timeout=30000)
    p.run_cell(7)
    p.activate_cell(0)
    expect(map_container).to_have_attribute("data-basemap-style", "vector.normal.map", timeout=30000)
