###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Behavioral integration tests for anywidgets features.

These tests verify widget behavior using purpose-built test notebooks
and semantic state markers (data-* attributes).

Run with:
    pytest tests/browser/test_behavioral_anywidgets.py -v              # Single worker
    pytest tests/browser/test_behavioral_anywidgets.py -n auto         # Parallel
    BROWSER_TEST_MODE=offline pytest tests/browser/test_behavioral_anywidgets.py -n auto  # Offline
"""

import base64

import pytest
from playwright.sync_api import expect

from .conftest import show
from .test_heading_tilt_playwright import COLOURS


class NetworkMonitor:
    """Helper to track network requests during test execution."""

    def __init__(self, page):
        self.page = page
        self.tile_requests = []
        self.api_requests = []

        # Intercept network requests
        self.page.on("response", self._on_response)

    def _on_response(self, response):
        """Track tile and API requests."""
        url = response.url
        status = response.status

        # Track tile requests
        if "vectortiles" in url or "maptile" in url:
            self.tile_requests.append({"url": url, "status": status})

        # Track API requests (copyrights, etc)
        if "/copyrights" in url or "hereapi.com" in url:
            self.api_requests.append({"url": url, "status": status})

    def get_tile_count(self):
        """Return number of successful tile requests."""
        return len([r for r in self.tile_requests if r["status"] == 200])

    def has_successful_tiles(self):
        """Check if any tiles loaded successfully."""
        return self.get_tile_count() > 0


def _statuses(monitor):
    """How many tile responses came back with each HTTP status, for a failure message."""
    counts = {}
    for r in monitor.tile_requests:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return f"{len(monitor.tile_requests)} tile responses, by status {counts}"


def _run_map_cell(lab, notebook, cell):
    """Runs the cell of ``notebook`` that shows a map, and waits until the map is drawn.

    The wait depends on the live HERE tile service. The kernel gets 5 s to start first, as in the other browser tests:
    a cell run while the kernel still starts spent part of the 30 s this wait used to have.
    """
    lab.open_notebook(notebook)
    lab.select_kernel(lab.kernel_display_name)
    lab.page.wait_for_timeout(5000)
    monitor = NetworkMonitor(lab.page)
    lab.run_cell(cell)
    map_output = lab.page.locator('.here-map-container[data-map-ready="true"]').first
    try:
        map_output.wait_for(timeout=60000)
    except Exception as error:
        raise AssertionError(f"the map was not ready within 60 s; {_statuses(monitor)}") from error
    return map_output, monitor


class TestPropertySync:
    """Tests for widget property synchronization."""

    def test_basestyle_property_updates_dom(self, jupyter_lab_page):
        """Verify basestyle property changes update the DOM state marker."""
        lab = jupyter_lab_page
        lab.open_notebook("tests/browser/notebooks/properties_sync.ipynb")
        lab.select_kernel(lab.kernel_display_name)

        # Cell 0: Create map with initial basestyle
        lab.run_cell(0)
        map_output = lab.page.locator('.here-map-container[data-map-ready="true"]').first
        expect(map_output).to_be_visible(timeout=30000)

        expect(map_output).to_have_attribute(
            "data-basemap-style",
            "vector.normal.map",
            timeout=10_000,
        )

        # Cell 1: Change basestyle
        lab.run_cell(1)
        lab.wait_for_idle()

        expect(map_output).to_have_attribute(
            "data-basemap-style",
            "raster.satellite.map",
            timeout=10_000,
        )

        # Verify no errors during property sync
        assert not lab.get_page_errors()
        assert not lab.get_console_errors()


class TestTileLoading:
    """Tests that verify tiles actually load (regression for missing tile rendering)."""

    @pytest.mark.online  # checks HERE's own tiles
    def test_basemaps_demo_loads_tiles(self, jupyter_lab_page):
        """Verify basemaps.ipynb actually loads map tiles from HERE API.

        This test catches regressions where the map container is visible
        but tiles don't actually render (silent rendering failures).
        """
        lab = jupyter_lab_page
        map_output, monitor = _run_map_cell(lab, "examples/basemaps.ipynb", 0)

        # Wait for tile requests to complete
        lab.wait_for_idle()
        lab.page.wait_for_timeout(1000)  # Extra time for lazy tile loading

        show(map_output)

        # Verify tiles actually loaded
        assert monitor.has_successful_tiles(), (
            f"No tiles loaded! Map may be rendering as empty gray area. Tile requests: {monitor.tile_requests}"
        )

        # Verify reasonable number of tiles (at least 1)
        tile_count = monitor.get_tile_count()
        assert tile_count >= 1, "No tiles loaded, expected at least 1. Map may have rendering issues."

        # Verify no console errors
        assert not lab.get_page_errors(), "Page had errors during tile loading"
        assert not lab.get_console_errors(), "Console had errors during tile loading"

    @pytest.mark.online  # checks HERE's own tiles
    def test_japan_basemap_loads_tiles(self, jupyter_lab_page):
        """Verify Japan basemap (tko.normal.day) loads tiles.

        Regression test for: basemap_style="tko.normal.day" silently
        failing to load tiles while showing no errors.
        """
        lab = jupyter_lab_page
        map_output, monitor = _run_map_cell(lab, "tests/browser/notebooks/japan_style.ipynb", 0)

        # Wait for tile requests to complete
        lab.wait_for_idle()
        lab.page.wait_for_timeout(1000)  # Extra time for lazy tile loading

        show(map_output)

        # CRITICAL: Verify tiles loaded with Japan core basemap
        assert monitor.has_successful_tiles(), (
            "tko.normal.day basemap failed to load tiles! "
            f"This indicates a regression in Japan basemap rendering. "
            f"Requests: {monitor.tile_requests}"
        )

        tile_count = monitor.get_tile_count()
        assert tile_count >= 1, (
            f"No tiles loaded with tko.normal.day, got {tile_count}. Japan basemap rendering appears broken."
        )

        # Verify no console errors
        assert not lab.get_page_errors(), "Page had errors with Japan basemap"
        assert not lab.get_console_errors(), "Console had errors with Japan basemap"

    @pytest.mark.online  # checks HERE's own tiles
    def test_japan_basemap_outside_japan_with_heading_and_tilt(self, jupyter_lab_page):
        """tko.normal.day in Strasbourg, at heading 30 and tilt 45: core vector tiles, a drawn map, the camera kept.

        The style is made for Japan, but the core vector tiles it draws cover the world. Seen working by hand on
        2026-11-27; this is the automated check.
        """
        lab = jupyter_lab_page
        map_output, monitor = _run_map_cell(lab, "tests/browser/notebooks/japan_style_abroad.ipynb", 0)
        lab.wait_for_idle()
        map_output.scroll_into_view_if_needed()
        lab.page.wait_for_timeout(3000)
        show(map_output)

        core = [r for r in monitor.tile_requests if "/vectortiles/core/" in r["url"]]
        assert any(r["status"] == 200 for r in core), f"no core vector tile loaded: {_statuses(monitor)}"
        assert not [r for r in monitor.tile_requests if "/vectortiles/base/" in r["url"]], "base tiles were asked for"
        colours = lab.page.evaluate(COLOURS, base64.b64encode(map_output.screenshot()).decode())
        print("core tiles", len(core), "colours", colours)
        assert colours > 200, f"the map looks empty: {colours} colours"  # a drawn tilted map has about 300

        lab.run_cell(1)
        expect(lab.page.locator(".widget-html-content", has_text="camera:")).to_have_text(
            "camera: heading=30 tilt=45", timeout=15000
        )
        assert not lab.get_page_errors(), "\n".join(lab.get_page_errors(filter_known=False))
        assert not lab.get_console_errors()

    """Tests for multiple views of the same widget model."""

    def test_same_model_multiple_outputs(self, jupyter_lab_page):
        """Verify the same widget can be displayed in multiple cells."""
        lab = jupyter_lab_page
        lab.open_notebook("tests/browser/notebooks/multiple_views.ipynb")
        lab.select_kernel(lab.kernel_display_name)

        # Cell 0: Create and display map
        lab.run_cell(0)
        lab.wait_for_idle()

        # Verify notebook runs without errors
        error_text = lab.page.locator(".jp-OutputArea-output .jp-RenderedText >> text=Error")
        expect(error_text).to_have_count(0)

        assert not lab.get_page_errors()
        assert not lab.get_console_errors()

    def test_sync_across_multiple_views(self, jupyter_lab_page):
        """Verify property changes sync across all views of same model."""
        lab = jupyter_lab_page
        lab.open_notebook("tests/browser/notebooks/multiple_views.ipynb")
        lab.select_kernel(lab.kernel_display_name)

        # Run all cells to create multiple views and change model
        lab.run_all_cells()
        lab.wait_for_idle()

        # Verify notebook runs without errors
        error_text = lab.page.locator(".jp-OutputArea-output .jp-RenderedText >> text=Error")
        expect(error_text).to_have_count(0)

        assert not lab.get_page_errors()
        assert not lab.get_console_errors()


class TestWidgetSizing:
    """Tests for widget width/height property binding."""

    def test_initial_size_applied(self, jupyter_lab_page):
        """Verify custom width/height in constructor are applied."""
        lab = jupyter_lab_page
        lab.open_notebook("tests/browser/notebooks/sizing.ipynb")
        lab.select_kernel(lab.kernel_display_name)

        lab.run_cell(0)
        container = lab.page.locator('.here-map-container[data-map-ready="true"]').first
        expect(container).to_be_visible(timeout=30000)

        # TODO: Uncomment once size markers are added
        # expect(container).to_have_css("width", "800px")
        # expect(container).to_have_css("height", "600px")

        assert not lab.get_page_errors()

    def test_size_changed_dynamically(self, jupyter_lab_page):
        """Verify size changes propagate to the DOM."""
        lab = jupyter_lab_page
        lab.open_notebook("tests/browser/notebooks/sizing.ipynb")
        lab.select_kernel(lab.kernel_display_name)

        # Cell 0: Create with initial size
        lab.run_cell(0)
        container = lab.page.locator('.here-map-container[data-map-ready="true"]').first
        expect(container).to_be_visible(timeout=30000)

        # Cell 1: Change size
        lab.run_cell(1)
        lab.wait_for_idle()

        # TODO: Uncomment once size markers are added
        # expect(container).to_have_css("width", "400px")
        # expect(container).to_have_css("height", "300px")

        assert not lab.get_page_errors()


class TestEventHandling:
    """Tests for widget event handling."""

    def test_events_notebook_runs(self, jupyter_lab_page):
        """Verify events notebook executes without errors.

        Note: Actual event firing depends on widget event API.
        This scaffold can be extended once event binding is fully implemented.
        """
        lab = jupyter_lab_page
        lab.open_notebook("tests/browser/notebooks/events.ipynb")
        lab.select_kernel(lab.kernel_display_name)

        # Cell 0: Create map with event handlers
        lab.run_cell(0)
        map_output = lab.page.locator('.here-map-container[data-map-ready="true"]').first
        expect(map_output).to_be_visible(timeout=30000)
        lab.wait_for_map_not_white(map_output, timeout=30000)

        show(map_output)

        # Cell 1: Check event logs
        lab.run_cell(1)
        lab.wait_for_idle()

        # Verify notebook ran without errors
        error_text = lab.page.locator(".jp-OutputArea-output .jp-RenderedText >> text=Error")
        expect(error_text).to_have_count(0)

        assert not lab.get_page_errors()
        assert not lab.get_console_errors()


class TestOfflineMode:
    """Tests that verify offline/mocked mode works correctly."""

    def test_properties_sync_offline(self, jupyter_lab_page):
        """Verify property sync works even with mocked network.

        This test uses the offline fixture which mocks HERE tile server
        and other network requests. The widget should still function for
        testing purposes.
        """
        # This test will run with mocked network when BROWSER_TEST_MODE=offline
        lab = jupyter_lab_page
        lab.open_notebook("tests/browser/notebooks/properties_sync.ipynb")
        lab.select_kernel(lab.kernel_display_name)

        lab.run_cell(0)
        map_output = lab.get_cell(0).locator(".here-map-container")
        expect(map_output).to_be_visible(timeout=30000)

        lab.run_cell(1)
        lab.wait_for_idle()

        assert not lab.get_page_errors()
        assert not lab.get_console_errors()
