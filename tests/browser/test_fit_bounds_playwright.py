###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""``fit_bounds`` before the first view: the camera that view publishes does not cancel the saved fit."""

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/fit_bounds.ipynb"


def _text(p, start):
    return p.page.locator(".widget-html-content", has_text=start)


def test_the_first_view_keeps_the_saved_fit_and_a_later_center_cancels_it(jupyter_lab_page):
    p = jupyter_lab_page
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    p.page.locator('.here-map-container[data-map-ready="true"]').first.wait_for(timeout=60000)
    p.page.wait_for_timeout(4000)  # the view fits, publishes its camera and says it is ready

    p.run_cell(1)
    expect(_text(p, "fit after the first view:")).to_have_text(
        "fit after the first view: [[47, 5], [55, 15]]", timeout=15000
    )

    p.run_cell(2)
    expect(_text(p, "fit after center:")).to_have_text("fit after center: []", timeout=15000)
    assert not p.get_page_errors(), "\n".join(p.get_page_errors(filter_known=False))
