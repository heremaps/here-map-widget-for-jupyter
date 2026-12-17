###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Offline, the test kernel may reach only the machine itself (``offline_kernel/sitecustomize.py``).

A request from Python to another host is refused and listed; the test that made it would fail at teardown, so this one
takes the request it expects with ``take_kernel_requests``.
"""

import pytest
from playwright.sync_api import expect

from . import offline_network

pytestmark = pytest.mark.skipif(offline_network.mode() != "offline", reason="the guard is on in offline mode only")


def test_offline_the_kernel_is_refused_a_host_outside_the_machine_and_the_request_is_listed(jupyter_lab_page):
    p = jupyter_lab_page
    p.open_notebook("tests/browser/notebooks/kernel_network.ipynb")
    p.select_kernel(p.kernel_display_name)

    p.run_cell(0)

    output = p.get_cell(0).locator(".jp-OutputArea-output")
    expect(output).to_have_text("outside: refused (URLError); loopback: ok", timeout=30000)
    assert p.take_kernel_requests() == ["example.com:443"]
