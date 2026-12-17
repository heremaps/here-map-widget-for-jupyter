/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

/*
 * anywidget frontend for `here_map_widget.credentials.CredentialsLoader`.
 *
 * `credentials_loader_logic.js` is prepended to this module by the Python side, which
 * is why its helpers are read off `globalThis.hereMapCredentialsLogic` rather than
 * imported -- the same pattern `here_map.mjs`/`here_map_logic.js` use, and the same
 * parsing code `here_map.mjs` itself reuses for its "waiting for an API key…" notice.
 */

const { parseProps, normalizeCredentials, isValidCredentials, hasValidActiveConfig } = globalThis.hereMapCredentialsLogic;

const DB_NAME = "here-map-widget-db";
const STORE_NAME = "files-store";
const CRED_KEY = "credentials.properties";
const COLOCATED_CREDENTIALS_FILENAMES = ["credentials.properties", "credentials.properties.txt"];
const REQUIRED_KEYS = [
  "here.token.endpoint.url",
  "here.access.key.id",
  "here.access.key.secret",
  "here.api.key",
];

function openDB(name) {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(name, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE_NAME);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

function getDB() {
  return openDB(DB_NAME);
}

function idbGetFromDB(db, key) {
  return new Promise((resolve) => {
    const tx = db.transaction(STORE_NAME, "readonly");
    const req = tx.objectStore(STORE_NAME).get(key);
    req.onsuccess = () => resolve(req.result);
  });
}

async function idbGet(key) {
  const db = await getDB();
  return idbGetFromDB(db, key);
}

async function idbSet(key, value) {
  const db = await getDB();
  return new Promise((resolve) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    tx.objectStore(STORE_NAME).put(value, key);
    tx.oncomplete = () => resolve();
  });
}

function activeConfigIsValid(model) {
  return hasValidActiveConfig(model.get("active_config") || {});
}

// Best-effort: pick up a credentials file served next to this page (e.g. a static
// HTML export or JupyterLite deployment with a colocated credentials.properties[.txt]),
// so viewers of that page don't have to upload one by hand. Silently gives up if
// fetch of a relative URL isn't usable here (e.g. the page was opened via file://)
// or no such file exists.
async function fetchColocatedCredentials() {
  for (const filename of COLOCATED_CREDENTIALS_FILENAMES) {
    try {
      const response = await fetch(new URL(filename, document.baseURI));
      if (!response.ok) continue;
      const text = await response.text();
      if (isValidCredentials(text)) return text;
    } catch (_error) {
      // fetch unsupported/blocked or network error for this filename -- try the next one
    }
  }
  return null;
}

// The key-or-tick box: what the widget shows, and the colors it takes.
function uploadBox(el) {
  const container = document.createElement("div");
  container.className = "cred-container";

  const uploadZone = document.createElement("div");
  uploadZone.className = "cred-upload-zone";

  const fileInput = document.createElement("input");
  fileInput.type = "file";
  fileInput.style.display = "none";

  const label = document.createElement("div");

  uploadZone.appendChild(fileInput);
  uploadZone.appendChild(label);
  container.appendChild(uploadZone);
  el.appendChild(container);

  function setStatus(loaded) {
    if (loaded) {
      label.innerHTML = "✅";
      uploadZone.style.borderColor = "#10b981";
      uploadZone.style.background = "#f0fdf4";
    } else {
      label.innerHTML = "🔑";
      uploadZone.style.borderColor = "#9c27b0";
      uploadZone.style.background = "#fdfaff";
    }
  }

  return { uploadZone, fileInput, setStatus };
}

// The credentials already there when the widget is shown: kept in the browser first, then a file next to the page.
async function loadKnownCredentials(model, setStatus, hasCredentials) {
  setStatus(hasCredentials());

  const blob = await idbGet(CRED_KEY);
  if (blob) {
    const text = await blob.text();
    if (isValidCredentials(text)) {
      model.set("_raw_text_sync", text);
      model.save_changes();
      setStatus(true);
      return;
    }
  }

  if (activeConfigIsValid(model) || model.get("_raw_text_sync")) return;

  const colocatedText = await fetchColocatedCredentials();
  if (colocatedText) {
    model.set("_raw_text_sync", colocatedText);
    model.save_changes();
    setStatus(true);
  }
}

function render({ model, el }) {
  const { uploadZone, fileInput, setStatus } = uploadBox(el);
  const hasCredentials = () => activeConfigIsValid(model) || !!model.get("_raw_text_sync");
  const showStatus = () => setStatus(hasCredentials());

  function flashError() {
    uploadZone.style.borderColor = "#ef4444";
    uploadZone.style.background = "#fee2e2";
    setTimeout(showStatus, 600);
  }

  async function ingestFile(file) {
    const text = await file.text();
    if (!isValidCredentials(text)) {
      flashError();
      return;
    }
    const blob = new Blob([text], { type: "text/plain" });
    await idbSet(CRED_KEY, blob);
    model.set("_raw_text_sync", text);
    model.save_changes();
    setStatus(true);
  }

  model.on("change:_flash_error", flashError);
  model.on("change:active_config", showStatus);
  model.on("change:_raw_text_sync", showStatus);

  uploadZone.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", (e) => {
    if (e.target.files[0]) ingestFile(e.target.files[0]);
  });
  uploadZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    uploadZone.style.background = "#e8f5e9";
  });
  uploadZone.addEventListener("dragleave", showStatus);
  uploadZone.addEventListener("drop", (e) => {
    e.preventDefault();
    if (e.dataTransfer.files[0]) ingestFile(e.dataTransfer.files[0]);
  });

  loadKnownCredentials(model, setStatus, hasCredentials);
}

export default { render };
