###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The pure modules of the package import only the standard library and each other.

They hold the logic that needs no widget: WKT parsing, styling, the configs, geometry and GeoJSON helpers. Keeping
``anywidget``, ``traitlets`` and the widget classes out of them keeps that logic testable on its own. An import under
``if TYPE_CHECKING:`` is only for annotations and does not count. Every import counts otherwise, at module level or
inside a function.
"""

import ast
import sys
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "here_map_widget"
PURE = (
    "_geometry",
    "_protocol",
    "_serialize",
    "_wkt",
    "configs",
    "export_html",
    "geojson_utils",
    "styling",
    "types",
)


def _is_type_checking(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )


def _imports(tree: ast.AST):
    """``(line, module)`` for every import that runs, leaving out the body of ``if TYPE_CHECKING:``."""
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.If) and _is_type_checking(node.test):
            yield from (item for child in node.orelse for item in _imports(child))
            continue
        if isinstance(node, ast.Import):
            yield from ((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield node.lineno, "." * node.level + (node.module or "")
        yield from _imports(node)


def _allowed(module: str) -> bool:
    if module.startswith("."):
        return module.lstrip(".").split(".")[0] in PURE
    top, _, rest = module.partition(".")
    if top == "here_map_widget":
        return rest.split(".")[0] in PURE
    return top in sys.stdlib_module_names or top == "__future__"


@pytest.mark.parametrize("name", PURE)
def test_a_pure_module_imports_only_the_standard_library_and_other_pure_modules(name):
    tree = ast.parse((PACKAGE / f"{name}.py").read_text(encoding="utf-8"))
    others = [f"line {line}: {module}" for line, module in _imports(tree) if not _allowed(module)]
    assert not others, f"{name}.py imports outside the pure modules and the standard library: {others}"


def test_the_check_sees_function_local_imports_and_skips_type_checking_blocks():
    tree = ast.parse(
        "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n    from .objects import Circle\n"
        "def f():\n    import traitlets\n"
    )
    assert [module for _, module in _imports(tree) if not _allowed(module)] == ["traitlets"]
