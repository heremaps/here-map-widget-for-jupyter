#!/bin/bash

###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

# Build the JupyterLite Pyodide site with jl-forge (PyPI).
# jl-forge replaces the former scripts/strip_notebooks.py,
# scripts/pyodide/patch_notebooks.py and scripts/pyodide/generate_install.py.

set -e

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)
ROOT_DIR=$(cd "$SCRIPT_DIR/.." && pwd -P)

PACKAGE_NAME="here-map-widget-for-jupyter"
WHEEL_EXTRAS="contrib,pyodide_notebook_build"
WORKSPACE="$ROOT_DIR/workspace"
PUBLIC_DIR="$WORKSPACE/public"
LITE_FLAVOR="pyodide"
LITE_PUBLIC_DIR="$PUBLIC_DIR/$LITE_FLAVOR"
LITE_DIR="$WORKSPACE/lite-$LITE_FLAVOR"
VENV_DIR="$WORKSPACE/venv-$LITE_FLAVOR"
NOTEBOOKS_DIR="$ROOT_DIR/examples"
CONTENT_NAME="content"

YELLOW='\033[33m'
NC='\033[0m'

# jl-forge for the steps that run outside the build venv (clean). Kernel- and
# env-reading steps (pyodide-install, pyodide-dist) run from the activated
# build venv further down, where jl-forge==0.10.0 is installed on its own.
JLFORGE="${JLFORGE:-jl-forge}"
# JLFORGE_INDEX, when set, is the index jl-forge alone comes from (CI sets it while the ELM
# mirror lacks jl-forge 0.10.0).
command -v "$JLFORGE" >/dev/null 2>&1 ||
    JLFORGE="uvx ${JLFORGE_INDEX:+--default-index $JLFORGE_INDEX} --from jl-forge==0.10.0 jl-forge"

KEEP=false
while [[ $# -gt 0 ]]; do
    case "$1" in
        --content)
            CONTENT_NAME="$2"
            shift 2
            ;;
        --keep)
            KEEP=true
            shift
            ;;
        *)
            shift
            ;;
    esac
done

CONTENT_DIR="$WORKSPACE/$CONTENT_NAME"

if ! $KEEP; then
    printf '%b\n' "${YELLOW}Clean workspace for JupyterLite pyodide${NC}"
    $JLFORGE clean "$WORKSPACE" --root "$ROOT_DIR"
fi

mkdir -p "$LITE_PUBLIC_DIR"
mkdir -p "$CONTENT_DIR"

printf '%b\n' "${YELLOW}Copy notebooks for JupyterLite pyodide${NC}"
NOT_ON_THE_SITE=()
tar -cf - -C "$NOTEBOOKS_DIR" --exclude='.ipynb_checkpoints' "${NOT_ON_THE_SITE[@]}" . 2>/dev/null | tar -xf - -C "$CONTENT_DIR"

printf '%b\n' "${YELLOW}Remove the try-it badge from the pyodide notebooks${NC}"
python3 "$SCRIPT_DIR/strip_try_badge.py" "$CONTENT_DIR"

printf '%b\n' "${YELLOW}Create Python environment for JupyterLite pyodide${NC}"
uv venv --python "${BUILD_PYTHON:-3.13}" "$VENV_DIR"
# shellcheck source=/dev/null
source "$VENV_DIR/bin/activate"

printf '%b\n' "${YELLOW}Install build dependencies for JupyterLite pyodide${NC}"
uv pip install -e ".[${WHEEL_EXTRAS}]" packaging
# jl-forge's one dependency, packaging, is installed above.
uv pip install --no-deps ${JLFORGE_INDEX:+--default-index "$JLFORGE_INDEX"} "jl-forge==0.10.0"
# Without --wheel, uv builds the sdist first and the wheel from it, so the wheel holds the
# tracked files only, never what an earlier build left in build/lib.
rm -rf "$WORKSPACE/dist"
uv build "$ROOT_DIR" --out-dir "$WORKSPACE/dist"
cp "$WORKSPACE/dist/"*.whl "$CONTENT_DIR/"

printf '%b\n' "${YELLOW}Generate install.py next to the wheel${NC}"
# aiohttp is replaced by pyfetch on emscripten.
jl-forge pyodide-install \
    --pyproject "$ROOT_DIR/pyproject.toml" \
    --package-name "$PACKAGE_NAME" \
    --wheel-dir "$CONTENT_DIR" \
    --extras contrib \
    --exclude aiohttp

printf '%b\n' "${YELLOW}Strip and patch notebooks for JupyterLite pyodide${NC}"
jl-forge notebooks "$CONTENT_DIR" --strip --pyodide-install

printf '%b\n' "${YELLOW}Bundle the pure-Python wheels piplite would fetch from PyPI${NC}"
# jupyter lite build indexes <lite-dir>/pypi. pyodide-dist --wheels-dir below then keeps the
# Pyodide distribution packages these wheels need (e.g. markupsafe, through branca -> jinja2),
# which pruning to the project's direct dependencies alone would drop.
jl-forge pyodide-wheels \
    --pyproject "$ROOT_DIR/pyproject.toml" \
    --extras contrib \
    --out-dir "$LITE_DIR/pypi"

printf '%b\n' "${YELLOW}Build Notebooks site for JupyterLite pyodide${NC}"
pushd "$WORKSPACE" >/dev/null
jupyter lite build \
    --contents "$CONTENT_DIR/" \
    --output-dir "$LITE_PUBLIC_DIR" \
    --lite-dir "$LITE_DIR" \
    --pyodide "$(jl-forge pyodide-dist \
        --pyproject "$ROOT_DIR/pyproject.toml" \
        --extras contrib \
        --wheels-dir "$LITE_DIR/pypi" \
        --out "$WORKSPACE/pyodide.tar.bz2")"
popd >/dev/null
deactivate

echo ""
echo "Serve locally:"
echo "python -m http.server 8000 --directory $PUBLIC_DIR 2>/dev/null"
echo ""
echo "JupyterLab UI:"
echo "http://localhost:8000/$LITE_FLAVOR/lab/"
echo ""
echo "Notebook UI:"
echo "http://localhost:8000/$LITE_FLAVOR/tree/"
echo "http://localhost:8000/$LITE_FLAVOR/notebooks/index.html?path=demo.ipynb"
echo ""
