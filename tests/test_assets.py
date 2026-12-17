###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The frontend is one text assembled from several files; a forgotten file works in node and breaks in the browser."""

import json
import re
import shutil
import subprocess

import pytest

from here_map_widget import _assets

JS_DIR = _assets._JS_DIR

NODE = shutil.which("node")


def test_every_logic_file_is_in_the_assembled_frontend():
    on_disk = {path.name for path in JS_DIR.glob("here_map_logic*.js")}
    assert on_disk == {name for name in _assets._LOGIC_PARTS if name.startswith("here_map_logic")}


def test_every_feature_file_is_in_the_assembled_frontend():
    on_disk = {path.name for path in JS_DIR.glob("here_map_*.js") if not path.name.startswith("here_map_logic")}
    assert on_disk == set(_assets._FEATURE_PARTS)
    for name in _assets._FEATURE_PARTS:
        assert (JS_DIR / name).read_text() in _assets._MAP_ESM


def test_the_parts_come_before_the_file_that_puts_them_together():
    names = list(_assets._LOGIC_PARTS)
    parts = [name for name in names if name.startswith("here_map_logic_")]
    assert parts, "no logic part found"
    assert all(names.index(part) < names.index("here_map_logic.js") for part in parts)


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_the_assembled_text_gives_the_same_helpers_as_requiring_the_file():
    script = f"""
    const fs = require("fs"), vm = require("vm"), path = require("path");
    const dir = {json.dumps(str(JS_DIR))};
    const names = {json.dumps(list(_assets._LOGIC_PARTS))};
    const text = names.map((n) => fs.readFileSync(path.join(dir, n), "utf8")).join("\\n");
    const context = {{}}; context.globalThis = context; vm.createContext(context); vm.runInContext(text, context);
    const loaded = context.hereMapLogic;
    const required = require(path.join(dir, "here_map_logic.js"));
    const same = (a, b) => typeof a === "function" ? a.toString() === b.toString() : JSON.stringify(a) === JSON.stringify(b);
    console.log(JSON.stringify({{
      browserKeys: Object.keys(loaded).sort(),
      nodeKeys: Object.keys(required).sort(),
      different: Object.keys(required).filter((k) => !same(required[k], loaded[k])),
    }}));
    """
    result = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True)
    report = json.loads(result.stdout)
    assert report["browserKeys"] == report["nodeKeys"]
    assert len(report["nodeKeys"]) > 40
    assert report["different"] == []
    assert not any(key.startswith("_") for key in report["browserKeys"])


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_setup_heatmaps_adds_a_layer_per_heatmap_and_removes_them_on_resync_and_dispose():
    script = f"""
    const fs = require("fs"), vm = require("vm"), path = require("path");
    const dir = {json.dumps(str(JS_DIR))};
    const logic = require(path.join(dir, "here_map_logic.js"));
    const context = {{}}; vm.createContext(context);
    vm.runInContext(fs.readFileSync(path.join(dir, "here_map_heatmap.js"), "utf8") + "\\nthis.setupHeatmaps = setupHeatmaps;", context);
    const added = [], removed = [], providers = [];
    class Provider {{ constructor(options) {{ this.options = options; this.points = []; providers.push(this); }} addData(p) {{ this.points.push(...p); }} }}
    class TileLayer {{ constructor(provider) {{ this.provider = provider; }} }}
    const H = {{ data: {{ heatmap: {{ Provider, DataPoint: class {{ constructor(lat, lng, value) {{ Object.assign(this, {{ lat, lng, value }}); }} }}, Colors: class {{ constructor(stops, interpolate) {{ this.stops = stops; this.interpolate = interpolate; }} }} }} }}, map: {{ layer: {{ TileLayer }} }} }};
    const map = {{ addLayer: (l) => added.push(l), removeLayer: (l) => removed.push(l) }};
    let data = [{{ data: [{{ lat: 1, lng: 2, value: 3 }}, {{ lat: 4, lng: 5 }}], opacity: 0.5, colors: {{ 0: "blue", 1: "red" }}, interpolate: true }}];
    const model = {{ get: (name) => (name === "_heatmaps_data" ? data : undefined) }};
    const heatmaps = context.setupHeatmaps({{ H, map, model, logic }});
    heatmaps.sync();
    const first = added.slice();
    data = [{{ data: [] }}, {{ data: [] }}];
    heatmaps.sync();
    const afterResync = {{ added: added.length, removed: removed.length, removedFirst: removed[0] === first[0] }};
    heatmaps.dispose();
    console.log(JSON.stringify({{
      firstCount: first.length,
      points: providers[0].points.length,
      opacity: providers[0].options.opacity,
      interpolate: providers[0].options.colors.interpolate,
      afterResync,
      removedAfterDispose: removed.length,
    }}));
    """
    result = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == {
        "firstCount": 1,
        "points": 2,
        "opacity": 0.5,
        "interpolate": True,
        "afterResync": {"added": 3, "removed": 1, "removedFirst": True},
        "removedAfterDispose": 3,
    }


# The namespace. The parts are concatenated into one ES module, so a name declared at the top of two of them breaks
# the whole module (SyntaxError), and what they put on globalThis is shared with every other script of the page.

ASSEMBLY = (*_assets._VENDOR_PARTS, *_assets._LOGIC_PARTS, *_assets._FEATURE_PARTS, "here_map.mjs")
CREDENTIALS_ASSEMBLY = ("credentials_loader_logic.js", "credentials_loader.mjs")

# A write to the page: `root.x = ` in the logic's wrapper (root is globalThis), `globalThis.x = `, `globalThis[X] = `.
GLOBAL_WRITE = re.compile(
    r"\b(?:root|globalThis|window|self)(?:\.([A-Za-z_$][\w$]*)|\[([A-Za-z_$][\w$]*)\])\s*(?:=(?!=)|\?\?=|\|\|=)"
)
STRING_CONSTANT = re.compile(r"^const ([A-Za-z_$][\w$]*) = \"([^\"]*)\";", re.MULTILINE)
TOP_LEVEL = re.compile(
    r"^(?:export\s+)?(?:async\s+)?(?:function\*?|const|let|var|class)\s+([A-Za-z_$][\w$]*|\{[^}]*\})", re.MULTILINE
)


def _page_writes(name: str) -> set[str]:
    text = (JS_DIR / name).read_text()
    constants = dict(STRING_CONSTANT.findall(text))
    return {attribute or constants.get(key, f"<{key}>") for attribute, key in GLOBAL_WRITE.findall(text)}


def _top_level_names(name: str) -> list[str]:
    names = []
    for declared in TOP_LEVEL.findall((JS_DIR / name).read_text()):
        if declared.startswith("{"):  # const { a, b: c } = ...
            names += [part.split(":")[-1].strip() for part in declared.strip("{}").split(",") if part.strip()]
        else:
            names.append(declared)
    return names


def test_the_page_globals_carry_the_widget_prefix():
    assert len(set(_assets._PAGE_GLOBALS)) == len(_assets._PAGE_GLOBALS)
    assert all(name.startswith(("hereMap", "__hereMap")) for name in _assets._PAGE_GLOBALS)


def test_the_frontend_writes_only_the_listed_names_on_the_page():
    written = {name: _page_writes(name) for name in (*ASSEMBLY, *CREDENTIALS_ASSEMBLY)}
    unlisted = {name: sorted(writes - set(_assets._PAGE_GLOBALS)) for name, writes in written.items()}
    assert {name: writes for name, writes in unlisted.items() if writes} == {}
    assert set().union(*written.values()) == set(_assets._PAGE_GLOBALS)  # no listed name is left unused


@pytest.mark.parametrize(
    ("assembly", "at_least"), [(ASSEMBLY, 80), (CREDENTIALS_ASSEMBLY, 15)], ids=["map", "credentials"]
)
def test_no_two_files_of_a_module_declare_the_same_top_level_name(assembly, at_least):
    first = {}
    clashes = []
    for name in assembly:
        for declared in _top_level_names(name):
            if declared in first:
                clashes.append(f"{declared}: {first[declared]} and {name}")
            first.setdefault(declared, name)
    assert clashes == []
    assert len(first) >= at_least  # the pattern still finds the declarations


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_evaluating_the_modules_leaves_only_the_listed_names_on_the_page(tmp_path):
    # Something else of the page may already hold one of the names (another version of the widget): the module puts
    # its own there before it reads them, so it runs with its own helpers.
    from here_map_widget.credentials import _CREDENTIALS_LOADER_ESM

    modules = {"map": _assets._MAP_ESM, "credentials": _CREDENTIALS_LOADER_ESM}
    for name, text in modules.items():
        (tmp_path / f"{name}.mjs").write_text(text, encoding="utf-8")
    script = f"""
    const {{ pathToFileURL }} = require("url");
    const listed = {json.dumps(list(_assets._PAGE_GLOBALS))};
    const report = {{}};
    (async () => {{
      for (const name of {json.dumps(list(modules))}) {{
        const before = new Set(Object.getOwnPropertyNames(globalThis));
        const sentinels = {{}};
        for (const key of listed) if (!(key in globalThis)) globalThis[key] = sentinels[key] = {{ notOurs: true }};
        const module = await import(pathToFileURL({json.dumps(str(tmp_path))} + "/" + name + ".mjs").href);
        report[name] = {{
          added: Object.getOwnPropertyNames(globalThis).filter((key) => !before.has(key)).sort(),
          stillForeign: listed.filter((key) => sentinels[key] && globalThis[key] === sentinels[key]),
          exported: Object.keys(module.default || {{}}).sort(),
        }};
        for (const key of listed) delete globalThis[key];
      }}
      console.log(JSON.stringify(report));
    }})();
    """
    result = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True)
    report = json.loads(result.stdout)
    for name in modules:
        assert set(report[name]["added"]) <= set(_assets._PAGE_GLOBALS), name
    assert report["map"]["exported"] == ["render"]
    # Evaluating the module replaces what was there; the SDK promise is set only when a map loads the SDK.
    assert report["map"]["stillForeign"] == ["__hereMapWidgetSdk"]
    assert set(report["credentials"]["stillForeign"]) == set(_assets._PAGE_GLOBALS) - {"hereMapCredentialsLogic"}


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_helper_name_belongs_to_one_part_of_the_logic():
    script = f"""
    const fs = require("fs"), vm = require("vm"), path = require("path");
    const dir = {json.dumps(str(JS_DIR))};
    const parts = ["here_map_logic_core.js", "here_map_logic_geo.js", "here_map_logic_style.js"];
    const keys = parts.map((p) => Object.keys(require(path.join(dir, p))).filter((k) => !k.startsWith("_")));
    const shared = keys.flatMap((k, i) => k.filter((name) => keys.some((other, j) => j !== i && other.includes(name))));
    const context = {{ hereMapLogicCore: {{ same: 1 }}, hereMapLogicGeo: {{ same: 2 }}, hereMapLogicStyle: {{}} }};
    context.globalThis = context;
    vm.createContext(context);
    let error = null;
    try {{ vm.runInContext(fs.readFileSync(path.join(dir, "here_map_logic.js"), "utf8"), context); }}
    catch (e) {{ error = e.message; }}
    console.log(JSON.stringify({{ shared: [...new Set(shared)], error, merged: !!context.hereMapLogic }}));
    """
    result = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == {
        "shared": [],
        "error": "hereMapLogic: same is defined by two of its parts",
        "merged": False,
    }


def test_supercluster_comes_first_in_the_assembled_frontend():
    assert _assets._MAP_ESM.startswith((JS_DIR / "vendor_supercluster.js").read_text())
    assert "const HereMapSupercluster = " in _assets._MAP_ESM
