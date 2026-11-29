// DEV-029b: el modo depuración de App Check solo vale en localhost; publicado se ignora aunque la compilación lo traiga.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { appCheckDebugAllowed } from "./apiBase.js";

test("depuración de App Check solo en esta máquina y solo con «true»", () => {
  for (const h of ["localhost", "127.0.0.1", "app.localhost"]) assert.equal(appCheckDebugAllowed("true", h), true, h);
  for (const h of ["app.modelcut.app", "modelcut.web.app", "pc.tail1234.ts.net", "192.168.1.5", ""]) assert.equal(appCheckDebugAllowed("true", h), false, h);
  for (const f of [undefined, "", "false", "TRUE", "1", true]) assert.equal(appCheckDebugAllowed(f, "localhost"), false, String(f));
});

test("hybridAI usa la comprobación (sin ella publicaría el modo depuración)", () => {
  const src = readFileSync(new URL("./hybridAI.js", import.meta.url), "utf8");
  assert.match(src, /const DEBUG = appCheckDebugAllowed\(env\.REACT_APP_APPCHECK_DEBUG, typeof window !== "undefined" \? window\.location\.hostname : ""\)/);
  assert.doesNotMatch(src, /const DEBUG = env\.REACT_APP_APPCHECK_DEBUG === "true"/);
});
