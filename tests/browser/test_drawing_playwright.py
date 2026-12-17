###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Each tool of the DrawControl, used with the mouse in a real browser, gives Python the map object it drew."""

import re

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/drawing.ipynb"


def _open_map(p):
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    container = p.page.locator(".here-map-container").first
    expect(container).to_have_attribute("data-map-render-revision", re.compile(r"^[1-9]\d*$"), timeout=60000)
    container.scroll_into_view_if_needed()
    p.page.wait_for_timeout(1500)
    return container


def _tool(container, name):
    return container.locator(f'.here-map-draw-btn[data-tool="{name}"]')


def _drawn(p):
    return p.page.locator(".widget-html-content", has_text="drawn:")


def _spot(container, fx, fy):
    box = container.bounding_box()
    return box["x"] + box["width"] * fx, box["y"] + box["height"] * fy


def test_the_toolbar_shows_its_tools_and_marks_the_one_picked(jupyter_lab_page):
    container = _open_map(jupyter_lab_page)
    names = [button.get_attribute("data-tool") for button in container.locator(".here-map-draw-btn").all()]
    assert names == ["marker", "polyline", "polygon", "rectangle", "circle", "edit"]
    _tool(container, "polygon").click()
    expect(_tool(container, "polygon")).to_have_class(re.compile("here-map-draw-active"))
    _tool(container, "polygon").click()
    expect(_tool(container, "polygon")).not_to_have_class(re.compile("here-map-draw-active"))


def test_a_marker_and_a_polygon_drawn_with_clicks_reach_python(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)

    _tool(container, "marker").click()
    p.page.mouse.click(*_spot(container, 0.5, 0.5))
    expect(_drawn(p)).to_have_text("drawn: created Marker at a point", timeout=15000)

    _tool(container, "polygon").click()
    for fx, fy in ((0.3, 0.3), (0.6, 0.3), (0.6, 0.7)):
        p.page.mouse.click(*_spot(container, fx, fy))
        p.page.wait_for_timeout(400)
    p.page.mouse.dblclick(*_spot(container, 0.35, 0.7))
    expect(_drawn(p)).to_have_text("drawn: created Polygon 4 points", timeout=15000)

    p.run_cell(1)
    expect(p.page.locator(".widget-html-content", has_text="objects:")).to_have_text(
        re.compile(r"^objects: 1 0 1 0 0 "), timeout=15000
    )


def test_a_rectangle_and_a_circle_drawn_by_dragging_reach_python_and_the_map_does_not_move(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)

    def drag(start, end):
        p.page.mouse.move(*_spot(container, *start))
        p.page.mouse.down()
        p.page.mouse.move(*_spot(container, *end), steps=12)
        p.page.mouse.up()

    _tool(container, "rectangle").click()
    drag((0.3, 0.3), (0.6, 0.6))
    expect(_drawn(p)).to_have_text("drawn: created Rectangle bounds", timeout=15000)

    _tool(container, "circle").click()
    drag((0.5, 0.5), (0.7, 0.5))
    expect(_drawn(p)).to_have_text("drawn: created Circle radius True", timeout=15000)

    p.run_cell(1)
    expect(p.page.locator(".widget-html-content", has_text="objects:")).to_have_text(
        "objects: 0 0 0 1 1 center 48.57 7.72", timeout=15000
    )
