# Workshopwahl

Kleine, selbst hostbare Web-App, mit der Teilnehmende genau einen Workshop wählen. Jeder Workshop hat eine
Maximalzahl an Plätzen; ist er voll, ist er sofort nicht mehr wählbar. Oberfläche: Deutsch.

- **Technik:** Node.js + Express, SQLite (eine Datei, über das in Node eingebaute `node:sqlite`), keine CDNs, keine externen Dienste, keine Tracker.
- **Cookies:** keine – außer dem Admin-Login-Cookie (`ws_admin`, HttpOnly, SameSite=Strict, nur für `/admin`).
- **Abhängigkeiten:** nur `express`. Kein nativer Build nötig.

## Voraussetzungen

Node.js **22.13 oder neuer** (wegen `node:sqlite`).

## Installation und Start

```bash
cd workshopwahl
npm install
ADMIN_PASSWORD='ein-langes-passwort' npm start
```

Dann: Teilnehmende unter `http://localhost:3000/`, Admin unter `http://localhost:3000/admin`.

### Konfiguration (Umgebungsvariablen)

| Variable | Bedeutung | Standard |
|---|---|---|
| `ADMIN_PASSWORD` | Admin-Passwort (mind. 8 Zeichen). Wird beim Start gehasht (scrypt), nur der Hash bleibt im Speicher. | – |
| `ADMIN_PASSWORD_HASH` | Alternative: fertiger Hash, dann steht kein Klartext in der Umgebung. Erzeugen: `npm run hash-password -- 'Passwort'` | – |
| `PORT` | Port | `3000` |
| `HOST` | Bind-Adresse; hinter Reverse Proxy `127.0.0.1` setzen | `0.0.0.0` |
| `DB_PATH` | Pfad der SQLite-Datei | `./data/workshopwahl.db` |
| `SITE_TITLE` | Titel der Seite (z. B. Schulname) | `Workshopwahl` |
| `TRUST_PROXY` | Anzahl vertrauenswürdiger Proxys (`1`) – nötig hinter Reverse Proxy, siehe unten | aus |
| `TZ` | Zeitzone für Wahl-Zeitfenster und Anzeige | `Europe/Berlin` |

Ohne `ADMIN_PASSWORD` bzw. `ADMIN_PASSWORD_HASH` startet die App bewusst nicht (es gibt kein Standardpasswort).

Die Datenbank ist eine einzelne Datei; Backup = Datei kopieren (bei laufender App besser kurz stoppen).

## Betrieb hinter Reverse Proxy mit HTTPS

Für den Echtbetrieb gehört die App hinter einen Reverse Proxy (nginx, Caddy, Apache …), der HTTPS terminiert.
Ohne HTTPS würden das Admin-Passwort und das Session-Cookie im Klartext übertragen.

1. App nur lokal lauschen lassen und dem Proxy vertrauen:
   ```bash
   HOST=127.0.0.1 TRUST_PROXY=1 ADMIN_PASSWORD='…' npm start
   ```
   `TRUST_PROXY=1` ist wichtig: Erst dadurch gilt die echte Client-IP (`X-Forwarded-For`) für die Login-Bremse
   und das Cookie bekommt das `Secure`-Flag (`X-Forwarded-Proto: https`). Ohne diese Einstellung würden
   alle Zugriffe als eine IP zählen und ein Angreifer könnte den Login für alle sperren.
2. Beispiel nginx:
   ```nginx
   server {
       listen 443 ssl http2;
       server_name workshops.example.org;
       # ssl_certificate / ssl_certificate_key (z. B. Let's Encrypt)
       add_header Strict-Transport-Security "max-age=31536000" always;

       location / {
           proxy_pass http://127.0.0.1:3000;
           proxy_set_header Host $host;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
           proxy_set_header X-Forwarded-Proto $scheme;
       }
   }
   ```
   Caddy genügt: `workshops.example.org { reverse_proxy 127.0.0.1:3000 }` (setzt die Header selbst).
3. Dauerbetrieb z. B. mit systemd oder Docker (`node:22-alpine`, `npm ci --omit=dev`, Datenordner als Volume).

Wichtig: **Nur eine App-Instanz** pro Datenbankdatei betreiben, solange Sessions und Login-Bremse im Arbeitsspeicher liegen
(die Platzvergabe selbst wäre auch mit mehreren Prozessen korrekt, siehe unten).

## Bedienung

**Teilnehmende (`/`)** – Workshops mit Beschreibung, Raum/Zeit und freien Plätzen („3 von 15 frei“). Volle Workshops sind
ausgegraut, nicht anklickbar und als „ausgebucht“ markiert. Die Platzanzeige aktualisiert sich alle ~10 Sekunden.
Pro Person (Name + Klasse, ohne Beachtung der Groß-/Kleinschreibung und überzähliger Leerzeichen) ist nur eine Anmeldung möglich.
Vor/nach dem Zeitfenster zeigt die Seite „Wahl noch nicht geöffnet“ bzw. „Wahl beendet“.

**Admin (`/admin`)** – Workshops anlegen/bearbeiten/löschen, Wahl-Zeitfenster und „Umwählen erlaubt“, Teilnehmerlisten,
einzelne Anmeldungen löschen oder in einen anderen Workshop verschieben (nur wenn dort Platz ist), CSV-Export
(UTF-8 mit BOM, Semikolon – öffnet in Excel direkt korrekt), druckfreundliche Listen pro Workshop oder für alle,
und „Alle Daten löschen“ (Sicherheitsabfrage + Eingabe von „LÖSCHEN“; optional inkl. Workshops; danach `VACUUM`).

Löscht man nach der Aktion alle Daten, sind die Anmeldungen auch physisch aus der Datenbankdatei entfernt (`secure_delete` + `VACUUM`).

## Wie die Platzvergabe funktioniert

- Zeitfenster, Duplikat-Prüfung, „noch Platz?“ und Speichern laufen in **einer** `BEGIN IMMEDIATE`-Transaktion (`src/db.js`, `register()`). Die Schreibsperre wird gleich zu Beginn geholt – auch mehrere Prozesse/Verbindungen können nicht überbuchen.
- **Zusätzlich** erzwingen SQLite-Trigger, dass nie mehr Anmeldungen als Plätze existieren und die Maximalzahl nie unter die Anmeldezahl sinkt. Das gilt selbst dann, wenn der Anwendungscode einen Fehler hätte.
- Die Prüfung im Browser (ausgegraute Karten, Polling) ist nur Komfort. Wurde ein Workshop zwischen Seitenaufruf und Absenden voll, erscheint eine freundliche Meldung; Name und Klasse bleiben erhalten, die Liste ist neu geladen.

## Sicherheit

- Passwort: scrypt-Hash, konstantzeitiger Vergleich. Login-Bremse: 5 Fehlversuche je IP und 15 Minuten, danach HTTP 429.
- CSRF: Admin-Formulare tragen ein sitzungsgebundenes Token; das öffentliche Formular ein zustandsloses, signiertes Token (kein Cookie nötig). Zusätzlich werden Browser-Anfragen mit `Sec-Fetch-Site: cross-site` abgelehnt.
- Eingaben werden serverseitig bereinigt, längenbegrenzt und beim Ausgeben HTML-escaped; alle SQL-Abfragen sind parametrisiert. CSV-Zellen sind gegen Formel-Injektion geschützt.
- Strenge Content-Security-Policy (nur eigene Dateien, kein Inline-Script/-Style), `nosniff`, `no-referrer`, `frame-ancestors 'none'`, `Cache-Control: no-store` für dynamische Seiten.

### Bekannte Grenzen (bewusst, wegen „keine Konten/Cookies“)

- Teilnehmende authentifizieren sich nicht. Wer Name und Klasse einer anderen Person kennt, kann deren Anmeldung sehen (Hinweis bei Doppelanmeldung nennt den Workshop) und – falls „Umwählen erlaubt“ – umwählen. Für eine Schulaktion meist vertretbar; bei Bedarf „Umwählen“ ausschalten oder ein nicht erratbares Kürzel verwenden lassen.
- Die Login-Bremse und die Admin-Sessions liegen im Arbeitsspeicher: Neustart = Admin wird abgemeldet.
- Eine Anmeldung ist an keinen Browser gebunden; die Bestätigungsseite ist über einen signierten Link erreichbar.

## Tests

```bash
npm test
```

Abgedeckt (`test/`):

1. 50 gleichzeitige Anmeldungen auf einen Workshop mit 10 Plätzen → genau 10 erfolgreich (HTTP, zusätzlich über 5 getrennte DB-Verbindungen in Worker-Threads, plus Trigger-Test)
2. Doppelte Anmeldung derselben Person wird abgelehnt (Groß-/Kleinschreibung egal)
3. Anmeldung vor Beginn / nach Ende des Zeitfensters wird abgelehnt (inkl. exakter Grenzen)
4. Max.-Zahl kann nicht unter die Anmeldezahl gesenkt werden (Dienst und Admin-Oberfläche)

Dazu: Login-Pflicht, Rate Limit, CSRF, XSS-Escaping, Validierung, CSV-Format, Umwählen, Verschieben, Löschen.

## Projektstruktur

```
src/server.js     Start, Umgebungsvariablen
src/app.js        Routen (Teilnehmende + Admin)
src/db.js         SQLite, Schema, Trigger, Platzvergabe (Transaktionen)
src/security.js   Passwort-Hash, Tokens, Sessions, Login-Bremse
src/validate.js   Eingabebereinigung/-prüfung
src/views.js      HTML-Vorlagen (mit Escaping)
src/csv.js        CSV-Export
public/           style.css, app.js (Polling), admin.js, print.js
test/             Tests (node:test)
```
