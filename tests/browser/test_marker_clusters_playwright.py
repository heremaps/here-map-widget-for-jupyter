###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""A MarkerCluster is drawn as clusters, and tapping one opens its bubble with the number of points."""

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/marker_clusters.ipynb"


def test_tapping_a_cluster_opens_a_bubble_with_its_number_of_points(jupyter_lab_page):
    p = jupyter_lab_page
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    container = p.page.locator('.here-map-container[data-map-ready="true"]').first
    container.wait_for(timeout=60000)
    container.scroll_into_view_if_needed()
    p.page.wait_for_timeout(3000)

    box = container.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    for dy in (0, -12, -24, 12):  # the cluster icon is drawn around its position
        p.page.mouse.click(x, y + dy)
        if container.locator(".H_ib_content", has_text="points").count():
            break
        p.page.wait_for_timeout(500)
    expect(container.locator(".H_ib_content", has_text="8 points")).to_be_visible(timeout=10000)
