'use strict';
/**
 * Datenschicht: SQLite (node:sqlite, eine einzige Datei) + gesamte Platzvergabe-Logik.
 *
 * Atomarität: Prüfung "noch Platz?" und Speichern laufen in einer BEGIN-IMMEDIATE-Transaktion
 * (Schreibsperre gleich am Anfang, auch über mehrere Prozesse/Verbindungen hinweg).
 * Zusätzlich erzwingen Trigger in der Datenbank selbst, dass nie mehr Anmeldungen als Plätze
 * existieren können – selbst bei einem Fehler im Anwendungscode.
 */
const { DatabaseSync } = require('node:sqlite');
const crypto = require('node:crypto');
const { personKey } = require('./validate');

const SCHEMA = `
CREATE TABLE IF NOT EXISTS meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS workshops (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  titel       TEXT NOT NULL,
  beschreibung TEXT NOT NULL DEFAULT '',
  raum_zeit   TEXT NOT NULL DEFAULT '',
  max_plaetze INTEGER NOT NULL CHECK (max_plaetze >= 1)
);
CREATE TABLE IF NOT EXISTS registrations (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  workshop_id INTEGER NOT NULL REFERENCES workshops(id) ON DELETE CASCADE,
  name        TEXT NOT NULL,
  klasse      TEXT NOT NULL DEFAULT '',
  person_key  TEXT NOT NULL UNIQUE,
  erstellt_am INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reg_workshop ON registrations(workshop_id);

CREATE TRIGGER IF NOT EXISTS trg_reg_kapazitaet_ins
BEFORE INSERT ON registrations
WHEN (SELECT COUNT(*) FROM registrations WHERE workshop_id = NEW.workshop_id)
     >= (SELECT max_plaetze FROM workshops WHERE id = NEW.workshop_id)
BEGIN SELECT RAISE(ABORT, 'workshop_full'); END;

CREATE TRIGGER IF NOT EXISTS trg_reg_kapazitaet_upd
BEFORE UPDATE OF workshop_id ON registrations
WHEN NEW.workshop_id <> OLD.workshop_id
     AND (SELECT COUNT(*) FROM registrations WHERE workshop_id = NEW.workshop_id)
         >= (SELECT max_plaetze FROM workshops WHERE id = NEW.workshop_id)
BEGIN SELECT RAISE(ABORT, 'workshop_full'); END;

CREATE TRIGGER IF NOT EXISTS trg_workshop_max_upd
BEFORE UPDATE OF max_plaetze ON workshops
WHEN NEW.max_plaetze < (SELECT COUNT(*) FROM registrations WHERE workshop_id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'max_below_count'); END;
`;

/** 'not_open' | 'open' | 'closed' */
function phaseOf(settings, now) {
  if (settings.start != null && now < settings.start) return 'not_open';
  if (settings.ende != null && now > settings.ende) return 'closed';
  return 'open';
}

function openStore(file, opts = {}) {
  const db = new DatabaseSync(file);
  // busy_timeout zuerst: parallele Verbindungen warten auf die Schreibsperre, statt zu scheitern.
  db.exec(`PRAGMA busy_timeout = ${Number(opts.busyTimeoutMs ?? 10000)}`);
  db.exec('PRAGMA foreign_keys = ON');
  db.exec('PRAGMA secure_delete = ON'); // gelöschte Daten werden in der Datei überschrieben
  db.exec(SCHEMA);
  db.prepare("INSERT OR IGNORE INTO meta(key, value) VALUES ('secret', ?)")
    .run(crypto.randomBytes(32).toString('hex'));
  const secret = db.prepare("SELECT value FROM meta WHERE key = 'secret'").get().value;

  const q = {
    meta: db.prepare('SELECT key, value FROM meta'),
    setMeta: db.prepare('INSERT INTO meta(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value'),
    delMeta: db.prepare('DELETE FROM meta WHERE key = ?'),
    workshops: db.prepare(`
      SELECT w.id, w.titel, w.beschreibung, w.raum_zeit, w.max_plaetze, COUNT(r.id) AS belegt
      FROM workshops w LEFT JOIN registrations r ON r.workshop_id = w.id
      GROUP BY w.id ORDER BY w.titel COLLATE NOCASE, w.id`),
    workshop: db.prepare(`
      SELECT w.id, w.titel, w.beschreibung, w.raum_zeit, w.max_plaetze,
             (SELECT COUNT(*) FROM registrations WHERE workshop_id = w.id) AS belegt
      FROM workshops w WHERE w.id = ?`),
    count: db.prepare('SELECT COUNT(*) AS n FROM registrations WHERE workshop_id = ?'),
    insWorkshop: db.prepare('INSERT INTO workshops(titel, beschreibung, raum_zeit, max_plaetze) VALUES (?, ?, ?, ?)'),
    updWorkshop: db.prepare('UPDATE workshops SET titel = ?, beschreibung = ?, raum_zeit = ?, max_plaetze = ? WHERE id = ?'),
    delWorkshop: db.prepare('DELETE FROM workshops WHERE id = ?'),
    regByKey: db.prepare(`
      SELECT r.id, r.workshop_id, r.name, r.klasse, r.erstellt_am, w.titel AS workshop_titel
      FROM registrations r JOIN workshops w ON w.id = r.workshop_id WHERE r.person_key = ?`),
    regById: db.prepare(`
      SELECT r.id, r.workshop_id, r.name, r.klasse, r.erstellt_am,
             w.titel AS workshop_titel, w.raum_zeit AS workshop_raum_zeit
      FROM registrations r JOIN workshops w ON w.id = r.workshop_id WHERE r.id = ?`),
    insReg: db.prepare('INSERT INTO registrations(workshop_id, name, klasse, person_key, erstellt_am) VALUES (?, ?, ?, ?, ?)'),
    moveReg: db.prepare('UPDATE registrations SET workshop_id = ? WHERE id = ?'),
    delReg: db.prepare('DELETE FROM registrations WHERE id = ?'),
    regsOfWorkshop: db.prepare(`
      SELECT id, workshop_id, name, klasse, erstellt_am FROM registrations
      WHERE workshop_id = ? ORDER BY name COLLATE NOCASE, id`),
    allRegs: db.prepare(`
      SELECT r.id, r.workshop_id, w.titel AS workshop_titel, w.raum_zeit AS workshop_raum_zeit,
             r.name, r.klasse, r.erstellt_am
      FROM registrations r JOIN workshops w ON w.id = r.workshop_id
      ORDER BY w.titel COLLATE NOCASE, w.id, r.name COLLATE NOCASE, r.id`),
    delAllRegs: db.prepare('DELETE FROM registrations'),
    delAllWorkshops: db.prepare('DELETE FROM workshops'),
  };

  function tx(fn) {
    db.exec('BEGIN IMMEDIATE');
    try {
      const result = fn();
      db.exec('COMMIT');
      return result;
    } catch (err) {
      try { db.exec('ROLLBACK'); } catch { /* bereits zurückgerollt */ }
      throw err;
    }
  }

  const isFullErr = (e) => /workshop_full/.test(String(e && e.message));
  const isMaxErr = (e) => /max_below_count/.test(String(e && e.message));
  const isUniqueErr = (e) => /UNIQUE constraint failed/.test(String(e && e.message));

  function getSettings() {
    const m = Object.fromEntries(q.meta.all().map((r) => [r.key, r.value]));
    return {
      start: m.wahl_start ? Number(m.wahl_start) : null,
      ende: m.wahl_ende ? Number(m.wahl_ende) : null,
      umwaehlen: m.umwaehlen === '1',
    };
  }

  function saveSettings({ start, ende, umwaehlen }) {
    tx(() => {
      for (const [key, val] of [['wahl_start', start], ['wahl_ende', ende]]) {
        if (val == null) q.delMeta.run(key); else q.setMeta.run(key, String(val));
      }
      q.setMeta.run('umwaehlen', umwaehlen ? '1' : '0');
    });
  }

  /**
   * Anmeldung. Liefert { ok:true, kind:'created'|'moved', registration }
   * oder { ok:false, error:'not_open'|'closed'|'unknown_workshop'|'full'|'duplicate', existing? }.
   * Alles (Zeitfenster, Duplikat, Platzprüfung, Speichern) in EINER Transaktion.
   */
  function register({ name, klasse, workshopId }, now = Date.now()) {
    try {
      return tx(() => {
        const phase = phaseOf(getSettings(), now);
        if (phase !== 'open') return { ok: false, error: phase };
        const w = q.workshop.get(workshopId);
        if (!w) return { ok: false, error: 'unknown_workshop' };
        const key = personKey(name, klasse);
        const existing = q.regByKey.get(key);
        if (existing) {
          if (existing.workshop_id === w.id || !getSettings().umwaehlen) {
            return { ok: false, error: 'duplicate', existing: { ...existing } };
          }
          if (w.belegt >= w.max_plaetze) return { ok: false, error: 'full' };
          q.moveReg.run(w.id, existing.id);
          return { ok: true, kind: 'moved', registration: { ...existing, workshop_id: w.id, workshop_titel: w.titel } };
        }
        if (w.belegt >= w.max_plaetze) return { ok: false, error: 'full' };
        const res = q.insReg.run(w.id, name, klasse, key, now);
        return {
          ok: true, kind: 'created',
          registration: { id: Number(res.lastInsertRowid), workshop_id: w.id, name, klasse, erstellt_am: now, workshop_titel: w.titel },
        };
      });
    } catch (err) {
      if (isFullErr(err)) return { ok: false, error: 'full' };
      if (isUniqueErr(err)) return { ok: false, error: 'duplicate' };
      throw err;
    }
  }

  function createWorkshop({ titel, beschreibung, raum_zeit, max_plaetze }) {
    return Number(q.insWorkshop.run(titel, beschreibung, raum_zeit, max_plaetze).lastInsertRowid);
  }

  /** { ok:true } | { ok:false, error:'unknown_workshop'|'max_below_count', belegt } */
  function updateWorkshop(id, { titel, beschreibung, raum_zeit, max_plaetze }) {
    try {
      return tx(() => {
        const w = q.workshop.get(id);
        if (!w) return { ok: false, error: 'unknown_workshop' };
        if (max_plaetze < w.belegt) return { ok: false, error: 'max_below_count', belegt: w.belegt };
        q.updWorkshop.run(titel, beschreibung, raum_zeit, max_plaetze, id);
        return { ok: true };
      });
    } catch (err) {
      if (isMaxErr(err)) return { ok: false, error: 'max_below_count', belegt: q.count.get(id).n };
      throw err;
    }
  }

  function deleteWorkshop(id) {
    return q.delWorkshop.run(id).changes > 0; // Anmeldungen entfallen per ON DELETE CASCADE
  }

  function deleteRegistration(id) {
    return q.delReg.run(id).changes > 0;
  }

  /** Admin: Anmeldung in anderen Workshop verschieben (nur wenn dort Platz ist). */
  function moveRegistration(id, targetWorkshopId) {
    try {
      return tx(() => {
        const reg = q.regById.get(id);
        if (!reg) return { ok: false, error: 'unknown_registration' };
        const target = q.workshop.get(targetWorkshopId);
        if (!target) return { ok: false, error: 'unknown_workshop' };
        if (reg.workshop_id === target.id) return { ok: false, error: 'same' };
        if (target.belegt >= target.max_plaetze) return { ok: false, error: 'full' };
        q.moveReg.run(target.id, id);
        return { ok: true };
      });
    } catch (err) {
      if (isFullErr(err)) return { ok: false, error: 'full' };
      throw err;
    }
  }

  /** Löscht alle personenbezogenen Daten (und optional auch die Workshops). */
  function resetAll({ includeWorkshops = false } = {}) {
    tx(() => {
      q.delAllRegs.run();
      if (includeWorkshops) q.delAllWorkshops.run();
    });
    db.exec('VACUUM'); // freigewordene Seiten aus der Datei entfernen
  }

  return {
    secret,
    getSettings, saveSettings, phaseOf: (now = Date.now()) => phaseOf(getSettings(), now),
    listWorkshops: () => q.workshops.all().map((r) => ({ ...r })),
    getWorkshop: (id) => { const w = q.workshop.get(id); return w ? { ...w } : null; },
    createWorkshop, updateWorkshop, deleteWorkshop,
    register, getRegistration: (id) => { const r = q.regById.get(id); return r ? { ...r } : null; },
    listRegistrations: (workshopId) => q.regsOfWorkshop.all(workshopId).map((r) => ({ ...r })),
    allRegistrations: () => q.allRegs.all().map((r) => ({ ...r })),
    deleteRegistration, moveRegistration, resetAll,
    close: () => db.close(),
  };
}

module.exports = { openStore, phaseOf };
