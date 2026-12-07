/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// Loading the HERE Maps API for JavaScript into the page, once for all the maps of the page, and the box a map shows
// in place of itself when that fails. A plain script, put in front of here_map.mjs by _assets.py.

// The promise of the load, kept on globalThis and not in a module variable: anywidget evaluates the module of each
// widget on its own, so a module variable starts empty for every map of the page. The CDN scripts were then found in
// the page by their URL, but the patched core, run from a new Blob URL each time, ran again on top of the first one,
// and the SDK's event code recursed until the stack overflowed: the second map of a notebook stayed blank.
const SDK_PROMISE = "__hereMapWidgetSdk";

function loadScript(url) {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${url}"]`);
    if (existing) {
      if (existing.dataset.hereLoaded === "true") {
        resolve();
      } else {
        existing.addEventListener("load", () => resolve());
        existing.addEventListener("error", () => reject(new Error(`Failed to load ${url}`)));
      }
      return;
    }
    const script = document.createElement("script");
    script.src = url;
    script.async = false;
    script.addEventListener("load", () => {
      script.dataset.hereLoaded = "true";
      resolve();
    });
    script.addEventListener("error", () => {
      // Take the failed element out of the page: left there, the next attempt would find it, see that it never
      // loaded, and wait for an event that does not come again.
      script.remove();
      reject(new Error(`Failed to load ${url}`));
    });
    document.head.appendChild(script);
  });
}

// The core script with logic.patchSdkCore applied (see there), run from a Blob URL. Falls back to the CDN script when
// the fetch fails, the code to patch is not found, or the page does not allow blob: scripts.
async function loadPatchedCore(url) {
  let result;
  try {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    result = logic.patchSdkCore(await response.text());
  } catch (error) {
    console.warn(`here-map-widget: could not patch ${url} (${error.message}), loading it as is`);
    return loadScript(url);
  }
  if (!result.patched) {
    console.warn("here-map-widget: SDK core changed, extruded polygons are not patched");
    return loadScript(url);
  }
  const blobUrl = URL.createObjectURL(new Blob([result.source], { type: "application/javascript" }));
  try {
    await loadScript(blobUrl);
  } catch {
    await loadScript(url);
  }
}

// The stylesheet goes in the <head> of the page, or in the shadow root `scope` when it is given: a stylesheet of the
// page does not reach into a shadow root, and marimo draws each anywidget inside one. Without it the SDK's controls
// (zoom, scale, view menu) are in the DOM with no style, and the zoom button covers the map.
function loadStylesheet(url, scope) {
  const [lookup, parent] = scope ? [scope, scope] : [document, document.head];
  if (lookup.querySelector(`link[href="${url}"]`)) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.type = "text/css";
  link.href = url;
  parent.appendChild(link);
}

// The shadow root the element of a map is in, or null when it is in the page itself (or not attached yet).
function shadowRootOf(el) {
  const root = el && el.getRootNode ? el.getRootNode() : null;
  return root && root.host ? root : null;
}

// The SDK, loaded once for the page, and its stylesheet in the shadow root of this map if it has one. The root is
// looked up after the load: the element of the map is attached by then, which it may not be when render starts.
function loadHereSdk(el) {
  return loadSdkOnce().then((H) => {
    const shadow = shadowRootOf(el);
    if (shadow) loadStylesheet(logic.SDK_STYLESHEET, shadow);
    return H;
  });
}

function loadSdkOnce() {
  if (globalThis[SDK_PROMISE]) return globalThis[SDK_PROMISE];
  globalThis[SDK_PROMISE] = (async () => {
    loadStylesheet(logic.SDK_STYLESHEET);
    for (const url of logic.sdkScriptUrls()) {
      await (url.endsWith("/mapsjs-core.js") ? loadPatchedCore(url) : loadScript(url));
    }
    if (!globalThis.H || !globalThis.H.Map) {
      throw new Error("HERE JS SDK loaded but window.H is not populated");
    }
    return globalThis.H;
  })().catch((error) => {
    globalThis[SDK_PROMISE] = null;
    throw error;
  });
  return globalThis[SDK_PROMISE];
}

function renderError(el, error) {
  const box = document.createElement("div");
  box.className = "here-map-error";
  box.textContent = `Map: ${error && error.message ? error.message : error}`;
  el.appendChild(box);
}

// The box a map without a key shows in its place. A click or a drop of a credentials.properties file on it gives the
// key: it lets a page with no api_key set some other way (e.g. a to_html() export opened in a viewer with no address
// bar to add ?apiKey=... to, like JupyterLite's own embedded HTML preview) supply one. Reuses the exact same pure
// parsing helpers credentials_loader_logic.js already ships (and tests) for the standalone CredentialsLoader widget --
// prepended into this bundle by the Python side, same as here_map_logic*.js above.
// The key in the address of the page (`?apiKey=<key>`), or "" when there is none. A map with no key reads it there:
// a JupyterLite link, a JupyterLab or marimo page, or a page from to_html() can carry the key, and the key never has
// to be in the notebook. There may be no address to read (a test runner, an unusual host).
function apiKeyFromPageAddress() {
  try {
    return new URLSearchParams(globalThis.location ? globalThis.location.search : "").get("apiKey") || "";
  } catch {
    return "";
  }
}

function apiKeyNotice(model) {
  const notice = document.createElement("div");
  notice.className = "here-map-notice";
  // Two lines, rendered via the .here-map-notice CSS's white-space: pre-line -- plain
  // textContent (not innerHTML), since it's static text with nothing to escape.
  notice.textContent =
    "Map: waiting for an API key\n" +
    "Add ?apiKey=<key> to the URL, or click/drop a credentials.properties file (containing the pair here.api.key=<key>) here";

  const fileInput = document.createElement("input");
  fileInput.type = "file";
  fileInput.style.display = "none";
  notice.appendChild(fileInput);

  const applyCredentialsFile = async (file) => {
    const text = await file.text();
    const credLogic = globalThis.hereMapCredentialsLogic;
    const apiKey = credLogic && credLogic.normalizeCredentials(credLogic.parseProps(text))["here.api.key"];
    if (!apiKey || apiKey === "...") {
      notice.classList.add("here-map-notice-error");
      setTimeout(() => notice.classList.remove("here-map-notice-error"), 600);
      return;
    }
    model.set("api_key", apiKey);
    model.save_changes();
  };

  notice.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", (event) => {
    if (event.target.files[0]) applyCredentialsFile(event.target.files[0]);
  });
  notice.addEventListener("dragover", (event) => event.preventDefault());
  notice.addEventListener("drop", (event) => {
    event.preventDefault();
    if (event.dataTransfer.files[0]) applyCredentialsFile(event.dataTransfer.files[0]);
  });
  return notice;
}
