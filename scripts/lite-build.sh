#!/bin/bash

###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

# Build both JupyterLite sites (xeus-python and Pyodide), then make them
# fully offline, deduplicate shared files and print the serve URLs with
# jl-forge (PyPI).

set -e

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)
PUBLIC_DIR="$(cd "$SCRIPT_DIR/.." && pwd -P)/workspace/public"

# These post-build steps read no kernel, so uvx is fine when jl-forge is not
# already on PATH (the sub-build venvs have deactivated by now).
JLFORGE="${JLFORGE:-jl-forge}"
# JLFORGE_INDEX, when set, is the index jl-forge alone comes from (CI sets it while the ELM
# mirror lacks jl-forge 0.10.0).
command -v "$JLFORGE" >/dev/null 2>&1 ||
    JLFORGE="uvx ${JLFORGE_INDEX:+--default-index $JLFORGE_INDEX} --from jl-forge==0.10.0 jl-forge"

"$SCRIPT_DIR/xeus.sh" --content content-xeus
"$SCRIPT_DIR/pyodide.sh" --content content-pyodide --keep

# Serve the files the built sites still fetch from other hosts, hardlink the
# files the two sites share, then list the serve command and notebook URLs.
$JLFORGE self-host "$PUBLIC_DIR"
$JLFORGE dedup "$PUBLIC_DIR"
# Without these two lab extensions a site builds fine but no map renders: fail
# the build instead.
$JLFORGE extensions "$PUBLIC_DIR" --require anywidget --require @jupyter-widgets/jupyterlab-manager
$JLFORGE urls "$PUBLIC_DIR"
