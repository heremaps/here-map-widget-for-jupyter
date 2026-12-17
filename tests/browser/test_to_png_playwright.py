###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""``Map.to_png`` in a real browser: the view captures the map, a later cell finds the file, the same bytes in
``last_png`` and the callback called, and the notebook shows the image (``IPython.display.Image``)."""

import re

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/to_png.ipynb"

# The size of the image the notebook shows, and how many of its pixels are the circle's red, read in the page.
SHOWN = """
(img) => {
    const canvas = document.createElement('canvas');
    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    const context = canvas.getContext('2d');
    context.drawImage(img, 0, 0);
    const { data } = context.getImageData(0, 0, canvas.width, canvas.height);
    let red = 0;
    for (let i = 0; i < data.length; i += 4) if (data[i] > 220 && data[i + 1] < 60 && data[i + 2] < 60) red += 1;
    return { width: img.naturalWidth, height: img.naturalHeight, red, src: img.src.slice(0, 22) };
}
"""


def test_to_png_writes_the_image_the_view_captured(jupyter_lab_page):
    p = jupyter_lab_page
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    view = p.page.locator('.here-map-container[data-map-ready="true"]').first

    p.run_cell(0)
    view.wait_for(timeout=60000)
    p.page.wait_for_timeout(1500)  # the view sends _ready once it is built; give the kernel time to receive it
    p.run_cell(1)
    p.page.wait_for_timeout(1500)  # the view answers once that cell has finished
    p.run_cell(2)

    output = p.get_cell(2).locator(".jp-OutputArea-output")
    expect(output).to_have_text(re.compile(r"png: True \d+x300 same=True callback=True"), timeout=30000)
    width = int(re.search(r"(\d+)x300", output.inner_text()).group(1))
    assert width > 300  # the width of the view, in CSS pixels

    p.run_cell(3)
    image = p.get_cell(3).locator(".jp-OutputArea-output img")
    expect(image).to_be_visible(timeout=30000)
    image.evaluate("(img) => img.decode()")
    shown = image.evaluate(SHOWN)
    print("shown", shown)
    assert shown["src"] == "data:image/png;base64,"
    assert (shown["width"], shown["height"]) == (width, 300)  # the file's image, at its own size
    assert shown["red"] > 2000  # the circle of the map is in it
    assert not p.get_page_errors(), "\n".join(p.get_page_errors(filter_known=False))
