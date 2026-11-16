/**
 * Fail the build if the generated API client is stale.
 *
 * WHY THIS EXISTS. The client is generated from the OpenAPI schema
 * (docs/adr/0002-frontend-stack.md). A generated file that is committed can
 * drift from its source, and then the types describe an API that no longer
 * exists - which is worse than hand-written types, because nobody suspects a
 * generated file.
 *
 * So CI regenerates it into a temporary file and compares. A backend response
 * change therefore cannot land without the frontend types moving with it.
 */
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const committed = "src/api/schema.d.ts";
const temporary = join(mkdtempSync(join(tmpdir(), "api-drift-")), "schema.d.ts");

try {
  execFileSync(
    process.platform === "win32" ? "npx.cmd" : "npx",
    ["openapi-typescript", "src/api/openapi.json", "-o", temporary],
    // `shell` on Windows: since Node 20.12 / 22 spawning a .cmd without a shell
    // fails with EINVAL (the CVE-2024-27980 fix). Every argument here is a
    // fixed string or a path made by mkdtempSync, so there is no injection.
    { stdio: "pipe", shell: process.platform === "win32" },
  );

  const current = readFileSync(committed, "utf8").replace(/\r\n/g, "\n");
  const regenerated = readFileSync(temporary, "utf8").replace(/\r\n/g, "\n");

  if (current !== regenerated) {
    console.error(
      "\nAPI client is STALE.\n" +
        "  src/api/schema.d.ts does not match src/api/openapi.json.\n" +
        "  Run:  npm run api:generate\n" +
        "\n  If openapi.json itself is out of date, regenerate it from the\n" +
        "  backend first:\n" +
        "    python -c \"import json;from service.main import app;" +
        "json.dump(app.openapi(), open('web/src/api/openapi.json','w'), indent=2)\"\n",
    );
    process.exit(1);
  }
  console.log("API client is in sync with the OpenAPI schema.");
} finally {
  try {
    rmSync(temporary, { force: true });
  } catch {
    /* best effort */
  }
}
