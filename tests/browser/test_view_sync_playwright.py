###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The view of the map and Python's ``zoom``, ``center`` and ``bounds`` follow each other, in both directions."""

import re

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/view_sync.ipynb"


def _open_map(p):
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    container = p.page.locator('.here-map-container[data-map-ready="true"]').first
    container.wait_for(timeout=60000)
    container.scroll_into_view_if_needed()
    p.page.wait_for_timeout(2000)
    return container


def _label(p, text):
    return p.page.locator(".widget-html-content", has_text=text)


def test_zooming_the_map_with_the_wheel_changes_zoom_in_python(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    expect(_label(p, "zoom=10")).to_be_visible(timeout=15000)

    box = container.bounding_box()
    p.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    for _ in range(6):
        p.page.mouse.wheel(0, -400)
        p.page.wait_for_timeout(200)
    expect(_label(p, "zoom=").first).not_to_have_text("zoom=10 lat=48.6 lng=7.7", timeout=15000)
    zoom = int(re.search(r"zoom=(\d+)", _label(p, "zoom=").first.inner_text()).group(1))
    assert zoom > 10


def test_moving_the_map_from_python_moves_it_in_the_browser(jupyter_lab_page):
    p = jupyter_lab_page
    _open_map(p)
    # bounds is only written by the browser: it follows the map that Python moved to Tokyo.
    expect(_label(p, "north=49")).to_be_visible(timeout=15000)

    p.run_cell(1)
    expect(_label(p, "zoom=6 lat=35.7 lng=139.7")).to_be_visible(timeout=15000)
    expect(_label(p, "north=3")).to_be_visible(timeout=15000)  # 30 to 39 degrees: around Tokyo, not Strasbourg
