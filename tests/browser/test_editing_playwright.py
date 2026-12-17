###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The edit tool of the DrawControl, used with the mouse in a real browser: dragging a handle reshapes the shape in
Python, and Delete removes it."""

import re

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/editing.ipynb"


def _open_map(p):
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    container = p.page.locator('.here-map-container[data-map-ready="true"]').first
    container.wait_for(timeout=60000)
    container.scroll_into_view_if_needed()
    p.page.wait_for_timeout(2000)
    p.run_cell(1)  # the shapes, placed from the bounds of the map now shown
    p.page.wait_for_timeout(2000)
    return container


def _spot(container, fx, fy):
    box = container.bounding_box()
    return box["x"] + box["width"] * fx, box["y"] + box["height"] * fy


def _drawn(p):
    return p.page.locator(".widget-html-content", has_text="drawn:")


def _geometry(p):
    p.run_cell(2)
    return p.page.locator(".widget-html-content", has_text="geometry:").last


def test_dragging_a_polygon_vertex_reshapes_the_polygon_in_python(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    container.locator('.here-map-draw-btn[data-tool="edit"]').click()
    p.page.mouse.click(*_spot(container, 0.35, 0.33))  # inside the polygon
    p.page.wait_for_timeout(800)

    p.page.mouse.move(*_spot(container, 0.5, 0.2))  # its second vertex
    p.page.mouse.down()
    p.page.mouse.move(*_spot(container, 0.6, 0.3), steps=12)
    p.page.mouse.up()
    expect(_drawn(p)).to_have_text("drawn: edited Polygon", timeout=15000)
    # The vertex moved to where it was dropped, the others stayed, and the map did not pan.
    expect(_geometry(p)).to_have_text(re.compile(r"^geometry: 0\.20,0\.20 0\.6\d,0\.3\d 0\.35,0\.60 "), timeout=15000)


def test_a_side_handle_adds_a_vertex_and_a_double_click_removes_it_without_zooming(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    container.locator('.here-map-draw-btn[data-tool="edit"]').click()
    p.page.mouse.click(*_spot(container, 0.35, 0.33))  # inside the polygon
    p.page.wait_for_timeout(800)

    p.page.mouse.move(*_spot(container, 0.35, 0.2))  # the middle of its first side
    p.page.mouse.down()
    p.page.mouse.move(*_spot(container, 0.35, 0.1), steps=12)
    p.page.mouse.up()
    expect(_drawn(p)).to_have_text("drawn: edited Polygon", timeout=15000)
    expect(_geometry(p)).to_have_text(
        re.compile(r"^geometry: 0\.20,0\.20 0\.3\d,0\.(09|10|11) 0\.50,0\.20 0\.35,0\.60 "), timeout=15000
    )

    p.run_cell(3)
    zoom = p.page.locator(".widget-html-content", has_text="zoom:").last
    expect(zoom).to_have_text(re.compile(r"^zoom: [\d.]+$"), timeout=15000)
    before = zoom.inner_text()

    container.scroll_into_view_if_needed()  # running the cell scrolled the notebook to it
    p.page.wait_for_timeout(500)
    p.page.mouse.dblclick(*_spot(container, 0.35, 0.1))  # the new vertex
    # Back to three vertices, and the map did not zoom.
    expect(_geometry(p)).to_have_text(re.compile(r"^geometry: 0\.20,0\.20 0\.50,0\.20 0\.35,0\.60 "), timeout=15000)
    p.page.wait_for_timeout(1500)  # a zoom would have reached Python by now
    p.run_cell(3)
    expect(p.page.locator(".widget-html-content", has_text="zoom:").last).to_have_text(before, timeout=15000)


def test_dragging_a_circle_center_moves_it_and_delete_removes_it(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    container.locator('.here-map-draw-btn[data-tool="edit"]').click()
    p.page.mouse.click(*_spot(container, 0.76, 0.52))  # inside the circle, off its center handle
    p.page.wait_for_timeout(800)

    p.page.mouse.move(*_spot(container, 0.75, 0.5))
    p.page.mouse.down()
    p.page.mouse.move(*_spot(container, 0.7, 0.7), steps=12)
    p.page.mouse.up()
    expect(_drawn(p)).to_have_text("drawn: edited Circle", timeout=15000)
    expect(_geometry(p)).to_have_text(re.compile(r"circle 0\.7\d,0\.7\d 1$"), timeout=15000)

    p.page.keyboard.press("Delete")
    expect(_drawn(p)).to_have_text("drawn: deleted Circle", timeout=15000)
    expect(_geometry(p)).to_have_text(re.compile(r" 0$"), timeout=15000)


def test_dragging_the_selected_polygon_moves_it_whole(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    container.locator('.here-map-draw-btn[data-tool="edit"]').click()
    p.page.mouse.click(*_spot(container, 0.35, 0.33))  # inside the polygon: selects it
    p.page.wait_for_timeout(800)

    p.page.mouse.move(*_spot(container, 0.35, 0.33))
    p.page.mouse.down()
    p.page.mouse.move(*_spot(container, 0.45, 0.43), steps=12)
    p.page.mouse.up()
    expect(_drawn(p)).to_have_text("drawn: edited Polygon", timeout=15000)
    # Every vertex moved by a tenth of the map both ways, and the map did not pan.
    expect(_geometry(p)).to_have_text(
        re.compile(r"^geometry: 0\.(29|30|31),0\.(29|30|31) 0\.(59|60|61),0\.(29|30|31) 0\.4\d,0\.(69|70|71) "),
        timeout=15000,
    )


def _shapes(p):
    p.run_cell(4)
    return p.page.locator(".widget-html-content", has_text="shapes:").last


def test_dragging_a_polyline_vertex_reshapes_the_line_in_python(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    container.locator('.here-map-draw-btn[data-tool="edit"]').click()
    p.page.mouse.click(*_spot(container, 0.165, 0.715))  # on the line, between its first two vertices
    p.page.wait_for_timeout(800)

    p.page.mouse.move(*_spot(container, 0.25, 0.68))  # its middle vertex
    p.page.mouse.down()
    p.page.mouse.move(*_spot(container, 0.25, 0.55), steps=12)
    p.page.mouse.up()
    expect(_drawn(p)).to_have_text("drawn: edited Polyline", timeout=15000)
    expect(_shapes(p)).to_have_text(re.compile(r"^shapes: line 0\.08,0\.75 0\.2\d,0\.5\d 0\.45,0\.78 "), timeout=15000)


def test_dragging_a_rectangle_corner_moves_that_corner_and_keeps_the_opposite_one(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    container.locator('.here-map-draw-btn[data-tool="edit"]').click()
    p.page.mouse.click(*_spot(container, 0.72, 0.21))  # inside the rectangle
    p.page.wait_for_timeout(800)

    p.page.mouse.move(*_spot(container, 0.85, 0.12))  # its north-east corner
    p.page.mouse.down()
    p.page.mouse.move(*_spot(container, 0.9, 0.2), steps=12)
    p.page.mouse.up()
    expect(_drawn(p)).to_have_text("drawn: edited Rectangle", timeout=15000)
    # bounds is [south-west, north-east]: the south-west corner stays, the north-east one is where it was dropped.
    expect(_shapes(p)).to_have_text(
        re.compile(r" rectangle 0\.60,0\.30 0\.(89|90|91),0\.(19|20|21) radius 120$"), timeout=15000
    )


def test_dragging_the_edge_handle_of_a_circle_sets_its_radius(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    # The edge handle is 120 m east of the center: that distance as a fraction of the map width, read from the map.
    p.run_cell(5)
    fraction = float(p.page.locator(".widget-html-content", has_text="edge:").last.inner_text().split()[1])
    container.scroll_into_view_if_needed()  # running the cell scrolled the notebook to it
    p.page.wait_for_timeout(500)

    container.locator('.here-map-draw-btn[data-tool="edit"]').click()
    p.page.mouse.click(*_spot(container, 0.76, 0.52))  # inside the circle, off its center handle
    p.page.wait_for_timeout(800)
    p.page.mouse.move(*_spot(container, 0.75 + fraction, 0.5))
    p.page.mouse.down()
    p.page.mouse.move(*_spot(container, 0.75 + 2 * fraction, 0.5), steps=12)
    p.page.mouse.up()
    expect(_drawn(p)).to_have_text("drawn: edited Circle", timeout=15000)
    radius = int(_shapes(p).inner_text().rsplit(" ", 1)[1])
    assert 200 <= radius <= 280  # twice the 120 m it had, give or take the mouse


def test_dragging_the_selected_rectangle_moves_it_whole(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    container.locator('.here-map-draw-btn[data-tool="edit"]').click()
    p.page.mouse.click(*_spot(container, 0.72, 0.21))  # inside the rectangle: selects it
    p.page.wait_for_timeout(800)

    p.page.mouse.move(*_spot(container, 0.72, 0.21))
    p.page.mouse.down()
    p.page.mouse.move(*_spot(container, 0.67, 0.31), steps=12)
    p.page.mouse.up()
    expect(_drawn(p)).to_have_text("drawn: edited Rectangle", timeout=15000)
    # Both corners moved by the same amount: 0.05 of the width to the west, 0.1 of the height to the south.
    expect(_shapes(p)).to_have_text(
        re.compile(r" rectangle 0\.5[4-6],0\.(39|40|41) 0\.(79|80|81),0\.(21|22|23) radius 120$"), timeout=15000
    )
