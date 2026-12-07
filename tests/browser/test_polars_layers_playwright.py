###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Polars layers in a real browser: two magenta squares, from WKT text and from WKB bytes in a LazyFrame, cover part
of the map, and ``remove_layer`` takes them off again."""

from .test_heatmaps_playwright import _share

NOTEBOOK = "tests/browser/notebooks/polars_layers.ipynb"


def test_polars_frames_are_drawn_as_layers_and_removed(jupyter_lab_page):
    p = jupyter_lab_page
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    container = p.page.locator('.here-map-container[data-map-ready="true"]').first
    container.wait_for(timeout=60000)
    before = _share(p, container)
    p.run_cell(1)  # add_layer of a WKT frame and of a WKB LazyFrame
    drawn = _share(p, container)
    p.run_cell(2)  # remove_layer of both
    removed = _share(p, container)
    print("magenta share", round(before, 4), round(drawn, 4), round(removed, 4))
    assert drawn > before + 0.05
    assert drawn < 0.6  # two squares, not the whole map
    assert abs(removed - before) < 0.005
    output = p.get_cell(1).locator(".jp-OutputArea").inner_text()
    assert "Error" not in output, output
    assert not p.get_page_errors(), "\n".join(p.get_page_errors(filter_known=False))
