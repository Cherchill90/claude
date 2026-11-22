"""Planungskalender: Streamlit-Komponente (Drag & Drop) und Speicherlogik."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import streamlit.components.v1 as components

from . import db, library

_COMPONENT = components.declare_component("wk_planner", path=str(Path(__file__).parent / "planner_component"))


def full_library() -> list[dict]:
    """Bibliothek aus den festen Bausteinen plus eigenen Einheiten."""
    custom = []
    for r in db.custom_library_df().itertuples():
        tss = float(r.tss) if r.tss is not None and r.tss == r.tss else None
        c = library.custom_unit(int(r.id), r.title, r.sport, int(r.duration_min), (tss / r.duration_min * 60) if tss else None, r.note or "")
        c.update(tss=tss, tss_open=tss is None, rate_stated=None)
        custom.append(c)
    return [*library.LIBRARY_JSON, *custom]


def lib_index() -> dict[int, dict]:
    return {d["id"]: d for d in full_library()}


def items_for_component() -> list[dict]:
    df = db.plan_items_df()
    out = []
    for r in df.itertuples():
        out.append(dict(uid=r.uid, date=r.date, lib_id=None if r.lib_id != r.lib_id or r.lib_id is None else int(r.lib_id), title=r.title, sport=r.sport,
                        duration=float(r.duration_min) if r.duration_min == r.duration_min and r.duration_min is not None else 60.0,
                        rate=None if r.rate != r.rate else r.rate, tss_override=None if r.tss_override != r.tss_override else r.tss_override,
                        iv=r.iv if isinstance(r.iv, dict) else None, note=r.note or ""))
    return out


def _num(v, lo, hi):
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return min(max(x, lo), hi)


def normalise(items: list[dict], lib: dict[int, dict] | None = None) -> list[dict]:
    """Eingaben aus der Oberfläche prüfen und TSS/Dauer serverseitig (autoritativ) berechnen."""
    lib = lib if lib is not None else lib_index()
    out, seen = [], set()
    for it in items or []:
        try:
            day = date.fromisoformat(str(it["date"]))
        except (KeyError, ValueError):
            continue
        uid = re.sub(r"[^A-Za-z0-9_-]", "", str(it.get("uid", "")))[:40]
        if not uid or uid in seen:
            continue
        seen.add(uid)
        lib_id = it.get("lib_id")
        lib_id = int(lib_id) if lib_id is not None and int(lib_id) in lib else None
        iv = it.get("iv")
        if isinstance(iv, dict):
            iv = dict(on=True, warm=_num(iv.get("warm"), 0, 120) or 0, cool=_num(iv.get("cool"), 0, 120) or 0, reps=int(_num(iv.get("reps"), 0, 60) or 0),
                      work_s=_num(iv.get("work_s"), 0, 3600) or 0, rest_s=_num(iv.get("rest_s"), 0, 1800) or 0)
        else:
            iv = None
        rec = dict(uid=uid, date=str(day), lib_id=lib_id, title=str(it.get("title") or (lib[lib_id]["title"] if lib_id else "Training"))[:200],
                   sport=it.get("sport") if it.get("sport") in ("Running", "Cycling") else "Running",
                   duration=_num(it.get("duration"), 1, 900) or 60.0, rate=_num(it.get("rate"), 0, 300), tss_override=_num(it.get("tss_override"), 0, 900),
                   iv=iv, note=str(it.get("note") or "")[:1000])
        c = library.compute(rec, lib)
        rec["duration_min"] = round(c["duration"], 1)
        rec["tss"] = None if c["tss"] is None else round(c["tss"], 1)
        out.append(rec)
    return out


def save(items: list[dict]) -> int:
    return db.save_plan_items(normalise(items))


def render(items, actual, races, colors, today, token, fuel_defs, key="planner"):
    return _COMPONENT(library=full_library(), items=items, actual=actual, races=races, colors=colors, today=today, token=token, fuel_defs=fuel_defs,
                      key=key, default=None)
