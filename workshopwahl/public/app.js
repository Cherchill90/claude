/* Teilnehmenden-Seite: aktualisiert die Platzanzeige alle 10 s (reiner Komfort –
   die verbindliche Prüfung passiert serverseitig beim Absenden). */
(function () {
  'use strict';
  var form = document.getElementById('wahlformular');
  var list = document.getElementById('workshop-liste');
  var hint = document.getElementById('auswahl-hinweis');
  if (!form || !list) return;

  var phase = form.getAttribute('data-phase');
  var last = list.innerHTML;
  var busy = false;

  function currentValue() {
    var c = list.querySelector('input[name="workshop"]:checked');
    return c ? c.value : null;
  }

  function apply(html) {
    var selected = currentValue();
    var focusId = document.activeElement && list.contains(document.activeElement) ? document.activeElement.id : null;
    list.innerHTML = html;
    last = list.innerHTML;
    if (selected) {
      var el = list.querySelector('input[name="workshop"][value="' + selected + '"]');
      if (el && !el.disabled) {
        el.checked = true;
        hint.hidden = true;
      } else {
        hint.textContent = 'Der zuvor gewählte Workshop ist inzwischen ausgebucht oder entfernt. Bitte wähle einen anderen.';
        hint.hidden = false;
      }
    }
    if (focusId) {
      var f = document.getElementById(focusId);
      if (f && !f.disabled) f.focus();
    }
  }

  function poll() {
    if (busy || document.hidden) return;
    busy = true;
    fetch('/api/workshops', { cache: 'no-store', headers: { Accept: 'application/json' } })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(new Error(r.status)); })
      .then(function (data) {
        if (data.phase !== phase) { window.location.reload(); return; }
        // Nur anfassen, wenn sich etwas geändert hat (Fokus/Auswahl bleiben sonst unberührt)
        var tmp = document.createElement('div');
        tmp.innerHTML = data.html;
        var selected = currentValue();
        if (selected) { var s = tmp.querySelector('input[value="' + selected + '"]'); if (s && !s.disabled) s.checked = true; }
        if (tmp.innerHTML !== last) apply(data.html);
      })
      .catch(function () { /* Netzwerkfehler: beim nächsten Takt erneut versuchen */ })
      .then(function () { busy = false; });
  }

  setInterval(poll, 10000);
  document.addEventListener('visibilitychange', function () { if (!document.hidden) poll(); });
})();
