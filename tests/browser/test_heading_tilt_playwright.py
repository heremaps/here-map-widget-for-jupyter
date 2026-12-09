###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Map.heading and Map.tilt in a real browser: heading is a compass heading (0 north up, 90 east up), a plain map
reports 0, and a tilted map that is tall enough draws its streets."""

import base64
import re

import pytest
from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/heading_tilt.ipynb"

# How many distinct colours a PNG has, computed by the page: an empty map is one or two flat colours.
COLOURS = """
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
    const seen = new Set();
    for (let i = 0; i < data.length; i += 16) seen.add((data[i] >> 4) * 256 + (data[i + 1] >> 4) * 16 + (data[i + 2] >> 4));
    return seen.size;
}
"""


def _open(p):
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    maps = p.page.locator('.here-map-container[data-map-ready="true"]')
    maps.nth(2).wait_for(timeout=60000)
    return maps


def _click_above_center(p, container):
    container.scroll_into_view_if_needed()
    p.page.wait_for_timeout(1500)
    box = container.bounding_box()
    p.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.25)
    p.page.wait_for_timeout(800)


def test_heading_is_a_compass_heading_and_a_plain_map_reports_0(jupyter_lab_page):
    p = jupyter_lab_page
    maps = _open(p)
    _click_above_center(p, maps.nth(0))
    _click_above_center(p, maps.nth(1))
    clicks = p.page.locator(".widget-html-content", has_text="clicks:")
    # Above the center is north on the plain map (lat up, lng the same) and east at heading 90 (lng up, lat the same).
    expect(clicks).to_have_text(
        re.compile(r"north:\+0\.00[1-9]\d,[+-]0\.000\d east:[+-]0\.000\d,\+0\.00[1-9]\d"), timeout=15000
    )
    p.run_cell(1)
    expect(p.page.locator(".widget-html-content", has_text="headings:")).to_have_text(
        "headings: north=0 east=90 tilted=0", timeout=15000
    )


@pytest.mark.online  # counts the colours of HERE's own tiles
def test_a_tilted_map_450_px_tall_draws_its_streets(jupyter_lab_page):
    p = jupyter_lab_page
    maps = _open(p)
    tilted = maps.nth(2)
    tilted.scroll_into_view_if_needed()
    p.page.wait_for_timeout(5000)
    colours = p.page.evaluate(COLOURS, base64.b64encode(tilted.screenshot()).decode())
    print("colours", colours)
    assert colours > 200  # streets, labels, parks: about 330; an empty tilted map, with its controls, about 80
