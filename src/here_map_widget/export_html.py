###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

import base64
import html
import json
import pathlib


def _bytes_as_json(value: object) -> dict:
    """A ``bytes`` value of the state (the float32 buffers of ``Heatmap.from_data``) as ``{"$bytes": <base64>}``: JSON
    has no binary type. The page turns it back into a ``Uint8Array`` before ``render``, as anywidget hands the live
    widget its binary buffers."""
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {"$bytes": base64.b64encode(bytes(value)).decode("ascii")}
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def standalone_html(state: dict, title: str, map_esm: str, map_css: str) -> str:
    """A self-contained HTML document rendering ``state`` with no Python/kernel link.

    Reuses ``_MAP_ESM`` verbatim -- the exact same reconciler/rendering code the
    live widget runs -- against a plain object standing in for anywidget's real
    model (``get``/``set``/``on``/``off``/``send``/``save_changes``, the entire
    surface ``render``/``buildMap`` in ``here_map.mjs`` actually calls, confirmed
    by grepping every ``model.<method>(`` call site there). ``set``/``on``/``send``
    are effectively no-ops here (nothing is listening on the other end), but the
    map itself stays fully interactive client-side (pan/zoom/tilt/heading/marker
    clicks, drag, popups) since none of that goes through the model at all --
    only *reporting* state back to Python would, and there's no Python here to
    report to. ``export default { render }`` at the end of ``_MAP_ESM`` is inert
    (nothing imports this module); ``render`` is called directly by name instead,
    since it's still an ordinary top-level binding in the same module scope.

    ``api_key`` is deliberately excluded from the embedded ``state`` -- this HTML
    is meant to be saved to a file (and plausibly published/committed/shared), so
    it must not bake in a credential. Instead the bootstrap script below reads it
    from the page's own URL (``?apiKey=...``), the same way any static site
    hands a client-side API key to the browser -- e.g.
    ``file:///.../map.html?apiKey=...`` locally, or ``https://.../map.html?apiKey=...``
    once hosted. With no ``api_key`` in the URL, the exported page falls back to
    the same "waiting for an API key..." notice a live ``Map()`` with no key
    shows -- which also accepts a dropped/selected ``credentials.properties``
    file directly (see ``here_map.mjs``), for viewers that don't expose a URL
    to edit (e.g. JupyterLite's own embedded HTML preview).
    """
    state = dict(state)
    state.pop("api_key", None)
    # A WidgetControl's embedded widget is a live "anywidget:<model_id>" reference,
    # resolved via model.widget_manager -- meaningless with no live kernel/manager
    # behind this exported page, so it's dropped rather than shipped as dead weight.
    state.pop("_controls_data", None)
    state_json = json.dumps(state, default=_bytes_as_json).replace("</", "<\\/")
    height = state.get("height") or "600px"
    return f"""\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>{map_css}</style>
</head>
<body>
<div id="here-map-root" style="width: 100%; height: {html.escape(height)};"></div>
<script type="module">
{map_esm}

// The binary buffers of the state, written as {{"$bytes": <base64>}} (see _bytes_as_json), as byte arrays again.
const fromJson = (value) => {{
  if (Array.isArray(value)) return value.map(fromJson);
  if (!value || typeof value !== "object") return value;
  const keys = Object.keys(value);
  if (keys.length === 1 && keys[0] === "$bytes" && typeof value.$bytes === "string") {{
    return Uint8Array.from(atob(value.$bytes), (c) => c.charCodeAt(0));
  }}
  return Object.fromEntries(keys.map((key) => [key, fromJson(value[key])]));
}};
const state = fromJson({state_json});
// Never embedded in this file -- read from ?apiKey=... on the page's own URL instead,
// so this exported HTML carries no credential even if saved/shared/published.
state.api_key = new URLSearchParams(window.location.search).get("apiKey") || "";
const listeners = {{}};
const model = {{
  get(key) {{ return state[key]; }},
  set(key, value) {{
    state[key] = value;
    // Matches real anywidget/Backbone semantics -- .set() fires local "change:<key>"
    // listeners synchronously regardless of who called it, not just updates that arrived
    // from a kernel. Needed so the "waiting for an API key…" notice's own credentials-file
    // upload (here_map.mjs) can drive the map to actually build once it sets api_key here.
    for (const callback of listeners[`change:${{key}}`] || []) callback();
  }},
  save_changes() {{}},
  send() {{}},
  on(event, callback) {{ (listeners[event] ??= new Set()).add(callback); }},
  off(event, callback) {{ listeners[event]?.delete(callback); }},
}};
render({{ model, el: document.getElementById("here-map-root") }});
</script>
</body>
</html>
"""


def export_path(filename: "str | pathlib.Path", browser_runtime: bool) -> pathlib.Path:
    """Where ``Map.to_html`` writes ``filename``.

    In a browser runtime (JupyterLite/Pyodide), a relative path goes under ``/drive``, the mount point JupyterLite's
    file browser reads from, instead of the kernel's working directory, which is not visible there. A relative path
    that already starts with ``drive`` is anchored as it is, not doubled into ``/drive/drive/...``. An absolute path,
    or any path outside a browser runtime, is kept.
    """
    path = pathlib.Path(filename)
    if not browser_runtime or path.is_absolute():
        return path
    return pathlib.Path("/") / path if path.parts[:1] == ("drive",) else pathlib.Path("/drive") / path
