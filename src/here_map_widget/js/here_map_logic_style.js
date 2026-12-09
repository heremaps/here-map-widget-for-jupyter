/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/


/*
 * Colours, numeric interpolation and per-feature style resolution.
 *
 * One part of the pure, DOM-free helpers for the Map anywidget; `here_map_logic.js` puts the parts
 * together. A plain script (no ESM syntax), so that `here_map.mjs` can load it in the browser and
 * `tests/js/here_map.test.mjs` can `require` it in node.
 */

(function (root) {
  function load(name, path) {
    return typeof module !== "undefined" && module.exports ? require(path) : root[name];
  }

  var numeric = load("hereMapLogicCore", "./here_map_logic_core.js")._numeric;

  var DEFAULT_POINT_STYLE = {
    strokeColor: "white",
    lineWidth: 1,
    fillColor: "#1b468d",
    fillOpacity: 0.7,
    radius: 5,
  };

  function numberOr(value, fallback) {
    return typeof value === "number" && isFinite(value) ? value : fallback;
  }

  function stringOr(value, fallback) {
    return typeof value === "string" && value !== "" ? value : fallback;
  }

  function circleIcon(pointStyle) {
    var style = pointStyle && typeof pointStyle === "object" ? pointStyle : {};
    var radius = numberOr(style.radius, DEFAULT_POINT_STYLE.radius);
    var lineWidth = numberOr(style.lineWidth, DEFAULT_POINT_STYLE.lineWidth);
    var fillColor = stringOr(style.fillColor, DEFAULT_POINT_STYLE.fillColor);
    var fillOpacity = numberOr(style.fillOpacity, DEFAULT_POINT_STYLE.fillOpacity);
    var strokeColor = stringOr(style.strokeColor, DEFAULT_POINT_STYLE.strokeColor);
    var size = 2 * (radius + lineWidth) + 2;
    var center = size / 2;
    var markup =
      '<svg width="' + size + '" height="' + size + '" xmlns="http://www.w3.org/2000/svg">' +
      '<circle cx="' + center + '" cy="' + center + '" r="' + radius + '" ' +
      'fill="' + fillColor + '" fill-opacity="' + fillOpacity + '" ' +
      'stroke="' + strokeColor + '" stroke-width="' + lineWidth + '" />' +
      "</svg>";
    return { markup: markup, anchor: { x: center, y: center } };
  }

  function interpolateNumber(value, stops) {
    if (stops && !Array.isArray(stops) && typeof stops === "object") {
      stops = Object.keys(stops).map(function (key) {
        return [Number(key), stops[key]];
      });
    }
    if (!Array.isArray(stops) || stops.length === 0 || numeric(value) === null) return null;
    var ordered = stops
      .map(function (stop) {
        return Array.isArray(stop) && stop.length >= 2 && numeric(stop[0]) !== null
          ? { value: stop[0], output: stop[1] }
          : null;
      })
      .filter(Boolean)
      .sort(function (a, b) {
        return a.value - b.value;
      });
    if (ordered.length === 0) return null;
    if (value <= ordered[0].value) return ordered[0].output;
    if (value >= ordered[ordered.length - 1].value) return ordered[ordered.length - 1].output;
    for (var i = 1; i < ordered.length; i += 1) {
      var low = ordered[i - 1];
      var high = ordered[i];
      if (value <= high.value) {
        var ratio = (value - low.value) / (high.value - low.value);
        if (numeric(low.output) !== null && numeric(high.output) !== null) {
          return low.output + ratio * (high.output - low.output);
        }
        return interpolateColor(low.output, high.output, ratio);
      }
    }
    return ordered[ordered.length - 1].output;
  }

  function colorComponents(color) {
    if (typeof color !== "string") return null;
    var named = {
      black: [0, 0, 0],
      white: [255, 255, 255],
      red: [255, 0, 0],
      green: [0, 128, 0],
      blue: [0, 0, 255],
      yellow: [255, 255, 0],
      orange: [255, 165, 0],
      purple: [128, 0, 128],
      gray: [128, 128, 128],
      grey: [128, 128, 128],
      transparent: [0, 0, 0, 0],
    };
    var namedValue = named[color.toLowerCase()];
    if (namedValue) return [namedValue[0], namedValue[1], namedValue[2], namedValue[3] === undefined ? 1 : namedValue[3]];
    var hex = color.match(/^#([0-9a-f]{3,8})$/i);
    if (hex) {
      var value = hex[1];
      if (value.length === 3 || value.length === 4) value = value.split("").map(function (c) { return c + c; }).join("");
      if (value.length === 6 || value.length === 8) {
        return [
          parseInt(value.slice(0, 2), 16),
          parseInt(value.slice(2, 4), 16),
          parseInt(value.slice(4, 6), 16),
          value.length === 8 ? parseInt(value.slice(6, 8), 16) / 255 : 1,
        ];
      }
    }
    var rgb = color.match(/^rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)$/i);
    return rgb ? [Number(rgb[1]), Number(rgb[2]), Number(rgb[3]), rgb[4] === undefined ? 1 : Number(rgb[4])] : null;
  }

  function interpolateColor(low, high, ratio) {
    var a = colorComponents(low);
    var b = colorComponents(high);
    if (!a || !b) return ratio < 0.5 ? low : high;
    var channels = [0, 1, 2].map(function (index) {
      return Math.round(a[index] + ratio * (b[index] - a[index]));
    });
    var alpha = a[3] + ratio * (b[3] - a[3]);
    return alpha >= 0.999
      ? "rgb(" + channels.join(",") + ")"
      : "rgba(" + channels.join(",") + "," + alpha + ")";
  }

  function resolveStyleValue(spec, properties) {
    if (typeof spec === "string" && spec.charAt(0) === "$") {
      return properties && properties[spec.slice(1)];
    }
    if (!spec || typeof spec !== "object" || Array.isArray(spec)) return spec;
    var property =
      spec.property !== undefined
        ? spec.property
        : spec.attribute !== undefined
          ? spec.attribute
          : spec.field;
    if (property === undefined) return spec;
    var value = properties && properties[property];
    if (value === undefined || value === null) return spec.default;
    var stops = spec.stops || spec.scale;
    if (!stops && Array.isArray(spec.colors) && spec.colors.length >= 2 && numeric(value) !== null) {
      var min = numeric(spec.min) !== null ? spec.min : Array.isArray(spec.domain) ? spec.domain[0] : 0;
      var max = numeric(spec.max) !== null ? spec.max : Array.isArray(spec.domain) ? spec.domain[1] : 1;
      stops = spec.colors.map(function (color, index) {
        return [min + (max - min) * (index / (spec.colors.length - 1)), color];
      });
    }
    var mapped = interpolateNumber(value, stops);
    if (mapped !== null) return mapped;
    if (spec.map && typeof spec.map === "object" && Object.prototype.hasOwnProperty.call(spec.map, value)) {
      return spec.map[value];
    }
    if (Array.isArray(spec.range) && spec.range.length >= 2 && numeric(value) !== null) {
      var domain = Array.isArray(spec.domain) && spec.domain.length >= 2
        ? spec.domain
        : [numeric(spec.min) !== null ? spec.min : 0, numeric(spec.max) !== null ? spec.max : 1];
      var ratio = (value - domain[0]) / (domain[1] - domain[0] || 1);
      ratio = Math.max(0, Math.min(1, ratio));
      if (numeric(spec.range[0]) !== null && numeric(spec.range[1]) !== null) {
        return spec.range[0] + ratio * (spec.range[1] - spec.range[0]);
      }
      return interpolateColor(spec.range[0], spec.range[1], ratio);
    }
    return value;
  }

  function resolveFeatureStyle(base, driven, properties, featureStyle) {
    var result = {};
    [base, featureStyle, driven].forEach(function (styles) {
      if (!styles || typeof styles !== "object") return;
      Object.keys(styles).forEach(function (key) {
        var spec = styles === driven && typeof styles[key] === "string"
          ? { property: styles[key] }
          : styles[key];
        var value = resolveStyleValue(spec, properties || {});
        if (value !== undefined && value !== null) result[key] = value;
      });
    });
    return result;
  }

  var api = {
    circleIcon: circleIcon,
    interpolateNumber: interpolateNumber,
    resolveStyleValue: resolveStyleValue,
    resolveFeatureStyle: resolveFeatureStyle,
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.hereMapLogicStyle = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
