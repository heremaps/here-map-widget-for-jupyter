###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

from playwright.sync_api import expect


def _open_map(p):
    p.open_notebook("examples/context_menu.ipynb")
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)  # the map with two circles
    p.run_cell(1)  # the context menu entries
    container = p.page.locator('.here-map-container[data-map-ready="true"]').first
    container.wait_for(timeout=60000)
    container.scroll_into_view_if_needed()
    p.page.wait_for_timeout(2000)
    return container


def _right_click(p, container, fx, fy):
    box = container.bounding_box()
    p.page.mouse.click(box["x"] + box["width"] * fx, box["y"] + box["height"] * fy, button="right")


def test_right_click_opens_the_map_menu_not_the_notebook_menu(jupyter_lab_page):
    """Regression: JupyterLab's cell menu covered the map's, and empty ground matched no "map" item."""
    p = jupyter_lab_page
    container = _open_map(p)
    _right_click(p, container, 0.7, 0.3)  # empty ground, away from the circles

    items = container.locator(".H_context_menu_item")
    expect(items.filter(has_text="Center map here")).to_have_count(1, timeout=10000)
    expect(items.filter(has_text="Inspect target")).to_have_count(1)
    expect(items.filter(has_text="Remove circle")).to_have_count(0)
    expect(p.page.locator(".lm-Menu:visible")).to_have_count(0)


def test_right_click_on_a_circle_offers_its_own_item(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    _right_click(p, container, 0.5, 0.5)  # the first circle sits on the map center

    items = container.locator(".H_context_menu_item")
    expect(items.filter(has_text="Remove circle")).to_have_count(1, timeout=10000)
    expect(items.filter(has_text="Center map here")).to_have_count(0)
