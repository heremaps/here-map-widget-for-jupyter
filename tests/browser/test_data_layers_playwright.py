###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""A GeoJSON layer added with ``add_vector`` is drawn, shows its tooltip on hover and is a "feature" target."""

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/data_layers.ipynb"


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


def _center(container):
    box = container.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def test_hovering_a_feature_shows_its_tooltip_and_leaving_it_hides_it(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    x, y = _center(container)

    p.page.mouse.move(x - 40, y)
    p.page.mouse.move(x, y, steps=5)
    expect(container.locator(".H_ib_content", has_text="Tooltip works")).to_be_visible(timeout=10000)

    p.page.mouse.move(x, y + 400, steps=10)  # out of the square, and out of the map
    expect(container.locator(".H_ib_content")).to_have_count(0, timeout=10000)


def test_right_clicking_a_feature_offers_the_entry_for_features(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    x, y = _center(container)

    p.page.mouse.click(x, y, button="right")
    expect(container.locator(".H_context_menu_item", has_text="Target is a feature")).to_have_count(1, timeout=10000)
