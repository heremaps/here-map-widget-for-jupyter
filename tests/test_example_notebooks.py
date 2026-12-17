###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Static checks on the example notebooks: no network, no kernel, no API key.

They catch what keeps a notebook from running before any cell does: a cell that is
not valid Python (for example two statements fused by a lost newline) and an import
of a name that ``here_map_widget`` does not provide.

``examples/migration/missing_features`` is skipped for the import check: those
notebooks show 1.x code for features 3.0 dropped, on purpose.
"""

import ast
import json
from pathlib import Path

import pytest

import here_map_widget

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
NOTEBOOKS = sorted(path for path in EXAMPLES.rglob("*.ipynb") if ".ipynb_checkpoints" not in path.parts)
LEGACY_DEMOS = EXAMPLES / "migration" / "missing_features"


def _code_cells(path: Path):
    notebook = json.loads(path.read_text(encoding="utf-8"))
    for index, cell in enumerate(notebook["cells"]):
        if cell["cell_type"] == "code":
            source = "".join(cell["source"])
            # IPython magics and shell escapes are not Python.
            yield index, "\n".join(line for line in source.splitlines() if not line.lstrip().startswith(("%", "!")))


def _id(path: Path) -> str:
    return str(path.relative_to(EXAMPLES))


@pytest.mark.parametrize("path", NOTEBOOKS, ids=_id)
def test_every_code_cell_is_valid_python(path):
    for index, source in _code_cells(path):
        try:
            compile(source, f"{path.name}[{index}]", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT | ast.PyCF_ONLY_AST)
        except SyntaxError as error:
            pytest.fail(f"{path.name} cell {index}: {error.msg}: {source[:100]!r}")


@pytest.mark.parametrize("path", [p for p in NOTEBOOKS if LEGACY_DEMOS not in p.parents], ids=_id)
def test_notebooks_only_import_names_the_package_provides(path):
    for index, source in _code_cells(path):
        tree = compile(source, path.name, "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT | ast.PyCF_ONLY_AST)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "here_map_widget":
                missing = [alias.name for alias in node.names if not hasattr(here_map_widget, alias.name)]
                assert not missing, f"{path.name} cell {index} imports {missing} from here_map_widget"
