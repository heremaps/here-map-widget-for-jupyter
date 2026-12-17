###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""A map with an external basemap asks that tile server for its tiles, and asks HERE again once the basemap is cleared."""

import base64
import re

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/external_basemap.ipynb"
TILES = re.compile(r"^https://tiles\.example\.test/(\d+)/(\d+)/(\d+)\.png$")
HERE_TILES = re.compile(r"^https://[^/]*\.(hereapi|here)\.com/")

# A 1 x 1 transparent PNG.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def test_the_map_asks_the_external_tile_server_and_goes_back_to_here_when_the_basemap_is_cleared(jupyter_lab_page):
    p = jupyter_lab_page
    tile_requests = []

    def answer(route):
        tile_requests.append(route.request.url)
        route.fulfill(status=200, content_type="image/png", body=PNG, headers={"access-control-allow-origin": "*"})

    p.page.route(TILES, answer)
    here_requests = []
    p.page.on("request", lambda request: here_requests.append(request.url) if HERE_TILES.match(request.url) else None)

    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    container = p.page.locator('.here-map-container[data-map-ready="true"]').first
    container.wait_for(timeout=60000)
    p.page.wait_for_timeout(2000)

    assert tile_requests, "the map asked the external tile server for nothing"
    zooms = {int(TILES.match(url).group(1)) for url in tile_requests}
    assert zooms <= set(range(10, 15)), zooms  # the tiles of the zoom the map shows, give or take a level
    expect(container.get_by_text("(c) the test tiles")).to_be_attached(timeout=10000)

    asked_before = len(here_requests)
    p.run_cell(1)
    p.page.wait_for_timeout(5000)
    assert len(here_requests) > asked_before, "after clearing the basemap the map did not ask HERE for tiles"
