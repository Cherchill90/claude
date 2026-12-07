#!/usr/bin/env python3
"""Ollama Studio - lokale Oberfläche für Ollama-Modelle mit Datei- und Programmzugriff.

Nur Python-Standardbibliothek. Start:  python server.py
Danach im Browser: http://127.0.0.1:8765
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
import webbrowser
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
CONFIG_PATH = Path(os.environ.get("OS_CONFIG") or BASE_DIR / "config.json")

DEFAULT_CONFIG = {
    "ollama_url": "http://127.0.0.1:11434",
    # Ordner, in denen das Modell Dateien lesen/schreiben/suchen darf.
    "allowed_roots": [str(Path.home())],
    # Werkzeuge, die ohne Rückfrage ausgeführt werden (nur lesende!).
    "auto_approve": ["list_directory", "read_file", "search_files", "system_info"],
    "command_timeout": 120,
    "max_output_chars": 20000,
}

TOKEN = secrets.token_urlsafe(24)
CONFIG_LOCK = threading.Lock()


# --------------------------------------------------------------------------- config
def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception as e:  # noqa: BLE001
            print(f"[warnung] config.json nicht lesbar: {e}", file=sys.stderr)
    return cfg


CONFIG = load_config()


def save_config(new: dict) -> dict:
    with CONFIG_LOCK:
        for key in DEFAULT_CONFIG:
            if key in new:
                CONFIG[key] = new[key]
        CONFIG["allowed_roots"] = [str(Path(os.path.expanduser(r)).resolve()) for r in CONFIG["allowed_roots"] if str(r).strip()]
        CONFIG_PATH.write_text(json.dumps(CONFIG, indent=2, ensure_ascii=False), encoding="utf-8")
    return CONFIG


# --------------------------------------------------------------------------- tools
class ToolError(Exception):
    pass


def _roots() -> list[Path]:
    return [Path(os.path.expanduser(r)).resolve() for r in CONFIG["allowed_roots"]]


def resolve_path(p: str | None, must_exist: bool = False) -> Path:
    roots = _roots()
    if not roots:
        raise ToolError("Keine freigegebenen Ordner konfiguriert (allowed_roots).")
    raw = os.path.expandvars(os.path.expanduser((p or "").strip() or str(roots[0])))
    path = Path(raw)
    if not path.is_absolute():
        path = roots[0] / path
    path = path.resolve()
    if not any(path == r or r in path.parents for r in roots):
        raise ToolError(
            f"Zugriff verweigert: {path} liegt außerhalb der freigegebenen Ordner "
            f"({', '.join(str(r) for r in roots)})."
        )
    if must_exist and not path.exists():
        raise ToolError(f"Pfad existiert nicht: {path}")
    return path


def _clip(text: str) -> str:
    limit = int(CONFIG["max_output_chars"])
    if len(text) > limit:
        return text[:limit] + f"\n\n[... gekürzt, {len(text) - limit} weitere Zeichen]"
    return text


def tool_list_directory(path: str = "", show_hidden: bool = False) -> str:
    d = resolve_path(path, must_exist=True)
    if not d.is_dir():
        raise ToolError(f"Kein Ordner: {d}")
    lines = [f"Inhalt von {d}:"]
    entries = sorted(d.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower()))
    for e in entries:
        if not show_hidden and e.name.startswith("."):
            continue
        try:
            if e.is_dir():
                lines.append(f"[DIR]  {e.name}/")
            else:
                st = e.stat()
                mod = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
                lines.append(f"[FILE] {e.name}  ({st.st_size} Bytes, geändert {mod})")
        except OSError:
            lines.append(f"[?]    {e.name}")
    if len(lines) == 1:
        lines.append("(leer)")
    return _clip("\n".join(lines))


def _read_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="replace")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    text = re.sub(r"<[^>]+>", "", xml)
    import html as _html

    return _html.unescape(text)


def tool_read_file(path: str, start_line: int = 1, max_lines: int = 500) -> str:
    f = resolve_path(path, must_exist=True)
    if f.is_dir():
        raise ToolError(f"{f} ist ein Ordner - nutze list_directory.")
    if f.suffix.lower() == ".docx":
        text = _read_docx(f)
    else:
        data = f.read_bytes()
        if b"\x00" in data[:4096]:
            raise ToolError(f"{f} ist eine Binärdatei ({len(data)} Bytes) und kann nicht als Text gelesen werden.")
        for enc in ("utf-8", "cp1252", "latin-1"):
            try:
                text = data.decode(enc)
                break
            except UnicodeDecodeError:
                continue
    lines = text.splitlines()
    start = max(1, int(start_line))
    chunk = lines[start - 1 : start - 1 + int(max_lines)]
    header = f"Datei {f} (Zeilen {start}-{start + len(chunk) - 1} von {len(lines)}):\n"
    return _clip(header + "\n".join(chunk))


def tool_search_files(path: str = "", name_pattern: str = "*", contains: str = "", max_results: int = 50) -> str:
    root = resolve_path(path, must_exist=True)
    results: list[str] = []
    needle = contains.lower()
    pattern = name_pattern or "*"
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("node_modules", "__pycache__", "AppData")]
        for name in filenames:
            if not fnmatch.fnmatch(name.lower(), pattern.lower()):
                continue
            full = Path(dirpath) / name
            if needle:
                try:
                    if full.stat().st_size > 5_000_000:
                        continue
                    if needle not in full.read_text(encoding="utf-8", errors="ignore").lower():
                        continue
                except OSError:
                    continue
            results.append(str(full))
            if len(results) >= int(max_results):
                return "\n".join(results) + f"\n[Limit von {max_results} Treffern erreicht]"
    return "\n".join(results) if results else "Keine Treffer."


def tool_write_file(path: str, content: str, append: bool = False) -> str:
    f = resolve_path(path)
    f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists() and not append:
        backup = f.with_name(f.name + ".bak")
        shutil.copy2(f, backup)
        note = f" (vorherige Version gesichert als {backup.name})"
    else:
        note = ""
    with open(f, "a" if append else "w", encoding="utf-8", newline="") as fh:
        fh.write(content)
    return f"{'Angehängt an' if append else 'Geschrieben'}: {f} ({len(content)} Zeichen){note}"


def tool_run_command(command: str, cwd: str = "") -> str:
    workdir = resolve_path(cwd, must_exist=True) if cwd else _roots()[0]
    try:
        proc = subprocess.run(
            command,
            shell=True,
            cwd=str(workdir),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=int(CONFIG["command_timeout"]),
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        raise ToolError(f"Zeitlimit von {CONFIG['command_timeout']} s überschritten.")
    out = f"Exit-Code: {proc.returncode}\n"
    if proc.stdout:
        out += f"--- stdout ---\n{proc.stdout}\n"
    if proc.stderr:
        out += f"--- stderr ---\n{proc.stderr}\n"
    return _clip(out)


def tool_open_path(path: str) -> str:
    target = resolve_path(path, must_exist=True)
    system = platform.system()
    if system == "Windows":
        os.startfile(str(target))  # type: ignore[attr-defined]
    elif system == "Darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return f"Geöffnet mit Standardprogramm: {target}"


def tool_start_program(program: str, arguments: list | str | None = None) -> str:
    if isinstance(arguments, str):
        import shlex

        args = shlex.split(arguments, posix=platform.system() != "Windows")
    else:
        args = [str(a) for a in (arguments or [])]
    exe = shutil.which(program) or program
    kwargs: dict = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL, "cwd": str(_roots()[0])}
    if platform.system() == "Windows":
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        p = subprocess.Popen([exe, *args], **kwargs)
    except FileNotFoundError:
        if platform.system() == "Darwin":
            subprocess.Popen(["open", "-a", program, *args])
            return f"Programm gestartet: {program}"
        raise ToolError(f"Programm nicht gefunden: {program}")
    return f"Programm gestartet: {exe} {' '.join(args)} (PID {p.pid})"


def tool_system_info() -> str:
    return json.dumps(
        {
            "betriebssystem": f"{platform.system()} {platform.release()}",
            "rechnername": platform.node(),
            "home": str(Path.home()),
            "freigegebene_ordner": [str(r) for r in _roots()],
            "aktuelle_zeit": datetime.now().isoformat(timespec="seconds"),
            "python": sys.version.split()[0],
        },
        ensure_ascii=False,
        indent=2,
    )


TOOLS = {
    "list_directory": (tool_list_directory, "Listet Dateien und Unterordner eines Ordners auf.", {
        "path": {"type": "string", "description": "Ordnerpfad (absolut oder relativ zum ersten freigegebenen Ordner). Leer = Startordner."},
        "show_hidden": {"type": "boolean", "description": "Versteckte Dateien anzeigen."},
    }, []),
    "read_file": (tool_read_file, "Liest eine Textdatei (auch .docx) und gibt den Inhalt zurück.", {
        "path": {"type": "string", "description": "Dateipfad."},
        "start_line": {"type": "integer", "description": "Erste Zeile (ab 1)."},
        "max_lines": {"type": "integer", "description": "Maximale Anzahl Zeilen."},
    }, ["path"]),
    "search_files": (tool_search_files, "Sucht rekursiv nach Dateien per Namensmuster und optional nach Textinhalt.", {
        "path": {"type": "string", "description": "Startordner der Suche."},
        "name_pattern": {"type": "string", "description": "Glob-Muster, z.B. '*.pdf' oder '*bericht*'."},
        "contains": {"type": "string", "description": "Optional: Text, der in der Datei vorkommen muss."},
        "max_results": {"type": "integer", "description": "Maximale Trefferzahl."},
    }, []),
    "write_file": (tool_write_file, "Schreibt Text in eine Datei (legt sie an oder überschreibt sie; alte Version wird als .bak gesichert).", {
        "path": {"type": "string", "description": "Dateipfad."},
        "content": {"type": "string", "description": "Zu schreibender Text."},
        "append": {"type": "boolean", "description": "true = anhängen statt überschreiben."},
    }, ["path", "content"]),
    "run_command": (tool_run_command, "Führt einen Shell-Befehl aus (Windows: cmd, sonst sh) und liefert die Ausgabe.", {
        "command": {"type": "string", "description": "Der Befehl."},
        "cwd": {"type": "string", "description": "Arbeitsordner (optional)."},
    }, ["command"]),
    "open_path": (tool_open_path, "Öffnet eine Datei oder einen Ordner mit dem Standardprogramm des Systems.", {
        "path": {"type": "string", "description": "Pfad der Datei oder des Ordners."},
    }, ["path"]),
    "start_program": (tool_start_program, "Startet ein Programm (z.B. 'notepad', 'code', 'firefox') im Hintergrund.", {
        "program": {"type": "string", "description": "Programmname oder Pfad zur ausführbaren Datei."},
        "arguments": {"type": "array", "items": {"type": "string"}, "description": "Argumente."},
    }, ["program"]),
    "system_info": (tool_system_info, "Liefert Betriebssystem, Home-Ordner, freigegebene Ordner und aktuelle Zeit.", {}, []),
}


def tool_schemas() -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": desc,
                "parameters": {"type": "object", "properties": props, "required": req},
            },
        }
        for name, (_, desc, props, req) in TOOLS.items()
    ]


def describe_call(name: str, args: dict) -> str:
    if name == "run_command":
        return f"Befehl ausführen:\n{args.get('command')}\n\nOrdner: {args.get('cwd') or _roots()[0]}"
    if name == "write_file":
        content = str(args.get("content", ""))
        preview = content if len(content) < 3000 else content[:3000] + "\n[...]"
        return f"Datei {'ergänzen' if args.get('append') else 'schreiben'}: {args.get('path')}\n\n{preview}"
    if name == "start_program":
        return f"Programm starten: {args.get('program')} {' '.join(map(str, args.get('arguments') or []))}"
    if name == "open_path":
        return f"Öffnen: {args.get('path')}"
    return f"{name}({json.dumps(args, ensure_ascii=False)})"


def execute_tool(name: str, args: dict, approved: bool) -> dict:
    if name not in TOOLS:
        return {"ok": False, "result": f"Unbekanntes Werkzeug: {name}"}
    if not isinstance(args, dict):
        try:
            args = json.loads(args) if args else {}
        except Exception:  # noqa: BLE001
            args = {}
    if name not in CONFIG["auto_approve"] and not approved:
        return {"needs_approval": True, "description": describe_call(name, args)}
    func, _, props, _ = TOOLS[name]
    clean = {k: v for k, v in args.items() if k in props}
    try:
        return {"ok": True, "result": func(**clean)}
    except ToolError as e:
        return {"ok": False, "result": f"Fehler: {e}"}
    except TypeError as e:
        return {"ok": False, "result": f"Fehler bei den Argumenten: {e}"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "result": f"Fehler: {type(e).__name__}: {e}"}


# --------------------------------------------------------------------------- HTTP
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}


class Handler(BaseHTTPRequestHandler):
    server_version = "OllamaStudio/1.0"

    def log_message(self, fmt, *args):  # leiser
        if os.environ.get("OS_DEBUG"):
            super().log_message(fmt, *args)

    # --- Schutz: nur localhost, Token gegen fremde Webseiten (CSRF / DNS-Rebinding)
    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost", "[::1]")

    def _auth_ok(self) -> bool:
        return self._host_ok() and secrets.compare_digest(self.headers.get("X-Token", ""), TOKEN)

    def _json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def _ollama(self, path: str, payload: dict | None = None, timeout=600):
        url = CONFIG["ollama_url"].rstrip("/") + path
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        return urllib.request.urlopen(req, timeout=timeout)

    def do_GET(self):
        if not self._host_ok():
            return self._json({"error": "forbidden host"}, 403)
        path = self.path.split("?")[0]
        if path == "/":
            path = "/index.html"
        if not path.startswith("/api/"):
            f = (STATIC_DIR / path.lstrip("/")).resolve()
            if STATIC_DIR not in f.parents or not f.is_file():
                return self._json({"error": "not found"}, 404)
            body = f.read_bytes()
            if f.name == "index.html":
                body = body.replace(b"__TOKEN__", TOKEN.encode())
            self.send_response(200)
            self.send_header("Content-Type", MIME.get(f.suffix, "application/octet-stream"))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if not self._auth_ok():
            return self._json({"error": "unauthorized"}, 401)
        if path == "/api/models":
            try:
                with self._ollama("/api/tags", timeout=10) as r:
                    return self._json(json.loads(r.read()))
            except Exception as e:  # noqa: BLE001
                return self._json({"error": f"Ollama nicht erreichbar unter {CONFIG['ollama_url']}: {e}"}, 502)
        if path == "/api/config":
            return self._json({**CONFIG, "tools": list(TOOLS)})
        if path == "/api/info":
            return self._json({"system_info": tool_system_info(), "platform": platform.system()})
        return self._json({"error": "not found"}, 404)

    def do_POST(self):
        if not self._auth_ok():
            return self._json({"error": "unauthorized"}, 401)
        path = self.path.split("?")[0]
        try:
            body = self._body()
        except Exception:  # noqa: BLE001
            return self._json({"error": "invalid json"}, 400)

        if path == "/api/config":
            return self._json(save_config(body))

        if path == "/api/show":
            try:
                with self._ollama("/api/show", {"model": body.get("model", "")}, timeout=15) as r:
                    info = json.loads(r.read())
                return self._json({"capabilities": info.get("capabilities")})
            except Exception as e:  # noqa: BLE001
                return self._json({"capabilities": None, "error": str(e)})

        if path == "/api/tool":
            res = execute_tool(body.get("name", ""), body.get("arguments") or {}, bool(body.get("approved")))
            return self._json(res)

        if path == "/api/chat":
            payload = {
                "model": body["model"],
                "messages": body["messages"],
                "stream": True,
                "options": body.get("options") or {},
            }
            if body.get("use_tools"):
                payload["tools"] = tool_schemas()
            if body.get("think"):
                payload["think"] = True
            if body.get("keep_alive"):
                payload["keep_alive"] = body["keep_alive"]
            try:
                upstream = self._ollama("/api/chat", payload)
            except urllib.error.HTTPError as e:
                msg = e.read().decode("utf-8", errors="replace")
                try:
                    msg = json.loads(msg).get("error", msg)
                except Exception:  # noqa: BLE001
                    pass
                return self._json({"error": msg}, e.code)
            except Exception as e:  # noqa: BLE001
                return self._json({"error": f"Ollama nicht erreichbar: {e}"}, 502)
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.close_connection = True
            try:
                with upstream:
                    for line in upstream:
                        if line.strip():
                            self.wfile.write(line if line.endswith(b"\n") else line + b"\n")
                            self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass  # Nutzer hat abgebrochen
            return

        return self._json({"error": "not found"}, 404)


def main():
    ap = argparse.ArgumentParser(description="Ollama Studio")
    ap.add_argument("--port", type=int, default=int(os.environ.get("OS_PORT", 8765)))
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    srv = None
    for port in range(args.port, args.port + 20):  # Port belegt? Nächsten versuchen.
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if srv is None:
        sys.exit(f"Kein freier Port zwischen {args.port} und {args.port + 19}.")
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    print(f"Ollama Studio läuft: {url}", flush=True)
    print(f"Ollama: {CONFIG['ollama_url']}")
    print(f"Freigegebene Ordner: {', '.join(CONFIG['allowed_roots'])}")
    print("Beenden mit Strg+C")
    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nBeendet.")


if __name__ == "__main__":
    main()
