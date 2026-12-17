###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Style(...) in a real browser: the night HARP style, given as a URL, a JSON string or a dict, draws a darker map
than the default style of the same view."""

import base64

NOTEBOOK = "tests/browser/notebooks/styles.ipynb"

# The mean brightness (0 to 255) of a PNG, computed by the page itself: no image library on the Python side.
MEAN_BRIGHTNESS = """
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
    let sum = 0;
    for (let i = 0; i < data.length; i += 4) sum += 0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2];
    return sum / (data.length / 4);
}
"""


def test_the_night_style_draws_a_darker_map_as_a_url_a_json_string_or_a_dict(jupyter_lab_page):
    p = jupyter_lab_page
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    maps = p.page.locator('.here-map-container[data-map-ready="true"]')
    maps.nth(3).wait_for(timeout=60000)
    brightness = []
    for i in range(4):
        container = maps.nth(i)
        container.scroll_into_view_if_needed()
        p.page.wait_for_timeout(3000)  # the tiles of the view
        png = base64.b64encode(container.screenshot()).decode()
        brightness.append(p.page.evaluate(MEAN_BRIGHTNESS, png))
    default, url, text, mapping = brightness
    print("brightness", [round(b) for b in brightness])
    assert default > 180  # the default style is a light map
    for styled in (url, text, mapping):
        assert styled < default - 60
