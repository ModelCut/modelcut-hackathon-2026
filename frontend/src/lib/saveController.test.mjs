import test from "node:test";
import assert from "node:assert/strict";
import { classifySaveError, createSaveController, draftMatchesServer, draftRecord, hasUnsavedChanges, leaveDraft, readDraft,
  recoverDraft } from "./saveController.js";

// Servidor simulado con la misma regla que PUT /projects/{id}: 409 si base_version < versión y sin force.
function fakeServer(initial = { name: "Cocina" }) {
  const s = { version: 1, data: { ...initial }, history: [], sends: [] };
  s.put = async (body, { force } = {}) => {
    s.sends.push({ body: { ...body }, force: !!force });
    if (s.offline) throw new Error("Network Error");
    if (body.base_version && body.base_version < s.version && !force) {
      const e = new Error("409"); e.response = { status: 409 }; throw e;
    }
    s.history.push({ version: s.version, data: { ...s.data } }); // copia previa, como project_versions
    const { base_version, ...rest } = body;
    s.data = { ...s.data, ...rest };
    s.version += 1;
    return { project: { ...s.data, version: s.version } };
  };
  return s;
}

// Un dispositivo: estado local + controlador conectado como en Editor.jsx.
function device(server, version = server.version) {
  const d = { local: { ...server.data, version }, states: [], drafts: [], cleared: 0, errors: [] };
  d.ctl = createSaveController({
    send: (body, opts) => server.put({ ...body, base_version: d.local.version }, opts),
    onSaved: (data) => { d.local = { ...d.local, version: data.project.version }; },
    onState: (st) => d.states.push(st),
    onError: (e) => d.errors.push(e),
    storeDraft: (body, kind) => d.drafts.push({ kind, body: { ...body } }),
    clearDraft: () => { d.cleared += 1; },
  });
  d.edit = (patch) => { d.local = { ...d.local, ...patch }; };
  d.body = () => { const { version, ...b } = d.local; return b; };
  d.save = () => d.ctl.save(d.body);
  return d;
}

const last = (a) => a[a.length - 1];

test("guardado normal: la versión avanza y los siguientes guardados funcionan", async () => {
  const srv = fakeServer();
  const a = device(srv);
  a.edit({ name: "A1" }); await a.save();
  a.edit({ name: "A2" }); await a.save();
  assert.equal(srv.data.name, "A2");
  assert.equal(srv.version, 3);
  assert.equal(a.local.version, 3);
  assert.equal(last(a.states), "saved");
  assert.ok(srv.sends.every((x) => !x.force));
});

test("edición simultánea: el dispositivo desfasado entra en conflicto y no sobrescribe", async () => {
  const srv = fakeServer();
  const a = device(srv), b = device(srv);
  a.edit({ name: "desde A" }); await a.save(); // servidor: versión 2
  b.edit({ name: "desde B" }); await b.save(); // B todavía tiene la versión 1
  assert.equal(srv.data.name, "desde A"); // nada sobrescrito
  assert.equal(last(b.states), "conflict");
  assert.equal(b.ctl.isConflict(), true);
  assert.deepEqual(last(b.drafts), { kind: "conflict", body: { name: "desde B" } }); // cambios locales a salvo
  assert.equal(b.local.name, "desde B");
});

test("en conflicto, los cambios siguientes se guardan en el dispositivo sin enviarse", async () => {
  const srv = fakeServer();
  const a = device(srv), b = device(srv);
  a.edit({ name: "A" }); await a.save();
  b.edit({ name: "B1" }); await b.save();
  const sends = srv.sends.length;
  b.edit({ name: "B2" }); await b.save();
  b.edit({ name: "B3" }); await b.save();
  assert.equal(srv.sends.length, sends); // no se reintenta solo
  assert.deepEqual(last(b.drafts).body, { name: "B3" });
  assert.equal(srv.data.name, "A");
});

test("conservar mis cambios: un solo envío con force y luego guardados normales", async () => {
  const srv = fakeServer();
  const a = device(srv), b = device(srv);
  a.edit({ name: "A" }); await a.save();
  b.edit({ name: "B" }); await b.save();
  await b.ctl.keepLocal(b.body); // tras confirmación explícita
  assert.equal(srv.data.name, "B");
  assert.equal(srv.history.at(-1).data.name, "A"); // la versión de A queda en el historial
  assert.equal(srv.sends.filter((x) => x.force).length, 1);
  assert.equal(b.ctl.isConflict(), false);
  b.edit({ name: "B después" }); await b.save();
  assert.equal(srv.data.name, "B después");
  assert.equal(srv.sends.at(-1).force, false);
  assert.equal(last(b.states), "saved");
});

test("usar la versión del servidor: descarta el borrador y los guardados continúan sin force", async () => {
  const srv = fakeServer();
  const a = device(srv), b = device(srv);
  a.edit({ name: "A" }); await a.save();
  b.edit({ name: "B" }); await b.save();
  const cleared = b.cleared;
  b.ctl.useServer();
  b.local = { ...srv.data, version: srv.version }; // Editor.jsx recarga el proyecto del servidor
  assert.equal(b.cleared, cleared + 1);
  assert.equal(b.ctl.isConflict(), false);
  b.edit({ name: "B sobre A" }); await b.save();
  assert.equal(srv.data.name, "B sobre A");
  assert.ok(srv.sends.every((x) => !x.force));
});

test("nunca se envía force sin keepLocal", async () => {
  const srv = fakeServer();
  const a = device(srv), b = device(srv);
  a.edit({ name: "A" }); await a.save();
  for (let i = 0; i < 5; i++) { b.edit({ name: `B${i}` }); await b.save(); }
  assert.ok(srv.sends.every((x) => !x.force));
  assert.equal(srv.data.name, "A");
});

test("guardados en serie: varios a la vez envían el último estado sin solaparse", async () => {
  const srv = fakeServer();
  const a = device(srv);
  a.edit({ name: "1" });
  const p1 = a.save();
  a.edit({ name: "2" }); const p2 = a.save();
  a.edit({ name: "3" }); const p3 = a.save();
  await Promise.all([p1, p2, p3]);
  assert.equal(srv.sends.length, 2); // el primero y una repetición con el último estado
  assert.equal(srv.data.name, "3");
  assert.equal(srv.version, 3);
});

test("keepLocal mientras hay un guardado en curso: se fuerza en la vuelta siguiente", async () => {
  const srv = fakeServer();
  const a = device(srv), b = device(srv);
  a.edit({ name: "A" }); await a.save();
  b.edit({ name: "B" });
  const p = b.save();          // en curso; terminará en conflicto
  const k = b.ctl.keepLocal(b.body);
  await Promise.all([p, k]);
  assert.equal(srv.data.name, "B");
  assert.equal(b.ctl.isConflict(), false);
});

test("sin red: borrador offline y, al volver, se guarda", async () => {
  const srv = fakeServer();
  const a = device(srv);
  srv.offline = true;
  a.edit({ name: "sin red" }); await a.save();
  assert.equal(last(a.states), "offline");
  assert.equal(last(a.drafts).kind, "offline");
  srv.offline = false;
  await a.save();
  assert.equal(srv.data.name, "sin red");
  assert.equal(last(a.states), "saved");
});

test("otros errores (400): estado error, sin borrador ni conflicto", async () => {
  const a = device(fakeServer());
  a.ctl = createSaveController({
    send: async () => { const e = new Error("400"); e.response = { status: 400 }; throw e; },
    onState: (st) => a.states.push(st), onError: (e) => a.errors.push(e),
    storeDraft: (body, kind) => a.drafts.push({ kind, body }),
  });
  await a.ctl.save(a.body);
  assert.equal(last(a.states), "error");
  assert.equal(a.drafts.length, 0);
  assert.equal(a.errors.length, 1);
  assert.equal(a.ctl.isConflict(), false);
});

test("clasificación de errores", () => {
  assert.equal(classifySaveError(new Error("Network Error")), "offline");
  assert.equal(classifySaveError({ response: { status: 409 } }), "conflict");
  assert.equal(classifySaveError({ response: { status: 400 } }), "error");
});

// ---------------------------------------------------------------- borradores al abrir el proyecto

const server = { name: "Servidor", version: 7, updated_at: "2026-11-23T10:00:00Z" };

test("borrador dañado o ausente: se ignora sin impedir abrir el proyecto", () => {
  assert.equal(readDraft(null), null);
  assert.equal(readDraft("{no es json"), null);
  assert.equal(readDraft('{"saved_at":"x"}'), null);
  const r = recoverDraft(server, null);
  assert.equal(r.project, server);
  assert.equal(r.recovered, false);
  assert.equal(r.flush, false);
  assert.equal(r.conflict, false);
});

test("borrador más antiguo que el servidor: se usa el servidor", () => {
  const d = draftRecord({ name: "viejo" }, "offline", 6, () => "2026-11-23T09:00:00Z");
  assert.equal(recoverDraft(server, d).project.name, "Servidor");
});

test("borrador sin conexión: se aplica con su versión base (el servidor decide si hay conflicto)", () => {
  const d = draftRecord({ name: "local" }, "offline", 5, () => "2026-11-23T11:00:00Z");
  const r = recoverDraft(server, d);
  assert.equal(r.project.name, "local");
  assert.equal(r.project.version, 5); // no la del servidor: si cambió, el guardado da 409
  assert.equal(r.flush, true);
  assert.equal(r.conflict, false);
});

test("borrador de conflicto: se muestran los cambios locales y no se guarda solo", () => {
  const d = draftRecord({ name: "local" }, "conflict", 5, () => "2026-11-23T11:00:00Z");
  const r = recoverDraft(server, d);
  assert.equal(r.project.name, "local");
  assert.equal(r.conflict, true);
  assert.equal(r.flush, false);
});

test("borradores antiguos sin versión base: comportamiento anterior", () => {
  const r = recoverDraft(server, { saved_at: "2026-11-23T11:00:00Z", data: { name: "local" } });
  assert.equal(r.project.version, 7);
  assert.equal(r.flush, true);
});

// ---------------------------------------------------------------- DEV-022: salir del editor con cambios sin guardar

test("aviso al salir solo con cambios sin guardar", () => {
  assert.equal(hasUnsavedChanges("saved"), false);
  for (const st of ["pending", "saving", "offline", "error", "conflict"]) assert.equal(hasUnsavedChanges(st), true, st);
});

test("borrador al salir: nada si todo está guardado; pendiente o conflicto si no", () => {
  const now = () => "2026-11-24T10:00:00Z";
  assert.equal(leaveDraft("saved", false, { name: "x" }, 3, now), null);
  assert.equal(leaveDraft("pending", false, null, 3, now), null);
  assert.deepEqual(leaveDraft("pending", false, { name: "x" }, 3, now), { saved_at: now(), kind: "pending", base_version: 3, data: { name: "x" } });
  assert.equal(leaveDraft("saving", false, { name: "x" }, 3, now).kind, "pending");
  assert.equal(leaveDraft("pending", true, { name: "x" }, 3, now).kind, "conflict"); // editado en conflicto
  assert.equal(leaveDraft("conflict", false, { name: "x" }, 3, now).kind, "conflict");
});

test("borrador pendiente: se recupera aunque el servidor tenga fecha posterior, con su versión base", () => {
  const d = draftRecord({ name: "local" }, "pending", 5, () => "2026-11-23T09:00:00Z"); // más antiguo que el servidor
  const r = recoverDraft(server, d);
  assert.equal(r.recovered, true);
  assert.equal(r.kind, "pending");
  assert.equal(r.flush, true);
  assert.equal(r.project.version, 5);
  assert.equal(r.project.name, "local");
});

test("borrador igual al servidor (el último guardado sí terminó): se descarta sin avisar", () => {
  const sv = { name: "Igual", spaces: [{ id: "s", modules: [{ id: "m", params: { width: 600, height: 800 } }] }], version: 4, updated_at: "2026-11-23T10:00:00Z" };
  const d = draftRecord({ name: "Igual", spaces: [{ modules: [{ params: { height: 800, width: 600 }, id: "m" }], id: "s" }] }, "pending", 3);
  assert.equal(draftMatchesServer(sv, d.data), true); // orden de claves distinto
  const r = recoverDraft(sv, d);
  assert.equal(r.recovered, false);
  assert.equal(r.discard, true);
  assert.equal(r.project, sv);
});

test("cerrar con cambios pendientes y volver: se guardan si el servidor no cambió", async () => {
  const srv = fakeServer();
  const a = device(srv);
  a.edit({ name: "sin terminar" }); // se cierra antes del guardado
  const d = leaveDraft("pending", false, a.body(), a.local.version);
  const r = recoverDraft({ ...srv.data, version: srv.version, updated_at: "2026-11-24T12:00:00Z" }, d);
  const b = device(srv, r.project.version);
  b.local = { ...r.project };
  await b.save();
  assert.equal(srv.data.name, "sin terminar");
  assert.equal(last(b.states), "saved");
  assert.ok(srv.sends.every((x) => !x.force));
});

test("cerrar con cambios pendientes y otro dispositivo guardó: conflicto, sin sobrescribir", async () => {
  const srv = fakeServer();
  const a = device(srv), other = device(srv);
  a.edit({ name: "de A, sin terminar" });
  const d = leaveDraft("pending", false, a.body(), a.local.version); // A cierra en la versión 1
  other.edit({ name: "del otro" }); await other.save(); // servidor: versión 2
  const r = recoverDraft({ ...srv.data, version: srv.version, updated_at: "2026-11-24T12:00:00Z" }, d);
  const back = device(srv, r.project.version);
  back.local = { ...r.project };
  await back.save();
  assert.equal(srv.data.name, "del otro"); // nada sobrescrito
  assert.equal(last(back.states), "conflict");
  assert.equal(last(back.drafts).kind, "conflict"); // los cambios de A siguen a salvo
});
