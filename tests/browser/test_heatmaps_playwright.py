###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Heatmap in a real browser: a magenta heatmap covers part of the map, from rows (`data`) and from the float32 buffers
of `Heatmap.from_data`, and `remove_layer` takes it off again."""

import base64

NOTEBOOK = "tests/browser/notebooks/heatmaps.ipynb"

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


def test_a_heatmap_is_drawn_from_rows_and_from_buffers_and_removed(jupyter_lab_page):
    p = jupyter_lab_page
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    container = p.page.locator('.here-map-container[data-map-ready="true"]').first
    container.wait_for(timeout=60000)
    before = _share(p, container)
    p.run_cell(1)  # add_layer(Heatmap(data=points))
    rows = _share(p, container)
    p.run_cell(2)  # remove_layer
    removed = _share(p, container)
    p.run_cell(3)  # add_layer(Heatmap.from_data(polars frame))
    buffers = _share(p, container)
    print("magenta share", round(before, 4), round(rows, 4), round(removed, 4), round(buffers, 4))
    assert rows > before + 0.02
    assert rows < 0.6  # a blob around the points, not the whole map
    assert abs(removed - before) < 0.005
    assert buffers > before + 0.02
    assert abs(buffers - rows) < 0.5 * rows  # the same points, the same blob
    assert not p.get_page_errors(), "\n".join(p.get_page_errors(filter_known=False))
