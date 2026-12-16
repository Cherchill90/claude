'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { Worker } = require('node:worker_threads');
const { openStore } = require('../src/db');
const h = require('./helpers');

// ---------------------------------------------------------------- Test 1
test('1) 50 gleichzeitige Anmeldungen auf Workshop mit 10 Plätzen: genau 10 erfolgreich (HTTP)', async () => {
  const srv = await h.startTestServer();
  try {
    h.openWindow(srv.store);
    const wid = srv.store.createWorkshop({ titel: 'Robotik', beschreibung: '', raum_zeit: '', max_plaetze: 10 });
    const token = await h.publicToken(srv.base);
    const responses = await Promise.all(
      Array.from({ length: 50 }, (_, i) => h.postAnmelden(srv.base, token, { name: `Person ${i}`, klasse: '9a', workshop: wid })),
    );
    const ok = responses.filter((r) => r.status === 303).length;
    const voll = responses.filter((r) => r.status === 409).length;
    assert.equal(ok, 10, 'genau 10 erfolgreiche Anmeldungen');
    assert.equal(voll, 40, 'die übrigen 40 werden als ausgebucht abgelehnt');
    assert.equal(srv.store.getWorkshop(wid).belegt, 10);
    assert.equal(srv.store.listRegistrations(wid).length, 10);
  } finally { await srv.close(); }
});

test('1b) 50 Anmeldeversuche über 5 getrennte DB-Verbindungen (echte Parallelität): genau 10 erfolgreich', async () => {
  const srv = await h.startTestServer();
  try {
    h.openWindow(srv.store);
    const wid = srv.store.createWorkshop({ titel: 'Theater', beschreibung: '', raum_zeit: '', max_plaetze: 10 });
    const startAt = Date.now() + 800;
    const runs = Array.from({ length: 5 }, (_, w) => new Promise((resolve, reject) => {
      const worker = new Worker(path.join(__dirname, 'worker-register.js'), {
        workerData: { file: srv.file, workshopId: wid, startAt, names: Array.from({ length: 10 }, (_, i) => `W${w}-P${i}`) },
      });
      worker.once('message', resolve); worker.once('error', reject);
    }));
    const all = (await Promise.all(runs)).flat();
    assert.equal(all.filter((r) => r === 'ok').length, 10);
    assert.equal(all.filter((r) => r === 'full').length, 40);
    assert.equal(srv.store.getWorkshop(wid).belegt, 10);
  } finally { await srv.close(); }
});

test('DB-Trigger verhindert Überbuchung selbst bei Umgehung der Anwendungslogik', () => {
  const dir = require('node:fs').mkdtempSync(path.join(require('node:os').tmpdir(), 'wsw-'));
  const { DatabaseSync } = require('node:sqlite');
  const file = path.join(dir, 't.db');
  const store = openStore(file);
  const wid = store.createWorkshop({ titel: 'X', beschreibung: '', raum_zeit: '', max_plaetze: 1 });
  const raw = new DatabaseSync(file);
  raw.prepare('INSERT INTO registrations(workshop_id,name,klasse,person_key,erstellt_am) VALUES (?,?,?,?,?)').run(wid, 'a', '', 'a\n', 1);
  assert.throws(() => raw.prepare('INSERT INTO registrations(workshop_id,name,klasse,person_key,erstellt_am) VALUES (?,?,?,?,?)').run(wid, 'b', '', 'b\n', 1), /workshop_full/);
  raw.close(); store.close();
  require('node:fs').rmSync(dir, { recursive: true, force: true });
});

// ---------------------------------------------------------------- Test 2
test('2) Doppelte Anmeldung derselben Person wird abgelehnt (Groß-/Kleinschreibung egal)', async () => {
  const srv = await h.startTestServer();
  try {
    h.openWindow(srv.store);
    const a = srv.store.createWorkshop({ titel: 'A', beschreibung: '', raum_zeit: '', max_plaetze: 5 });
    const b = srv.store.createWorkshop({ titel: 'B', beschreibung: '', raum_zeit: '', max_plaetze: 5 });
    const token = await h.publicToken(srv.base);

    const first = await h.postAnmelden(srv.base, token, { name: 'Mia K.', klasse: '8b', workshop: a });
    assert.equal(first.status, 303);
    const dup = await h.postAnmelden(srv.base, token, { name: '  mia   k. ', klasse: '8B', workshop: b });
    assert.equal(dup.status, 409);
    const html = await dup.text();
    assert.match(html, /bereits angemeldet/);
    assert.match(html, /„A“/, 'Hinweis nennt die bestehende Anmeldung');
    assert.equal(srv.store.allRegistrations().length, 1);

    // andere Klasse = andere Person
    const other = await h.postAnmelden(srv.base, token, { name: 'Mia K.', klasse: '8c', workshop: b });
    assert.equal(other.status, 303);
    assert.equal(srv.store.allRegistrations().length, 2);
  } finally { await srv.close(); }
});

test('Umwählen: nur wenn vom Admin erlaubt; Platzprüfung gilt auch beim Umwählen', async () => {
  const srv = await h.startTestServer();
  try {
    const a = srv.store.createWorkshop({ titel: 'A', beschreibung: '', raum_zeit: '', max_plaetze: 5 });
    const b = srv.store.createWorkshop({ titel: 'B', beschreibung: '', raum_zeit: '', max_plaetze: 1 });
    h.openWindow(srv.store, { umwaehlen: true });
    const token = await h.publicToken(srv.base);
    assert.equal((await h.postAnmelden(srv.base, token, { name: 'x', workshop: a })).status, 303);
    const moved = await h.postAnmelden(srv.base, token, { name: 'X', workshop: b });
    assert.equal(moved.status, 303);
    assert.match(moved.headers.get('location'), /k=moved/);
    assert.equal(srv.store.getWorkshop(a).belegt, 0);
    assert.equal(srv.store.getWorkshop(b).belegt, 1);
    // jemand anderes will nach A, B ist voll → "x" kann nicht nach B zurück/neu; und y kann B nicht wählen
    assert.equal((await h.postAnmelden(srv.base, token, { name: 'y', workshop: b })).status, 409);
    // Umwählen aus: zweite Wahl wird abgelehnt
    h.openWindow(srv.store, { umwaehlen: false });
    assert.equal((await h.postAnmelden(srv.base, token, { name: 'x', workshop: a })).status, 409);
    assert.equal(srv.store.getWorkshop(b).belegt, 1);
  } finally { await srv.close(); }
});

// ---------------------------------------------------------------- Test 3
test('3) Anmeldung außerhalb des Zeitfensters wird abgelehnt', async () => {
  const srv = await h.startTestServer();
  try {
    const wid = srv.store.createWorkshop({ titel: 'Z', beschreibung: '', raum_zeit: '', max_plaetze: 5 });
    const token = await h.publicToken(srv.base);
    const hour = 3600 * 1000;

    h.openWindow(srv.store, { start: Date.now() + hour }); // noch nicht geöffnet
    let r = await h.postAnmelden(srv.base, token, { name: 'früh', workshop: wid });
    assert.equal(r.status, 403);
    assert.match(await r.text(), /noch nicht geöffnet/);
    assert.match(await (await fetch(`${srv.base}/`)).text(), /Die Wahl ist noch nicht geöffnet/);

    h.openWindow(srv.store, { start: Date.now() - 2 * hour, ende: Date.now() - hour }); // beendet
    r = await h.postAnmelden(srv.base, token, { name: 'spät', workshop: wid });
    assert.equal(r.status, 403);
    assert.match(await r.text(), /beendet/);
    assert.match(await (await fetch(`${srv.base}/`)).text(), /Die Wahl ist beendet/);

    assert.equal(srv.store.allRegistrations().length, 0);

    h.openWindow(srv.store, { start: Date.now() - hour, ende: Date.now() + hour }); // offen
    assert.equal((await h.postAnmelden(srv.base, token, { name: 'rechtzeitig', workshop: wid })).status, 303);
    // Grenzen exakt
    const s = srv.store;
    s.saveSettings({ start: 1000, ende: 2000, umwaehlen: false });
    assert.equal(s.register({ name: 'g1', klasse: '', workshopId: wid }, 999).error, 'not_open');
    assert.equal(s.register({ name: 'g2', klasse: '', workshopId: wid }, 1000).ok, true);
    assert.equal(s.register({ name: 'g3', klasse: '', workshopId: wid }, 2000).ok, true);
    assert.equal(s.register({ name: 'g4', klasse: '', workshopId: wid }, 2001).error, 'closed');
  } finally { await srv.close(); }
});

// ---------------------------------------------------------------- Test 4
test('4) Max.-Zahl kann nicht unter die aktuelle Anmeldezahl gesenkt werden', async () => {
  const srv = await h.startTestServer();
  try {
    h.openWindow(srv.store);
    const wid = srv.store.createWorkshop({ titel: 'M', beschreibung: '', raum_zeit: '', max_plaetze: 5 });
    for (let i = 0; i < 3; i++) srv.store.register({ name: `p${i}`, klasse: '', workshopId: wid });

    // Dienstebene
    const data = { titel: 'M', beschreibung: '', raum_zeit: '' };
    const bad = srv.store.updateWorkshop(wid, { ...data, max_plaetze: 2 });
    assert.deepEqual([bad.ok, bad.error, bad.belegt], [false, 'max_below_count', 3]);
    assert.equal(srv.store.getWorkshop(wid).max_plaetze, 5);
    assert.equal(srv.store.updateWorkshop(wid, { ...data, max_plaetze: 3 }).ok, true);

    // Über die Admin-Oberfläche
    const session = await h.adminLogin(srv.base);
    const res = await h.adminPost(srv.base, session, `/admin/workshops/${wid}`, { ...data, max_plaetze: '2' });
    assert.equal(res.status, 422);
    assert.match(await res.text(), /nicht unter der aktuellen Anmeldezahl/);
    assert.equal(srv.store.getWorkshop(wid).max_plaetze, 3);
    const ok = await h.adminPost(srv.base, session, `/admin/workshops/${wid}`, { ...data, max_plaetze: '10' });
    assert.equal(ok.status, 303);
    assert.equal(srv.store.getWorkshop(wid).max_plaetze, 10);
  } finally { await srv.close(); }
});
