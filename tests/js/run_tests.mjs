/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

import { spawnSync } from "node:child_process";
import { readdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));

const tests = readdirSync(here)
  .filter((name) => name.endsWith(".test.mjs"))
  .sort();

let failed = false;

for (const test of tests) {
  const result = spawnSync(
    process.execPath,
    [resolve(here, test)],
    {
      stdio: "inherit",
      cwd: here,
    }
  );

  if (result.status !== 0) {
    failed = true;
  }
}

process.exit(failed ? 1 : 0);
