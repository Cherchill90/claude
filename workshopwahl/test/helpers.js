'use strict';
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { openStore } = require('../src/db');
const { createApp } = require('../src/app');
const { hashPassword } = require('../src/security');

const PASSWORD = 'test-passwort-123';

async function startTestServer({ loginMax } = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'wsw-'));
  const file = path.join(dir, 'test.db');
  const store = openStore(file);
  const app = createApp({ store, adminHash: await hashPassword(PASSWORD), loginMax });
  const server = await new Promise((resolve) => { const s = app.listen(0, '127.0.0.1', () => resolve(s)); });
  const base = `http://127.0.0.1:${server.address().port}`;
  return {
    base, store, file, dir,
    async close() {
      await new Promise((r) => server.close(r));
      store.close();
      fs.rmSync(dir, { recursive: true, force: true });
    },
  };
}

const form = (obj) => new URLSearchParams(obj).toString();
const FORM_HEADERS = { 'Content-Type': 'application/x-www-form-urlencoded' };

/** Holt das (zustandslose) CSRF-Token der öffentlichen Seite. */
async function publicToken(base) {
  const html = await (await fetch(`${base}/`)).text();
  return /name="_csrf" value="([^"]+)"/.exec(html)[1];
}

async function postAnmelden(base, token, fields) {
  return fetch(`${base}/anmelden`, {
    method: 'POST', redirect: 'manual', headers: FORM_HEADERS,
    body: form({ _csrf: token, ...fields }),
  });
}

/** Admin-Login → { cookie, csrf } */
async function adminLogin(base, password = PASSWORD) {
  const html = await (await fetch(`${base}/admin/login`)).text();
  const token = /name="_csrf" value="([^"]+)"/.exec(html)[1];
  const res = await fetch(`${base}/admin/login`, {
    method: 'POST', redirect: 'manual', headers: FORM_HEADERS, body: form({ _csrf: token, passwort: password }),
  });
  const setCookie = res.headers.get('set-cookie');
  if (res.status !== 303 || !setCookie) return { res };
  const cookie = setCookie.split(';')[0];
  const dash = await (await fetch(`${base}/admin`, { headers: { cookie } })).text();
  const csrf = /name="_csrf" value="([^"]+)"/.exec(dash)[1];
  return { cookie, csrf, res };
}

async function adminPost(base, session, pathname, fields) {
  return fetch(`${base}${pathname}`, {
    method: 'POST', redirect: 'manual',
    headers: { ...FORM_HEADERS, cookie: session.cookie },
    body: form({ _csrf: session.csrf, ...fields }),
  });
}

function openWindow(store, extra = {}) {
  store.saveSettings({ start: null, ende: null, umwaehlen: false, ...extra });
}

module.exports = { startTestServer, publicToken, postAnmelden, adminLogin, adminPost, openWindow, form, FORM_HEADERS, PASSWORD };
