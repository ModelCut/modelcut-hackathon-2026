// DEV-029b (R4): etiquetas imprimibles sin inyección de HTML.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { esc, labelsPrintHtml } from "./fabrication.js";

const EVIL = `<img src=x onerror="alert(1)">`;

test("todo texto del carpintero o de la IA se escapa en las etiquetas", () => {
  const parts = [{ id: `p1${EVIL}`, name: `Lateral${EVIL}`, qty: 2, cut_length: `700<b>`, cut_width: 560, thickness: 18, material_id: "m1", module_name: `Bajo</div><script>x()</script>` }];
  const html = labelsPrintHtml(parts, { m1: { name: `Melamina"><svg onload=alert(2)>` } }, `Cocina</title><script>alert(3)</script>`);
  assert.doesNotMatch(html, /<img src=x|<svg|700<b>|onerror="|<\/title><script>alert|<script>x\(\)/);
  assert.match(html, /700&lt;b&gt;/); // la <b> del usuario se escapa; la de la plantilla es propia
  assert.equal((html.match(/<script>/g) || []).length, 1); // solo el window.print() propio
  assert.match(html, /&lt;img src=x onerror=&quot;alert\(1\)&quot;&gt;/);
  assert.match(html, /1\/2/);
  assert.match(html, /2\/2/); // una etiqueta por unidad
});

test("cantidades fuera de rango no generan miles de etiquetas ni errores", () => {
  assert.doesNotThrow(() => labelsPrintHtml([{ name: "X", qty: "abc" }, { name: "Y", qty: -3 }, { name: "Z", qty: 1e9 }], {}, "P"));
  const html = labelsPrintHtml([{ name: "Z", qty: 1e9 }], {}, "P");
  assert.equal((html.match(/class="l"/g) || []).length, 500);
  assert.equal(labelsPrintHtml(null, null, "P").includes('<div class="g"></div>'), true);
});

test("esc cubre los cinco caracteres especiales", () => {
  assert.equal(esc(`&<>"'`), "&amp;&lt;&gt;&quot;&#39;");
  assert.equal(esc(null), "");
  assert.equal(esc(0), "0");
});

test("el panel de despiece usa la función escapada (no arma HTML propio)", () => {
  const src = readFileSync(new URL("../pages/editor/PartsPanel.jsx", import.meta.url), "utf8");
  assert.match(src, /w\.document\.write\(labelsPrintHtml\(parts, mats, name, \{ lang: getLang\(\) \}\)\)/);
  assert.doesNotMatch(src, /<div class="l">/);
});
