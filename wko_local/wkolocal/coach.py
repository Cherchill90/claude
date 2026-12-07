"""Trainer-Betrieb: Athletenverwaltung, Teamübersicht mit Ampel, Soll/Ist-Auswertung, Berichte und Plan-Export.

Jeder Athlet hat eine eigene Datenbank (siehe config.py). Alles läuft lokal; es werden keine Daten an Dritte gesendet.
Die Ampel-Schwellen sind Praxisregeln (📐), keine Studienwerte – sie lenken nur die Aufmerksamkeit des Trainers.
"""
from __future__ import annotations

import html
import json
import re
import shutil
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

from . import config, db, pmc, wellness


# ------------------------------------------------------------------ Registry
def _load() -> list[dict]:
    try:
        d = json.loads(config.REGISTRY.read_text())
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _save(rows: list[dict]) -> None:
    config.BASE.mkdir(parents=True, exist_ok=True)
    config.REGISTRY.write_text(json.dumps(rows, ensure_ascii=False, indent=1))


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")).strip("-")
    return s[:30] or "athlet"


def list_athletes(include_archived: bool = False) -> list[dict]:
    """[{slug, name, archived, group}] – „default“ (bisherige Daten) steht immer an erster Stelle."""
    rows = _load()
    default = next((r for r in rows if r["slug"] == "default"), None) or dict(slug="default", name="Standard", archived=False, group="")
    out = [default] + [r for r in rows if r["slug"] != "default"]
    return [r for r in out if include_archived or not r.get("archived")]


def name_of(slug: str) -> str:
    return next((r["name"] for r in list_athletes(True) if r["slug"] == slug), slug)


def create_athlete(name: str, group: str = "") -> str:
    name = name.strip()
    if not name:
        raise ValueError("Name fehlt")
    rows = _load()
    taken = {r["slug"] for r in rows} | {"default"}
    base = slugify(name)
    slug, i = base, 2
    while slug in taken:
        slug, i = f"{base}-{i}", i + 1
    rows.append(dict(slug=slug, name=name, archived=False, group=group, created=datetime.now().isoformat(timespec="seconds")))
    _save(rows)
    with config.athlete(slug):
        config.ensure_dirs()
        db.set_setting("athlete_name", name)
    return slug


def update_athlete(slug: str, **fields) -> None:
    rows = _load()
    if not any(r["slug"] == slug for r in rows):
        rows.append(dict(slug=slug, name=name_of(slug), archived=False, group=""))
    for r in rows:
        if r["slug"] == slug:
            r.update({k: v for k, v in fields.items() if k in ("name", "archived", "group")})
    _save(rows)


def delete_athlete(slug: str) -> None:
    """Datenverzeichnis und Eintrag endgültig löschen („default“ nicht löschbar)."""
    if slug == "default":
        raise ValueError("Der Standard-Athlet kann nicht gelöscht werden.")
    _save([r for r in _load() if r["slug"] != slug])
    shutil.rmtree(config.athlete_root(slug), ignore_errors=True)


# ------------------------------------------------------------------ Teamübersicht
STATUS_ORDER = {"rot": 0, "gelb": 1, "grün": 2, "–": 3}


def summary(slug: str, today: date | None = None) -> dict:
    """Kennzahlen und Ampel eines Athleten (liest dessen Datenbank, ohne Streamlit-Cache)."""
    today = today or date.today()
    out = dict(slug=slug, name=name_of(slug), status="–", flags=[], last=None, days_since=None, ctl=None, atl=None, tsb=None, ramp=None,
               tss7=None, soll7=None, erfuellung=None, ready=None, race=None, race_days=None, n=0, goal="")
    if not (config.athlete_root(slug) / "wko.sqlite").exists():
        out["flags"] = ["Noch keine Daten"]
        return out
    with config.athlete(slug):
        s = db.get_settings()
        out["goal"] = s.get("athlete_goal", "")
        w = db.workouts_df(str(today - timedelta(days=400)), str(today))
        out["n"] = len(w)
        if len(w):
            if s.get("other_sports_load", "ja") == "nein":
                w = w[w.sport.isin(["Cycling", "Running"])]
            daily = w.groupby("date").tss.sum()
            daily.index = pd.to_datetime(daily.index)
            t = pd.Timestamp(today)
            if daily.index.max() < t:
                daily.loc[t] = 0.0
            d = pmc.pmc(daily, float(s["ctl_tau"]), float(s["atl_tau"]))
            r = d.iloc[-1]
            out.update(ctl=float(r.ctl), atl=float(r.atl), tsb=float(r.tsb), ramp=float(r.ramp) if pd.notna(r.ramp) else 0.0)
            last = pd.to_datetime(w.date).max().date()
            out.update(last=str(last), days_since=(today - last).days)
            out["tss7"] = float(w[pd.to_datetime(w.date) > pd.Timestamp(today - timedelta(days=7))].tss.sum())
        pl = db.planned_df()
        if len(pl):
            a, b = str(today - timedelta(days=7)), str(today)
            soll = float(pl[(pl.date > a) & (pl.date <= b)].tss.fillna(0).sum())
            out["soll7"] = soll
            if soll > 0 and out["tss7"] is not None:
                out["erfuellung"] = out["tss7"] / soll
        wl = db.wellness_df(str(today - timedelta(days=40)), str(today))
        if len(wl):
            out["ready"] = wellness.readiness(wl, today).get("state")
        rc = db.races_df()
        up = rc[rc.date >= str(today)].sort_values("date") if len(rc) else rc
        if len(up):
            out["race"] = f"{up.iloc[0]['priority']}: {up.iloc[0]['name']}"
            out["race_days"] = (date.fromisoformat(up.iloc[0]["date"]) - today).days
    out.update(_traffic_light(out))
    return out


def _traffic_light(x: dict) -> dict:
    red, yel = [], []
    if x["n"] == 0:
        return dict(status="–", flags=["Keine Trainingsdaten"])
    if x["days_since"] is not None and x["days_since"] >= 10:
        yel.append(f"Seit {x['days_since']} Tagen kein Training (Daten alt oder Pause?)")
    if x["tsb"] is not None and x["tsb"] < -30:
        red.append(f"Form {x['tsb']:+.0f}: sehr müde")
    elif x["tsb"] is not None and x["tsb"] < -20:
        yel.append(f"Form {x['tsb']:+.0f}: deutlich müde")
    if x["ramp"] is not None and x["ramp"] > 8:
        red.append(f"Rampe {x['ramp']:+.1f} CTL/Woche – sehr steil")
    elif x["ramp"] is not None and x["ramp"] > 6:
        yel.append(f"Rampe {x['ramp']:+.1f} CTL/Woche")
    if x["ready"] == "low":
        red.append("Erholung (HRV/Schlaf) niedrig")
    elif x["ready"] == "reduced":
        yel.append("Erholung (HRV/Schlaf) reduziert")
    if x["erfuellung"] is not None and x["erfuellung"] < 0.6:
        yel.append(f"Plan nur zu {x['erfuellung'] * 100:.0f} % erfüllt (7 Tage)")
    elif x["erfuellung"] is not None and x["erfuellung"] > 1.3:
        yel.append(f"Plan um {(x['erfuellung'] - 1) * 100:.0f} % übererfüllt (7 Tage)")
    if x["race_days"] is not None and x["race_days"] <= 14 and x["tsb"] is not None and x["tsb"] < -10:
        yel.append(f"Rennen in {x['race_days']} Tagen bei Form {x['tsb']:+.0f}")
    st = "rot" if red else "gelb" if yel else "grün"
    return dict(status=st, flags=red + yel or ["Unauffällig"])


def team_overview(today: date | None = None, include_archived: bool = False) -> pd.DataFrame:
    rows = [summary(a["slug"], today) | dict(group=a.get("group", "")) for a in list_athletes(include_archived)]
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["_o"] = df.status.map(STATUS_ORDER)
    return df.sort_values(["_o", "name"]).drop(columns="_o").reset_index(drop=True)


# ------------------------------------------------------------------ Soll/Ist
def weekly_compliance(weeks: int = 12, today: date | None = None) -> pd.DataFrame:
    """Aktuell gewählter Athlet: Wochenweise Plan-TSS vs. Ist-TSS (Mo–So) und Einheiten geplant/absolviert."""
    today = today or date.today()
    start = monday(today) - timedelta(weeks=weeks - 1)
    w = db.workouts_df(str(start), str(today + timedelta(days=7)))
    pl = db.planned_df()
    rows = []
    for i in range(weeks + 1):
        a = start + timedelta(weeks=i)
        b = a + timedelta(days=6)
        if a > today + timedelta(days=7):
            break
        wk = w[(w.date >= str(a)) & (w.date <= str(b))] if len(w) else w
        pw = pl[(pl.date >= str(a)) & (pl.date <= str(b))] if len(pl) else pl
        ist, soll = float(wk.tss.sum()) if len(wk) else 0.0, float(pw.tss.fillna(0).sum()) if len(pw) else 0.0
        rows.append(dict(woche=a, soll_tss=round(soll), ist_tss=round(ist), erfuellung=(ist / soll if soll else np.nan),
                         soll_h=round(float(pw.duration_min.fillna(0).sum()) / 60, 1) if len(pw) else 0.0, ist_h=round(float(wk.duration_s.sum()) / 3600, 1) if len(wk) else 0.0,
                         soll_n=len(pw), ist_n=len(wk), zukunft=a > today))
    return pd.DataFrame(rows)


def session_compliance(days: int = 28, today: date | None = None) -> pd.DataFrame:
    """Geplante Einheiten der letzten `days` Tage: absolviert (gleiche Sportart, ±1 Tag), ersetzt oder ausgefallen."""
    today = today or date.today()
    a = today - timedelta(days=days)
    pl = db.planned_df()
    pl = pl[(pl.date >= str(a)) & (pl.date < str(today))] if len(pl) else pl
    w = db.workouts_df(str(a - timedelta(days=1)), str(today))
    rows, used = [], set()
    for r in pl.sort_values("date").itertuples():
        sport = r.sport if r.sport in ("Running", "Cycling") else None
        d = date.fromisoformat(r.date)
        cand = w[(w.date >= str(d - timedelta(days=1))) & (w.date <= str(d + timedelta(days=1)))] if len(w) else w
        cand = cand[~cand.uid.isin(used)] if len(cand) else cand
        if sport:
            cand = cand[cand.sport == sport]
        if len(cand):
            c = cand.iloc[(pd.to_datetime(cand.date) - pd.Timestamp(d)).abs().argsort()].iloc[0]
            used.add(c.uid)
            rel = float(c.tss or 0) / r.tss if r.tss and r.tss == r.tss and r.tss > 0 else np.nan
            rows.append(dict(Datum=r.date, Plan=r.name, Plan_TSS=r.tss, Ist=c["name"], Ist_TSS=round(float(c.tss or 0)),
                             Erfüllung=rel, Status="absolviert" if np.isnan(rel) or 0.75 <= rel <= 1.25 else "abweichend"))
        else:
            rows.append(dict(Datum=r.date, Plan=r.name, Plan_TSS=r.tss, Ist="–", Ist_TSS=0, Erfüllung=0.0, Status="ausgefallen"))
    return pd.DataFrame(rows)


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


# ------------------------------------------------------------------ Export
def plan_csv(from_day: str | None = None) -> str:
    df = db.plan_items_df()
    if len(df) and from_day:
        df = df[df.date >= from_day]
    cols = ["date", "title", "sport", "duration_min", "tss", "note"]
    return (df[cols] if len(df) else pd.DataFrame(columns=cols)).rename(
        columns=dict(date="Datum", title="Einheit", sport="Sportart", duration_min="Dauer_min", tss="Plan_TSS", note="Hinweise")).to_csv(index=False)


def plan_ics(athlete_name: str, from_day: str | None = None) -> str:
    """Kalenderdatei (.ics) mit ganztägigen Terminen – der Athlet kann den Plan in Kalender-Apps importieren."""
    df = db.plan_items_df()
    if len(df) and from_day:
        df = df[df.date >= from_day]
    esc = lambda t: str(t or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//WKO Lokal//Trainingsplan//DE", "CALSCALE:GREGORIAN"]
    for r in df.itertuples():
        d = date.fromisoformat(r.date)
        dur = f"{int(r.duration_min)} min" if r.duration_min == r.duration_min and r.duration_min else ""
        tss = f"TSS {r.tss:.0f}" if r.tss == r.tss and r.tss is not None else "TSS offen"
        lines += ["BEGIN:VEVENT", f"UID:{r.uid}@wkolokal", f"DTSTAMP:{datetime.now():%Y%m%dT%H%M%S}",
                  f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}",
                  f"SUMMARY:{esc(r.title)} ({dur}, {tss})".replace(" (, ", " ("), f"DESCRIPTION:{esc(r.note)}", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def copy_plan(src_slug: str, dst_slug: str, shift_days: int = 0, from_day: str | None = None) -> int:
    """Planeinträge (Vorlage) von einem Athleten zum anderen kopieren, Datum um `shift_days` verschoben; bestehende Einträge des Ziels bleiben."""
    from . import planner
    with config.athlete(src_slug):
        items = [i for i in planner.items_for_component() if not from_day or i["date"] >= from_day]
    for i in items:
        i["date"] = str(date.fromisoformat(i["date"]) + timedelta(days=shift_days))
        i["uid"] = "cp" + re.sub(r"[^A-Za-z0-9]", "", f"{i['uid']}{shift_days}")[:36]
    with config.athlete(dst_slug):
        existing = planner.items_for_component()
        have = {i["uid"] for i in existing}
        planner.save(existing + [i for i in items if i["uid"] not in have])
    return len(items)


def report_html(slug: str, weeks: int = 8, today: date | None = None) -> str:
    """Eigenständige HTML-Datei (druckbar/als PDF speicherbar) mit Stand, Wochenlast, Plan der nächsten 14 Tage und Trainer-Notizen."""
    today = today or date.today()
    sm = summary(slug, today)
    e = html.escape
    with config.athlete(slug):
        comp = weekly_compliance(weeks, today)
        pl = db.plan_items_df()
        pl = pl[(pl.date >= str(today)) & (pl.date <= str(today + timedelta(days=14)))] if len(pl) else pl
        notes = db.notes_df()
        s = db.get_settings()
        rc = db.races_df()
    f = lambda v, p="{:.0f}": (p.format(v) if v is not None and v == v else "–")
    rows = "".join(f"<tr><td>{r.woche:%d.%m.}</td><td>{r.soll_tss}</td><td>{r.ist_tss}</td><td>{f(r.erfuellung * 100 if r.erfuellung == r.erfuellung else None)} %</td>"
                   f"<td>{r.ist_h}</td></tr>" for r in comp.itertuples() if not r.zukunft)
    plan = "".join(f"<tr><td>{r.date}</td><td>{e(str(r.title))}</td><td>{f(r.duration_min)} min</td><td>{f(r.tss)}</td><td>{e(str(r.note or ''))[:240]}</td></tr>" for r in pl.itertuples())
    nt = "".join(f"<li><b>{e(str(r.date))}</b> [{e(str(r.category))}] {e(str(r.text))}</li>" for r in notes.head(8).itertuples()) if len(notes) else ""
    races = "".join(f"<li>{e(str(r.date))}: {e(str(r.priority))}-Rennen {e(str(r.name))}</li>" for r in rc[rc.date >= str(today)].head(5).itertuples()) if len(rc) else ""
    flags = "".join(f"<li>{e(x)}</li>" for x in sm["flags"])
    return f"""<!doctype html><html lang="de"><meta charset="utf-8"><title>Trainingsbericht {e(sm['name'])}</title>
<style>body{{font:14px/1.5 -apple-system,Segoe UI,sans-serif;max-width:820px;margin:24px auto;color:#222}}h1{{margin:0}}h2{{margin-top:28px;border-bottom:1px solid #ddd}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #eee;padding:4px 8px;text-align:left}}.k{{display:inline-block;margin:0 18px 8px 0}}.k b{{font-size:22px;display:block}}</style>
<h1>Trainingsbericht – {e(sm['name'])}</h1><div>Stand {today:%d.%m.%Y} · Ziel: {e(s.get('athlete_goal') or '–')}</div>
<h2>Aktueller Stand</h2>
<span class="k"><b>{f(sm['ctl'])}</b>Fitness (CTL)</span><span class="k"><b>{f(sm['atl'])}</b>Ermüdung (ATL)</span><span class="k"><b>{f(sm['tsb'], '{:+.0f}')}</b>Form (TSB)</span>
<span class="k"><b>{f(sm['tss7'])}</b>TSS letzte 7 Tage</span><span class="k"><b>{f(sm['days_since'])}</b>Tage seit letztem Training</span>
<h2>Hinweise</h2><ul>{flags}</ul>
<h2>Plan-Erfüllung (je Woche)</h2><table><tr><th>Woche ab</th><th>Soll TSS</th><th>Ist TSS</th><th>Erfüllung</th><th>Ist h</th></tr>{rows}</table>
<h2>Plan der nächsten 14 Tage</h2><table><tr><th>Datum</th><th>Einheit</th><th>Dauer</th><th>TSS</th><th>Hinweise</th></tr>{plan}</table>
{('<h2>Rennen</h2><ul>' + races + '</ul>') if races else ''}{('<h2>Trainer-Notizen</h2><ul>' + nt + '</ul>') if nt else ''}
<p style="color:#888;font-size:12px;margin-top:30px">Automatisch erstellt (WKO Lokal). Kennzahlen sind Modellwerte; Hinweise sind Praxisregeln und ersetzen keine Beratung durch den Trainer.</p></html>"""
