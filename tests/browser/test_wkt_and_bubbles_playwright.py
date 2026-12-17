###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""In a real browser: a WKT polygon keeps its hole, and standalone bubbles open, update and close back to Python."""

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/wkt_and_bubbles.ipynb"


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


def _right_click(p, container, fx, fy):
    box = container.bounding_box()
    p.page.mouse.click(box["x"] + box["width"] * fx, box["y"] + box["height"] * fy, button="right")


def test_a_wkt_polygon_is_drawn_with_its_hole(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    items = container.locator(".H_context_menu_item")

    _right_click(p, container, 0.35, 0.75)  # between the outer ring and the hole, away from the base map's labels
    expect(items.filter(has_text="On the polygon")).to_have_count(1, timeout=10000)
    p.page.keyboard.press("Escape")
    p.page.wait_for_timeout(500)

    _right_click(p, container, 0.53, 0.55)  # in the hole, away from the base map's labels
    expect(items.filter(has_text="On the ground")).to_have_count(1, timeout=10000)
    expect(items.filter(has_text="On the polygon")).to_have_count(0)


def test_bubbles_open_update_and_closing_one_tells_python(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    contents = container.locator(".H_ib_content")
    expect(contents.filter(has_text="first bubble")).to_be_visible(timeout=10000)
    expect(contents.filter(has_text="second bubble")).to_be_visible()

    second = container.locator(".H_ib_body", has=p.page.locator(".H_ib_content", has_text="second bubble"))
    second.locator(".H_ib_close").click()
    expect(contents.filter(has_text="second bubble")).to_have_count(0, timeout=10000)

    p.run_cell(1)
    expect(p.page.locator(".widget-html-content", has_text="bubbles:")).to_have_text("bubbles: 1", timeout=15000)

    p.run_cell(2)
    expect(contents.filter(has_text="first, changed")).to_be_visible(timeout=10000)
