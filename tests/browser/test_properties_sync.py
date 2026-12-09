###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Behavioral integration tests for widget property synchronization.

These tests verify that Python widget model changes propagate correctly
to the rendered JavaScript UI, using semantic state markers (data-* attributes).
"""

from playwright.sync_api import expect

from .conftest import show


def test_basemap_style_property_sync(jupyter_lab_page):
    """Verify that basemap_style property changes update the rendered map.

    This test uses a purpose-built notebook (not the demo) that:
    1. Creates a map with basemap_style="vector.normal.map"
    2. Changes basemap_style to "raster.satellite.map"
    3. Verifies the DOM reflects the semantic state change

    Note: Requires the widget to expose data-basemap-style attribute.
    This is a future enhancement pending JS widget instrumentation.
    """
    jupyter_lab_page.open_notebook("tests/browser/notebooks/properties_sync.ipynb")
    jupyter_lab_page.select_kernel(jupyter_lab_page.kernel_display_name)

    # Run first cell to create the map
    jupyter_lab_page.run_cell(0)

    map_output = jupyter_lab_page.page.locator('.here-map-container[data-map-ready="true"]').first
    expect(map_output).to_be_visible(timeout=30000)

    show(map_output)

    expect(map_output).to_have_attribute(
        "data-basemap-style",
        "vector.normal.map",
        timeout=10_000,
    )

    # Run second cell to change basemap_style
    jupyter_lab_page.run_cell(1)
    jupyter_lab_page.wait_for_idle()

    show(map_output)

    expect(map_output).to_have_attribute(
        "data-basemap-style",
        "raster.satellite.map",
        timeout=10_000,
    )

    # For now, just verify the notebook runs without errors
    error_text = jupyter_lab_page.page.locator(".jp-OutputArea-output .jp-RenderedText >> text=Error")
    expect(error_text).to_have_count(0)

    assert not jupyter_lab_page.get_page_errors()
    assert not jupyter_lab_page.get_console_errors()
