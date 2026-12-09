###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Every notebook of ``examples/`` runs top to bottom in JupyterLab, and the maps it makes come up.

Each notebook is opened in a browser, run with Run All, and saved. The saved file is what is checked: every code cell
ran, none has an error output. A notebook that draws a map must also have a map that is ready in the page, and the
page must not have logged a script error.

It is slow (a notebook takes half a minute or more), so it is a test of its own: deselect it with
``-m "not example_notebooks"``, or run only it with ``-m example_notebooks``.
"""

import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
NOTEBOOKS = sorted(path for path in EXAMPLES.rglob("*.ipynb") if ".ipynb_checkpoints" not in path.parts)

# Notebooks that cannot run here, with the reason. Keep this short: a notebook that fails is a bug to fix, not to list.
NOT_RUN = {}

RUN_TIMEOUT_MS = 600_000
QUIET_MS = 5_000

pytestmark = pytest.mark.example_notebooks


def _id(path: Path) -> str:
    return path.relative_to(EXAMPLES).as_posix()


def _code(path: Path) -> str:
    notebook = json.loads(path.read_text(encoding="utf-8"))
    lines = "\n".join("".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code").splitlines()
    return "\n".join(line for line in lines if not line.lstrip().startswith("#"))


def _clear_outputs(path: Path) -> None:
    """Start from a notebook that has never run, so that a number in a cell's prompt means it ran just now."""
    notebook = json.loads(path.read_text(encoding="utf-8"))
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            cell["outputs"] = []
            cell["execution_count"] = None
    path.write_text(json.dumps(notebook, indent=1), encoding="utf-8")


def _wait_until_the_run_is_over(p) -> None:
    """Wait for Run All to end: a cell has run, none is running, and nothing has changed for a few seconds.

    The cells are not all marked as queued at once, so "none is queued" alone is true between two cells. Waiting for
    quiet also covers a run that stops early on an error.
    """
    p.page.evaluate("window.__runState = null")
    p.page.wait_for_function(
        """
        () => {
            const notebook = document.querySelector('.jp-Notebook:not(.lm-mod-hidden)');
            if (!notebook) return false;
            const prompts = Array.from(notebook.querySelectorAll('.jp-InputPrompt')).map((prompt) => prompt.textContent);
            const running = prompts.some((text) => text.includes('[*]'));
            const done = prompts.filter((text) => /\\[\\d+\\]/.test(text)).length;
            const now = Date.now();
            const state = window.__runState || (window.__runState = { done: -1, since: now });
            if (running || done !== state.done) {
                state.done = done;
                state.since = now;
                return false;
            }
            return done > 0 && now - state.since > QUIET_MS;
        }
        """.replace("QUIET_MS", str(QUIET_MS)),
        timeout=RUN_TIMEOUT_MS,
        polling=500,
    )


def _summary(notebook: dict) -> str:
    """One line per code cell: whether it ran, and the start of what it printed."""
    lines = []
    for index, cell in enumerate(notebook["cells"]):
        if cell["cell_type"] != "code":
            continue
        printed = " ".join("".join(output.get("text", output.get("evalue", ""))) for output in cell.get("outputs", []))
        lines.append(f"cell {index} [{cell.get('execution_count')}] {printed.strip()[:100]!r}")
    return "\n".join(lines)


def _close_all_tabs(p) -> None:
    """Notebooks of the same name (``basemaps.ipynb`` twice) would otherwise be told apart by the tab title alone."""
    p.page.wait_for_selector(".jp-LabShell", timeout=30000)
    p.page.get_by_role("menuitem", name="File", exact=True).click()
    p.page.locator('li.lm-Menu-item[data-command="application:close-all"]').click()
    p.page.wait_for_timeout(500)
    dialog = p.page.get_by_role("button", name="Discard")
    if dialog.count():
        dialog.first.click()
    p.page.wait_for_timeout(500)


def _save(p) -> None:
    p.page.get_by_role("menuitem", name="File", exact=True).click()
    p.page.locator('li.lm-Menu-item[data-command="docmanager:save"]').click()
    p.page.wait_for_timeout(1500)


@pytest.mark.parametrize("path", NOTEBOOKS, ids=_id)
def test_the_notebook_runs_top_to_bottom(jupyter_lab_page, path):
    relative = path.relative_to(EXAMPLES.parent).as_posix()
    if relative in NOT_RUN:
        pytest.skip(NOT_RUN[relative])

    p = jupyter_lab_page
    if not _code(path).strip():
        pytest.skip("no code to run")
    _clear_outputs(p.root_dir / relative)
    _close_all_tabs(p)
    p.open_notebook(relative)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(3000)
    # Run All is sometimes dropped after the first cells (seen once, on a notebook that then ran fine). A run that
    # stops without an error is run again; a cell that fails, or never runs, still fails the test.
    for attempt in range(3):
        p.run_all_cells()
        _wait_until_the_run_is_over(p)
        _save(p)
        saved = json.loads((p.root_dir / relative).read_text(encoding="utf-8"))
        code_cells = [
            cell for cell in saved["cells"] if cell["cell_type"] == "code" and "".join(cell["source"]).strip()
        ]
        has_error = any(
            output.get("output_type") == "error" for cell in saved["cells"] for output in cell.get("outputs", [])
        )
        if has_error or all(cell.get("execution_count") is not None for cell in code_cells):
            break

    errors = [
        f"cell {index}: {output.get('ename')}: {output.get('evalue')}"
        for index, cell in enumerate(saved["cells"])
        for output in cell.get("outputs", [])
        if output.get("output_type") == "error"
    ]
    assert not errors, "\n".join(errors)
    not_run = [cell for cell in code_cells if cell.get("execution_count") is None]
    assert not not_run, f"{len(not_run)} of {len(code_cells)} code cells did not run\n{_summary(saved)}"

    # this package's Map, not a MapLibre or other ``x.Map(``, nor a JavaScript ``new Map(``
    if re.search(r"(?<![\w.])(?<!new )Map\(", _code(path)):
        expect(p.page.locator('.here-map-container[data-map-ready="true"]').first).to_be_attached(timeout=30000)
    assert not p.get_page_errors(), "\n".join(p.get_page_errors(filter_known=False))
