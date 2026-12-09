#!/bin/bash

###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

# Build the JupyterLite xeus-python site with jl-forge (PyPI).
# jl-forge replaces the former scripts/strip_notebooks.py and
# scripts/xeus/create_env.py, and the hand-rolled size/dedup steps.

set -e

WHEEL_NAME="here_map_widget"
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)
ROOT_DIR=$(cd "$SCRIPT_DIR/.." && pwd -P)

WORKSPACE="$ROOT_DIR/workspace"
PUBLIC_DIR="$WORKSPACE/public"
LITE_FLAVOR="xeus"
LITE_PUBLIC_DIR="$PUBLIC_DIR/$LITE_FLAVOR"
VENV_DIR="$WORKSPACE/venv-$LITE_FLAVOR"
NOTEBOOKS_DIR="$ROOT_DIR/examples"
XEUS_CACHE_DIR="${XEUS_CACHE_DIR:-$HOME/.cache/jl-forge/xeus}"
CONTENT_NAME="content"

YELLOW='\033[33m'
NC='\033[0m'

# jl-forge for the steps that run outside the build venv (clean, notebooks,
# size). The env-reading steps (xeus-env, xeus-mount, xeus-pack-config) run
# from the activated build venv further down, where jl-forge==0.10.0 is
# installed alongside jupyterlite-xeus.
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
    printf '%b\n' "${YELLOW}Clean workspace for JupyterLite xeus${NC}"
    $JLFORGE clean "$WORKSPACE" --root "$ROOT_DIR"
fi

mkdir -p "$LITE_PUBLIC_DIR"
mkdir -p "$CONTENT_DIR"

printf '%b\n' "${YELLOW}Copy notebooks for JupyterLite xeus${NC}"
tar -cf - -C "$NOTEBOOKS_DIR" --exclude='.ipynb_checkpoints' . 2>/dev/null | tar -xf - -C "$CONTENT_DIR"

printf '%b\n' "${YELLOW}Remove the try-it badge from the xeus notebooks${NC}"
python3 "$SCRIPT_DIR/strip_try_badge.py" "$CONTENT_DIR"

printf '%b\n' "${YELLOW}Strip notebooks for JupyterLite xeus${NC}"
$JLFORGE notebooks "$CONTENT_DIR" --strip

printf '%b\n' "${YELLOW}Create Python environment for JupyterLite xeus${NC}"
uv venv --python "${BUILD_PYTHON:-3.13}" "$VENV_DIR"
# shellcheck source=/dev/null
source "$VENV_DIR/bin/activate"

printf '%b\n' "${YELLOW}Install build dependencies for JupyterLite xeus${NC}"
export UV_PROJECT_ENVIRONMENT="$VENV_DIR"
uv pip install jupyter_server jupyterlite-core jupyterlab_server jupyterlite-xeus libarchive-c packaging
# jl-forge's own dependency is packaging (and jupyterlite-xeus for the xeus extra), installed above.
uv pip install --no-deps ${JLFORGE_INDEX:+--default-index "$JLFORGE_INDEX"} "jl-forge==0.10.0"

XEUS_EXTRAS=(contrib-xeus migration)

printf '%b\n' "${YELLOW}Build (cached) xeus-python prefix${NC}"
PREFIX=$(jl-forge xeus-env \
    --micromamba \
    --cache-dir "$XEUS_CACHE_DIR" \
    --pyproject "$ROOT_DIR/pyproject.toml" \
    --extras "${XEUS_EXTRAS[@]}")

XEUS_MOUNTS=(--XeusAddon.mounts="$(jl-forge xeus-mount "$ROOT_DIR/src/$WHEEL_NAME" --prefix "$PREFIX")")

printf '%b\n' "${YELLOW}Build site for JupyterLite xeus${NC}"
pushd "$WORKSPACE" >/dev/null
jupyter lite build --apps notebooks --apps tree --apps edit --apps lab \
    --contents "$CONTENT_DIR/" \
    --output-dir "$LITE_PUBLIC_DIR" \
    --XeusAddon.prefix="$PREFIX" \
    --XeusAddon.mount_jupyterlite_content=True \
    --XeusAddon.empack_config="$(jl-forge xeus-pack-config --out "$WORKSPACE/empack.yml")" \
    "${XEUS_MOUNTS[@]}"
popd >/dev/null
deactivate

printf '%b\n' "${YELLOW}Site size for JupyterLite xeus${NC}"
$JLFORGE size "$LITE_PUBLIC_DIR"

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
