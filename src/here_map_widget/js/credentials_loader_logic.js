/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

(function (root) {
  var API_KEY = "here.api.key";
  var ACCESS_KEY_ID = "here.access.key.id";
  var ACCESS_KEY_SECRET = "here.access.key.secret";
  var TOKEN_ENDPOINT_URL = "here.token.endpoint.url";

  function parseProps(text) {
    var props = {};
    var lines = String(text).split("\n");
    for (var i = 0; i < lines.length; i += 1) {
      var trimmed = lines[i].trim();
      if (!trimmed || trimmed.indexOf("#") === 0) continue;
      var idx = trimmed.indexOf("=");
      if (idx === -1) continue;
      var key = trimmed.slice(0, idx).trim().toLowerCase();
      var value = trimmed.slice(idx + 1).trim();
      props[key] = value;
    }
    return props;
  }

  function normalizeCredentials(properties) {
    var p = properties || {};
    return {
      "here.token.endpoint.url": p["here.token.endpoint.url"] || "",
      "here.access.key.id": p["here.access.key.id"] || "",
      "here.access.key.secret": p["here.access.key.secret"] || "",
      "here.api.key": p["here.api.key"] || p.apikey || "",
    };
  }

  function isValidCredentials(text) {
    var normalized = normalizeCredentials(parseProps(text));
    return hasValidActiveConfig(normalized);
  }

  function isSet(value) {
    return !!value && value !== "...";
  }

  function hasValidActiveConfig(activeConfig) {
    var config = activeConfig || {};
    var apiKeySet = isSet(config[API_KEY]);
    var accessKeyIdSet = isSet(config[ACCESS_KEY_ID]);
    var accessKeySecretSet = isSet(config[ACCESS_KEY_SECRET]);
    var tokenEndpointSet = isSet(config[TOKEN_ENDPOINT_URL]);

    if (!apiKeySet) return false;
    if (!accessKeyIdSet && !accessKeySecretSet && !tokenEndpointSet) return true;
    if (accessKeyIdSet && accessKeySecretSet && !tokenEndpointSet) return true;
    if (accessKeyIdSet && accessKeySecretSet && tokenEndpointSet) return true;
    return false;
  }

  var api = {
    parseProps: parseProps,
    normalizeCredentials: normalizeCredentials,
    isValidCredentials: isValidCredentials,
    hasValidActiveConfig: hasValidActiveConfig,
  };

  root.hereMapCredentialsLogic = api;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
