/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/


/*
 * Pure, DOM-free helpers for the Map anywidget, put together from three parts:
 * `here_map_logic_core.js` (constants, view maths, normalizers, the object store),
 * `here_map_logic_geo.js` (GeoJSON and lat/lng) and `here_map_logic_style.js` (colours and styles).
 *
 * Kept in a plain script (no ESM syntax) so that `here_map.mjs` can load it in the browser and
 * `tests/js/here_map.test.mjs` can `require` it in node. In the browser the parts are loaded before
 * this file, in that order (see `_assets.py`), and leave their helpers on `globalThis`.
 */

(function (root) {
  var parts =
    typeof module !== "undefined" && module.exports
      ? [
          require("./here_map_logic_core.js"),
          require("./here_map_logic_geo.js"),
          require("./here_map_logic_style.js"),
        ]
      : [root.hereMapLogicCore, root.hereMapLogicGeo, root.hereMapLogicStyle];

  // A helper of one part must not replace another's: the second would win without a word.
  var api = {};
  parts.forEach(function (part) {
    Object.keys(part).forEach(function (name) {
      if (name.charAt(0) === "_") return;
      if (Object.prototype.hasOwnProperty.call(api, name)) {
        throw new Error("hereMapLogic: " + name + " is defined by two of its parts");
      }
      api[name] = part[name];
    });
  });

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.hereMapLogic = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
