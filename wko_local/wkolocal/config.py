"""Pfade und Konstanten.

Trainer-Betrieb: Jeder Athlet hat ein eigenes Datenverzeichnis (Datenbank, Streams, Garmin-Token, Inbox).
„default“ ist das bisherige Verzeichnis (bestehende Daten bleiben unverändert); weitere Athleten liegen unter <BASE>/athletes/<slug>/.
`use_athlete(slug)` schaltet die Pfade um (gilt prozessweit – die App ruft es bei jedem Lauf zuerst auf).
"""
import os
from contextlib import contextmanager
from pathlib import Path

BASE = Path(os.environ.get("WKOLOCAL_HOME", Path(__file__).resolve().parent.parent / "data"))
ATHLETES_DIR = BASE / "athletes"
REGISTRY = BASE / "athletes.json"

ROOT = BASE
DB_PATH = ROOT / "wko.sqlite"
STREAM_DIR = ROOT / "streams"
TOKEN_DIR = ROOT / "garmin_tokens"
INBOX = ROOT / "inbox"  # hier abgelegte Dateien (FIT/TCX/GPX/CSV/ZIP) werden importiert
CURRENT = "default"


def athlete_root(slug: str) -> Path:
    return BASE if slug in ("", "default") else ATHLETES_DIR / slug


def use_athlete(slug: str) -> str:
    """Pfade auf das Verzeichnis des Athleten umstellen."""
    global ROOT, DB_PATH, STREAM_DIR, TOKEN_DIR, INBOX, CURRENT
    ROOT = athlete_root(slug)
    DB_PATH, STREAM_DIR, TOKEN_DIR, INBOX = ROOT / "wko.sqlite", ROOT / "streams", ROOT / "garmin_tokens", ROOT / "inbox"
    CURRENT = slug or "default"
    return CURRENT


@contextmanager
def athlete(slug: str):
    """Vorübergehend auf einen anderen Athleten wechseln (z. B. für die Teamübersicht)."""
    prev = CURRENT
    use_athlete(slug)
    try:
        yield
    finally:
        use_athlete(prev)


def ensure_dirs() -> None:
    for d in (ROOT, STREAM_DIR, TOKEN_DIR, INBOX):
        d.mkdir(parents=True, exist_ok=True)
