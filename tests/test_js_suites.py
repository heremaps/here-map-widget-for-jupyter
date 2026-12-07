###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Runs the node test scripts under ``tests/js`` through pytest.

The JavaScript that backs the widgets is tested by hand-rolled node
scripts that print TAP-ish lines and exit non-zero on failure.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

JS_TEST_DIR = Path(__file__).parent / "js"
JS_TESTS = sorted(JS_TEST_DIR.glob("*.test.mjs"))


@pytest.mark.parametrize("js_test", JS_TESTS, ids=lambda path: path.name)
def test_js_suite(js_test):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")

    result = subprocess.run(
        [node, str(js_test)],
        capture_output=True,
        text=True,
        cwd=js_test.parent,
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(f"{js_test.name} failed:\n{result.stdout}\n{result.stderr}")
