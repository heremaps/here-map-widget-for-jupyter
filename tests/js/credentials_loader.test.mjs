/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const {
  parseProps,
  normalizeCredentials,
  isValidCredentials,
  hasValidActiveConfig,
} = require("../../src/here_map_widget/js/credentials_loader_logic.js");

var assert = {
  equal: function (left, right) {
    if (left !== right) {
      throw new Error("Assertion failed: expected " + JSON.stringify(right) + " but got " + JSON.stringify(left));
    }
  },
};

function run(name, fn) {
  try {
    fn();
    console.log(`ok - ${name}`);
  } catch (error) {
    console.error(`not ok - ${name}`);
    console.error(error);
    process.exitCode = 1;
  }
}

run("parseProps handles properties and comments", () => {
  const parsed = parseProps(`
# comment
here.access.key.id = id-123
apiKey = api-123
`);

  assert.equal(parsed["here.access.key.id"], "id-123");
  assert.equal(parsed.apikey, "api-123");
});

run("normalizeCredentials maps apiKey fallback", () => {
  const normalized = normalizeCredentials({ apikey: "abc" });
  assert.equal(normalized["here.api.key"], "abc");
  assert.equal(normalized["here.access.key.id"], "");
  assert.equal(normalized["here.access.key.secret"], "");
  assert.equal(normalized["here.token.endpoint.url"], "");
});

run("isValidCredentials accepts a file with just here.api.key", () => {
  const valid = isValidCredentials(`
here.api.key=api
`);

  assert.equal(valid, true);
});

run("isValidCredentials accepts apiKey as a fallback key name", () => {
  const valid = isValidCredentials(`
apiKey=api
`);

  assert.equal(valid, true);
});

run('isValidCredentials rejects a placeholder here.api.key value "..."', () => {
  const valid = isValidCredentials(`
here.api.key=...
`);

  assert.equal(valid, false);
});

run("isValidCredentials accepts api key + access key id + access key secret", () => {
  const valid = isValidCredentials(`
here.access.key.id=id
here.access.key.secret=secret
here.api.key=api
`);

  assert.equal(valid, true);
});

run("isValidCredentials accepts api key + id + secret + token endpoint", () => {
  const valid = isValidCredentials(`
here.token.endpoint.url=https://token.example.com
here.access.key.id=id
here.access.key.secret=secret
here.api.key=api
`);

  assert.equal(valid, true);
});

run("isValidCredentials rejects api key + token endpoint without id/secret", () => {
  const valid = isValidCredentials(`
here.token.endpoint.url=https://token.example.com
here.api.key=api
`);

  assert.equal(valid, false);
});

run("isValidCredentials rejects api key + id without secret", () => {
  const valid = isValidCredentials(`
here.access.key.id=id
here.api.key=api
`);

  assert.equal(valid, false);
});

run("isValidCredentials rejects api key + secret without id", () => {
  const valid = isValidCredentials(`
here.access.key.secret=secret
here.api.key=api
`);

  assert.equal(valid, false);
});

run("hasValidActiveConfig accepts an active_config with just here.api.key", () => {
  const valid = hasValidActiveConfig({ "here.api.key": "api" });

  assert.equal(valid, true);
});

run("hasValidActiveConfig accepts api key + id + secret", () => {
  const valid = hasValidActiveConfig({
    "here.api.key": "api",
    "here.access.key.id": "id",
    "here.access.key.secret": "secret",
  });

  assert.equal(valid, true);
});

run("hasValidActiveConfig accepts api key + id + secret + token endpoint", () => {
  const valid = hasValidActiveConfig({
    "here.api.key": "api",
    "here.access.key.id": "id",
    "here.access.key.secret": "secret",
    "here.token.endpoint.url": "https://token.example.com",
  });

  assert.equal(valid, true);
});

run('hasValidActiveConfig rejects a placeholder here.api.key "..." in active_config', () => {
  const valid = hasValidActiveConfig({ "here.api.key": "..." });

  assert.equal(valid, false);
});

run("hasValidActiveConfig rejects missing api key", () => {
  const valid = hasValidActiveConfig({
    "here.token.endpoint.url": "https://token.example.com",
    "here.access.key.id": "id",
    "here.access.key.secret": "secret",
  });

  assert.equal(valid, false);
});

run("hasValidActiveConfig rejects token endpoint without id/secret", () => {
  const valid = hasValidActiveConfig({
    "here.api.key": "api",
    "here.token.endpoint.url": "https://token.example.com",
  });

  assert.equal(valid, false);
});

run("hasValidActiveConfig rejects id without secret", () => {
  const valid = hasValidActiveConfig({
    "here.api.key": "api",
    "here.access.key.id": "id",
  });

  assert.equal(valid, false);
});
