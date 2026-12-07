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


# ------------------------------------------------------------------ Makrozyklen → konkreter Wochenplan (Bibliothekseinheiten)
# Bausteine je Sportart (Bibliotheks-Nummern). z3 = Schwellen-/Tempoeinheit, z4 = kurze harte Intervalle, sprint = Hügel-/Antritts-Sprints.
APP_HARD = dict(U=0, B=1, I=2, S=2, T=1, R=0, G=0)    # bisherige App-Regel: bis ca. 2 harte Einheiten/Woche (Q4, Q6)
UNITS_FOR = {
    "Running": dict(easy=2, steady=1, long=5, long2=4, z3=10, z4=17, sprint=31, activation=9, recovery=2),
    "Cycling": dict(easy=37, steady=36, long=35, long2=34, z3=41, z4=43, sprint=39, activation=37, recovery=37),
}
BREAK_FACTOR = {"kein Bruch (100 %)": 1.0, "≤ 2 Wochen Pause / Sportartwechsel (80 %)": 0.8, "> 4 Wochen Pause (50 %)": 0.5}


def plan_weeks(macros, start: date, v0_h: float, peak_h: float, break_factor: float = 1.0) -> list[dict]:
    """Wochen mit Typ und Soll-Umfang (h) über alle Makrozyklen ab `start` (Montag). Buch: ≤ ~8–10 %/Woche, R-Woche ≈ −50 %, Taper-Verlauf."""
    if macros is None or len(macros) == 0:
        return []
    last = max(_d(x) for x in macros.end)
    wk = max(monday(start), monday(min(_d(x) for x in macros.start)))
    out, build, peak_seen = [], v0_h * break_factor, v0_h * break_factor
    first = True
    while wk <= last:
        p = phase_on(macros, wk + timedelta(days=3)) or phase_on(macros, wk)
        if p is None:
            wk += timedelta(weeks=1)
            continue
        k, t = p["phase"], week_type(macros, wk + timedelta(days=3)) or "B"
        n_left = (monday(_d(p["end"])) - wk).days // 7
        if first:
            v, first = build, False
        elif t == "R":
            v = 0.5 * peak_seen if k != "recovery" else 0.4 * peak_seen
        elif t in ("T",):
            v = (0.7 if n_left >= 1 else 0.6) * peak_seen
        elif t == "G":
            v = 0.5 * peak_seen
        elif k == "competition":
            v = 0.7 * peak_seen
        elif k == "specific":
            v = min(peak_seen, peak_h)
        else:
            step = 1.07 if k == "transition" else 1.08
            v = min(build * step, peak_h)
        if t not in ("R", "T", "G") and k not in ("recovery", "competition"):
            build = v
            peak_seen = max(peak_seen, v) if k != "transition" else max(peak_seen, v)
        out.append(dict(woche=wk, phase=k, typ=t, h=round(v, 2), name=p["name"], idx=(wk - monday(_d(p["start"]))).days // 7))
        wk += timedelta(weeks=1)
    return out


# Rotationen (Bibliotheks-Nummern). Quelle der Struktur: Buch (Wochentypen B/I/R/S/T/G, Einheitenkategorien); Einheiten aus der Bibliothek.
POOLS = {
    "Running": dict(long=[5, 4, 6], long_spec=[5, 28, 6, 4], eff=[7, 8], trail=3, downhill=29, z3=[10, 12, 16, 13, 18, 22], z3_light=[10, 11], z4=[17, 14, 15, 17]),
    "Cycling": dict(long=[35, 34, 35], long_spec=[35, 42, 34], eff=[36, 38], trail=37, downhill=40, z3=[41, 42, 45], z3_light=[41], z4=[43, 44, 43]),
}
STRIDES = "Steigerungsläufe: 6×15 s bis 8×30 s locker-schnell, je 2 min Trabpause (Buch: Pick-ups)"
SPRINTS = "Hügelsprints in den Lauf integrieren: 6×10 s am steilen Hang, volle Pause ≥ 2–3 min, +2 Wdh. pro Woche (Buch)"


def _pick(lst, i):
    return lst[i % len(lst)]


def _week_sessions(t: str, k: str, v_h: float, days: list[int], u: dict, long_event: bool, hard_cap: int, idx: int = 0, sport: str = "Running",
                   lib: dict | None = None) -> dict:
    """Einheiten einer Woche: sessions [{dow, unit, minutes|None, note}], rest = freie Tage für lockere Einheiten."""
    P = POOLS[sport]
    lib = lib or {}
    mins = v_h * 60
    days = sorted(days)
    if not days or mins < 20:
        return dict(sessions=[], rest=[], used=0)
    sat = 5 if 5 in days else days[-1]
    sun = 6 if 6 in days and 6 != sat else None
    sess: list[dict] = []
    used = {sat}

    def put(dow, unit, minutes=None, note=""):
        sess.append(dict(dow=dow, unit=unit, minutes=minutes, note=note))

    long_share = 0.30 if len(days) >= 5 else 0.35 if len(days) == 4 else 0.40
    if t == "S" and long_event and sun is not None:
        put(sat, _pick(P["long_spec"], idx), mins * 0.40, "Back-to-back, Tag 1 (zusammen 60–80 % des Wochenumfangs), Gelände wie im Rennen")
        put(sun, _pick(P["long_spec"], idx + 1), mins * 0.30, "Back-to-back, Tag 2 – müde Beine, Verpflegung üben")
        used.add(sun)
    elif t == "T":
        put(sat, P["long"][0], mins * 0.50, "Taper: lange Einheit ≈ 50 % des (reduzierten) Wochenumfangs")
    elif t == "G":
        put(sat, u["activation"], None, "Rennwoche: kurz aktivieren, nichts Neues")
    elif t == "R":
        put(sat, P["long"][0], mins * 0.40, "Entlastungswoche: lange Einheit spät in der Woche, ca. 40 %")
    elif t == "U":
        put(sat, P["long"][0], mins * 0.25, "Übergang: eine lange Einheit ≈ 25 % des Wochenumfangs, locker")
    else:
        put(sat, _pick(P["long"], idx), mins * long_share, f"Lange Einheit ≈ {long_share * 100:.0f} % des Wochenumfangs (Wechsel Straße/Trail/Hike)")
    cand = [d for d in days if d not in used]

    def spot(pool, placed):
        others = list(used) + placed
        return max(pool, key=lambda x: min([abs(x - y) for y in others] or [9]))

    quality: list[tuple[int, str]] = []
    if t == "I" and hard_cap >= 1:
        quality.append((_pick(P["z3"], idx), "Zone 3 (Buch: Einstieg ≈ 5 % des Wochenumfangs, danach höchstens +10 %/Woche; Beine nach 48 h wieder frisch?)"))
        if hard_cap >= 2:
            quality.append((_pick(P["z3_light"], idx), "zweite, kürzere Zone-3-Einheit (nur bei LT-Lücke ≤ 10 % bzw. App-Regel)"))
    elif t == "S" and hard_cap >= 1:
        quality.append((_pick(P["z4"], idx), "Zone 4 (≥ 72 h Abstand zu den Langeinheiten, Studien: Intensität hält die Spezifik)"))
        if not long_event and hard_cap >= 2:
            quality.append((_pick(P["z4"], idx + 1), "zweite Zone-4-Einheit (kurze Rennen)"))
    elif t == "T" and hard_cap >= 1:
        quality.append((P["z3_light"][0], "Taper: Intensität beibehalten, Umfang kürzen (Meta-Analyse Q36); Buch: Intensitätsumfang ≈ −30 %/Woche"))
    elif t == "B" and hard_cap >= 1 and idx >= 2:
        quality.append((P["z3_light"][0], "Sub-Schwelle (App-Regel: bis zu 1 Qualitätseinheit schon in der Basis)"))
    placed: list[int] = []
    for unit, note in quality:
        pool = [d for d in cand if d not in placed]
        if not pool:
            break
        d = spot(pool, placed)
        placed.append(d); put(d, unit, None, note)

    # aerobe Abwechslung (Buch: nicht nur „leicht“): Effizienzlauf, Trail/Bergab-Pick-ups
    aero = []
    if t in ("B", "I", "S", "U"):
        if t != "U":
            aero.append((_pick(P["eff"], idx), "Aerober Effizienzlauf: Pace-HF-Verhältnis beobachten (Fortschritts-Check)"))
        if t in ("B", "I") and idx % 2 == 0:
            aero.append((P["downhill"], "Bergab-Technik und schnelle Bergab-Pick-ups (Buch: in zwei Läufen pro Woche)"))
        elif t == "U" or idx % 2 == 1:
            aero.append((P["trail"], "Trail im Gelände, locker – Bindegewebe und Technik"))
    for unit, note in aero:
        pool = [d for d in cand if d not in placed and d not in [x["dow"] for x in sess]]
        if len(pool) <= 1:               # mindestens ein Tag für lockere/Erholungseinheit lassen
            break
        d = spot([x for x in pool if not any(abs(x - y) == 1 and y in placed for y in [x])] or pool, placed)
        dur = lib.get(unit, {}).get("duration", 60)
        put(d, unit, max(40, min(dur, 0.28 * mins)), note)
        placed.append(d)
    rest = [d for d in cand if d not in [x["dow"] for x in sess]]
    if t == "G":
        rest = rest[:2]
    return dict(sessions=sess, rest=rest, used=sum((x["minutes"] or 0) for x in sess))


def build_items(weeks: list[dict], sport: str, days: list[int], long_event: bool, lt1: float | None, lt2: float | None, macros,
                lib: dict[int, dict], mode: str = "buch") -> list[dict]:
    """Planeinträge (für planner.normalise) aus den Wochen. Feste Intervall-/Sprinteinheiten behalten ihre Bibliotheksdauer."""
    import re
    u = UNITS_FOR[sport]
    items: list[dict] = []
    for w in weeks:
        k, t, mon = w["phase"], w["typ"], w["woche"]
        hard_cap = max_hard_per_week(macros, mon + timedelta(days=2), lt1, lt2) if mode == "buch" else APP_HARD.get(t, 1)
        ws = _week_sessions(t, k, w["h"], days, u, long_event, hard_cap, w.get("idx", 0), sport, lib)
        if not ws:
            continue
        sess, rest = ws["sessions"], ws["rest"]
        fixed = sum(lib[s["unit"]]["duration"] for s in sess if s["minutes"] is None and s["unit"] in lib)
        used = sum(s["minutes"] or 0 for s in sess)
        left = max(w["h"] * 60 - fixed - used, 0)
        if rest:
            longmin = max([x["minutes"] or 0 for x in sess] + [0])
            cap = 40 if t == "G" else min(75, 0.6 * longmin) if t in ("R", "T") else max(60, 0.65 * longmin)   # lockere Einheiten bleiben deutlich kürzer als die lange
            per = min(left / len(rest), cap)
            while rest and per < 30 and len(rest) > 1:                       # lieber weniger, aber sinnvoll lange Einheiten
                rest = rest[:-1]; per = min(left / len(rest), cap)
            for j, d in enumerate(rest):
                kind = "recovery" if (t in ("R", "T", "G") or j % 2 == 1) else "easy"
                sess.append(dict(dow=d, unit=u[kind], minutes=max(20, round(per / 5) * 5),
                                 note="Locker; Erholungseinheit: danach besser fühlen als vorher" if kind == "recovery" else "Zone 1 (bei großer LT-Lücke Zone 2)"))
            if t in ("B", "I", "S") and sport == "Running":
                easy = [x for x in sess if x["unit"] == u["easy"] and x["dow"] in rest]
                if easy:
                    easy[0]["note"] += " · " + (SPRINTS if t in ("I", "S") else STRIDES)
        label = f"{w['typ']}-Woche · {phase_label(k)} · Soll {w['h']:.1f} h"
        for i, s in enumerate(sorted(sess, key=lambda x: x["dow"])):
            lb = lib.get(s["unit"])
            if not lb:
                continue
            day = mon + timedelta(days=s["dow"])
            note = s["note"] + (" · " + label if i == 0 else "")
            if i == 0:
                note += " · Kraft: " + GUIDE[k]["strength"]
            dur = float(s["minutes"]) if s["minutes"] else float(lb["duration"])
            uid = re.sub(r"[^A-Za-z0-9]", "", f"mc{day:%y%m%d}{s['unit']}")
            items.append(dict(uid=uid, date=str(day), lib_id=s["unit"], title=lb["title"], sport=lb["sport"], duration=round(dur), note=note))
    return items
