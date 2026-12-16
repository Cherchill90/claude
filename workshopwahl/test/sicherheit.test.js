'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const h = require('./helpers');

test('Admin-Bereich verlangt Login', async () => {
  const srv = await h.startTestServer();
  try {
    for (const p of ['/admin', '/admin/export.csv', '/admin/druck']) {
      const r = await fetch(`${srv.base}${p}`, { redirect: 'manual' });
      assert.equal(r.status, 303);
      assert.match(r.headers.get('location'), /\/admin\/login/);
    }
    const bad = await h.adminLogin(srv.base, 'falsch');
    assert.equal(bad.res.status, 401);
    const good = await h.adminLogin(srv.base);
    assert.ok(good.cookie);
    const r = await fetch(`${srv.base}/admin`, { headers: { cookie: good.cookie } });
    assert.equal(r.status, 200);
    assert.match(good.res.headers.get('set-cookie'), /HttpOnly/i);
    assert.match(good.res.headers.get('set-cookie'), /SameSite=Strict/i);
  } finally { await srv.close(); }
});

test('Rate Limit: nach 5 Fehlversuchen wird auch das richtige Passwort gesperrt (429)', async () => {
  const srv = await h.startTestServer({ loginMax: 5 });
  try {
    for (let i = 0; i < 5; i++) assert.equal((await h.adminLogin(srv.base, 'falsch')).res.status, 401);
    const blocked = await h.adminLogin(srv.base, h.PASSWORD);
    assert.equal(blocked.res.status, 429);
    assert.ok(blocked.res.headers.get('retry-after'));
  } finally { await srv.close(); }
});

test('CSRF: Admin-POST ohne/mit falschem Token wird abgelehnt; öffentliches Formular braucht gültiges Token', async () => {
  const srv = await h.startTestServer();
  try {
    h.openWindow(srv.store);
    const wid = srv.store.createWorkshop({ titel: 'C', beschreibung: '', raum_zeit: '', max_plaetze: 2 });
    const session = await h.adminLogin(srv.base);
    for (const csrf of ['', 'falsch']) {
      const r = await fetch(`${srv.base}/admin/workshops/${wid}/loeschen`, {
        method: 'POST', redirect: 'manual', headers: { ...h.FORM_HEADERS, cookie: session.cookie }, body: h.form({ _csrf: csrf }),
      });
      assert.equal(r.status, 403);
    }
    assert.ok(srv.store.getWorkshop(wid));
    // Cross-Site laut Browser-Header
    const cross = await fetch(`${srv.base}/admin/workshops/${wid}/loeschen`, {
      method: 'POST', redirect: 'manual',
      headers: { ...h.FORM_HEADERS, cookie: session.cookie, 'Sec-Fetch-Site': 'cross-site' }, body: h.form({ _csrf: session.csrf }),
    });
    assert.equal(cross.status, 403);
    assert.ok(srv.store.getWorkshop(wid));

    const r = await h.postAnmelden(srv.base, 'kaputt', { name: 'x', workshop: wid });
    assert.equal(r.status, 403);
    assert.equal(srv.store.allRegistrations().length, 0);
  } finally { await srv.close(); }
});

test('Eingaben werden escaped (XSS) und validiert', async () => {
  const srv = await h.startTestServer();
  try {
    h.openWindow(srv.store);
    const evil = '<script>alert(1)</script>';
    const wid = srv.store.createWorkshop({ titel: evil, beschreibung: '<img src=x onerror=1>', raum_zeit: '', max_plaetze: 5 });
    const token = await h.publicToken(srv.base);
    const page = await (await fetch(`${srv.base}/`)).text();
    assert.ok(!page.includes(evil) && page.includes('&lt;script&gt;'));

    const r = await h.postAnmelden(srv.base, token, { name: evil, klasse: '', workshop: wid });
    assert.equal(r.status, 303);
    const conf = await (await fetch(`${srv.base}${r.headers.get('location')}`)).text();
    assert.ok(!conf.includes(evil) && conf.includes('&lt;script&gt;'));
    // Bestätigungslink ist signiert
    assert.equal((await fetch(`${srv.base}/bestaetigung?r=1&s=abc`)).status, 404);

    assert.equal((await h.postAnmelden(srv.base, token, { name: '   ', workshop: wid })).status, 422);
    assert.equal((await h.postAnmelden(srv.base, token, { name: 'a'.repeat(81), workshop: wid })).status, 422);
    assert.equal((await h.postAnmelden(srv.base, token, { name: 'ok', workshop: "1 OR 1=1" })).status, 422);
    assert.equal((await h.postAnmelden(srv.base, token, { name: 'ok', workshop: 9999 })).status, 409);
  } finally { await srv.close(); }
});

test('CSV-Export: UTF-8 mit BOM, Semikolon, Formel-Schutz', async () => {
  const srv = await h.startTestServer();
  try {
    h.openWindow(srv.store);
    const wid = srv.store.createWorkshop({ titel: 'Köch;en', beschreibung: '', raum_zeit: 'Raum 1', max_plaetze: 5 });
    srv.store.register({ name: '=SUMME(A1)', klasse: '9a', workshopId: wid });
    srv.store.register({ name: 'Jörg "J"', klasse: '', workshopId: wid });
    const session = await h.adminLogin(srv.base);
    const r = await fetch(`${srv.base}/admin/export.csv`, { headers: { cookie: session.cookie } });
    assert.match(r.headers.get('content-type'), /text\/csv; charset=utf-8/);
    const buf = Buffer.from(await r.arrayBuffer());
    assert.deepEqual([...buf.subarray(0, 3)], [0xef, 0xbb, 0xbf], 'BOM');
    const text = buf.toString('utf8').slice(1);
    const lines = text.trim().split('\r\n');
    assert.equal(lines[0], 'Workshop;Raum/Zeit;Name/Kürzel;Klasse/Kurs;Angemeldet am');
    assert.match(lines[1], /^"Köch;en";Raum 1;/);
    assert.ok(text.includes("'=SUMME(A1)"));
    assert.ok(text.includes('"Jörg ""J"""'));
  } finally { await srv.close(); }
});

test('Admin: verschieben, einzeln löschen, Daten löschen', async () => {
  const srv = await h.startTestServer();
  try {
    h.openWindow(srv.store);
    const a = srv.store.createWorkshop({ titel: 'A', beschreibung: '', raum_zeit: '', max_plaetze: 5 });
    const b = srv.store.createWorkshop({ titel: 'B', beschreibung: '', raum_zeit: '', max_plaetze: 1 });
    const r1 = srv.store.register({ name: 'p1', klasse: '', workshopId: a }).registration.id;
    const r2 = srv.store.register({ name: 'p2', klasse: '', workshopId: a }).registration.id;
    const s = await h.adminLogin(srv.base);

    assert.equal((await h.adminPost(srv.base, s, `/admin/anmeldungen/${r1}/verschieben`, { ziel: b, von: a })).status, 303);
    assert.equal(srv.store.getWorkshop(b).belegt, 1);
    await h.adminPost(srv.base, s, `/admin/anmeldungen/${r2}/verschieben`, { ziel: b, von: a }); // B ist voll
    assert.equal(srv.store.getWorkshop(b).belegt, 1);
    assert.equal(srv.store.getWorkshop(a).belegt, 1);

    await h.adminPost(srv.base, s, `/admin/anmeldungen/${r2}/loeschen`, { von: a });
    assert.equal(srv.store.getWorkshop(a).belegt, 0);

    // Löschen nur mit Sicherheitswort
    await h.adminPost(srv.base, s, '/admin/alles-loeschen', { bestaetigung: 'nein' });
    assert.equal(srv.store.allRegistrations().length, 1);
    await h.adminPost(srv.base, s, '/admin/alles-loeschen', { bestaetigung: 'löschen' });
    assert.equal(srv.store.allRegistrations().length, 0);
    assert.equal(srv.store.listWorkshops().length, 2, 'Workshops bleiben standardmäßig erhalten');
    await h.adminPost(srv.base, s, '/admin/alles-loeschen', { bestaetigung: 'LÖSCHEN', workshops_auch: '1' });
    assert.equal(srv.store.listWorkshops().length, 0);
  } finally { await srv.close(); }
});
