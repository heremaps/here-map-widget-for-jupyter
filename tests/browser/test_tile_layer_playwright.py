###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""A TileLayer asks its server for tiles over the HERE base layer, shows its attribution, and leaves when removed."""

import base64
import re

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/tile_layer.ipynb"
TILES = re.compile(r"^https://overlay\.example\.test/(\d+)/(\d+)/(\d+)\.png$")
HERE_TILES = re.compile(r"^https://[^/]*\.(hereapi|here)\.com/")
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def test_a_tile_layer_is_drawn_over_the_here_base_layer_and_removed(jupyter_lab_page):
    p = jupyter_lab_page
    overlay, here = [], []

    def answer(route):
        overlay.append(route.request.url)
        route.fulfill(status=200, content_type="image/png", body=PNG, headers={"access-control-allow-origin": "*"})

    p.page.route(TILES, answer)
    p.page.on("request", lambda request: here.append(request.url) if HERE_TILES.match(request.url) else None)

    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    # The tiles keep the engine busy while they arrive: wait for the map to be ready once, not to stay ready.
    container = p.page.locator(".here-map-container").first
    expect(container).to_have_attribute("data-map-render-revision", re.compile(r"^[1-9]\d*$"), timeout=60000)
    p.page.wait_for_timeout(2000)

    assert overlay, "the map asked the tile layer's server for nothing"
    assert here, "the HERE base layer is not drawn under the tile layer"
    assert {int(TILES.match(url).group(1)) for url in overlay} <= set(range(10, 15))
    expect(container.get_by_text("(c) the test overlay")).to_be_attached(timeout=10000)

    p.run_cell(1)
    p.page.wait_for_timeout(1000)
    asked = len(overlay)
    box = container.bounding_box()
    p.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    p.page.mouse.down()
    p.page.mouse.move(box["x"] + box["width"] / 2 - 300, box["y"] + box["height"] / 2, steps=10)
    p.page.mouse.up()
    p.page.wait_for_timeout(3000)
    assert len(overlay) == asked, "the removed layer still asks for tiles after the map moved"
    expect(container.get_by_text("(c) the test overlay")).to_have_count(0, timeout=10000)
