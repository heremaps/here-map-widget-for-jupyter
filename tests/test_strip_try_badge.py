###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""scripts/strip_try_badge.py drops the try-it badge and nothing else."""

import json
import shutil
from pathlib import Path

from scripts.strip_try_badge import strip_notebook

ROOT = Path(__file__).resolve().parents[1]


def _write(path, source):
    nb = {
        "cells": [
            {"cell_type": "markdown", "metadata": {}, "source": source},
            {"cell_type": "code", "metadata": {}, "source": ["[me]: kept\n"], "outputs": [], "execution_count": None},
        ],
        "metadata": {},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    path.write_text(json.dumps(nb), encoding="utf-8")


def test_removes_badge_definitions_and_marker(tmp_path):
    nb = tmp_path / "a.ipynb"
    _write(
        nb,
        [
            "[![tryme][badge]][me]\n",
            "# Title\n",
            "[1]: https://example.org\n",
            "[badge]: https://jupyterlite.rtfd.io/en/latest/_static/badge.svg\n",
            "[me]: https://internal.example/xeus/lab/index.html?path=a.ipynb\n",
            "<!-- github: [me]: https://example.org/xeus/lab/index.html?path=a.ipynb -->",
        ],
    )
    assert strip_notebook(nb) is True
    cells = json.loads(nb.read_text())["cells"]
    assert cells[0]["source"] == ["# Title\n", "[1]: https://example.org\n"]
    assert cells[1]["source"] == ["[me]: kept\n"]  # code cells are untouched


def test_leaves_a_notebook_without_the_badge_alone(tmp_path):
    nb = tmp_path / "b.ipynb"
    _write(nb, ["# Title\n"])
    before = nb.read_text()
    assert strip_notebook(nb) is False
    assert nb.read_text() == before


def test_every_example_notebook_ends_up_without_the_badge(tmp_path):
    shutil.copytree(ROOT / "examples", tmp_path / "examples", ignore=shutil.ignore_patterns(".ipynb_checkpoints"))
    for path in (tmp_path / "examples").rglob("*.ipynb"):
        strip_notebook(path)
        assert "[badge]" not in path.read_text(), path
        assert "[me]" not in path.read_text() or "[me]: kept" in path.read_text(), path
