'use strict';
/** Eingabebereinigung und -validierung (serverseitig maßgebend). */

const len = (s) => [...s].length; // Zeichen statt UTF-16-Einheiten

/** Einzeiliger Text: Steuerzeichen entfernen, Leerraum zusammenfassen. */
function cleanLine(v) {
  return String(typeof v === 'string' ? v : '')
    .normalize('NFC')
    .replace(/[\u0000-\u001F\u007F-\u009F​-‏‪-‮⁦-⁩﻿]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

/** Mehrzeiliger Text: Zeilenumbrüche bleiben, Steuerzeichen werden entfernt. */
function cleanMultiline(v) {
  return String(typeof v === 'string' ? v : '')
    .normalize('NFC')
    .replace(/\r\n?/g, '\n')
    .replace(/[\u0000-\u0009\u000B-\u001F\u007F-\u009F​-‏‪-‮⁦-⁩﻿]/g, '')
    .split('\n').map((l) => l.replace(/[ \t]+/g, ' ').trim()).join('\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

/** Eindeutigkeit über Name + Klasse, ohne Groß-/Kleinschreibung. */
function personKey(name, klasse) {
  const n = (s) => cleanLine(s).toLowerCase();
  return `${n(name)}\n${n(klasse)}`;
}

function validateRegistration(body) {
  const errors = {};
  const name = cleanLine(body.name);
  const klasse = cleanLine(body.klasse);
  const workshopId = /^\d{1,9}$/.test(String(body.workshop ?? '')) ? Number(body.workshop) : null;
  if (!name) errors.name = 'Bitte gib deinen Namen oder dein Kürzel an.';
  else if (len(name) > 80) errors.name = 'Name oder Kürzel ist zu lang (höchstens 80 Zeichen).';
  if (len(klasse) > 40) errors.klasse = 'Klasse/Kurs ist zu lang (höchstens 40 Zeichen).';
  if (!workshopId) errors.workshop = 'Bitte wähle einen Workshop aus.';
  return { ok: Object.keys(errors).length === 0, errors, value: { name, klasse, workshopId } };
}

function validateWorkshop(body) {
  const errors = {};
  const titel = cleanLine(body.titel);
  const beschreibung = cleanMultiline(body.beschreibung);
  const raum_zeit = cleanLine(body.raum_zeit);
  const maxRaw = String(body.max_plaetze ?? '').trim();
  const max_plaetze = /^\d{1,4}$/.test(maxRaw) ? Number(maxRaw) : NaN;
  if (!titel) errors.titel = 'Bitte gib einen Titel an.';
  else if (len(titel) > 120) errors.titel = 'Der Titel ist zu lang (höchstens 120 Zeichen).';
  if (len(beschreibung) > 2000) errors.beschreibung = 'Die Beschreibung ist zu lang (höchstens 2000 Zeichen).';
  if (len(raum_zeit) > 120) errors.raum_zeit = 'Raum/Zeit ist zu lang (höchstens 120 Zeichen).';
  if (!(max_plaetze >= 1 && max_plaetze <= 1000)) errors.max_plaetze = 'Die maximale Teilnehmerzahl muss eine ganze Zahl von 1 bis 1000 sein.';
  return { ok: Object.keys(errors).length === 0, errors, value: { titel, beschreibung, raum_zeit, max_plaetze } };
}

/** "YYYY-MM-DDTHH:mm" (datetime-local, Serverzeit) → ms; '' → null; ungültig → NaN. */
function parseLocalDateTime(v) {
  const s = String(typeof v === 'string' ? v : '').trim();
  if (!s) return null;
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(s)) return NaN;
  const ms = new Date(s).getTime();
  return Number.isFinite(ms) ? ms : NaN;
}

function validateSettings(body) {
  const errors = {};
  const start = parseLocalDateTime(body.start);
  const ende = parseLocalDateTime(body.ende);
  if (Number.isNaN(start)) errors.start = 'Ungültiger Beginn.';
  if (Number.isNaN(ende)) errors.ende = 'Ungültiges Ende.';
  if (!errors.start && !errors.ende && start != null && ende != null && ende <= start) {
    errors.ende = 'Das Ende muss nach dem Beginn liegen.';
  }
  return { ok: Object.keys(errors).length === 0, errors, value: { start, ende, umwaehlen: body.umwaehlen === '1' } };
}

module.exports = {
  cleanLine, cleanMultiline, personKey,
  validateRegistration, validateWorkshop, validateSettings, parseLocalDateTime,
};
