#!/usr/bin/env python3

###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Remove the "try it in JupyterLite" badge from the notebooks of a directory, in place.

The badge links a notebook shown on a Git host to the hosted JupyterLite site. Inside
that site it is a link to itself, so the notebooks copied into the JupyterLite content must
not carry it.

Usage: strip_try_badge.py DIR
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# The badge line, its two link definitions and the public-copy marker that follows them.
_DROP = re.compile(
    r"^\s*(\[!\[[^\]]*\]\[badge\]\]\[me\]"
    r"|\[badge\]:.*"
    r"|\[me\]:.*"
    r"|<!--\s*github:\s*\[me\]:.*-->)\s*$"
)


def _strip_source(source: list[str]) -> list[str]:
    return [line for line in source if not _DROP.match(line.rstrip("\n"))]


def strip_notebook(path: Path) -> bool:
    """Strip one notebook. Return True when it changed."""
    text = path.read_text(encoding="utf-8")
    nb = json.loads(text)
    changed = False
    for cell in nb.get("cells", []):
        if cell.get("cell_type") != "markdown":
            continue
        source = cell.get("source", [])
        if isinstance(source, str):
            source = source.splitlines(keepends=True)
        new = _strip_source(source)
        if new != source:
            cell["source"] = new
            changed = True
    if changed:
        path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return changed


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    count = sum(
        strip_notebook(p) for p in sorted(Path(argv[1]).rglob("*.ipynb")) if ".ipynb_checkpoints" not in p.parts
    )
    print(f"Removed the try-it badge from {count} notebook(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
