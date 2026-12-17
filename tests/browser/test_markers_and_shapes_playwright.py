###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Markers, polylines, polygons, rectangles and circles are drawn, and a marker can be dragged.

Each cell of ``notebooks/markers_and_shapes.ipynb`` is a map with one object at its center and a context menu entry
per kind of target. Right-clicking the object offers the entry of its kind only, which shows that the map drew it and
knows what it is.
"""

import pytest
from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/markers_and_shapes.ipynb"
KINDS = ("marker", "polyline", "polygon", "rectangle", "circle")

# The default marker icon sits above the point it marks: aim at the icon, not at the point.
ICON_OFFSET_Y = -14


def _open_map(p, code_cell_index):
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(code_cell_index)
    container = p.page.locator('.here-map-container[data-map-ready="true"]').first
    container.wait_for(timeout=60000)
    container.scroll_into_view_if_needed()
    p.page.wait_for_timeout(2000)
    return container


def _center(container, dx=0, dy=0):
    box = container.bounding_box()
    return box["x"] + box["width"] / 2 + dx, box["y"] + box["height"] / 2 + dy


def _right_click(p, x, y):
    p.page.mouse.click(x, y, button="right")


def _offered_kinds(container):
    items = container.locator(".H_context_menu_item")
    expect(items.first).to_be_visible(timeout=10000)
    return sorted(kind for kind in KINDS if items.filter(has_text=f"Target is a {kind}").count())


@pytest.mark.parametrize(
    "cell, kind", [(0, "marker"), (1, "polyline"), (2, "polygon"), (3, "rectangle"), (4, "circle")]
)
def test_the_map_draws_each_kind_of_object_where_it_was_put(jupyter_lab_page, cell, kind):
    p = jupyter_lab_page
    container = _open_map(p, cell)
    x, y = _center(container, dy=ICON_OFFSET_Y if kind == "marker" else 0)
    _right_click(p, x, y)
    assert _offered_kinds(container) == [kind]


def test_a_marker_opens_its_info_bubble_when_tapped(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p, 0)
    x, y = _center(container, dy=ICON_OFFSET_Y)
    p.page.mouse.click(x, y)
    expect(container.locator(".H_ib_content", has_text="Hello bubble")).to_be_visible(timeout=10000)


def test_a_dragged_marker_stays_where_it_was_dropped(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p, 5)
    start_x, start_y = _center(container, dy=ICON_OFFSET_Y)
    drag = 150

    p.page.mouse.move(start_x, start_y)
    p.page.mouse.down()
    p.page.mouse.move(start_x + drag, start_y, steps=15)
    p.page.mouse.up()
    p.page.wait_for_timeout(1000)

    # The marker lands a little short of the pointer (the SDK starts the drag after a few pixels), so aim at the
    # middle of where its icon can be.
    _right_click(p, start_x + drag - 20, start_y)
    assert _offered_kinds(container) == ["marker"]
    p.page.keyboard.press("Escape")

    # Nothing is left at the old position: the menu has no entry for the map itself, so it does not open at all.
    _right_click(p, start_x, start_y)
    expect(container.locator(".H_context_menu_item")).to_have_count(0)
