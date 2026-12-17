###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The frontend of ``CredentialsLoader``, as the browser gets it, run in node with a fake page.

It shows a key while it has no credentials and a tick once it has; it takes them from the browser's storage, then from
a file next to the page, then from a file dropped or chosen; and it flashes red for a file that is not credentials.
"""

import json
import shutil
import subprocess

import pytest

from here_map_widget.credentials import _CREDENTIALS_LOADER_ESM

NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

VALID = "here.api.key = a-key\n"

HARNESS = r"""
import { readFileSync } from "node:fs";
const scenario = JSON.parse(readFileSync(process.argv[3], "utf8"));

class FakeElement {
  constructor(tag) { this.tag = tag; this.children = []; this.style = {}; this.listeners = {}; this.innerHTML = ""; }
  appendChild(child) { this.children.push(child); return child; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  fire(type, event = {}) { for (const fn of this.listeners[type] || []) fn({ preventDefault() {}, ...event }); }
  click() { this.clicked = (this.clicked || 0) + 1; }
}
globalThis.document = { createElement: (tag) => new FakeElement(tag), baseURI: "http://site.test/lab/" };

// The browser's storage: an IndexedDB with one store, kept in memory.
const stored = new Map(scenario.stored ? [["credentials.properties", new Blob([scenario.stored])]] : []);
const request = (result) => { const r = { result }; setTimeout(() => r.onsuccess && r.onsuccess(), 0); return r; };
globalThis.indexedDB = {
  open: () => {
    const r = request({ transaction: () => ({
      objectStore: () => ({ get: (key) => request(stored.get(key)), put: (value, key) => stored.set(key, value) }),
      set oncomplete(fn) { setTimeout(fn, 0); },
    }) });
    return r;
  },
};
// The files next to the page.
const fetched = [];
globalThis.fetch = async (url) => {
  fetched.push(String(url));
  const text = (scenario.colocated || {})[String(url).split("/").pop()];
  return text === undefined ? { ok: false } : { ok: true, text: async () => text };
};

const state = { active_config: {}, _raw_text_sync: "" };
const listeners = {};
const saved = [];
const model = {
  get: (name) => state[name],
  set: (name, value) => { state[name] = value; },
  save_changes: () => saved.push({ ...state }),
  on: (name, fn) => (listeners[name] ||= []).push(fn),
};

const bundle = await import(`data:text/javascript;base64,${Buffer.from(readFileSync(process.argv[2], "utf8")).toString("base64")}`);
const el = new FakeElement("div");
bundle.default.render({ model, el });
const zone = el.children[0].children[0];
const label = zone.children[1];
const tick = () => new Promise((resolve) => setTimeout(resolve, 30));
await tick();
const result = { first: label.innerHTML, rawText: state._raw_text_sync, saves: saved.length, fetched: fetched.map((u) => u.split("/").pop()) };

if (scenario.drop !== undefined) {
  zone.fire("drop", { dataTransfer: { files: [{ text: async () => scenario.drop }] } });
  await tick();
  result.afterDrop = { label: label.innerHTML, border: zone.style.borderColor, rawText: state._raw_text_sync, stored: stored.has("credentials.properties") };
}
zone.fire("click");
result.clickOpensTheFileInput = zone.children[0].clicked === 1;
console.log(JSON.stringify(result));
"""


def run(tmp_path, **scenario):
    (tmp_path / "bundle.mjs").write_text(_CREDENTIALS_LOADER_ESM, encoding="utf-8")
    (tmp_path / "harness.mjs").write_text(HARNESS, encoding="utf-8")
    (tmp_path / "scenario.json").write_text(json.dumps(scenario), encoding="utf-8")
    result = subprocess.run(
        [NODE, str(tmp_path / "harness.mjs"), str(tmp_path / "bundle.mjs"), str(tmp_path / "scenario.json")],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(f"the harness failed:\n{result.stderr[-2000:]}")
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_with_nothing_anywhere_it_shows_a_key_and_looks_for_a_file_next_to_the_page(tmp_path):
    report = run(tmp_path)
    assert report["first"] == "🔑"
    assert report["rawText"] == ""
    assert report["fetched"] == ["credentials.properties", "credentials.properties.txt"]
    assert report["clickOpensTheFileInput"] is True


def test_credentials_kept_in_the_browser_are_used_first(tmp_path):
    report = run(tmp_path, stored=VALID, colocated={"credentials.properties": "here.api.key = other\n"})
    assert report["first"] == "✅"
    assert report["rawText"] == VALID
    assert report["fetched"] == []


def test_a_credentials_file_next_to_the_page_is_used_when_the_browser_has_none(tmp_path):
    report = run(tmp_path, colocated={"credentials.properties.txt": VALID})
    assert report["first"] == "✅"
    assert report["rawText"] == VALID
    assert report["saves"] == 1


def test_a_dropped_credentials_file_is_kept_and_a_dropped_file_that_is_not_one_flashes_red(tmp_path):
    good = run(tmp_path, drop=VALID)
    assert good["afterDrop"] == {"label": "✅", "border": "#10b981", "rawText": VALID, "stored": True}
    bad = run(tmp_path, drop="not credentials")
    assert bad["afterDrop"]["border"] == "#ef4444"
    assert bad["afterDrop"]["rawText"] == ""
    assert bad["afterDrop"]["stored"] is False
