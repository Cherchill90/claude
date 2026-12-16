'use strict';
const express = require('express');
const path = require('node:path');
const sec = require('./security');
const v = require('./validate');
const views = require('./views');
const { toCsv } = require('./csv');

const COOKIE = 'ws_admin';

/**
 * @param {object} o
 * @param {object} o.store          Ergebnis von openStore()
 * @param {string} o.adminHash      scrypt-Hash des Admin-Passworts
 * @param {string} [o.siteTitle]
 * @param {string|number|boolean} [o.trustProxy]
 */
function createApp({ store, adminHash, siteTitle = 'Workshopwahl', trustProxy = false, loginMax = 5 }) {
  const app = express();
  app.disable('x-powered-by');
  if (trustProxy) app.set('trust proxy', trustProxy);

  const sessions = sec.createSessionStore();
  const limiter = sec.createLoginLimiter({ max: loginMax });
  const secret = store.secret;
  const asStr = (x) => (typeof x === 'string' ? x : '');

  // ---- Sicherheits-Header
  app.use((req, res, next) => {
    res.set({
      'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
      'X-Content-Type-Options': 'nosniff',
      'Referrer-Policy': 'no-referrer',
      'X-Frame-Options': 'DENY',
      'Permissions-Policy': 'geolocation=(), camera=(), microphone=()',
    });
    next();
  });

  app.use(express.static(path.join(__dirname, '..', 'public'), { maxAge: 0, etag: true }));
  app.use((req, res, next) => { res.set('Cache-Control', 'no-store'); next(); });
  app.use(express.urlencoded({ extended: false, limit: '32kb' }));

  // ---- CSRF, Stufe 1: Browser melden Cross-Site-Anfragen selbst (Sec-Fetch-Site)
  app.use((req, res, next) => {
    if (req.method === 'POST' && req.get('sec-fetch-site') === 'cross-site') {
      return res.status(403).type('text/plain').send('Anfrage von fremder Seite abgelehnt.');
    }
    next();
  });

  // ---- Hilfen
  const page = (res, status, html) => res.status(status).type('html').send(html);
  const secureCookie = (req) => req.secure;
  const sessionOf = (req) => sessions.get(sec.parseCookies(req.headers.cookie)[COOKIE]);
  const intParam = (s) => (/^\d{1,9}$/.test(String(s)) ? Number(s) : null);
  const back = (res, url, key, val) => res.redirect(303, `${url}?${key}=${encodeURIComponent(val)}`);

  /* ================================================================ Teilnehmende */

  function renderIndex(res, { status = 200, values = {}, errors = {}, error = '', link = '' } = {}) {
    const settings = store.getSettings();
    const phase = store.phaseOf();
    return page(res, status, views.indexPage({
      siteTitle, phase, settings, workshops: store.listWorkshops(),
      csrf: sec.makeFormToken(secret, 'anmeldung'), values, errors, error, link,
    }));
  }

  app.get('/', (req, res) => renderIndex(res));

  // Polling-Endpunkt: nur Anzeige-Komfort, die Prüfung passiert beim Absenden.
  app.get('/api/workshops', (req, res) => {
    const phase = store.phaseOf();
    res.json({
      phase,
      html: views.workshopList(store.listWorkshops(), { selectable: phase === 'open', selected: null }),
    });
  });

  const confirmLink = (id) => `/bestaetigung?r=${id}&s=${sec.confirmSig(secret, id)}`;

  app.post('/anmelden', (req, res) => {
    const body = req.body || {};
    const check = v.validateRegistration({ name: body.name, klasse: body.klasse, workshop: body.workshop });
    const values = { name: check.value.name, klasse: check.value.klasse, workshop: asStr(body.workshop) };

    if (!sec.verifyFormToken(secret, 'anmeldung', asStr(body._csrf))) {
      return renderIndex(res, { status: 403, values, error: 'Das Formular ist abgelaufen oder ungültig. Bitte versuche es noch einmal.' });
    }
    if (!check.ok) return renderIndex(res, { status: 422, values, errors: check.errors, error: 'Bitte prüfe deine Eingaben.' });

    const r = store.register({ name: check.value.name, klasse: check.value.klasse, workshopId: check.value.workshopId });
    if (r.ok) return res.redirect(303, `${confirmLink(r.registration.id)}&k=${r.kind}`);

    switch (r.error) {
      case 'full':
        return renderIndex(res, { status: 409, values: { ...values, workshop: '' },
          error: 'Dieser Workshop ist leider inzwischen ausgebucht. Bitte wähle einen anderen – die Liste unten ist aktuell.' });
      case 'duplicate': {
        const ex = r.existing;
        const msg = ex
          ? `Du bist bereits angemeldet: „${ex.workshop_titel}“. ${ex.workshop_id === check.value.workshopId
            ? 'Das ist derselbe Workshop, es ist nichts zu tun.'
            : 'Eine Änderung ist nicht vorgesehen. Bei Fragen wende dich an die Workshop-Leitung.'}`
          : 'Du bist bereits angemeldet.';
        const link = ex ? `<p><a href="${confirmLink(ex.id)}">Bestehende Anmeldung ansehen</a></p>` : '';
        return renderIndex(res, { status: 409, values, error: msg, link });
      }
      case 'not_open':
        return renderIndex(res, { status: 403, values, error: 'Die Wahl ist noch nicht geöffnet.' });
      case 'closed':
        return renderIndex(res, { status: 403, values, error: 'Die Wahl ist beendet.' });
      default:
        return renderIndex(res, { status: 409, values: { ...values, workshop: '' }, error: 'Dieser Workshop existiert nicht mehr. Bitte wähle erneut.' });
    }
  });

  app.get('/bestaetigung', (req, res) => {
    const id = intParam(req.query.r);
    const s = asStr(req.query.s);
    const reg = id && sec.safeEqual(s, sec.confirmSig(secret, id)) ? store.getRegistration(id) : null;
    if (!reg) {
      return page(res, 404, views.messagePage({ siteTitle, title: 'Nicht gefunden', text: 'Diese Anmeldung existiert nicht (mehr).' }));
    }
    const settings = store.getSettings();
    return page(res, 200, views.confirmationPage({
      siteTitle, registration: reg, kind: asStr(req.query.k) === 'moved' ? 'moved' : 'created',
      umwaehlen: settings.umwaehlen, open: store.phaseOf() === 'open',
    }));
  });

  /* ================================================================ Admin */

  const adminPath = (p) => `/admin${p}`;

  app.get('/admin/login', (req, res) => {
    if (sessionOf(req)) return res.redirect(303, '/admin');
    return page(res, 200, views.loginPage({ siteTitle, csrf: sec.makeFormToken(secret, 'login') }));
  });

  app.post('/admin/login', async (req, res, next) => {
    try {
      const fresh = () => sec.makeFormToken(secret, 'login');
      const lim = limiter.check(req.ip);
      if (lim.blocked) {
        res.set('Retry-After', String(lim.retryAfterSec));
        return page(res, 429, views.loginPage({ siteTitle, csrf: fresh(),
          error: `Zu viele Fehlversuche. Bitte warte ${Math.ceil(lim.retryAfterSec / 60)} Minute(n).` }));
      }
      if (!sec.verifyFormToken(secret, 'login', asStr(req.body && req.body._csrf))) {
        return page(res, 403, views.loginPage({ siteTitle, csrf: fresh(), error: 'Formular abgelaufen. Bitte erneut versuchen.' }));
      }
      const ok = await sec.verifyPassword(asStr(req.body.passwort), adminHash);
      if (!ok) {
        limiter.fail(req.ip);
        return page(res, 401, views.loginPage({ siteTitle, csrf: fresh(), error: 'Falsches Passwort.' }));
      }
      limiter.reset(req.ip);
      const s = sessions.create();
      res.cookie(COOKIE, s.id, {
        httpOnly: true, sameSite: 'strict', secure: secureCookie(req), path: '/admin', maxAge: sessions.ttlMs,
      });
      return res.redirect(303, '/admin');
    } catch (e) { return next(e); }
  });

  // Alles Weitere unter /admin braucht Login; POSTs zusätzlich CSRF-Token der Session.
  app.use('/admin', (req, res, next) => {
    const s = sessionOf(req);
    if (!s) return res.redirect(303, '/admin/login');
    req.session = s;
    if (req.method === 'POST' && !sec.safeEqual(asStr(req.body && req.body._csrf), s.csrf)) {
      return res.status(403).type('text/plain').send('Ungültiges Sicherheitstoken (CSRF). Bitte Seite neu laden.');
    }
    next();
  });

  app.post('/admin/logout', (req, res) => {
    sessions.destroy(req.session.id);
    res.clearCookie(COOKIE, { path: '/admin' });
    res.redirect(303, '/admin/login');
  });

  function renderDashboard(req, res, extra = {}) {
    const workshops = store.listWorkshops();
    return page(res, extra.status || 200, views.dashboardPage({
      siteTitle, csrf: req.session.csrf, phase: store.phaseOf(), settings: store.getSettings(), workshops,
      totalRegs: workshops.reduce((a, w) => a + w.belegt, 0),
      flash: { ok: asStr(req.query.ok), fehler: asStr(req.query.fehler) }, ...extra,
    }));
  }

  app.get('/admin', (req, res) => renderDashboard(req, res));

  app.post('/admin/einstellungen', (req, res) => {
    const c = v.validateSettings(req.body);
    if (!c.ok) {
      return renderDashboard(req, res, { status: 422, errors: c.errors, errorMsg: 'Bitte prüfe die Einstellungen.',
        settingsValues: { start: asStr(req.body.start), ende: asStr(req.body.ende), umwaehlen: req.body.umwaehlen === '1' } });
    }
    store.saveSettings(c.value);
    return back(res, '/admin', 'ok', 'gespeichert');
  });

  app.post('/admin/workshops', (req, res) => {
    const c = v.validateWorkshop(req.body);
    if (!c.ok) {
      return renderDashboard(req, res, { status: 422, errors: c.errors, errorMsg: 'Bitte prüfe die Eingaben.',
        newValues: { titel: c.value.titel, beschreibung: c.value.beschreibung, raum_zeit: c.value.raum_zeit, max_plaetze: asStr(req.body.max_plaetze) } });
    }
    const id = store.createWorkshop(c.value);
    return back(res, adminPath(`/workshops/${id}`), 'ok', 'angelegt');
  });

  function renderWorkshop(req, res, w, extra = {}) {
    return page(res, extra.status || 200, views.adminWorkshopPage({
      siteTitle, csrf: req.session.csrf, workshop: w, registrations: store.listRegistrations(w.id),
      others: store.listWorkshops().filter((o) => o.id !== w.id),
      flash: { ok: asStr(req.query.ok), fehler: asStr(req.query.fehler) }, ...extra,
    }));
  }
  const loadWorkshop = (req, res) => {
    const w = store.getWorkshop(intParam(req.params.id));
    if (!w) { back(res, '/admin', 'fehler', 'unbekannt'); return null; }
    return w;
  };

  app.get('/admin/workshops/:id', (req, res) => {
    const w = loadWorkshop(req, res); if (w) renderWorkshop(req, res, w);
  });

  app.post('/admin/workshops/:id', (req, res) => {
    const w = loadWorkshop(req, res); if (!w) return;
    const c = v.validateWorkshop(req.body);
    const formVals = { ...c.value, max_plaetze: asStr(req.body.max_plaetze) };
    if (!c.ok) return renderWorkshop(req, res, w, { status: 422, errors: c.errors, values: formVals, errorMsg: 'Bitte prüfe die Eingaben.' });
    const r = store.updateWorkshop(w.id, c.value);
    if (r.ok) return back(res, adminPath(`/workshops/${w.id}`), 'ok', 'gespeichert');
    if (r.error === 'max_below_count') {
      return renderWorkshop(req, res, w, { status: 422, values: formVals,
        errors: { max_plaetze: `Die Maximalzahl darf nicht unter der aktuellen Anmeldezahl (${r.belegt}) liegen.` },
        errorMsg: 'Nicht gespeichert: Es sind bereits mehr Personen angemeldet, als die neue Maximalzahl zulässt.' });
    }
    return back(res, '/admin', 'fehler', 'unbekannt');
  });

  app.post('/admin/workshops/:id/loeschen', (req, res) => {
    const ok = store.deleteWorkshop(intParam(req.params.id));
    return ok ? back(res, '/admin', 'ok', 'geloescht') : back(res, '/admin', 'fehler', 'unbekannt');
  });

  app.post('/admin/anmeldungen/:id/loeschen', (req, res) => {
    const ok = store.deleteRegistration(intParam(req.params.id));
    const von = intParam(req.body.von);
    const target = von ? adminPath(`/workshops/${von}`) : '/admin';
    return ok ? back(res, target, 'ok', 'geloescht') : back(res, target, 'fehler', 'unbekannt');
  });

  app.post('/admin/anmeldungen/:id/verschieben', (req, res) => {
    const von = intParam(req.body.von);
    const target = von ? adminPath(`/workshops/${von}`) : '/admin';
    const r = store.moveRegistration(intParam(req.params.id), intParam(req.body.ziel));
    if (r.ok) return back(res, target, 'ok', 'verschoben');
    return back(res, target, 'fehler', r.error === 'full' ? 'voll' : r.error === 'same' ? 'gleich' : 'unbekannt');
  });

  app.post('/admin/alles-loeschen', (req, res) => {
    const word = v.cleanLine(req.body.bestaetigung).toUpperCase();
    if (word !== 'LÖSCHEN' && word !== 'LOESCHEN') return back(res, '/admin', 'fehler', 'bestaetigung');
    const withWs = req.body.workshops_auch === '1';
    store.resetAll({ includeWorkshops: withWs });
    return back(res, '/admin', 'ok', withWs ? 'alles_ws' : 'alles');
  });

  app.get('/admin/export.csv', (req, res) => {
    const wid = req.query.workshop ? intParam(req.query.workshop) : null;
    if (req.query.workshop && !wid) return res.status(400).type('text/plain').send('Ungültiger Workshop.');
    const regs = store.allRegistrations().filter((r) => !wid || r.workshop_id === wid);
    const csv = toCsv(
      ['Workshop', 'Raum/Zeit', 'Name/Kürzel', 'Klasse/Kurs', 'Angemeldet am'],
      regs.map((r) => [r.workshop_titel, r.workshop_raum_zeit, r.name, r.klasse, views.fmtDate(r.erstellt_am)]),
    );
    res.set({
      'Content-Type': 'text/csv; charset=utf-8',
      'Content-Disposition': `attachment; filename="${wid ? `anmeldungen-workshop-${wid}` : 'anmeldungen'}.csv"`,
    });
    return res.send(csv);
  });

  app.get('/admin/druck', (req, res) => {
    const items = store.listWorkshops().map((w) => ({ workshop: w, registrations: store.listRegistrations(w.id) }));
    return page(res, 200, views.printPage({ siteTitle, items }));
  });

  app.get('/admin/workshops/:id/druck', (req, res) => {
    const w = loadWorkshop(req, res); if (!w) return;
    return page(res, 200, views.printPage({ siteTitle, items: [{ workshop: w, registrations: store.listRegistrations(w.id) }] }));
  });

  // ---- 404 und Fehler
  app.use((req, res) => page(res, 404, views.messagePage({ siteTitle, title: 'Seite nicht gefunden', text: 'Diese Seite gibt es nicht.' })));
  // eslint-disable-next-line no-unused-vars
  app.use((err, req, res, next) => {
    if (err && err.type === 'entity.too.large') return res.status(413).type('text/plain').send('Anfrage zu groß.');
    if (err && err.status >= 400 && err.status < 500) return res.status(err.status).type('text/plain').send('Ungültige Anfrage.');
    console.error(err);
    return page(res, 500, views.messagePage({ siteTitle, title: 'Fehler', text: 'Es ist ein interner Fehler aufgetreten. Bitte versuche es später erneut.' }));
  });

  return app;
}

module.exports = { createApp };
