###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Polygon(extrusion=...) in a real browser: an extruded polygon covers more of the screen than the same polygon flat
(the camera has perspective, so the roof is nearer), and setting its extrusion back to 0 flattens it."""

import base64

NOTEBOOK = "tests/browser/notebooks/extrusion.ipynb"

# The share of a PNG's pixels that are magenta-ish, computed by the page itself: no image library in Python.
MAGENTA_SHARE = """
async (b64) => {
    const image = new Image();
    image.src = 'data:image/png;base64,' + b64;
    await image.decode();
    const canvas = document.createElement('canvas');
    canvas.width = image.width;
    canvas.height = image.height;
    const context = canvas.getContext('2d');
    context.drawImage(image, 0, 0);
    const { data } = context.getImageData(0, 0, image.width, image.height);
    let count = 0;
    for (let i = 0; i < data.length; i += 4) {
        const [r, g, b] = [data[i], data[i + 1], data[i + 2]];
        if (r > 120 && b > 120 && g < 0.6 * Math.min(r, b)) count += 1;
    }
    return count / (data.length / 4);
}
"""


def _share(p, container):
    container.scroll_into_view_if_needed()
    p.page.wait_for_timeout(3000)
    return p.page.evaluate(MAGENTA_SHARE, base64.b64encode(container.screenshot()).decode())


def test_an_extruded_polygon_stands_up(jupyter_lab_page):
    p = jupyter_lab_page
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    maps = p.page.locator('.here-map-container[data-map-ready="true"]')
    maps.nth(1).wait_for(timeout=60000)
    flat, block = _share(p, maps.nth(0)), _share(p, maps.nth(1))
    p.run_cell(1)  # tower.extrusion = 0
    flattened = _share(p, maps.nth(1))
    print("magenta share", round(flat, 3), round(block, 3), round(flattened, 3))
    assert flat > 0.005  # the polygon is in view
    assert block > 1.5 * flat
    assert abs(flattened - flat) < 0.25 * flat
