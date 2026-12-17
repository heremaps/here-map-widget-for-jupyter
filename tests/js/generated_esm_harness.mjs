/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

import { readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

class FakeClassList {
  constructor() {
    this._set = new Set();
  }

  add(name) {
    this._set.add(name);
  }

  remove(name) {
    this._set.delete(name);
  }

  contains(name) {
    return this._set.has(name);
  }

  toArray() {
    return Array.from(this._set).sort();
  }
}

class FakeElement {
  constructor(tagName, ownerDocument) {
    this.tagName = tagName.toUpperCase();
    this.ownerDocument = ownerDocument;
    this.children = [];
    this.parentNode = null;
    this.className = "";
    this.style = {};
    this.textContent = "";
    this.type = "";
    this.files = [];
    this.eventListeners = new Map();
    this.classList = new FakeClassList();
  }

  appendChild(child) {
    child.parentNode = this;
    this.children.push(child);
    return child;
  }

  remove() {
    if (!this.parentNode) return;
    this.parentNode.children = this.parentNode.children.filter((child) => child !== this);
    this.parentNode = null;
  }

  addEventListener(type, callback) {
    const listeners = this.eventListeners.get(type) || [];
    listeners.push(callback);
    this.eventListeners.set(type, listeners);
  }

  dispatchEvent(event) {
    event.target ||= this;
    event.currentTarget = this;
    event.preventDefault ||= () => {
      event.defaultPrevented = true;
    };
    for (const callback of this.eventListeners.get(event.type) || []) {
      callback(event);
    }
  }

  click() {
    this.dispatchEvent({ type: "click" });
  }
}

class FakeDocument {
  constructor() {
    this.eventListeners = new Map();
    this.root = new FakeElement("body", this);
  }

  createElement(tagName) {
    return new FakeElement(tagName, this);
  }

  addEventListener(type, callback) {
    const listeners = this.eventListeners.get(type) || [];
    listeners.push(callback);
    this.eventListeners.set(type, listeners);
  }
}

class FakeModel {
  constructor(state) {
    this.state = { ...state };
    this.listeners = new Map();
    this.setCalls = [];
    this.saveChangesCount = 0;
  }

  get(key) {
    return this.state[key];
  }

  set(key, value) {
    this.state[key] = value;
    this.setCalls.push([key, value]);
    for (const callback of this.listeners.get(`change:${key}`) || []) callback();
  }

  save_changes() {
    this.saveChangesCount += 1;
  }

  on(event, callback) {
    const listeners = this.listeners.get(event) || [];
    listeners.push(callback);
    this.listeners.set(event, listeners);
  }

  off(event, callback) {
    const listeners = this.listeners.get(event) || [];
    this.listeners.set(
      event,
      listeners.filter((candidate) => candidate !== callback),
    );
  }
}

function collectByClass(root, className, acc = []) {
  if ((root.className || "").split(/\s+/).includes(className)) acc.push(root);
  for (const child of root.children) collectByClass(child, className, acc);
  return acc;
}

async function loadRender(esmPath) {
  const moduleUrl = `file://${esmPath}?t=${Date.now()}`;
  const moduleNs = await import(moduleUrl);
  assert(typeof moduleNs.default.render === "function", "generated ESM did not export render()");
  return moduleNs.default.render;
}

async function runDropCredentialsScenario(render, esmText, credentialsText) {
  assert(esmText.includes("applyCredentialsFile"), "expected generated ESM to include API-key notice flow");
  const document = new FakeDocument();
  globalThis.document = document;
  globalThis.window = { location: { search: "" } };
  globalThis.setTimeout = (callback) => {
    callback();
    return 1;
  };
  globalThis.clearTimeout = () => {};

  const host = document.createElement("div");
  const model = new FakeModel({
    api_key: "",
    basemap: {},
    height: "400px",
  });

  await render({ model, el: host });

  const notices = collectByClass(host, "here-map-notice");
  assert(notices.length === 1, "expected waiting-for-api-key notice to be rendered");
  const notice = notices[0];

  notice.dispatchEvent({
    type: "drop",
    dataTransfer: {
      files: [
        {
          async text() {
            return credentialsText;
          },
        },
      ],
    },
  });

  await new Promise((resolve) => setImmediate(resolve));

  return {
    apiKey: model.get("api_key"),
    setCalls: model.setCalls,
    saveChangesCount: model.saveChangesCount,
    noticeClasses: notice.classList.toArray(),
  };
}

async function main() {
  const scenario = JSON.parse(readFileSync(process.argv[2], "utf8"));
  const esmText = readFileSync(process.argv[3], "utf8");
  const render = await loadRender(process.argv[3]);

  let result;
  if (scenario.type === "drop-credentials") {
    result = await runDropCredentialsScenario(render, esmText, scenario.credentialsText);
  } else {
    throw new Error(`Unknown scenario: ${scenario.type}`);
  }

  console.log(JSON.stringify(result));
}

await main();
