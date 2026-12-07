###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Two maps in two cells of one notebook both draw, and the page loads the SDK core once.

anywidget evaluates the module of each widget on its own. When the "load once" guard of here_map_sdk.js was a module
variable, the second map ran the patched SDK core a second time, from a new Blob URL; the SDK's event code then
recursed until the stack overflowed and the second map stayed blank.
"""

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/two_maps.ipynb"

# The SDK core is either the patched copy, run from a blob: URL, or the CDN script when patching fails.
CORE_SCRIPTS = """() => [...document.querySelectorAll("script[src]")]
  .filter((s) => s.src.startsWith("blob:") || s.src.endsWith("/mapsjs-core.js")).length"""


def test_two_maps_in_two_cells_both_draw_and_the_sdk_core_runs_once(jupyter_lab_page):
    p = jupyter_lab_page
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    for cell in (0, 1):
        p.run_cell(cell)
        p.page.wait_for_timeout(2000)

    ready = p.page.locator('.here-map-container[data-map-ready="true"]')
    expect(ready).to_have_count(2, timeout=60000)
    assert p.page.evaluate(CORE_SCRIPTS) == 1
    assert not p.get_page_errors(), "\n".join(p.get_page_errors(filter_known=False))
