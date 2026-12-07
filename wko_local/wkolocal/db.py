"""SQLite-Persistenz: Workouts, Schwellenwerte, Planung."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date

import numpy as np
import pandas as pd

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS workouts(
  uid TEXT PRIMARY KEY, start_time TEXT, date TEXT, sport TEXT, name TEXT, source TEXT,
  duration_s INTEGER, distance_m REAL, ascent_m REAL,
  avg_power REAL, np REAL, if_ REAL, tss REAL, tss_method TEXT, vi REAL, work_kj REAL,
  avg_hr REAL, max_hr REAL, avg_cad REAL, ef REAL, decoupling REAL, ftp_used REAL,
  mmp TEXT, fatigue TEXT, tags TEXT DEFAULT '', notes TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS ix_w_date ON workouts(date);
CREATE TABLE IF NOT EXISTS thresholds(date TEXT PRIMARY KEY, ftp REAL, lthr REAL, weight REAL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS races(
  id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, name TEXT, sport TEXT, priority TEXT,
  duration_h REAL, tss REAL, notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS macrocycles(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, phase TEXT, start TEXT, end TEXT, goal TEXT DEFAULT '', notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS coach_notes(
  id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, category TEXT, text TEXT, pinned INTEGER DEFAULT 0, created TEXT);
CREATE TABLE IF NOT EXISTS wellness(
  date TEXT PRIMARY KEY, sleep_s INTEGER, deep_s INTEGER, light_s INTEGER, rem_s INTEGER, awake_s INTEGER,
  sleep_score REAL, hrv_night REAL, hrv_week REAL, hrv_status TEXT, hrv_low REAL, hrv_high REAL,
  resting_hr REAL, source TEXT);
CREATE TABLE IF NOT EXISTS strength_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, kind TEXT, minutes REAL, notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS plan_items(
  uid TEXT PRIMARY KEY, date TEXT, lib_id INTEGER, title TEXT, sport TEXT, duration_min REAL, rate REAL,
  tss_override REAL, tss REAL, iv TEXT, note TEXT DEFAULT '', created TEXT);
CREATE INDEX IF NOT EXISTS ix_plan_date ON plan_items(date);
CREATE TABLE IF NOT EXISTS library_custom(
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, sport TEXT, duration_min REAL, tss REAL, note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS planned(
  id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, name TEXT, sport TEXT,
  tss REAL, duration_min REAL, notes TEXT DEFAULT '');
"""

DEFAULT_SETTINGS = {"sex": "m", "max_hr": "190", "rest_hr": "50", "crank_mm": "172.5",
                    "ctl_tau": "42", "atl_tau": "7", "strength_experience": "Einsteiger", "hf_max": "", "lt1_hr": "", "lt2_hr": "", "rule_decisions": "{}", "athlete_name": "", "athlete_goal": "", "athlete_limits": "", "athlete_days": "Di,Do,Sa,So", "athlete_birth_year": "", "athlete_sports": "Laufen+Rad", "other_sports_load": "ja"}


MIGRATIONS = {"workouts": [("ngp", "REAL"), ("avg_speed", "REAL"), ("smm", "TEXT")],
              "thresholds": [("run_pace", "REAL"), ("lthr_run", "REAL")]}


def _migrate(con) -> None:
    for table, cols in MIGRATIONS.items():
        have = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        for name, typ in cols:
            if name not in have:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {name} {typ}")


def _migrate_planned(con) -> None:
    """Alte Planeinträge (Tabelle planned) einmalig in den Kalender (plan_items) übernehmen."""
    if con.execute("SELECT value FROM settings WHERE key='planned_migrated'").fetchone():
        return
    for r in con.execute("SELECT * FROM planned").fetchall():
        con.execute("INSERT OR IGNORE INTO plan_items(uid,date,lib_id,title,sport,duration_min,rate,tss_override,tss,iv,note,created) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (f"legacy{r['id']}", r["date"], None, r["name"], r["sport"] or "Cycling", r["duration_min"], None, r["tss"], r["tss"], None,
                     r["notes"] or "", "legacy"))
    con.execute("INSERT OR REPLACE INTO settings VALUES('planned_migrated','1')")


@contextmanager
def connect():
    config.ensure_dirs()
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    _migrate(con)
    _migrate_planned(con)
    try:
        yield con
        con.commit()
    finally:
        con.close()


# ---- Einstellungen -------------------------------------------------------
def get_settings() -> dict:
    with connect() as c:
        s = dict(DEFAULT_SETTINGS)
        s.update({r["key"]: r["value"] for r in c.execute("SELECT * FROM settings")})
    return s


def set_setting(key: str, value) -> None:
    with connect() as c:
        c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, str(value)))


def add_threshold(day: str, ftp=None, lthr=None, weight=None, run_pace=None, lthr_run=None) -> None:
    """Schwellenwerte ab Datum. run_pace in s/km. None = bestehenden Wert des Tages behalten."""
    new = dict(ftp=ftp, lthr=lthr, weight=weight, run_pace=run_pace, lthr_run=lthr_run)
    with connect() as c:
        old = c.execute("SELECT * FROM thresholds WHERE date=?", (day,)).fetchone()
        o = dict(old) if old else {}
        vals = {k: (v if v is not None else o.get(k)) for k, v in new.items()}
        c.execute("INSERT OR REPLACE INTO thresholds(date,ftp,lthr,weight,run_pace,lthr_run) VALUES(?,?,?,?,?,?)",
                  (day, *vals.values()))


def thresholds_df() -> pd.DataFrame:
    with connect() as c:
        return pd.read_sql("SELECT * FROM thresholds ORDER BY date", c)


def threshold_on(day: str, field: str, default=None):
    """Letzter eingetragener Wert <= day (sonst frühester Eintrag, sonst default)."""
    df = thresholds_df()
    df = df.dropna(subset=[field])
    if df.empty:
        return default
    past = df[df["date"] <= day]
    row = past.iloc[-1] if len(past) else df.iloc[0]
    return float(row[field])


# ---- Workouts --------------------------------------------------------------
def upsert_workout(w: dict) -> None:
    w = dict(w)
    for k in ("mmp", "fatigue", "smm"):
        w[k] = json.dumps(w.get(k) or {})
    cols = ",".join(w)
    with connect() as c:
        c.execute(f"INSERT OR REPLACE INTO workouts({cols}) VALUES({','.join('?' * len(w))})",
                  list(w.values()))


def workouts_df(start: str | None = None, end: str | None = None, sport: str | None = None) -> pd.DataFrame:
    q, p = "SELECT * FROM workouts WHERE 1=1", []
    if start: q += " AND date>=?"; p.append(start)
    if end: q += " AND date<=?"; p.append(end)
    if sport and sport != "Alle": q += " AND sport=?"; p.append(sport)
    with connect() as c:
        df = pd.read_sql(q + " ORDER BY start_time", c, params=p)
    for k in ("mmp", "fatigue", "smm"):
        df[k] = df[k].map(lambda s: json.loads(s) if s else {})
    return df


def has_workout(uid: str) -> bool:
    with connect() as c:
        return c.execute("SELECT 1 FROM workouts WHERE uid=?", (uid,)).fetchone() is not None


def delete_workout(uid: str) -> None:
    with connect() as c:
        c.execute("DELETE FROM workouts WHERE uid=?", (uid,))
    (config.STREAM_DIR / f"{uid}.npz").unlink(missing_ok=True)


def update_workout(uid: str, **fields) -> None:
    with connect() as c:
        c.execute(f"UPDATE workouts SET {','.join(f'{k}=?' for k in fields)} WHERE uid=?",
                  [*fields.values(), uid])


# ---- Streams ---------------------------------------------------------------
def save_stream(uid: str, df: pd.DataFrame) -> None:
    config.ensure_dirs()
    np.savez_compressed(config.STREAM_DIR / f"{uid}.npz",
                        **{c: df[c].to_numpy(dtype="float32") for c in df.columns})


def load_stream(uid: str) -> pd.DataFrame:
    with np.load(config.STREAM_DIR / f"{uid}.npz") as z:
        return pd.DataFrame({k: z[k] for k in z.files})


# ---- Planung (Kalender) ----------------------------------------------------
PLAN_COLS = ["uid", "date", "lib_id", "title", "sport", "duration_min", "rate", "tss_override", "tss", "iv", "note"]


def plan_items_df() -> pd.DataFrame:
    with connect() as c:
        df = pd.read_sql("SELECT * FROM plan_items ORDER BY date, rowid", c)
    df["iv"] = df["iv"].map(lambda x: json.loads(x) if isinstance(x, str) and x else None)
    return df


def planned_df() -> pd.DataFrame:
    """Plan als einfache Tabelle für Prognose/Empfehlung: id, date, name, sport, tss, duration_min, notes (tss NaN = offen)."""
    df = plan_items_df()
    return pd.DataFrame({"id": df.uid, "date": df.date, "name": df.title, "sport": df.sport, "tss": df.tss.astype(float),
                         "duration_min": df.duration_min, "notes": df.note})


def save_plan_items(items: list[dict]) -> int:
    """Gesamten Kalender ersetzen (atomar). items: Dicts mit den Feldern aus PLAN_COLS (iv als dict)."""
    from datetime import datetime
    now = datetime.now().isoformat(timespec="seconds")
    with connect() as c:
        c.execute("DELETE FROM plan_items")
        for it in items:
            c.execute("INSERT INTO plan_items(uid,date,lib_id,title,sport,duration_min,rate,tss_override,tss,iv,note,created) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                      (it["uid"], it["date"], it.get("lib_id"), it.get("title", ""), it.get("sport", "Running"), it.get("duration_min"), it.get("rate"),
                       it.get("tss_override"), it.get("tss"), json.dumps(it["iv"]) if it.get("iv") else None, it.get("note", ""), now))
    return len(items)


def add_planned(day: str, name: str, tss: float, sport="Cycling", duration_min=None, notes="") -> None:
    """Einfachen Eintrag mit festem TSS in den Kalender legen (z. B. aus dem Aufbauplan-Generator)."""
    import uuid
    with connect() as c:
        c.execute("INSERT INTO plan_items(uid,date,lib_id,title,sport,duration_min,rate,tss_override,tss,iv,note,created) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                  (uuid.uuid4().hex[:12], day, None, name, sport, duration_min, None, tss, tss, None, notes, "generator"))


def delete_planned(uid: str) -> None:
    with connect() as c:
        c.execute("DELETE FROM plan_items WHERE uid=?", (str(uid),))


def clear_planned_from(day: str, created: str | None = None) -> None:
    with connect() as c:
        if created:
            c.execute("DELETE FROM plan_items WHERE date>=? AND created=?", (day, created))
        else:
            c.execute("DELETE FROM plan_items WHERE date>=?", (day,))


def custom_library_df() -> pd.DataFrame:
    with connect() as c:
        return pd.read_sql("SELECT * FROM library_custom ORDER BY id", c)


def add_custom_unit(title: str, sport: str, duration_min: float, tss: float | None, note: str = "") -> None:
    with connect() as c:
        c.execute("INSERT INTO library_custom(title,sport,duration_min,tss,note) VALUES(?,?,?,?,?)", (title, sport, duration_min, tss, note))


def delete_custom_unit(cid: int) -> None:
    with connect() as c:
        c.execute("DELETE FROM library_custom WHERE id=?", (int(cid),))


# ---- Wettkämpfe ------------------------------------------------------------
def races_df() -> pd.DataFrame:
    with connect() as c:
        return pd.read_sql("SELECT * FROM races ORDER BY date", c)


def add_race(day: str, name: str, sport="Cycling", priority="B", duration_h=None, tss=None, notes="") -> None:
    with connect() as c:
        c.execute("INSERT INTO races(date,name,sport,priority,duration_h,tss,notes) VALUES(?,?,?,?,?,?,?)",
                  (day, name, sport, priority, duration_h, tss, notes))


def delete_race(rid: int) -> None:
    with connect() as c:
        c.execute("DELETE FROM races WHERE id=?", (rid,))


# ---- Trainer-Notizen -------------------------------------------------------
def notes_df() -> pd.DataFrame:
    with connect() as c:
        return pd.read_sql("SELECT * FROM coach_notes ORDER BY pinned DESC, date DESC, id DESC", c)


def add_note(day: str, category: str, text: str, pinned: bool = False) -> None:
    from datetime import datetime
    with connect() as c:
        c.execute("INSERT INTO coach_notes(date,category,text,pinned,created) VALUES(?,?,?,?,?)",
                  (day, category, text, int(pinned), datetime.now().isoformat(timespec="seconds")))


def delete_note(nid: int) -> None:
    with connect() as c:
        c.execute("DELETE FROM coach_notes WHERE id=?", (nid,))


def toggle_note_pin(nid: int) -> None:
    with connect() as c:
        c.execute("UPDATE coach_notes SET pinned=1-pinned WHERE id=?", (nid,))


# ---- Makrozyklen (Phasen der Saisonplanung) ----------------------------------
def macros_df() -> pd.DataFrame:
    with connect() as c:
        return pd.read_sql("SELECT * FROM macrocycles ORDER BY start", c)


def add_macro(name: str, phase: str, start: str, end: str, goal: str = "", notes: str = "") -> None:
    with connect() as c:
        c.execute("INSERT INTO macrocycles(name,phase,start,end,goal,notes) VALUES(?,?,?,?,?,?)", (name, phase, start, end, goal, notes))


def update_macro(mid: int, **fields) -> None:
    ok = {k: v for k, v in fields.items() if k in ("name", "phase", "start", "end", "goal", "notes")}
    if ok:
        with connect() as c:
            c.execute(f"UPDATE macrocycles SET {', '.join(k + '=?' for k in ok)} WHERE id=?", (*ok.values(), mid))


def delete_macro(mid: int) -> None:
    with connect() as c:
        c.execute("DELETE FROM macrocycles WHERE id=?", (mid,))


def replace_macros(rows: list[dict]) -> None:
    """Alle Makrozyklen durch `rows` ersetzen (z. B. nach „Vorschlag übernehmen“)."""
    with connect() as c:
        c.execute("DELETE FROM macrocycles")
        c.executemany("INSERT INTO macrocycles(name,phase,start,end,goal,notes) VALUES(?,?,?,?,?,?)",
                      [(r["name"], r["phase"], r["start"], r["end"], r.get("goal", ""), r.get("notes", "")) for r in rows])


# ---- Erholung (Schlaf/HRV) --------------------------------------------------
WELLNESS_COLS = ["date", "sleep_s", "deep_s", "light_s", "rem_s", "awake_s", "sleep_score", "hrv_night", "hrv_week",
                 "hrv_status", "hrv_low", "hrv_high", "resting_hr", "source"]


def upsert_wellness(row: dict) -> None:
    vals = [row.get(c) for c in WELLNESS_COLS]
    with connect() as c:
        c.execute(f"INSERT OR REPLACE INTO wellness({','.join(WELLNESS_COLS)}) VALUES({','.join('?' * len(WELLNESS_COLS))})", vals)


def wellness_df(start: str | None = None, end: str | None = None) -> pd.DataFrame:
    q, p = "SELECT * FROM wellness WHERE 1=1", []
    if start: q += " AND date>=?"; p.append(start)
    if end: q += " AND date<=?"; p.append(end)
    with connect() as c:
        return pd.read_sql(q + " ORDER BY date", c, params=p)


def has_wellness(day: str) -> bool:
    with connect() as c:
        return c.execute("SELECT 1 FROM wellness WHERE date=?", (day,)).fetchone() is not None


# ---- Krafttraining (manuell erfasst; Garmin-Krafteinheiten kommen als Workouts) -------------------
def strength_log_df() -> pd.DataFrame:
    with connect() as c:
        return pd.read_sql("SELECT * FROM strength_log ORDER BY date", c)


def add_strength(day: str, kind: str, minutes: float = 40, notes: str = "") -> None:
    with connect() as c:
        c.execute("INSERT INTO strength_log(date,kind,minutes,notes) VALUES(?,?,?,?)", (day, kind, minutes, notes))


def delete_strength(sid: int) -> None:
    with connect() as c:
        c.execute("DELETE FROM strength_log WHERE id=?", (sid,))
