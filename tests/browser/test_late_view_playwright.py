###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""A second view of a map that joins after a one-off command, in a real browser.

Once a view has said it is ready (``_ready``), ``add_object`` sends a one-off command to the open views and leaves
``_circles_data`` as it was. A view shown after that is built from the lists; when it says it is ready, the map syncs
the circles in full, so the late view draws the circle too, and the first one still does.
"""

import base64

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/late_view.ipynb"

# How many pixels of a PNG are the circle's red, computed by the page.
RED = """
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
    let red = 0;
    for (let i = 0; i < data.length; i += 4) if (data[i] > 220 && data[i + 1] < 60 && data[i + 2] < 60) red += 1;
    return red;
}
"""


def _red(p, view):
    view.scroll_into_view_if_needed()
    p.page.wait_for_timeout(1500)
    return p.page.evaluate(RED, base64.b64encode(view.screenshot()).decode())


def test_a_late_view_draws_what_a_one_off_add_sent_before_it_joined(jupyter_lab_page):
    p = jupyter_lab_page
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    views = p.page.locator('.here-map-container[data-map-ready="true"]')

    p.run_cell(0)
    views.first.wait_for(timeout=60000)
    p.page.wait_for_timeout(1000)  # the view sends _ready once it is built; give the kernel time to receive it
    p.run_cell(1)
    expect(p.page.locator(".widget-html-content", has_text="state:")).to_have_text(
        "state: rendered=True listed=0", timeout=15000
    )
    first = _red(p, views.nth(0))

    p.run_cell(2)
    expect(views).to_have_count(2, timeout=60000)
    p.page.wait_for_timeout(1000)  # the late view sends _ready once it is built, and the map answers with a full sync
    p.run_cell(3)
    expect(p.page.locator(".widget-html-content", has_text="after the late view:")).to_have_text(
        "after the late view: listed=1", timeout=15000
    )
    p.page.wait_for_timeout(1500)
    after = [_red(p, views.nth(0)), _red(p, views.nth(1))]
    print("red pixels", first, after)

    assert first > 2000  # the first view drew the circle sent as a one-off command
    assert min(after) > first / 2  # the full sync that answered the late view's _ready brought it to both
    assert not p.get_page_errors(), "\n".join(p.get_page_errors(filter_known=False))
