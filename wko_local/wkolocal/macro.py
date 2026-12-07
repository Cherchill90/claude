"""Makrozyklen (Saisonphasen) und Regel-Abgleich mit „Training for the Uphill Athlete“ (Steve House, Scott Johnston, Kílian Jornet; 2019).

WICHTIG zur Einordnung: Das Buch ist Trainerpraxis/Expertenmeinung (Quellen im Buch teils Beobachtungsdaten, z. B. Seiler). Die App-Regeln
aus der Literaturrecherche (Q-Nummern) sind teils Studien. Deshalb kennzeichnet die App alles, was hier aus dem Buch kommt, mit 📖 und lässt
Dich je Regel entscheiden (`RULES`, Entscheidung in den Einstellungen gespeichert). Texte sind sinngemäß zusammengefasst, keine Zitate.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta

BOOK = "Buch"          # Marker in Begründungstexten → „📖“

# ------------------------------------------------------------------ Phasen (Buch Kap. 4, 9–13)
PHASES: dict[str, dict] = {
    "transition": dict(label="Übergang", short="U", color="#8aa4c8", weeks=(2, 8), week_types="B-leicht",
                       what="Vorbereitung auf die Grundlagenphase: nach Pause, bei Neueinstieg oder Sportartwechsel. Rein allgemeine Kondition."),
    "base": dict(label="Grundlage", short="B", color="#2f6fba", weeks=(8, 30), week_types="B, R",
                 what="Kernphase: Arbeitskapazität und Ermüdungswiderstand aufbauen. Viel lockerer Umfang, noch wenig Intensität."),
    "intensity": dict(label="Grundlage + Intensität", short="I", color="#e08a1e", weeks=(4, 10), week_types="I, R",
                      what="Wie Grundlage, zusätzlich Zone-3-Einheiten (später Zone 4). Intensität ergänzt den Umfang, ersetzt ihn nicht."),
    "specific": dict(label="Spezifik", short="S", color="#c4452d", weeks=(2, 4), week_types="S",
                     what="Wettkampfnahe Reize: für Ultras Back-to-back-Langeinheiten, für kurze Rennen mehr Zone-4-Intervalle."),
    "taper": dict(label="Taper", short="T", color="#2e9e6a", weeks=(1, 3), week_types="T, G",
                  what="Umfang senken, Frische aufbauen. Keine neuen Experimente mehr."),
    "competition": dict(label="Wettkampf", short="W", color="#a23b8f", weeks=(1, 20), week_types="G, R",
                        what="Rennen nutzen die Kapazität. Zwischen Rennen: Erholung und, wenn Platz ist, kurze Wiederaufbau-Blöcke."),
    "recovery": dict(label="Erholung nach Rennen", short="E", color="#7d8a99", weeks=(1, 8), week_types="R",
                     what="Nach einem A-Rennen: gezielt entlasten. Nicht trainieren, um Fitness zu „halten“."),
}
PHASE_ORDER = list(PHASES)


def phase_label(k: str) -> str:
    return PHASES.get(k, {}).get("label", k)


# Wochenrichtwerte je Phase (Buch). hard = Obergrenze harter (Zone 3+) Einheiten pro Woche für die Empfehlung.
GUIDE: dict[str, dict] = {
    "transition": dict(
        hard=0, strength="1–2 allgemeine Kraft-Einheiten (Stufe nach Kraft-Assessment), Rumpf als Aufwärmen",
        volume=["Start nach > 4 Wochen Pause: ca. 50 % des Ø-Wochenumfangs des letzten Zyklus; nach ≤ 2 Wochen Pause (nur Sportartwechsel): ca. 80 %.",
                "Steigerung höchstens 7–10 % pro Woche; die ersten Wochen dürfen sich nicht anstrengend anfühlen.",
                "Eine lange Einheit pro Woche ≈ 25 % des Wochenumfangs, locker (Z1; Z2 nur bei großer Lücke zwischen aerober und anaerober Schwelle).",
                "Laufen nach längerer Laufpause: 4–6 Wochen langsam an tägliches Laufen heranführen (Sehnen/Bindegewebe).",
                "Letzte Woche der Phase als Entlastung (ca. −50 %)."],
        intensity="Keine Intensität: Zone 1–2 und Erholungs-Einheiten, auf den Füßen (Laufen/Gehen im Gelände)."),
    "base": dict(
        hard=0, strength="2 Einheiten/Woche (allgemein oder spezifisch, je nach Assessment); optional Hügelsprints 1×/Woche, wenn die allgemeine Kraft reicht",
        volume=["Lange Einheit 30–40 % des Wochenumfangs, Rest auf mindestens 4 weitere Einheiten verteilen; bei kleinem Umfang ist der Anteil der Langen höher.",
                "Wochenumfang höchstens ~10 % pro Woche steigern, nicht länger als 3 Wochen in Folge; nie Umfang und Intensität in derselben Woche steigern.",
                "Rhythmus 3 Aufbau- + 1 Entlastungswoche (bei Bedarf 2:1); Entlastungswoche −40 bis −60 % des Umfangs der größten Woche.",
                "Zone 2 sparsam: höchstens ~15 % des Wochenumfangs – außer bei großer Lücke zwischen aerober und anaerober Schwelle (dann fast alles in Z2)."],
        intensity="Kaum Intensität: Steigerungsläufe/Hügelsprints; Zone 3 erst, wenn die aerobe Basis passt (Lücke AeT–LT ≤ 10 %) bzw. in den letzten ~2 Monaten vor dem ersten Rennen."),
    "intensity": dict(
        hard=1, strength="1 Hügelsprint-/Bounding-Einheit + 2 Rumpf-Einheiten pro Woche",
        volume=["Aerober Umfang bleibt Hauptsache: Zone 3 darf den Z1-/Z2-Umfang um höchstens ~5 % drücken.",
                "Einstieg mit ca. 5 % des Wochenumfangs in Zone 3 (z. B. 3×7–8 min, Verhältnis Belastung:Pause 3:1 bis 4:1), danach höchstens +10 % pro Woche.",
                "Bei ≤ 10 % Lücke zwischen aerober und anaerober Schwelle bis zu 2 Zone-3-Einheiten pro Woche, sonst höchstens 1.",
                "Zone 4 erst, wenn Zone 3 ≈ 10 % des Wochenumfangs ausmacht und gut verträgliche; Einstieg mit ≤ 5 % des Wochenumfangs (z. B. 30/30er).",
                "Zone 2 reduzieren/weglassen, sobald Zone 3/4 beginnt – lockeren Umfang in Zone 1 sammeln."],
        intensity="Zone 3 (Einstieg), später Zone 4. Nach 48 h sollten die Beine wieder frisch sein, nach 72 h noch müde → nächste Einheit kürzen."),
    "specific": dict(
        hard=1, strength="1 Hügelsprint-/Bounding-Einheit + 2 Rumpf-Einheiten",
        volume=["Ultra/lange Rennen: Back-to-back-Langeinheiten, zusammen 60–80 % des Wochenumfangs.",
                "Kurze Rennen (VK/Skimo): Basis etwas reduzieren, zweite Zone-4-Einheit mit ≥ 72 h Abstand."],
        intensity="Ultra: Zone 3 streichen, nur eine Zone-4-Einheit ≥ 72 h von den Langeinheiten entfernt. Kurz: Zone 3 streichen, zwei Zone-4-Einheiten."),
    "taper": dict(
        hard=1, strength="1 Rumpf-Einheit/Woche; Hügelsprint-Umfang −30 % von Woche zu Woche",
        volume=["Lange Einheit ≈ 50 % des (reduzierten) Wochenumfangs; Umfang der Intensität ca. −30 % pro Woche.",
                "A-Rennen: deutlicherer Taper; B-Rennen: nur wenige leichtere Tage davor/danach; C-Rennen: einfach mittrainieren.",
                "Wer oft startet (z. B. Elite-Vielstarter), tapert kaum – sonst sinkt die Fitness über die Saison.",
                "Keine neuen Einheiten, um „noch schnell“ fitter zu werden."],
        intensity="Kurz, mit langen Pausen – nur Schärfung."),
    "competition": dict(
        hard=1, strength="1 Rumpf-Einheit; bei Lücken ≥ 3 Wochen zwischen Rennen wieder kurze Kraftblöcke",
        volume=["≥ 2 Wochen zwischen kurzen Rennen, 4–6 Wochen zwischen Ultras; dazwischen Erholung, danach ggf. Basis-Wiederaufbau.",
                "Bei 3 Wochen Abstand bleiben nach Erholung und Taper oft nur ~10 Tage echtes Training.",
                "Nicht zu viele A-Rennen: mehrere A-Ziele brauchen mehrere Wochen Basisphase dazwischen."],
        intensity="Rennen = harte Einheit. Dazwischen lockere Einheiten und kurze Schärfung."),
    "recovery": dict(
        hard=0, strength="Nur Rumpf/Mobilität",
        volume=["Nach A-Rennen bewusst entlasten (Dauer individuell; bei Ultras Wochen).", "Erholungs-Einheiten, andere Sportarten (Schwimmen, locker Rad)."],
        intensity="Keine."),
}


# ------------------------------------------------------------------ Datenzugriff / Hilfen
def _d(x) -> date:
    return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def phase_on(macros, day: date) -> dict | None:
    """Makrozyklus-Zeile, die `day` enthält (bei Überlappung die später beginnende)."""
    hit = None
    if macros is None or len(macros) == 0:
        return None
    for r in macros.itertuples():
        if _d(r.start) <= day <= _d(r.end):
            if hit is None or _d(r.start) >= _d(hit["start"]):
                hit = dict(id=r.id, name=r.name, phase=r.phase, start=r.start, end=r.end, goal=r.goal, notes=r.notes)
    return hit


def week_type(macros, day: date) -> str | None:
    """Wochentyp (B/I/R/S/T/G/U) nach Buch: 3:1-Rhythmus in Grundlage/Intensität, Entlastung am Ende langer Übergangsphasen."""
    p = phase_on(macros, day)
    if not p:
        return None
    k, s, e = p["phase"], _d(p["start"]), _d(p["end"])
    wk = (monday(day) - monday(s)).days // 7 + 1
    n = (monday(e) - monday(s)).days // 7 + 1
    if k == "transition":
        return "R" if n >= 6 and wk == n else "U"
    if k in ("base", "intensity"):
        return "R" if wk % 4 == 0 else PHASES[k]["short"]
    if k == "taper":
        return "G" if wk == n and n >= 2 else "T"
    if k == "competition":
        return "G"
    if k == "recovery":
        return "R"
    return PHASES[k]["short"]


def suggest(a_race: date, start: date, transition_weeks: int = 4, long_event: bool = True, race_name: str = "A-Rennen") -> tuple[list[dict], list[str]]:
    """Rückwärtsplanung vom A-Rennen: Taper 2 Wochen, Spezifik 3 (kurz 2), Intensität bis ~8 Wochen vor dem ersten Rennen, davor Grundlage, davor Übergang."""
    notes: list[str] = []
    race_wk = monday(a_race)
    taper_start = race_wk - timedelta(days=7)
    spec_w = 3 if long_event else 2
    spec_start = taper_start - timedelta(weeks=spec_w)
    int_start = max(monday(a_race) - timedelta(weeks=8) - timedelta(weeks=0), monday(start))
    int_start = min(int_start, spec_start)
    t_start = monday(start)
    t_end = t_start + timedelta(weeks=transition_weeks) - timedelta(days=1)
    rows = []
    total = (race_wk - t_start).days // 7
    if total < transition_weeks + 8 + spec_w + 2:
        notes.append(f"Nur {total} Wochen bis zum Rennen: laut Buch braucht ein A-Ziel mehrere Monate; die Phasen werden verkürzt, die Basis leidet zuerst.")
    if t_end >= int_start - timedelta(weeks=1):
        transition_weeks = max(0, (int_start - t_start).days // 7 - 2)
        t_end = t_start + timedelta(weeks=transition_weeks) - timedelta(days=1)
    if transition_weeks >= 1:
        rows.append(dict(name="Übergang", phase="transition", start=str(t_start), end=str(t_end)))
    base_start = t_end + timedelta(days=1) if transition_weeks >= 1 else t_start
    if int_start > base_start:
        rows.append(dict(name="Grundlage", phase="base", start=str(base_start), end=str(int_start - timedelta(days=1))))
    else:
        int_start = base_start
    rows.append(dict(name="Grundlage + Intensität", phase="intensity", start=str(int_start), end=str(spec_start - timedelta(days=1))))
    rows.append(dict(name="Spezifik", phase="specific", start=str(spec_start), end=str(taper_start - timedelta(days=1))))
    rows.append(dict(name="Taper", phase="taper", start=str(taper_start), end=str(race_wk + timedelta(days=6)), goal=race_name))
    return [r for r in rows if _d(r["start"]) <= _d(r["end"])], notes


# ------------------------------------------------------------------ Regeln: App vs. Buch
@dataclass
class Rule:
    id: str
    title: str
    app: str            # bisherige App-Regel inkl. Evidenz
    book: str           # Buch-Regel (sinngemäß)
    verdict: str        # Widerspruch | Teilweise | Übereinstimmung | Ergänzung
    effect: str         # wo die Entscheidung wirkt
    wired: bool = True
    options: tuple = ("app", "buch")


RULES: list[Rule] = [
    Rule("weekly_increase", "Wöchentliche Umfangssteigerung",
         "Keine Wochengrenze. Ein RCT mit 532 Einsteigern fand keinen Verletzungsschutz durch eine 10-%-Regel [Q38].",
         "Umfang (Zeit/Distanz/Höhenmeter) höchstens ~10 % pro Woche steigern, nicht länger als 3 Wochen am Stück, nicht Umfang und Intensität in derselben Woche. Nach Entlastungswoche darf der Sprung größer sein. (Trainerpraxis)",
         "Widerspruch", "Laufauswertung: zusätzliche Prüfung der Wochensteigerung."),
    Rule("long_run_cap", "Obergrenze für den nächsten langen Lauf",
         "Nächster Lauf höchstens +10 % über dem längsten Lauf der letzten 30 Tage; darüber Warnung (Kohorte mit 5205 Läufern: höheres Verletzungsrisiko) [Q37].",
         "Kein Einzellauf-Deckel. Langer Lauf = 30–40 % des Wochenumfangs; vor Ultras Back-to-back-Langeinheiten (zusammen 60–80 %). Steigerung über den Wochenumfang steuern. (Trainerpraxis)",
         "Widerspruch", "Laufauswertung „Nächster Lauf höchstens“, Warnungen zu Steigerungen, Obergrenze in der Tagesempfehlung."),
    Rule("hard_quota", "Zahl harter Einheiten pro Woche",
         "Bis zu ca. 2 harte Einheiten in 7 Tagen (Tagesempfehlung); begründet mit Beobachtungsdaten zu erfolgreichen Ausdauersportlern [Q4, Q6].",
         "Phasenabhängig: Übergang/Grundlage keine, Intensitätsphase 1 (2 nur bei ≤ 10 % Lücke zwischen aerober und anaerober Schwelle), Spezifik/Taper/Wettkampf 1. Ohne Makrozyklus: vorsichtig 1. (Trainerpraxis)",
         "Widerspruch", "Tagesempfehlung (Dashboard): Obergrenze harter Einheiten richtet sich nach der aktuellen Makrozyklus-Phase."),
    Rule("taper", "Taper vor dem Rennen",
         "2 Wochen, Umfang exponentiell −41…60 %, Intensität UND Häufigkeit unverändert [Q36, Meta-Analyse]. Taper für A- und B-Rennen.",
         "Taper individuell; A-Rennen deutlich, B-Rennen nur wenige leichte Tage, C-Rennen kein Taper. Umfang der Intensität ca. −30 % pro Woche, kurz mit langen Pausen. Wer sehr oft startet, tapert kaum. (Trainerpraxis)",
         "Teilweise", "Taper-Tabelle (Laufauswertung): Intensitätsangabe und ob auch B-Rennen einen Taper bekommen."),
    Rule("distribution", "Intensitätsverteilung",
         "Beschreibend: Anteil Z1/Z2/Z3 der Laufzeit; „ein belegter Sollwert existiert nicht“ [Q6].",
         "Etwa 80–85 % des Umfangs unterhalb der aeroben Schwelle (Seiler, Beobachtung an Eliten); Zone 3 insgesamt ≲ 10 % des Jahresumfangs; Zone 4 + 5 klein. (Trainerpraxis, beruft sich auf Beobachtungsdaten)",
         "Teilweise", "Laufauswertung: Verteilung wird zusätzlich mit dem Buch-Richtwert verglichen."),
    Rule("spread_test", "10-%-Test (Lücke aerobe ↔ anaerobe Schwelle)",
         "Nicht vorhanden. Die App unterscheidet Grundlage/Intensität nicht nach der Schwellenlücke.",
         "Ist die Lücke zwischen aerober Schwelle (AeT ≈ LT1-HF) und LT (LT2-HF) > 10 %, zuerst Basis aufbauen; erst ≤ 10 % lohnt mehr Zone-3-Arbeit. (Trainerpraxis)",
         "Ergänzung", "Laufauswertung: Prüfung mit Deinen LT1/LT2-Herzfrequenzen; Intensitätsquote in der Tagesempfehlung."),
    Rule("zone_model", "Zonenmodell",
         "3 Zonen (Seiler): Z1 bis LT1, Z2 zwischen LT1 und LT2, Z3 über LT2.",
         "5 Zonen + Erholungszone. Obergrenze Z1 ≈ 10 % unter der aeroben Schwelle, Z2 bis AeT, Z3 bis zur anaeroben Schwelle (LT), Z4 darüber, Z5 maximal. Erholungsläufe ≥ 20 % unter der Z1-Obergrenze. "
         "Vorsicht beim Vergleichen: Die „Z2“ der App (LT1–LT2) entspricht in etwa Z3 des Buchs. (Trainerpraxis)",
         "Teilweise", "Nur Hinweis (keine Änderung der Berechnung).", wired=False, options=("app",)),
    Rule("recovery_week", "Entlastungswoche",
         "Kein fester Rhythmus in den Auswertungen; der Aufbauplan nutzt jede 4. Woche mit 60 % Last (−40 %).",
         "3 Aufbau- + 1 Entlastungswoche (bei Bedarf 2:1); Entlastungswoche −40 bis −60 % (ca. −50 %); nach bewusstem Overreaching bis −70 %. (Trainerpraxis)",
         "Übereinstimmung", "–", wired=False, options=("app",)),
    Rule("strength", "Krafttraining",
         "Schwere Kraft + Plyometrie 1–2×/Woche (Evidenz aus Reviews/RCT, Laufökonomie) [siehe Quellen]; Dosis nach Erfahrung und Wochenlast.",
         "Kraft hat nur unterstützende Rolle; Fokus Muskelausdauer/Hügelsprints. Grundlage 2×/Woche, Intensitäts-/Spezifikphase 1 Hügelsprint + 2 Rumpf, Entlastung/Taper 1 Rumpf. Wenige Gym-Stunden. (Trainerpraxis)",
         "Teilweise", "Makrozyklen-Ansicht zeigt die Buch-Dosis je Phase; die Kraft-Empfehlung im Dashboard bleibt unverändert.", wired=False, options=("app",)),
    Rule("races", "Rennen in der Saison",
         "A-Ziel: Form am Renntag +5…+25 (Prognose); alle Rennen gleich behandelt, B-Rennen mit Taper.",
         "A/B/C-Rangfolge: C-Rennen nur als Trainingseinheit; B-Rennen mit kleiner Entlastung; zwischen A-Rennen mehrere Wochen Basis; 2 Wochen zwischen kurzen, 4–6 Wochen zwischen Ultra-Rennen. (Trainerpraxis)",
         "Teilweise", "Makrozyklen-Ansicht: Warnungen bei zu dichten A-/Ultra-Rennen.", wired=False, options=("app",)),
]
RULES_BY_ID = {r.id: r for r in RULES}


def decisions() -> dict[str, str]:
    try:
        from . import db
        d = json.loads(db.get_settings().get("rule_decisions") or "{}")
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def decision(rule_id: str) -> str:
    """„app“ (bisherige Regel, Standard) oder „buch“."""
    v = decisions().get(rule_id, "app")
    r = RULES_BY_ID.get(rule_id)
    return v if r and v in r.options else "app"


def save_decisions(d: dict[str, str]) -> None:
    from . import db
    db.set_setting("rule_decisions", json.dumps(d))


def spread_pct(lt1: float | None, lt2: float | None) -> float | None:
    """Lücke zwischen aerober und anaerober Schwelle nach Buch: höhere HF / niedrigere HF − 1."""
    if lt1 and lt2 and lt1 > 0 and lt2 > lt1:
        return (lt2 / lt1 - 1) * 100
    return None


def max_hard_per_week(macros, day: date, lt1: float | None = None, lt2: float | None = None) -> int:
    """Obergrenze harter Einheiten pro Woche nach Buch für `day`."""
    p = phase_on(macros, day)
    if p is None:
        return 1
    k = p["phase"]
    wt = week_type(macros, day)
    if wt == "R":
        return 0
    if k == "intensity":
        sp = spread_pct(lt1, lt2)
        return 2 if sp is not None and sp <= 10 else 1
    return GUIDE[k]["hard"]


def check_weekly_increase(volumes: list[tuple[date, float]]) -> list[str]:
    """Buch-Prüfung: Steigerung > 10 % (nach einer Entlastungswoche erlaubt) und > 3 Steigerungswochen in Folge. volumes: (Wochenstart, Stunden)."""
    msgs, run_up = [], 0
    vals = [v for _, v in volumes]
    for i in range(1, len(volumes)):
        wk, v, prev = volumes[i][0], volumes[i][1], vals[i - 1]
        if prev <= 0:
            continue
        ch = (v / prev - 1) * 100
        after_rest = i >= 2 and vals[i - 2] > 0 and prev < 0.75 * vals[i - 2]       # Vorwoche war Entlastung
        if ch > 10 and not after_rest:
            msgs.append(f"Woche ab {wk:%d.%m.}: {ch:+.0f} % gegenüber der Vorwoche ({prev:.1f} → {v:.1f} h)")
        run_up = run_up + 1 if ch > 2 and not after_rest else 0
        if run_up == 4:
            msgs.append(f"Woche ab {wk:%d.%m.}: 4. Steigerungswoche in Folge – laut Buch spätestens jetzt eine Entlastungswoche.")
    return msgs
