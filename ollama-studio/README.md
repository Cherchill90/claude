# Ollama Studio

Lokale Weboberfläche für Ihre Ollama-Modelle. Die Modelle können darin auf Dateien und Programme Ihres Rechners zugreifen.
Sie brauchen nur **Python 3.9+**, sonst nichts zu installieren. Läuft unter Windows, macOS und Linux.

## Start

1. Ollama muss laufen (`ollama serve`, bzw. die Ollama-App ist gestartet).
2. Starten:
   - **Windows:** Doppelklick auf `start.bat`
   - **macOS/Linux:** `./start.sh`
3. Der Browser öffnet `http://127.0.0.1:8765`.

Optionen: `python server.py --port 9000 --no-browser`

## Funktionen

- Chat mit Streaming, Markdown und Code-Blöcken (mit Kopieren-Knopf)
- Modellauswahl aus allen installierten Ollama-Modellen
- Gespeicherter Chatverlauf im Browser mit mehreren Chats
- Anhänge per 📎 oder Drag & Drop: Textdateien werden eingefügt, Bilder gehen an Vision-Modelle (z.B. `llava`, `gemma3`)
- „Denken“-Schalter für Reasoning-Modelle (z.B. `qwen3`, `deepseek-r1`)
- Stopp-Knopf, Einstellungen für Systemprompt, Temperatur und Kontextlänge

## Werkzeuge (Zugriff auf Ihren Rechner)

| Werkzeug | Funktion | Standard |
|---|---|---|
| `list_directory` | Ordner auflisten | automatisch |
| `read_file` | Textdatei / `.docx` lesen | automatisch |
| `search_files` | Dateien nach Name/Inhalt suchen | automatisch |
| `system_info` | OS, Home-Ordner, Uhrzeit | automatisch |
| `write_file` | Datei schreiben (alte Version → `.bak`) | **Rückfrage** |
| `run_command` | Shell-Befehl ausführen | **Rückfrage** |
| `open_path` | Datei/Ordner mit Standardprogramm öffnen | **Rückfrage** |
| `start_program` | Programm starten (z.B. `notepad`, `code`) | **Rückfrage** |

Bei Rückfrage-Werkzeugen zeigt ein Dialog den genauen Befehl bzw. Dateiinhalt.
Zur Wahl stehen *Einmal erlauben*, *Für diesen Chat erlauben* und *Ablehnen*. Eine Ablehnung wird dem Modell mitgeteilt.

**Nicht jedes Modell kann Werkzeuge nutzen.** Gut geeignet sind z.B. `qwen3`, `qwen2.5`, `llama3.1`/`3.2`, `mistral-nemo` und `gpt-oss`.
Modelle ohne Tool-Support antworten automatisch ohne Werkzeuge, die Statuszeile weist darauf hin.
Kleine Modelle (unter ca. 7B) rufen Werkzeuge oft unzuverlässig auf.

## Sicherheit: Grenzen

- Datei-Werkzeuge sind auf die **freigegebenen Ordner** beschränkt (Standard: Home-Ordner; änderbar unter ⚙ Einstellungen oder in `config.json`).
  Tipp: Geben Sie nur die Ordner frei, die das Modell wirklich braucht.
- **`run_command` und `start_program` sind nicht auf diese Ordner beschränkt.** Ein Befehl kann alles, was Ihr Benutzerkonto darf.
  Ihr Schutz ist der Bestätigungsdialog. Lesen Sie Befehle, bevor Sie sie erlauben.
- Der Server lauscht nur auf `127.0.0.1` und ist nicht aus dem Netzwerk erreichbar.
  Jeder Start erzeugt ein zufälliges Token, und fremde Host-Header werden abgewiesen.
  Andere Webseiten in Ihrem Browser können die API deshalb nicht missbrauchen.
- Inhalte aus gelesenen Dateien oder Befehlsausgaben können das Modell zu Aktionen verleiten (Prompt-Injection).
  Das ist ein weiterer Grund, Schreib- und Ausführungsaktionen nicht pauschal freizuschalten.

## Konfiguration

`config.json` wird beim ersten Speichern der Einstellungen angelegt. Vorlage: `config.example.json`.
Ist Ollama auf einem anderen Rechner, tragen Sie dessen Adresse als `ollama_url` ein.

## Tests

```bash
python3 tests/mock_ollama.py 11999 &
OS_CONFIG=/pfad/zu/test-config.json python3 server.py --port 8799 --no-browser &
node tests/e2e.js
```
