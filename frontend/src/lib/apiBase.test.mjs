// DEV-030: acceso remoto privado (Tailscale Serve): `/api` del mismo origen, sin localhost fijo en la aplicación.
import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { isLoopbackHost, resolveApiBase, resolveBackendBase } from "./apiBase.js";

const require = createRequire(import.meta.url);
const { DEFAULT_TARGET, devServerOverrides, loopbackTarget } = require("../../devServerProxy.js");
const SRC = fileURLToPath(new URL("..", import.meta.url));
const read = (rel) => readFileSync(new URL(rel, import.meta.url), "utf8");

test("REACT_APP_BACKEND_URL vacío o ausente: rutas relativas /api del mismo origen", () => {
  for (const env of ["", "   ", undefined, null, "undefined", "null", "/", "/api", "ftp://x", "localhost:8001", "//otro.host"]) {
    assert.equal(resolveApiBase(env, "m.tailnet.ts.net"), "/api", String(env));
    assert.equal(resolveApiBase(env, "localhost"), "/api", String(env));
    assert.equal(resolveApiBase(env, ""), "/api", String(env));
  }
});

test("desarrollo local con la URL del backend: todo sigue como antes", () => {
  assert.equal(resolveApiBase("http://localhost:8001", "localhost"), "http://localhost:8001/api");
  assert.equal(resolveApiBase("http://localhost:8001/", "127.0.0.1"), "http://localhost:8001/api");
  assert.equal(resolveApiBase("http://127.0.0.1:8001", "localhost"), "http://127.0.0.1:8001/api");
  assert.equal(resolveApiBase("http://localhost:8001", ""), "http://localhost:8001/api"); // sin ventana (pruebas): se respeta
  assert.equal(resolveBackendBase("http://localhost:8001///", "localhost"), "http://localhost:8001");
});

test("abierto desde otro computador (Tailscale) con una URL local antigua: se usa el mismo origen", () => {
  for (const host of ["mi-pc.tail1234.ts.net", "100.101.102.103", "192.168.1.20", "ejemplo.com"]) {
    assert.equal(resolveApiBase("http://localhost:8001", host), "/api", host);
    assert.equal(resolveApiBase("http://127.0.0.1:8001", host), "/api", host);
    assert.equal(resolveApiBase("http://[::1]:8001", host), "/api", host);
  }
});

test("un backend en otro sitio (producción con dominios propios) se respeta", () => {
  assert.equal(resolveApiBase("https://api.modelcut.app", "app.modelcut.app"), "https://api.modelcut.app/api");
  assert.equal(resolveApiBase("https://api.modelcut.app/", "localhost"), "https://api.modelcut.app/api");
});

test("hosts de la propia máquina", () => {
  for (const h of ["localhost", "LOCALHOST", "127.0.0.1", "::1", "[::1]", "0.0.0.0", "app.localhost"]) assert.equal(isLoopbackHost(h), true, h);
  for (const h of ["", "mi-pc.ts.net", "192.168.0.5", "localhost.evil.com", "notlocalhost"]) assert.equal(isLoopbackHost(h), false, h);
});

test("la aplicación no fija localhost ni el puerto del backend (documentos, imágenes, archivos, portal y enlaces compartidos)", () => {
  const files = [];
  const walk = (dir) => {
    for (const name of readdirSync(dir)) {
      const p = join(dir, name);
      if (statSync(p).isDirectory()) walk(p);
      else if (/\.(js|jsx)$/.test(name) && !/\.test\./.test(name)) files.push(p);
    }
  };
  walk(SRC);
  assert.ok(files.length > 50);
  for (const f of files) {
    const src = readFileSync(f, "utf8");
    const rel = f.slice(SRC.length).replace(/\\/g, "/");
    if (rel === "lib/apiBase.js") continue; // define qué es «la propia máquina»
    assert.doesNotMatch(src, /localhost|127\.0\.0\.1|:8001\b/, `${rel}: URL fija de la máquina local`);
    if (rel !== "lib/api.js") assert.doesNotMatch(src, /REACT_APP_BACKEND_URL/, `${rel}: la base de la API se resuelve solo en lib/api.js`);
  }
});

test("todas las direcciones salen de API o del origen actual", () => {
  assert.match(read("./api.js"), /export const API = resolveApiBase\(process\.env\.REACT_APP_BACKEND_URL, typeof window/);
  assert.match(read("./api.js"), /axios\.create\(\{ baseURL: API, withCredentials: true \}\)/);
  assert.match(read("../pages/QuoteView.jsx"), /\$\{API\}\/quotes\/\$\{id\}\/pdf/); // PDF
  assert.match(read("../components/ManufacturingOrders.jsx"), /\$\{API\}\/manufacturing\/\$\{mo\.id\}\/parts\.csv/); // CSV de la orden
  assert.match(read("../pages/editor/PartsPanel.jsx"), /\$\{API\}\/projects\/\$\{proj\.id\}\/export\/parts\.csv/); // CSV del despiece
  assert.match(read("../pages/Portal.jsx"), /\$\{API\}\/portal\/\$\{token\}\/logo/); // imagen del portal
  assert.match(read("../pages/Portal.jsx"), /\$\{API\}\/portal\/\$\{token\}\/pdf/); // PDF del portal
  assert.match(read("../pages/Profile.jsx"), /\$\{API\}\/account\/export/);
  assert.match(read("../pages/editor/SpacePanel.jsx"), /api\.get\(`\/files\/\$\{id\}`/); // fotos: por la instancia de axios
  // El enlace privado del portal usa el origen desde el que se abre la aplicación (por Tailscale, el nombre de Tailscale).
  assert.equal((read("../pages/QuoteView.jsx").match(/window\.location\.origin\}\/p\//g) || []).length, 2);
});

// ---------------------------------------------------------------- servidor de desarrollo
test("el servidor de desarrollo reenvía /api al backend local y no cambia el Host", () => {
  const o = devServerOverrides({}, {});
  assert.deepEqual(o.proxy, [{ context: ["/api"], target: "http://127.0.0.1:8001", changeOrigin: false, ws: false }]);
  assert.equal(DEFAULT_TARGET, "http://127.0.0.1:8001");
  assert.equal(devServerOverrides({ BACKEND_PROXY_TARGET: "http://localhost:9000/" }, {}).proxy[0].target, "http://localhost:9000");
  assert.deepEqual(o.warnings, []);
});

test("el destino del reenvío solo puede ser la propia máquina", () => {
  for (const bad of ["http://192.168.1.5:8001", "https://api.modelcut.app", "ftp://localhost", "no es una url", "http://localhost.evil.com:8001"]) {
    const o = devServerOverrides({ BACKEND_PROXY_TARGET: bad }, {});
    assert.equal(o.proxy[0].target, DEFAULT_TARGET, bad);
    assert.equal(o.warnings.length, 1, bad);
  }
  assert.equal(loopbackTarget("http://[::1]:8001"), "http://[::1]:8001");
});

test("se respeta un proxy ya configurado", () => {
  const mine = [{ context: ["/x"], target: "http://127.0.0.1:1" }];
  assert.equal(devServerOverrides({}, { proxy: mine }).proxy, mine);
});

test("hosts aceptados: localhost y nombres de Tailscale; «all» solo si se pide; escucha solo en esta máquina", () => {
  assert.deepEqual(devServerOverrides({}, {}).allowedHosts, ["localhost", ".localhost", ".ts.net"]);
  assert.deepEqual(devServerOverrides({ DEV_ALLOWED_HOSTS: "mi-pc, otro.local" }, {}).allowedHosts, ["localhost", ".localhost", ".ts.net", "mi-pc", "otro.local"]);
  assert.equal(devServerOverrides({ DEV_ALLOWED_HOSTS: "all" }, {}).allowedHosts, "all");
  assert.equal(devServerOverrides({}, {}).host, "127.0.0.1"); // sin HOST: no se abre a la red local
  assert.equal(devServerOverrides({ HOST: "0.0.0.0" }, {}).host, "0.0.0.0"); // quien lo pida expresamente, lo tiene
});

test("craco aplica el reenvío, los hosts y la dirección de escucha", () => {
  const c = read("../../craco.config.js");
  assert.match(c, /require\("\.\/devServerProxy"\)/);
  assert.match(c, /devServerConfig\.proxy = overrides\.proxy/);
  assert.match(c, /devServerConfig\.allowedHosts = overrides\.allowedHosts/);
  assert.match(c, /devServerConfig\.host = overrides\.host/);
});

test("el ejemplo de entorno del frontend usa el mismo origen", () => {
  const ex = readFileSync(new URL("../../.env.example", import.meta.url), "utf8");
  assert.match(ex, /^REACT_APP_BACKEND_URL=\s*$/m);
});
