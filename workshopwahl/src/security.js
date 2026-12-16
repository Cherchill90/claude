'use strict';
const crypto = require('node:crypto');

const SCRYPT = { N: 16384, r: 8, p: 1, keylen: 64 };

function scryptAsync(password, salt, params) {
  return new Promise((resolve, reject) => {
    crypto.scrypt(password, salt, params.keylen, { N: params.N, r: params.r, p: params.p, maxmem: 64 * 1024 * 1024 },
      (err, key) => (err ? reject(err) : resolve(key)));
  });
}

/** Format: scrypt$N$salt(base64url)$hash(base64url) */
async function hashPassword(password) {
  const salt = crypto.randomBytes(16);
  const key = await scryptAsync(password.normalize('NFKC'), salt, SCRYPT);
  return `scrypt$${SCRYPT.N}$${salt.toString('base64url')}$${key.toString('base64url')}`;
}

async function verifyPassword(password, stored) {
  const parts = String(stored).split('$');
  if (parts.length !== 4 || parts[0] !== 'scrypt') return false;
  const N = Number(parts[1]);
  if (!Number.isInteger(N) || N < 1024 || N > 1 << 20) return false;
  const salt = Buffer.from(parts[2], 'base64url');
  const expected = Buffer.from(parts[3], 'base64url');
  if (!expected.length) return false;
  const key = await scryptAsync(String(password).normalize('NFKC'), salt, { ...SCRYPT, N, keylen: expected.length });
  return crypto.timingSafeEqual(key, expected);
}

function safeEqual(a, b) {
  const x = Buffer.from(String(a));
  const y = Buffer.from(String(b));
  return x.length === y.length && crypto.timingSafeEqual(x, y);
}

const sign = (secret, msg) => crypto.createHmac('sha256', secret).update(msg).digest('base64url');

/**
 * Zustandslose Tokens (ohne Cookie) für öffentliche Formulare:
 * "<zeitstempel>.<hmac>" – gültig 24 h. Dient als CSRF-Schutz zusätzlich zur Sec-Fetch-Site-Prüfung.
 */
const FORM_TOKEN_MAX_AGE = 24 * 3600 * 1000;
function makeFormToken(secret, purpose, now = Date.now()) {
  const ts = String(now);
  return `${ts}.${sign(secret, `form:${purpose}:${ts}`)}`;
}
function verifyFormToken(secret, purpose, token, now = Date.now()) {
  const [ts, mac] = String(token || '').split('.');
  if (!/^\d{10,14}$/.test(ts || '') || !mac) return false;
  const age = now - Number(ts);
  if (age < -300000 || age > FORM_TOKEN_MAX_AGE) return false;
  return safeEqual(mac, sign(secret, `form:${purpose}:${ts}`));
}

/** Signatur für Bestätigungslinks (/bestaetigung?r=<id>&s=<sig>) */
const confirmSig = (secret, id) => sign(secret, `bestaetigung:${id}`);

/** Admin-Sessions im Arbeitsspeicher (Neustart = Abmeldung). */
function createSessionStore({ ttlMs = 8 * 3600 * 1000 } = {}) {
  const map = new Map();
  const prune = (now) => { for (const [k, v] of map) if (v.expires <= now) map.delete(k); };
  return {
    ttlMs,
    create(now = Date.now()) {
      prune(now);
      const id = crypto.randomBytes(32).toString('base64url');
      const session = { id, csrf: crypto.randomBytes(24).toString('base64url'), expires: now + ttlMs };
      map.set(id, session);
      return session;
    },
    get(id, now = Date.now()) {
      const s = id ? map.get(id) : null;
      if (!s) return null;
      if (s.expires <= now) { map.delete(id); return null; }
      return s;
    },
    destroy(id) { map.delete(id); },
  };
}

/** Brute-Force-Bremse pro Client-IP: max. N Fehlversuche je Zeitfenster. */
function createLoginLimiter({ max = 5, windowMs = 15 * 60 * 1000 } = {}) {
  const map = new Map();
  return {
    check(key, now = Date.now()) {
      const e = map.get(key);
      if (!e || now - e.first > windowMs) return { blocked: false };
      if (e.count >= max) return { blocked: true, retryAfterSec: Math.ceil((e.first + windowMs - now) / 1000) };
      return { blocked: false };
    },
    fail(key, now = Date.now()) {
      for (const [k, v] of map) if (now - v.first > windowMs) map.delete(k);
      const e = map.get(key);
      if (!e || now - e.first > windowMs) map.set(key, { count: 1, first: now });
      else e.count += 1;
    },
    reset(key) { map.delete(key); },
  };
}

function parseCookies(header) {
  const out = {};
  for (const part of String(header || '').split(';')) {
    const i = part.indexOf('=');
    if (i > 0) out[part.slice(0, i).trim()] = part.slice(i + 1).trim();
  }
  return out;
}

module.exports = {
  hashPassword, verifyPassword, safeEqual, makeFormToken, verifyFormToken, confirmSig,
  createSessionStore, createLoginLimiter, parseCookies,
};
