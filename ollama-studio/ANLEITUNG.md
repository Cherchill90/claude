# Ollama Studio – Anleitung

## Teil 1: Einmalige Installation

### Schritt 1: Ollama installieren (falls noch nicht vorhanden)
1. Gehen Sie auf **ollama.com** und laden Sie Ollama für Ihr System herunter.
2. Installieren Sie es wie jedes andere Programm.
3. Laden Sie ein Modell herunter, das Werkzeuge nutzen kann. Öffnen Sie dazu die Eingabeaufforderung (Windows: Starttaste → „cmd“ eingeben → Enter) und tippen Sie:
   ```
   ollama pull qwen3:8b
   ```
   Der Download ist einige GB groß und dauert ein paar Minuten.

### Schritt 2: Python installieren
- **Windows:**
  1. Gehen Sie auf **python.org** → „Downloads“ und laden Sie die aktuelle Version herunter.
  2. Setzen Sie im Installer **unbedingt den Haken bei „Add python.exe to PATH“**.
  3. Klicken Sie auf „Install Now“.
- **Mac:** Python ist meist schon da. Falls nicht, installieren Sie es ebenfalls von python.org.

So prüfen Sie die Installation: Tippen Sie in der Eingabeaufforderung `python --version` (Mac: `python3 --version`). Erscheint eine Versionsnummer wie `Python 3.12.x`, ist alles in Ordnung.

### Schritt 3: Ollama Studio herunterladen
1. Öffnen Sie das Repository auf GitHub.
2. Wählen Sie oben links im Branch-Menü den Branch **`claude/affectionate-carson-2jn5vz`**.
3. Klicken Sie auf den grünen Knopf **„Code“** → **„Download ZIP“**.
4. Entpacken Sie die ZIP-Datei (Rechtsklick → „Alle extrahieren“).
5. Darin finden Sie den Ordner **`ollama-studio`**. Verschieben Sie ihn an einen festen Ort, z. B. in „Dokumente“.

## Teil 2: Starten

1. Stellen Sie sicher, dass Ollama läuft. Unter Windows sehen Sie das Lama-Symbol unten rechts in der Taskleiste.
2. Öffnen Sie den Ordner `ollama-studio`.
3. **Windows:** Doppelklicken Sie auf **`start.bat`**.
   **Mac:** Rechtsklick auf `start.sh` → „Öffnen mit“ → „Terminal“.
4. Es öffnet sich ein schwarzes Fenster. **Lassen Sie es offen**, solange Sie die App nutzen.
5. Ihr Browser öffnet automatisch die Oberfläche. Falls nicht, geben Sie ein: **http://127.0.0.1:8765**

**Beenden:** Schließen Sie das schwarze Fenster (oder drücken Sie darin Strg+C).

## Teil 2b: Als Mac-App (statt Teil 2)

Auf dem Mac können Sie Ollama Studio als richtige App bauen. Sie bekommt ein eigenes Fenster und ein eigenes Symbol im Dock, und Sie brauchen weder Browser noch Terminal-Fenster.

**Einmalig bauen (ca. 2 Minuten):**
1. Öffnen Sie das Programm **Terminal**: Cmd+Leertaste → „Terminal“ → Enter.
2. Kopieren Sie diese **eine Zeile** ins Terminal und drücken Sie **Enter**:
   ```
   cd ~/Downloads && curl -fL https://codeload.github.com/cherchill90/claude/tar.gz/refs/heads/claude/affectionate-carson-2jn5vz | tar -xz && sh claude-claude-affectionate-carson-2jn5vz/ollama-studio/mac/build-app.sh
   ```
   Der Befehl lädt Ollama Studio in Ihren Downloads-Ordner und baut die App.
3. Falls ein Fenster „Entwicklerwerkzeuge installieren“ erscheint:
   1. Klicken Sie auf **Installieren** und warten Sie, bis die Installation fertig ist.
   2. Wiederholen Sie dann Schritt 2.
   Die Werkzeuge bringen auch Python mit. Die Python-Installation aus Teil 1 ist auf dem Mac dann nicht nötig.
4. Die Frage „In den Programme-Ordner kopieren?“ beantworten Sie mit **j** und Enter.

**Benutzen:** Starten Sie **Ollama Studio** wie jede andere App, über Launchpad oder den Programme-Ordner. Für schnellen Zugriff können Sie es ins Dock ziehen.
Beim Schließen des Fensters wird alles beendet.

**Gut zu wissen:**
- Wenn das Modell zum ersten Mal auf „Dokumente“ oder „Schreibtisch“ zugreift, fragt macOS nach. Klicken Sie auf **Erlauben**.
- Einstellungen und freigegebene Ordner werden hier gespeichert: Menü **Ollama Studio → Konfigurationsordner öffnen**.
- Nach einem Update des `ollama-studio`-Ordners führen Sie das Bau-Skript einfach erneut aus.

## Teil 3: Erste Einrichtung (empfohlen, 1 Minute)

1. Klicken Sie unten links auf **⚙ Einstellungen**.
2. Unter **„Freigegebene Ordner“** steht zunächst Ihr ganzer Benutzerordner. Ersetzen Sie ihn durch die Ordner, mit denen das Modell arbeiten soll, einen pro Zeile, z. B.:
   ```
   C:\Users\IhrName\Documents
   C:\Users\IhrName\Desktop
   ```
3. Lassen Sie unter „Ohne Rückfrage erlaubt“ nur die vier lesenden Werkzeuge angehakt.
4. Klicken Sie auf **Speichern**.

## Teil 4: Benutzung

### Chatten
- Wählen Sie oben das **Modell** aus.
- Schreiben Sie unten Ihre Nachricht. **Enter** sendet, **Shift+Enter** macht eine neue Zeile.
- Mit **Stopp** brechen Sie eine Antwort ab.
- Ein neues Gespräch starten Sie links mit **„+ Neuer Chat“**. Alte Chats bleiben gespeichert.

### Dateien anhängen
- Klicken Sie auf die **Büroklammer 📎** oder ziehen Sie eine Datei ins Fenster.
- Textdateien liest das Modell direkt. Bilder verstehen nur Bildmodelle (z. B. `gemma3`).

### Das Modell auf Ihrem Rechner arbeiten lassen
Der Haken **„Werkzeuge“** oben muss gesetzt sein. Dann können Sie z. B. schreiben:
- „Welche Dateien liegen in meinem Dokumente-Ordner?“
- „Lies die Datei Notizen.txt auf dem Desktop und fasse sie zusammen.“
- „Suche alle Word-Dateien, in denen ‚Elternabend‘ vorkommt.“
- „Schreibe eine Einkaufsliste in die Datei Einkauf.txt auf dem Desktop.“
- „Öffne den Ordner Dokumente.“ / „Starte den Editor.“

**Lesen** passiert sofort. Beim **Schreiben, Öffnen, Programme starten oder Befehle ausführen** erscheint ein Fenster mit drei Möglichkeiten:
- **Einmal erlauben**: nur diese eine Aktion.
- **Für diesen Chat erlauben**: diese Art Aktion im laufenden Chat nicht mehr nachfragen.
- **Ablehnen**: Das Modell erfährt, dass Sie Nein gesagt haben.

Unter jeder Antwort sehen Sie aufklappbare Kästchen (▸ Werkzeug: …). Dort steht genau, was das Modell gemacht hat und welches Ergebnis es bekam.

## Wichtig für Ihre Sicherheit
- **Lesen Sie jeden Befehl, bevor Sie „Erlauben“ klicken.** Ein erlaubter Befehl kann alles, was Sie selbst an Ihrem Rechner dürfen, auch löschen.
- Wenn Sie nicht verstehen, was ein Befehl tut: **Ablehnen** und das Modell fragen, was er bewirkt.
- Überschriebene Dateien werden als `.bak` gesichert. Gelöschte Dateien kann die App aber nicht wiederherstellen.

## Wenn etwas nicht klappt

| Problem | Lösung |
|---|---|
| Oben rechts steht „Ollama nicht erreichbar“ | Ollama starten und die Seite neu laden (F5). |
| „Keine Modelle installiert“ | In der Eingabeaufforderung `ollama pull qwen3:8b` ausführen. |
| Das schwarze Fenster schließt sich sofort | Python fehlt oder steht nicht im PATH → Schritt 2 wiederholen, Haken „Add to PATH“ setzen. |
| Das Modell benutzt keine Werkzeuge | Haken „Werkzeuge“ prüfen. Ein anderes Modell wählen (z. B. `qwen3`, `llama3.1`). Die Statuszeile zeigt, ob das Modell Werkzeuge unterstützt. |
| „Zugriff verweigert … außerhalb der freigegebenen Ordner“ | Ordner unter ⚙ Einstellungen freigeben. |
| Antworten sind sehr langsam | Ein kleineres Modell wählen (z. B. `qwen3:4b`). |
| Mac-App zeigt „Python 3 wurde nicht gefunden“ | Im Terminal `xcode-select --install` ausführen, danach die App neu starten. |
| Mac-App zeigt „Server wurde unerwartet beendet“ | Fehlertext notieren. Prüfen, ob Ollama Studio zusätzlich noch im Terminal läuft, und es dort beenden. |
