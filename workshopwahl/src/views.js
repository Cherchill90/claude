'use strict';
/** HTML-Vorlagen. Alles Dynamische läuft durch esc(). */

const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ESC[c]);

const pad = (n) => String(n).padStart(2, '0');
const fmtDate = (ms) => new Intl.DateTimeFormat('de-DE', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(ms));
const toInput = (ms) => {
  if (ms == null) return '';
  const d = new Date(ms);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
};

function layout({ title, body, nav = '', scripts = [], bodyClass = '', admin = false }) {
  return `<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
${admin ? '<meta name="robots" content="noindex, nofollow">' : ''}
<title>${esc(title)}</title>
<link rel="stylesheet" href="/style.css">
</head>
<body class="${esc(bodyClass)}">
<a class="skip" href="#inhalt">Zum Inhalt springen</a>
${nav}
<main id="inhalt">
${body}
</main>
${scripts.map((s) => `<script src="${esc(s)}" defer></script>`).join('\n')}
</body>
</html>`;
}

const alertBox = (msg, kind = 'fehler') =>
  msg ? `<div class="hinweis ${kind}" role="${kind === 'fehler' ? 'alert' : 'status'}">${esc(msg)}</div>` : '';
const fieldErr = (errors, key, id) => (errors && errors[key] ? `<p class="feldfehler" id="${id}">${esc(errors[key])}</p>` : '');
const csrfField = (t) => `<input type="hidden" name="_csrf" value="${esc(t)}">`;

/* ---------------------------------------------------------------- Teilnehmende */

function workshopList(workshops, { selectable, selected }) {
  if (!workshops.length) return '<p class="leer">Es sind noch keine Workshops angelegt.</p>';
  const items = workshops.map((w) => {
    const frei = Math.max(0, w.max_plaetze - w.belegt);
    const voll = frei === 0;
    const id = `w-${w.id}`;
    const checked = !voll && selected != null && String(selected) === String(w.id);
    const inner = `
      <span class="titel">${esc(w.titel)}</span>
      ${w.raum_zeit ? `<span class="meta">${esc(w.raum_zeit)}</span>` : ''}
      ${w.beschreibung ? `<span class="beschreibung">${esc(w.beschreibung)}</span>` : ''}
      <span class="plaetze">${voll
        ? '<span class="badge-voll">ausgebucht</span> <span class="zahl">0 von ' + w.max_plaetze + ' frei</span>'
        : `<span class="zahl">${frei} von ${w.max_plaetze} frei</span>`}</span>`;
    const control = selectable
      ? `<input type="radio" name="workshop" id="${id}" value="${w.id}" required${voll ? ' disabled' : ''}${checked ? ' checked' : ''}>
         <label for="${id}" class="inhalt">${inner}</label>`
      : `<span class="leer-radio" aria-hidden="true"></span><div class="inhalt">${inner}</div>`;
    return `<li class="karte${voll ? ' voll' : ''}">${control}</li>`;
  });
  return `<ul class="workshops">${items.join('')}</ul>`;
}

function phaseBanner(phase, settings) {
  if (phase === 'not_open') {
    return `<div class="hinweis info" role="status"><strong>Die Wahl ist noch nicht geöffnet.</strong>${
      settings.start != null ? ` Sie beginnt am ${esc(fmtDate(settings.start))}.` : ''}</div>`;
  }
  if (phase === 'closed') {
    return '<div class="hinweis info" role="status"><strong>Die Wahl ist beendet.</strong> Anmeldungen sind nicht mehr möglich.</div>';
  }
  return settings.ende != null
    ? `<p class="zeitfenster">Die Wahl ist geöffnet bis ${esc(fmtDate(settings.ende))}.</p>` : '';
}

function indexPage({ siteTitle, phase, settings, workshops, csrf, values = {}, errors = {}, error = '', link = '' }) {
  const open = phase === 'open';
  const body = `
<header class="kopf"><h1>${esc(siteTitle)}</h1></header>
${phaseBanner(phase, settings)}
${alertBox(error)}${link}
<form method="post" action="/anmelden" id="wahlformular" data-phase="${esc(phase)}">
  ${csrfField(csrf)}
  ${open ? `
  <div class="feld${errors.name ? ' hat-fehler' : ''}">
    <label for="name">Name oder Kürzel <span class="pflicht">(Pflicht)</span></label>
    <input type="text" id="name" name="name" required maxlength="80" autocomplete="off" autocapitalize="words"
      value="${esc(values.name)}"${errors.name ? ' aria-invalid="true" aria-describedby="err-name"' : ''}>
    ${fieldErr(errors, 'name', 'err-name')}
  </div>
  <div class="feld${errors.klasse ? ' hat-fehler' : ''}">
    <label for="klasse">Klasse/Kurs <span class="optional">(optional)</span></label>
    <input type="text" id="klasse" name="klasse" maxlength="40" autocomplete="off"
      value="${esc(values.klasse)}"${errors.klasse ? ' aria-invalid="true" aria-describedby="err-klasse"' : ''}>
    ${fieldErr(errors, 'klasse', 'err-klasse')}
  </div>` : ''}
  <fieldset class="${errors.workshop ? 'hat-fehler' : ''}">
    <legend>${open ? 'Workshop wählen' : 'Workshops'}</legend>
    ${fieldErr(errors, 'workshop', 'err-workshop')}
    <p id="auswahl-hinweis" class="hinweis fehler" role="status" hidden></p>
    <div id="workshop-liste">${workshopList(workshops, { selectable: open, selected: values.workshop })}</div>
  </fieldset>
  ${open ? `
  <p class="klein">${settings.umwaehlen
    ? 'Du kannst deine Wahl später ändern, solange die Wahl offen ist: einfach mit denselben Angaben (Name und Klasse) erneut absenden.'
    : 'Bitte wähle sorgfältig: Eine spätere Änderung ist nicht vorgesehen.'}</p>
  <button type="submit" class="knopf primaer">Verbindlich anmelden</button>` : ''}
</form>`;
  return layout({ title: siteTitle, body, scripts: ['/app.js'] });
}

function confirmationPage({ siteTitle, registration, kind, umwaehlen, open }) {
  const r = registration;
  const headline = kind === 'moved' ? 'Deine Wahl wurde geändert' : 'Anmeldung gespeichert';
  const body = `
<header class="kopf"><h1>${esc(siteTitle)}</h1></header>
<section class="bestaetigung" aria-labelledby="bt">
  <h2 id="bt">${esc(headline)}</h2>
  <dl>
    <dt>Name/Kürzel</dt><dd>${esc(r.name)}</dd>
    ${r.klasse ? `<dt>Klasse/Kurs</dt><dd>${esc(r.klasse)}</dd>` : ''}
    <dt>Dein Workshop</dt><dd><strong>${esc(r.workshop_titel)}</strong></dd>
    ${r.workshop_raum_zeit ? `<dt>Raum/Zeit</dt><dd>${esc(r.workshop_raum_zeit)}</dd>` : ''}
  </dl>
  <p class="klein">Bitte merke dir den Workshop. Du musst nichts weiter tun.</p>
  ${umwaehlen && open ? '<p><a class="knopf" href="/">Anderen Workshop wählen</a></p>' : '<p><a href="/">Zur Startseite</a></p>'}
</section>`;
  return layout({ title: `${headline} – ${siteTitle}`, body });
}

function messagePage({ siteTitle, title, text }) {
  return layout({
    title: `${title} – ${siteTitle}`,
    body: `<header class="kopf"><h1>${esc(siteTitle)}</h1></header><h2>${esc(title)}</h2><p>${esc(text)}</p><p><a href="/">Zur Startseite</a></p>`,
  });
}

/* ---------------------------------------------------------------- Admin */

const OK_MSG = {
  gespeichert: 'Gespeichert.', angelegt: 'Workshop angelegt.', geloescht: 'Gelöscht.',
  verschoben: 'Anmeldung verschoben.', alles: 'Alle Anmeldungen wurden gelöscht.',
  alles_ws: 'Alle Daten (Anmeldungen und Workshops) wurden gelöscht.',
};
const ERR_MSG = {
  voll: 'Der Ziel-Workshop ist voll. Erhöhe zuerst dort die Maximalzahl.',
  unbekannt: 'Eintrag nicht gefunden (evtl. bereits gelöscht).',
  bestaetigung: 'Sicherheitsabfrage nicht bestanden. Bitte genau „LÖSCHEN“ eingeben.',
  gleich: 'Die Anmeldung ist bereits in diesem Workshop.',
  ungueltig: 'Ungültige Eingabe.',
};
const flashHtml = (flash) => {
  if (!flash) return '';
  if (flash.ok && OK_MSG[flash.ok]) return alertBox(OK_MSG[flash.ok], 'ok');
  if (flash.fehler && ERR_MSG[flash.fehler]) return alertBox(ERR_MSG[flash.fehler]);
  return '';
};

function adminNav(csrf) {
  return `<nav class="adminnav" aria-label="Admin">
  <a href="/admin">Übersicht</a>
  <a href="/admin/export.csv">CSV-Export</a>
  <a href="/admin/druck">Alle Listen drucken</a>
  <a href="/" target="_blank" rel="noopener">Teilnehmenden-Seite ↗</a>
  <form method="post" action="/admin/logout">${csrfField(csrf)}<button type="submit" class="linkknopf">Abmelden</button></form>
</nav>`;
}

function loginPage({ siteTitle, csrf, error = '' }) {
  const body = `
<header class="kopf"><h1>${esc(siteTitle)} – Admin</h1></header>
${alertBox(error)}
<form method="post" action="/admin/login" class="schmal">
  ${csrfField(csrf)}
  <div class="feld">
    <label for="passwort">Passwort</label>
    <input type="password" id="passwort" name="passwort" required autocomplete="current-password" autofocus>
  </div>
  <button type="submit" class="knopf primaer">Anmelden</button>
</form>`;
  return layout({ title: `Admin-Login – ${siteTitle}`, body, admin: true });
}

const phaseText = { not_open: 'noch nicht geöffnet', open: 'geöffnet', closed: 'beendet' };

function workshopFormFields(v = {}, errors = {}) {
  return `
  <div class="feld${errors.titel ? ' hat-fehler' : ''}">
    <label for="titel">Titel</label>
    <input type="text" id="titel" name="titel" required maxlength="120" value="${esc(v.titel)}">${fieldErr(errors, 'titel', 'err-titel')}
  </div>
  <div class="feld${errors.beschreibung ? ' hat-fehler' : ''}">
    <label for="beschreibung">Beschreibung <span class="optional">(optional)</span></label>
    <textarea id="beschreibung" name="beschreibung" rows="4" maxlength="2000">${esc(v.beschreibung)}</textarea>${fieldErr(errors, 'beschreibung', 'err-beschr')}
  </div>
  <div class="feld${errors.raum_zeit ? ' hat-fehler' : ''}">
    <label for="raum_zeit">Raum / Zeit <span class="optional">(optional)</span></label>
    <input type="text" id="raum_zeit" name="raum_zeit" maxlength="120" value="${esc(v.raum_zeit)}">${fieldErr(errors, 'raum_zeit', 'err-rz')}
  </div>
  <div class="feld${errors.max_plaetze ? ' hat-fehler' : ''}">
    <label for="max_plaetze">Max. Teilnehmende</label>
    <input type="number" id="max_plaetze" name="max_plaetze" required min="1" max="1000" step="1" inputmode="numeric" value="${esc(v.max_plaetze)}">${fieldErr(errors, 'max_plaetze', 'err-max')}
  </div>`;
}

function dashboardPage({ siteTitle, csrf, phase, settings, workshops, totalRegs, flash, errors = {}, settingsValues, newValues = {}, errorMsg = '' }) {
  const sv = settingsValues || { start: toInput(settings.start), ende: toInput(settings.ende), umwaehlen: settings.umwaehlen };
  const rows = workshops.map((w) => `
    <tr>
      <th scope="row">${esc(w.titel)}</th>
      <td>${esc(w.raum_zeit)}</td>
      <td class="zahl">${w.belegt} / ${w.max_plaetze}${w.belegt >= w.max_plaetze ? ' <span class="badge-voll">voll</span>' : ''}</td>
      <td class="aktionen"><a class="knopf klein" href="/admin/workshops/${w.id}">Verwalten</a>
        <a class="knopf klein" href="/admin/workshops/${w.id}/druck">Drucken</a>
        <a class="knopf klein" href="/admin/export.csv?workshop=${w.id}">CSV</a></td>
    </tr>`).join('');
  const body = `
<header class="kopf"><h1>Admin – ${esc(siteTitle)}</h1></header>
${flashHtml(flash)}${alertBox(errorMsg)}
<p>Status der Wahl: <strong>${phaseText[phase]}</strong> · ${totalRegs} Anmeldung${totalRegs === 1 ? '' : 'en'} insgesamt</p>

<section aria-labelledby="h-einst">
  <h2 id="h-einst">Einstellungen</h2>
  <form method="post" action="/admin/einstellungen" class="schmal">
    ${csrfField(csrf)}
    <div class="feld${errors.start ? ' hat-fehler' : ''}">
      <label for="start">Beginn der Wahl <span class="optional">(leer = sofort)</span></label>
      <input type="datetime-local" id="start" name="start" value="${esc(sv.start)}">${fieldErr(errors, 'start', 'err-start')}
    </div>
    <div class="feld${errors.ende ? ' hat-fehler' : ''}">
      <label for="ende">Ende der Wahl <span class="optional">(leer = offen)</span></label>
      <input type="datetime-local" id="ende" name="ende" value="${esc(sv.ende)}">${fieldErr(errors, 'ende', 'err-ende')}
    </div>
    <p class="klein">Zeiten gelten in der Zeitzone des Servers.</p>
    <div class="feld check">
      <input type="checkbox" id="umwaehlen" name="umwaehlen" value="1"${sv.umwaehlen ? ' checked' : ''}>
      <label for="umwaehlen">Umwählen erlaubt (solange die Wahl offen ist)</label>
    </div>
    <button type="submit" class="knopf primaer">Einstellungen speichern</button>
  </form>
</section>

<section aria-labelledby="h-ws">
  <h2 id="h-ws">Workshops</h2>
  ${workshops.length ? `<div class="tabelle"><table>
    <thead><tr><th scope="col">Workshop</th><th scope="col">Raum/Zeit</th><th scope="col">Belegt</th><th scope="col">Aktionen</th></tr></thead>
    <tbody>${rows}</tbody></table></div>` : '<p class="leer">Noch keine Workshops.</p>'}
</section>

<section aria-labelledby="h-neu">
  <h2 id="h-neu">Neuen Workshop anlegen</h2>
  <form method="post" action="/admin/workshops" class="schmal">
    ${csrfField(csrf)}
    ${workshopFormFields(newValues, errors)}
    <button type="submit" class="knopf primaer">Workshop anlegen</button>
  </form>
</section>

<section aria-labelledby="h-gefahr" class="gefahr">
  <h2 id="h-gefahr">Alle Daten löschen</h2>
  <p>Löscht alle Anmeldungen (personenbezogene Daten) unwiderruflich. Das ist nach Ende der Aktion aus Datenschutzgründen vorgesehen.</p>
  <form method="post" action="/admin/alles-loeschen" class="schmal" data-confirm="Wirklich ALLE Anmeldungen unwiderruflich löschen?">
    ${csrfField(csrf)}
    <div class="feld check">
      <input type="checkbox" id="auch-ws" name="workshops_auch" value="1">
      <label for="auch-ws">Auch alle Workshops löschen</label>
    </div>
    <div class="feld">
      <label for="bestaetigung">Zur Bestätigung „LÖSCHEN“ eingeben</label>
      <input type="text" id="bestaetigung" name="bestaetigung" autocomplete="off" required>
    </div>
    <button type="submit" class="knopf gefahrknopf">Alle Daten löschen</button>
  </form>
</section>`;
  return layout({ title: `Admin – ${siteTitle}`, body, nav: adminNav(csrf), scripts: ['/admin.js'], admin: true });
}

function adminWorkshopPage({ siteTitle, csrf, workshop, registrations, others, flash, errors = {}, values, errorMsg = '' }) {
  const w = workshop;
  const v = values || w;
  const moveOptions = (reg) => others.filter((o) => o.id !== reg.workshop_id).map((o) =>
    `<option value="${o.id}"${o.belegt >= o.max_plaetze ? ' disabled' : ''}>${esc(o.titel)} (${o.belegt}/${o.max_plaetze})</option>`).join('');
  const rows = registrations.map((r) => `
    <tr>
      <th scope="row">${esc(r.name)}</th>
      <td>${esc(r.klasse)}</td>
      <td>${esc(fmtDate(r.erstellt_am))}</td>
      <td>${others.length ? `<form method="post" action="/admin/anmeldungen/${r.id}/verschieben" class="inline">
          ${csrfField(csrf)}<input type="hidden" name="von" value="${w.id}">
          <label class="sr-only" for="ziel-${r.id}">Verschieben nach</label>
          <select id="ziel-${r.id}" name="ziel" required><option value="">Verschieben nach …</option>${moveOptions(r)}</select>
          <button type="submit" class="knopf klein">Verschieben</button></form>` : '–'}</td>
      <td><form method="post" action="/admin/anmeldungen/${r.id}/loeschen" class="inline" data-confirm="Anmeldung „${esc(r.name)}“ wirklich löschen?">
          ${csrfField(csrf)}<input type="hidden" name="von" value="${w.id}">
          <button type="submit" class="knopf klein gefahrknopf">Löschen</button></form></td>
    </tr>`).join('');
  const body = `
<header class="kopf"><p><a href="/admin">← Übersicht</a></p><h1>${esc(w.titel)}</h1></header>
${flashHtml(flash)}${alertBox(errorMsg)}
<p>${w.belegt} von ${w.max_plaetze} Plätzen belegt${w.raum_zeit ? ' · ' + esc(w.raum_zeit) : ''}</p>
<p class="aktionen"><a class="knopf" href="/admin/workshops/${w.id}/druck">Liste drucken</a>
  <a class="knopf" href="/admin/export.csv?workshop=${w.id}">CSV-Export</a></p>

<section aria-labelledby="h-tn">
  <h2 id="h-tn">Teilnehmende (${registrations.length})</h2>
  ${registrations.length ? `<div class="tabelle"><table>
    <thead><tr><th scope="col">Name/Kürzel</th><th scope="col">Klasse/Kurs</th><th scope="col">Angemeldet</th><th scope="col">Verschieben</th><th scope="col">Löschen</th></tr></thead>
    <tbody>${rows}</tbody></table></div>` : '<p class="leer">Noch keine Anmeldungen.</p>'}
</section>

<section aria-labelledby="h-bearb">
  <h2 id="h-bearb">Workshop bearbeiten</h2>
  <form method="post" action="/admin/workshops/${w.id}" class="schmal">
    ${csrfField(csrf)}
    ${workshopFormFields(v, errors)}
    <p class="klein">Die Maximalzahl darf nicht unter die aktuelle Anmeldezahl (${w.belegt}) sinken.</p>
    <button type="submit" class="knopf primaer">Speichern</button>
  </form>
</section>

<section aria-labelledby="h-del" class="gefahr">
  <h2 id="h-del">Workshop löschen</h2>
  <p>Löscht den Workshop samt seiner ${w.belegt} Anmeldung${w.belegt === 1 ? '' : 'en'}.</p>
  <form method="post" action="/admin/workshops/${w.id}/loeschen" data-confirm="Workshop „${esc(w.titel)}“ mit allen ${w.belegt} Anmeldungen wirklich löschen?">
    ${csrfField(csrf)}
    <button type="submit" class="knopf gefahrknopf">Workshop löschen</button>
  </form>
</section>`;
  return layout({ title: `${w.titel} – Admin`, body, nav: adminNav(csrf), scripts: ['/admin.js'], admin: true });
}

function printPage({ siteTitle, items }) {
  const sections = items.map(({ workshop: w, registrations }) => `
<section class="druckblock">
  <h1>${esc(w.titel)}</h1>
  <p>${w.raum_zeit ? esc(w.raum_zeit) + ' · ' : ''}${registrations.length} von ${w.max_plaetze} Plätzen belegt</p>
  <table class="druckliste">
    <thead><tr><th scope="col" class="nr">Nr.</th><th scope="col">Name/Kürzel</th><th scope="col">Klasse/Kurs</th><th scope="col" class="anw">Anwesend</th></tr></thead>
    <tbody>${registrations.map((r, i) => `<tr><td class="nr">${i + 1}</td><td>${esc(r.name)}</td><td>${esc(r.klasse)}</td><td class="anw"></td></tr>`).join('')
      || '<tr><td colspan="4">Keine Anmeldungen.</td></tr>'}</tbody>
  </table>
</section>`).join('');
  const body = `
<p class="nodruck"><a href="/admin">← Zurück</a> <button type="button" class="knopf primaer" id="druckknopf">Drucken</button></p>
${sections || '<p>Keine Workshops.</p>'}
<p class="klein druckfuss">${esc(siteTitle)} · Stand ${esc(fmtDate(Date.now()))}</p>`;
  return layout({ title: `Teilnehmerlisten – ${siteTitle}`, body, scripts: ['/print.js'], bodyClass: 'druck', admin: true });
}

module.exports = {
  esc, fmtDate, workshopList, indexPage, confirmationPage, messagePage,
  loginPage, dashboardPage, adminWorkshopPage, printPage,
};
