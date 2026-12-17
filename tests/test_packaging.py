###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""What the wheel ships: the package-data patterns match tracked files only."""

import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "here_map_widget"


def _tracked() -> set[str]:
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run(
        ["git", "ls-files", "src/here_map_widget"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return set(out.stdout.split())


def test_package_data_matches_tracked_files_only():
    patterns = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["setuptools"]["package-data"][
        "here_map_widget"
    ]
    matched = {p.relative_to(ROOT).as_posix() for pattern in patterns for p in PACKAGE.glob(pattern) if p.is_file()}
    assert matched, "the package-data patterns match nothing"
    stray = matched - _tracked()
    assert not stray, f"untracked files would go into the wheel: {sorted(stray)}"


def test_every_tracked_js_file_is_package_data():
    patterns = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["setuptools"]["package-data"][
        "here_map_widget"
    ]
    matched = {p.relative_to(ROOT).as_posix() for pattern in patterns for p in PACKAGE.glob(pattern)}
    js = {f for f in _tracked() if f.startswith("src/here_map_widget/js/")}
    assert js <= matched, f"tracked files left out of the wheel: {sorted(js - matched)}"
