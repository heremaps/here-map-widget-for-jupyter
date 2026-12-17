###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""List the functions of the Python and JavaScript sources that are longer than they should be.

Run it from the root of the repository::

    python scripts/function_sizes.py            # report, always exits 0 (a warning)
    python scripts/function_sizes.py --strict   # exit 1 when something is over (the gate it is meant to become)

A function is measured in source lines: its lines from the signature to the end, without the docstring, the blank
lines and the comment-only lines (the same idea as ``sloc-badge`` for modules). A function that holds others is
measured with them, except for the ``setupX`` functions of the JavaScript feature files, which are the container of a
feature and have a limit of their own; the functions inside one are measured one by one.

The JavaScript reader is a brace matcher that knows strings, templates and comments, not a parser: it is good enough
to find a function that is far too long, not to settle one that is a line over.
"""

import argparse
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHON_LIMIT = 60
JS_LIMIT = 60
JS_SETUP_LIMIT = 200
DEFAULT_PATHS = ("src/here_map_widget",)

JS_FUNCTION = re.compile(
    r"(?:async\s+)?function\s+(\w+)\s*\([^)]*\)\s*\{"
    r"|(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>\s*\{"
    r"|(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?function[^{]*\{"
)


def python_sizes(path: Path) -> list[tuple[int, int, str]]:
    """``(source lines, first line, name)`` of every function of a Python file."""
    source = path.read_text(encoding="utf-8")
    lines = source.splitlines()
    sizes = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        skipped = set()
        if ast.get_docstring(node):
            docstring = node.body[0]
            skipped = set(range(docstring.lineno, docstring.end_lineno + 1))
        count = sum(
            1
            for number in range(node.lineno, node.end_lineno + 1)
            if number not in skipped and lines[number - 1].strip() and not lines[number - 1].lstrip().startswith("#")
        )
        sizes.append((count, node.lineno, node.name))
    return sizes


def _blank_out(source: str) -> str:
    """The source with comments, strings and template literals turned into spaces (newlines kept)."""
    out = []
    i, n = 0, len(source)

    def blank(text):
        return re.sub(r"[^\n]", " ", text)

    while i < n:
        char = source[i]
        if source.startswith("//", i):
            end = source.find("\n", i)
            end = n if end < 0 else end
            out.append(" " * (end - i))
            i = end
        elif source.startswith("/*", i):
            end = source.find("*/", i) + 2
            out.append(blank(source[i:end]))
            i = end
        elif char in "\"'`":
            end = i + 1
            while end < n and source[end] != char:
                end += 2 if source[end] == "\\" else 1
            out.append(blank(source[i : end + 1]))
            i = end + 1
        else:
            out.append(char)
            i += 1
    return "".join(out)


def javascript_sizes(path: Path) -> list[tuple[int, int, str]]:
    """``(source lines, first line, name)`` of every function of a JavaScript file."""
    blanked = _blank_out(path.read_text(encoding="utf-8"))
    sizes = []
    for match in JS_FUNCTION.finditer(blanked):
        name = match.group(1) or match.group(2) or match.group(3)
        start = match.end() - 1
        depth = 0
        end = start
        while end < len(blanked):
            if blanked[end] == "{":
                depth += 1
            elif blanked[end] == "}":
                depth -= 1
                if depth == 0:
                    break
            end += 1
        count = sum(1 for line in blanked[start : end + 1].split("\n") if line.strip())
        sizes.append((count, blanked.count("\n", 0, match.start()) + 1, name))
    return sizes


def too_long(paths, python_limit=PYTHON_LIMIT, js_limit=JS_LIMIT, js_setup_limit=JS_SETUP_LIMIT):
    """``(source lines, limit, 'file:line', name)`` of the functions over their limit, longest first."""
    found = []
    for root in paths:
        root = Path(root)
        files = [root] if root.is_file() else sorted(root.rglob("*"))
        for path in files:
            if ".ipynb_checkpoints" in path.parts:
                continue
            if path.suffix == ".py":
                sizes = python_sizes(path)
            elif path.suffix in (".js", ".mjs"):
                sizes = javascript_sizes(path)
            else:
                continue
            for count, line, name in sizes:
                if path.suffix == ".py":
                    limit = python_limit
                else:
                    limit = js_setup_limit if name.startswith("setup") else js_limit
                if count > limit:
                    found.append((count, limit, f"{path}:{line}", name))
    return sorted(found, reverse=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "paths", nargs="*", default=DEFAULT_PATHS, help="files or folders (default: src/here_map_widget)"
    )
    parser.add_argument("--strict", action="store_true", help="exit 1 when a function is over its limit")
    args = parser.parse_args(argv)

    found = too_long(args.paths)
    for count, limit, where, name in found:
        print(f"{count:4d} source lines (limit {limit})  {where}  {name}")
    print(f"{len(found)} function(s) over their limit.")
    return 1 if found and args.strict else 0


if __name__ == "__main__":
    sys.exit(main())
