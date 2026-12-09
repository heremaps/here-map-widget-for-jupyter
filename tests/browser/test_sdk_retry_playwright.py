###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""A map made after the download of the HERE SDK failed gets through: the failure does not stay in the page."""

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/sdk_retry.ipynb"


def test_a_map_made_after_a_failed_sdk_download_is_drawn(jupyter_lab_page):
    p = jupyter_lab_page
    state = {"blocked": 0, "allowed": 0}

    # The first load asks twice: the fetch of the core to patch it, then the plain script tag it falls back to.
    def first_download_fails(route):
        if state["blocked"] < 2:
            state["blocked"] += 1
            route.abort()
        else:
            state["allowed"] += 1
            route.continue_()

    p.page.route("**/mapsjs-core.js", first_download_fails)
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)

    p.run_cell(0)
    expect(p.page.locator(".here-map-error", has_text="Failed to load")).to_be_visible(timeout=30000)
    assert state["blocked"] == 2

    p.run_cell(1)
    expect(p.page.locator('.here-map-container[data-map-ready="true"]').first).to_be_attached(timeout=60000)
    assert state["allowed"] >= 1
