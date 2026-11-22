"""Trainingseinheiten-Bibliothek (Bausteine) und TSS-Berechnung für den Planungskalender.

Alle Angaben stammen aus den Kalenderdaten des Nutzers. Markierungen wie [Certain]/[Likely]/[Guessing] stehen im
Originaltext und bleiben unverändert erhalten. Plan-TSS offen (Nr. 21, 46) wird NICHT ergänzt, sondern als offen gemeldet.

TSS-Modell: TSS = Dauer × Rate, Rate = Plan-TSS / Plan-Dauer der Einheit (Plan-TSS/h). Die Staffelungen aus den Angaben
(Nr. 4: 90 min = 60 … 210 min = 140 TSS; Nr. 6: 180 = 120 … 270 = 180) liegen exakt auf 40 TSS/h und sind damit abgedeckt.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict

SPORT_DE = {"Running": "Laufen", "Cycling": "Radfahren"}
GROUPS = {"A": "Grundlage Laufen", "B": "Schwelle & Intensität Laufen", "C": "Rad"}
FUEL_CODES = ["V-Basis", "V-Lang", "V-Intensiv", "V-Sprint", "V-Rad"]


@dataclass
class Unit:
    no: int
    group: str
    sport: str                 # Running | Cycling
    title: str
    duration: int              # min
    rate_stated: float | None  # Plan-TSS/h laut Kalender
    tss: float | None          # Plan-TSS laut Kalender; None = offen
    rpe: str = ""
    terrain: str = ""
    fuel: str = ""
    execution: str = ""
    effect: str = ""
    hint: str = ""
    extra: str = ""            # Trittfrequenz, Ausrüstung …
    range_note: str = ""       # z. B. „üblich 90–210 min“
    staffel: dict[int, float] = field(default_factory=dict)

    @property
    def rate(self) -> float | None:
        """Plan-TSS pro Stunde, abgeleitet aus Plan-TSS und Plan-Dauer (liefert exakt den Kalender-TSS bei Plan-Dauer)."""
        return None if self.tss is None else self.tss / self.duration * 60

    @property
    def tss_open(self) -> bool:
        return self.tss is None

    def to_json(self) -> dict:
        d = asdict(self)
        d["rate"] = self.rate
        d["tss_open"] = self.tss_open
        d["sport_de"] = SPORT_DE[self.sport]
        d["group_name"] = GROUPS[self.group]
        d["staffel"] = {str(k): v for k, v in self.staffel.items()}
        return d


_U: dict[int, Unit] = {}


def _add(no, group, sport, title, dur, rate, tss, rpe="", terrain="", fuel="", ex="", effect="", hint="", extra="",
         range_note="", staffel=None, like: int | None = None, ex_mode="own", inh_effect=True) -> None:
    """ex_mode: own = nur eigener Text · append = eigener Text, danach Ausführung der Einheit `like` ·
    copy = Ausführung von `like`. Fehlende Felder (fuel/effect/terrain) werden von `like` übernommen."""
    p = _U.get(like) if like else None
    if p:
        fuel = fuel or p.fuel
        effect = effect or (p.effect if inh_effect else "")
        terrain = terrain or p.terrain
        if ex_mode == "copy" and not ex:
            ex = p.execution
        elif ex_mode == "append":
            ex = f"{ex} Ansonsten wie Nr. {like}: {p.execution}"
    _U[no] = Unit(no, group, sport, title, dur, rate, tss, rpe, terrain, fuel, ex, effect, hint, extra, range_note, staffel or {})


R, C = "Running", "Cycling"

# ============================================================ A. Grundlage Laufen
_add(1, "A", R, "Dauerlauf (HR) - Grundlage #AerobicBase2", 60, 50, 50, "RPE 1–3", "flach, wellig", "V-Basis",
     "Locker und entspannt, Straße, Forstweg oder Trail, nicht zu steil. Jederzeit unterhaltsam sprechen können. Herzfrequenz nach dem Start langsam ansteigen "
     "lassen, im mittleren Bereich einpendeln, Obergrenze nur kurz ausreizen. Bei Bedarf gehen. Bei Müdigkeit lieber unter der Vorgabe laufen.",
     "Fettstoffwechsel und aerobe Basis. Zu hohe Intensität blockiert den Fettstoffwechsel und ermüdet für die nächste harte Einheit.")
_add(2, "A", R, "Leichter Dauerlauf (HR) - Grundlage #AerobicBase1", 60, 40, 40, "RPE 1–2", "Straße, Forstweg oder Trail, nicht zu steil",
     "Vorher wie V-Basis. Während: bis 90 min nichts, danach 25–40 g KH/h. Nachher wie V-Basis.",
     "Noch lockerer als der Dauerlauf, gleichmäßiges ruhiges Tempo ohne Variationen. Im steilen Gelände gehen. Fällt das Einhalten der Vorgaben im Laufschritt "
     "schwer, die Einheit lieber auf dem Rad machen. Am Ende weder kaputt noch müde.",
     "[Likely] Regeneration mit Bewegung, aerobe Basis ohne Ermüdung.")
_add(3, "A", R, "Dauerlauf im Trail (HR) - Grundlage #AerobicBase2", 75, 40, 50, "RPE 1–3", "flach, wellig", "V-Basis",
     "Wie Dauerlauf, aber im welligen bis hügeligen, größtenteils laufbaren Trail ohne lange oder steile Anstiege. Kurze Hike-Passagen sind erlaubt. Längere "
     "Asphaltabschnitte vermeiden.", "[Likely] Wie Dauerlauf plus Trail-Kraft und Koordination.", like=1, ex_mode="own")
_add(4, "A", R, "Langer Dauerlauf im Trail (HR) - Grundlage #AerobicBase2", 120, 40, 80, "RPE 1–4", "wellig, Trail",
     "V-Lang mit Während: 40–60 g KH/h (Riegel, Gels, Drops oder Kohlenhydratgetränke).",
     "Wie Trail-Dauerlauf, Herzfrequenz langsam ansteigen lassen, Obergrenze nur kurz ausreizen.",
     "[Likely] Aerobe Ausdauer, Fettstoffwechsel, Verpflegungstraining.", range_note="120 min (üblich 90–210 min)",
     staffel={90: 60, 105: 70, 120: 80, 150: 100, 180: 120, 210: 140})
_add(5, "A", R, "Langer Dauerlauf (HR) - Grundlage #AerobicBase2", 120, 40, 80, "RPE 1–4", "flach bis leicht wellig",
     "V-Lang mit Während: 40–60 g KH/h.", "Wie Nr. 4, aber auf gut laufbaren Wegen (Wald, Park, Feldwege).", "",
     "Plan-TSS in meinen Daten nicht hinterlegt, 40/h ist aus dem Ist-Wert abgeleitet [Likely].")
_add(6, "A", R, "Lauf/Hike Wechsel (HR) - Grundlage #AerobicBase2", 180, 40, 120, "RPE 1–4", "Trail",
     "V-Lang mit Während: 60–90 g KH/h.",
     "Steile Anstiege im Hike-Schritt, flache Abschnitte und Downhills locker laufen. Stöcke nutzen, wenn sie auch im Wettkampf gebraucht werden. Gut zum Test "
     "von Ausrüstung und Verpflegung. In flachem Gelände wenig sinnvoll.", "[Likely] Wettkampfspezifische Ausdauer im alpinen Trail.",
     staffel={180: 120, 240: 160, 270: 180})
_add(7, "A", R, "Aerober Effizienz-Dauerlauf (HR) - Grundlage #AerobicBase2", 75, 46, 57, "RPE 2–5", "flach, wellig", "V-Basis",
     "Gewohntes Pacing, den vorgegebenen Abschnitt um wenige Sekunden pro km schneller. Herzfrequenz darf zügig steigen, soll sich dann stabilisieren; steigt "
     "sie weiter an, Tempo reduzieren. Gleichmäßige Strecke mit wenig Anstiegen, keine Tempowechsel.",
     "Metabolischer Reiz, bessere Verwertung von Sauerstoff und Laktat, bessere Laufökonomie.")
_add(8, "A", R, "Aerober Effizienz-Dauerlauf (Pace) - Grundlage #AerobicBase2", 75, 74, 92, "RPE 2–5", "flach, wellig", like=7, ex_mode="copy")
_add(9, "A", R, "Aktivierungslauf vor dem Wettkampf (HR) - Grundlage #AerobicBase1", 35, 39, 23, "RPE 1–2", "flach, wellig",
     "Vorher wie V-Basis. Während: nichts. Nachher: normale Alltagsnahrung bzw. gewohnte Mahlzeit vor dem Rennen.",
     "Sehr locker. Optional in der Mitte 3–5 kurze Steigerungen über 80–100 m. Tempo egal, nur Lockerheit. Schwerfälliges Gefühl vor dem Wettkampf ist normal. "
     "Eigene bewährte Routine hat Vorrang.", "Aktivierung ohne Ermüdung.")

# ============================================================ B. Schwelle und Intensität Laufen
_add(10, "B", R, "Sub-Threshold-Intervalle im Gelaende (HR) - Entwicklung #SubThreshold", 65, 56, 61, "RPE 5–6",
     "wellig, leichter Trail, Forst- oder Feldwege", "V-Intensiv, Während: 30–60 g schnell verfügbare KH pro Einheit (Gel oder Kohlenhydratgetränk).",
     "Welliges bis leicht hügeliges Gelände, Asphalt vermeiden. Uphills in zügigem Laufschritt, Downhills kontrolliert mit Druck. Anfangs fühlen sich die "
     "Wiederholungen locker an, durch die kurzen Pausen steigt die Belastung (gewollt). Konsequent an die Vorgaben halten. Pausen locker traben, kein Stehen "
     "oder Gehen. Am Ende angenehm gefordert, nicht erschöpft.", "[Likely] Laktatverwertung und Tempohärte knapp unter der Schwelle.",
     "Im Kalender nach Distanz geplant (11–14 km). Struktur offen.")
_add(11, "B", R, "Sub-Threshold-Intervalle (Pace) - Entwicklung #SubThreshold", 65, 83, 90, "RPE 5–6", "Straße oder Bahn", like=10,
     ex="Gut laufbares Gelände, Straße oder Bahn. Optional kurzes Lauf-ABC mit Steigerungsläufen vor dem Start. Keine zusätzlichen Pausen.", ex_mode="append")
_add(12, "B", R, "Bergintervalle (HR) - Tempohaerte #Threshold", 70, 55, 64, "RPE 7–8", "Berg, Forstweg, leichter Trail, Straße",
     "V-Intensiv, Während: 40–70 g schnell verfügbare KH pro Einheit.",
     "Gleichmäßige Steigung, konstanter Laufrhythmus. Pausen als lockeres Bergabtraben. Erste Wiederholung zurückhaltend, Herzfrequenz soll stetig steigen. "
     "Zu schnelles Starten ist der größte Fehler. Am Ende wäre noch eine Wiederholung möglich. Immer denselben Streckenabschnitt nutzen.",
     "[Likely] Schwellenleistung und Kraftausdauer am Berg.")
_add(13, "B", R, "Flache Bergintervalle (HR) - Tempohaerte #Threshold", 90, 55, 83, "RPE 7–8", "Berg", "V-Intensiv, Während: 50–70 g KH/h.",
     "Flache gleichmäßige Steigung mit hohem Druck und sauberer Technik, Laufstil nah am flachen Laufen. Pause meist so lang wie die Belastung, locker bergab "
     "traben. Konstantes Tempo, zurückhaltender Start.", "[Likely] Schwellenleistung mit hoher Übertragbarkeit aufs flache Laufen.")
_add(14, "B", R, "Steile Bergintervalle (HR) - Entwicklung #Threshold", 70, 54, 63, "RPE 6–8", "steile, noch laufbare Steigung",
     "V-Intensiv, Während: ca. 60 g schnell verfügbare KH/h.",
     "Sehr steile, gerade noch durchgehend laufbare Steigung, maximaler Krafteinsatz bei sauberer Technik. Wird Gehen nötig, ist die Steigung zu steil. "
     "Erste Wiederholung kontrolliert. Pausen locker bergab traben.", "Maximale Kraft im Bergauflaufen mit kontrollierter Lauftechnik.")
_add(15, "B", R, "Steile Bergintervalle (HR) - Entwicklung #SubThreshold", 80, 51, 68, "RPE 5–6", "", like=14, ex_mode="copy")
_add(16, "B", R, "Laufbare Bergintervalle (HR) - Spezifisch Trail #SubThreshold", 90, 52, 78, "RPE 5–6", "Trail, Forststraße, Straße",
     "V-Intensiv, Während: ca. 60 g KH/h.",
     "Gleichmäßige Steigung, konstantes Tempo, Herzfrequenz steigt gleichmäßig an, Pausen locker bergab. Längere Erholungspausen sind in Ordnung.")
_add(17, "B", R, "5min Bergintervalle (HR) - VO₂max #HighIntensity", 60, 63, 63, "RPE 7–9", "Berg",
     "V-Intensiv, Während: über 60 min 30–60 g KH pro Einheit, kürzer bei Bedarf ein Gel.",
     "Gleichmäßige Steigung, Intensität an bzw. leicht über der anaeroben Schwelle. Kontrollierter Start, Herzfrequenz steigt stetig und erreicht den "
     "Zielbereich in den ersten Wiederholungen erst spät. Pausen locker traben und nicht verlängern. Immer denselben Abschnitt.",
     "[Likely] VO₂max und Laufökonomie bei hoher Intensität.")
_add(18, "B", R, "Stufen Intervalle im Gelaende (HR) - Spezifisch Trail #SubThreshold", 80, 61, 80, "RPE 4–7", "wellig, leichter Trail",
     "V-Intensiv, Während: ca. 60 g KH/h.",
     "Erstes Intervall nur leicht über Dauerlauftempo, danach Tempo und Intensität schrittweise steigern. In ruhigen Abschnitten muss der Puls deutlich sinken.")
_add(19, "B", R, "Kurzer Wechsellauf im Gelaende (HR) - Spezifisch Trail #SubThreshold", 95, 54, 85, "RPE 4–6", "wellig, leichter Trail",
     "V-Intensiv, Während: 60–80 g KH/h.",
     "Schnelle Abschnitte im Halbmarathon-Tempo, Herzfrequenz soll allmählich in den Zielbereich steigen, nicht zu schnell beginnen. In den ruhigen Abschnitten "
     "Puls deutlich senken. Asphalt vermeiden.")
_add(20, "B", R, "Mittlerer Wechsellauf im Gelaende (HR) - Spezifisch Trail #SubThreshold", 105, 53, 93, "RPE 4–6", "", like=19, ex_mode="copy")
_add(21, "B", R, "Langer Wechsellauf im Gelaende (HR) - Spezifisch Trail #SubThreshold", 120, 55, None, "RPE 4–6", "", "V-Intensiv, Während: 70–90 g KH/h.",
     "", "", "Plan-TSS in meinen Daten nicht hinterlegt (nur Ist). Trage keinen TSS ein, sondern melde es.", like=19, ex_mode="copy")
_add(22, "B", R, "Intervalle im Gelaende und Bergtempolauf (HR) - Spezifisch Trail #SubThreshold", 80, 59, 80, "RPE 5–6", "",
     "V-Intensiv, Während: 60–80 g KH/h.",
     "Zwei Teile. Erst Intervalle im welligen Gelände (kaum Asphalt), dann Tempolauf an gleichmäßiger, leichter Steigung ohne große technische Anforderungen. "
     "Halbmarathon-Tempo, Herzfrequenz steigt allmählich.")
_add(23, "B", R, "Intervalle im Gelaende im langen Dauerlauf (HR) - Spezifisch Trail #SubThreshold", 125, 47, 98, "RPE 2–5", "",
     "V-Lang, Während: 60–90 g KH/h.",
     "Lockerer Dauerlauf, ergänzt durch mehrere kurze Tempopassagen im Trail, nur leicht über dem gewohnten Dauerlauftempo. Insgesamt entspannt und "
     "kontrolliert, nach jeder Tempopassage zurück in den gewohnten Rhythmus.")
_add(24, "B", R, "Dauerlauf im Trail mit Bergintervalle (HR) - Spezifisch Trail #SubThreshold", 140, 46, 110, "RPE 1–4 und 4–5,5", "",
     "V-Lang, Während: 60–90 g KH/h.",
     "Zwei Teile. Erst längerer Dauerlauf auf gut laufbarer Runde ohne lange Uphill-Passagen, dann zügige Bergintervalle (oder mehrere kürzere Anstiege, bis "
     "die geplante Gesamtzeit an Uphill-Belastung erreicht ist). Pausen locker bergab laufen.")
_add(25, "B", R, "Bergintervalle mit langen Auslaufen (HR) - Spezifisch Trail #SubThreshold", 120, 51, 102, "RPE 6–7 und 2–6", "",
     "V-Lang, Während: 60–80 g KH/h.",
     "Zwei Teile, Fokus auf Umfang. Erst zügige Bergintervalle (oder mehrere kürzere Anstiege, Gesamtzeit an Uphill-Belastung erreichen), danach lockerer "
     "Dauerlauf im eher flachen Gelände mit der Vorbelastung der Intervalle.")
_add(26, "B", R, "Steile Bergintervalle mit Hike (HR) - Spezifisch Trail #SubThreshold", 95, 55, 88, "RPE 4–6", "",
     "V-Intensiv, Während: ca. 60 g KH/h.",
     "Sehr steile Steigung, die gerade noch laufbar ist oder bei der zwischendurch gewandert wird (notfalls Treppen als Hike-Abschnitte). Ziel ist der "
     "effiziente Wechsel zwischen Laufen und Hiken. Längere Erholungspausen sind in Ordnung.")
_add(27, "B", R, "Hike-Intervalle (HR) - Ermuedungsresistenz #SubThreshold", 110, 56, 105, "RPE 4–5", "",
     "V-Lang, Während: 60–90 g KH/h.",
     "Besonders steile Anstiege (Trail, Piste; alternativ Laufband, Crosstrainer oder Stair Master). Stöcke einsetzen, wenn sie auch im Wettkampf genutzt "
     "werden. Pause mindestens 5 min, locker bergab. Alternativ kürzere sehr steile Abschnitte mehrfach, bis die vorgesehene Belastungszeit erreicht ist.",
     "[Likely] Ausdauer in steilem Gelände unter Vorermüdung, Gehstärke.")
_add(28, "B", R, "Dauerlauf im Trail mit Hiking (HR) - Ermuedungsresistenz #SubThreshold", 165, 48, 133, "RPE 1–4 und 4–5,5", "",
     "V-Lang, Während: 60–90 g KH/h.",
     "Zwei Teile. Erst langer Dauerlauf auf gut laufbarer Runde ohne lange Hike-Passagen, dann intensive Hiking-Intervalle an sehr steilen Anstiegen (oder "
     "mehrere kürzere). Stöcke im zweiten Teil einsetzen. Pausen locker bergab laufen.")
_add(29, "B", R, "Downhill-Training (HR) - Technik #Grundlage - SubThreshold", 75, 48, 60, "", "Gefälle 10–20 %",
     "Vorher wie V-Basis. Während: bis 90 min nichts, danach 30–50 g KH/h. Nachher wie V-Basis.",
     "Wechsel aus lockerem Laufen im welligen Gelände und technischen Downhills auf Wald- und Wurzeltrail, der fordert, aber nicht überfordert. "
     "Downhill-Abschnitte so verteilen, dass eine ähnliche Downhill-Belastung auf der Runde entsteht. Sobald der Trail schnell und sicher läuft, die "
     "technische Anforderung beim nächsten Mal steigern.", "[Likely] Technik und exzentrische Belastbarkeit im Bergablauf.",
     "Sicherheit: Nur durchführen, wenn du fokussiert, energiereich und konzentriert bist.")
_add(30, "B", R, "20sek Bergsprints (Pwr) - Effizienz #HighIntensity", 60, 55, 55, "RPE 10", "Berg, Straße, Forststraße", "V-Sprint.",
     "Gemütlich einlaufen, leichtes Lauf-ABC oder Mobilisation möglich. Steilen Anstieg wählen (Brücke, Hügel, Rampe). Maximale Intensität (RPE 10), aber so "
     "dosiert, dass alle Wiederholungen gleichmäßig gelingen. Pause: locker zurückgehen, ideal 2–5 min. Nur 5–10 min locker auslaufen. Bei akuten "
     "Beschwerden Sprints weglassen.", "[Likely] Neuromuskuläre Reize, Maximalkraft, Laufeffizienz. Der TSS entsteht überwiegend im Ein- und Auslaufen.")
_add(31, "B", R, "20sek Bergsprints (RPE) - Effizienz #HighIntensity", 56, 57, 53, "RPE 10", "", like=30, ex_mode="copy")
_add(32, "B", R, "Bergansprints (Pwr) - Effizienz #HighIntensity", 56, 66, 62, "RPE 10", "Berg, Straße, Forststraße", "V-Sprint.",
     "Wie Nr. 30, aber flacher Anstieg, damit die Sprintbewegung der im Flachen ähnelt (raumgreifend, kein übertriebener Kniehub). Pausen laut Vorgabe "
     "einhalten, nicht deutlich kürzer oder länger.", like=30, inh_effect=False)
_add(33, "B", R, "20sek Sprints (Pace) - Effizienz #HighIntensity", 64, 72, 76, "RPE 10", "Asphalt oder ebene Straße", "V-Sprint.",
     "Auf ebener Strecke.", like=30, ex_mode="append", inh_effect=False)

# ============================================================ C. Rad
_add(34, "C", C, "Rad Ausdauer Zone2 (Pwr)", 90, 41, 61, "", "Steigung flach-wellig", "Während: 30–60 g KH/h ab 1 h, Recovery ab 2 h.",
     "Reine Ausdauerfahrt, lieber zu langsam als zu schnell. Zu hohe Intensität verhindert die Fettverstoffwechselung und ermüdet für das nächste Training.",
     "Ökonomisierung des aeroben Stoffwechsels, besonders des Fettstoffwechsels, gute Erholung bei hohem Gesamtumfang.",
     extra="Trittfrequenz 80–90 · Rennrad, Gravel oder MTB")
_add(35, "C", C, "Rad Ausdauer (HR) - Grundlage #AerobicBase2", 120, 40, 80, "RPE 1–3", "", "V-Rad.", like=34, ex_mode="copy")
_add(36, "C", C, "Rad Ausdauer (Pwr) - Grundlage #AerobicBase2", 90, 41, 61, "RPE 1–3", "", like=35, ex_mode="copy")
_add(37, "C", C, "Lockere Rad-Ausdauer (HR) - #AerobicBase2", 90, 40, 60, "RPE 1–3", "flach, wellig", like=35, ex_mode="copy")
_add(38, "C", C, "Lockere Rad-Ausdauer (Pwr) - #AerobicBase2", 90, 40, 60, "RPE 1–3", "flach, wellig", like=37, ex_mode="copy")
_add(39, "C", C, "Rad Zone2 K1 Sprints 6-8sek (Pwr)", 90, 43, 65, "Fettverbrennung", "flach-wellig", "V-Rad.",
     "Normal im vorgegebenen Bereich fahren. Nach mindestens 20 min Einfahren Sprints: sehr dicken Gang auflegen, auf 0 km/h herunterbremsen, kurz vor "
     "Stillstand 6–8 s mit allem antreten, Ende bei 70–100 U/min. Pause zwischen den Sprints mindestens 5, maximal 10 min.",
     "Effektivität der Fettverbrennung. Die Sprints erhöhen Ventilation und Sauerstoffverbrauch und nutzen Kreatinphosphat, ohne Laktat zu bilden.",
     "Struktur (Sprintanzahl) offen.", "Trittfrequenz 80–90")
_add(40, "C", C, "Lockere Rad-Ausdauer mit 8sek Sprints (Pwr) - #AerobicBase2", 106, 43, 77, "", "", like=39, ex_mode="copy",
     hint="Inhalt wie Nr. 39.")
_add(41, "C", C, "Wechseltraining Zone3 (Pwr)", 100, 56, 95, "", "flach bis leicht wellig", "Während: 30–60 g KH/h ab 1 h, Recovery ab 2 h.",
     "Locker einfahren, in den Belastungsphasen gleichmäßig fahren. Die erste Wiederholung kann sich locker anfühlen. Keine harten Intervalle, nur etwas mehr "
     "Sauerstoffumsatz.", extra="80–100 U/min")
_add(42, "C", C, "Langes Wechseltraining Zone3 (Pwr)", 110, 53, 99, "", "", like=41, ex_mode="copy", extra="80–100 U/min")
_add(43, "C", C, "Schwellen Intervalle Zone4 (Pwr)", 72, 68, 82, "", "bergauf", "Vorher gut versorgt starten. Während: 30–60 g KH/h. Danach Recovery.",
     "Locker einfahren, ggf. kurz anrampen oder ein Sprint. In den Belastungsphasen gleichmäßig an der anaeroben Schwelle. Die erste Wiederholung fühlt sich "
     "noch locker an, jede weitere wird härter. Am Ende locker ausfahren.",
     "Intervalle knapp über 90 % der VO₂max erhöhen die VO₂max, das Tempo an der Laktatschwelle und die Zeit, wie lange sie gehalten werden kann.",
     extra="80–100 U/min")
_add(44, "C", C, "Sub-Schwelle Intervalle Zone4 (Pwr)", 62, 64, 67, "", "bergauf-wellig", "", "Die Wattvorgabe halten und nicht darüber gehen, auch wenn am Anfang "
     "mehr möglich wäre.", like=43, ex_mode="append", extra="80–100 U/min", inh_effect=False)
_add(45, "C", C, "sub Schwelle + Schwellen Intervalle Zone3 Zone4 (Pwr)", 88, 64, 94, "", "bergauf-wellig", "", "", like=44, ex_mode="copy",
     hint="Beschreibung wie Nr. 44.", extra="80–100 U/min")
_add(46, "C", C, "Bergintervalle (Pwr) - #Threshold", 71, None, None, "RPE 7–8", "Rolle, Straße, Forstweg", "V-Intensiv, Während: 50–100 g KH pro Einheit.",
     "Gleichmäßige Steigung mit konstantem Rhythmus. Längere Erholungspausen sind in Ordnung. Erste Wiederholung zurückhaltend, am Ende wäre noch eine "
     "weitere möglich.", "", "Plan-TSS nicht hinterlegt (Ist: 77 TSS bei 72 min). Trage keinen TSS ein.", "80–100 U/min")
_add(47, "C", C, "Ermittlung Funktionsleistungsschwelle FTP", 56, 85, 79, "RPE 8–9", "Rolle oder leicht ansteigend",
     "Leichte KH-Mahlzeit 2–3 h vorher, ausgeruht antreten, ausreichend trinken.",
     "Nach Einfahren in Zone 2 ein Steigerungsintervall (5 min) bis Zone 4. Danach 10 min Zone 2. Dann 21 min möglichst gleichmäßig maximal; nicht zu schnell "
     "starten, am Ende sollte das Tempo nicht länger zu halten sein.",
     "Bestimmung der Funktionsleistungsschwelle als Grundlage der Radzonen (Rechenmodell, kein Laborwert).",
     hint="Verpflegung: [Guessing] In der Beschreibung nicht hinterlegt – obiger Text ist eine Ergänzung.", extra="Ausrüstung: Pulsgurt und Wattmesser")

UNITS: list[Unit] = [_U[i] for i in sorted(_U)]
BY_NO: dict[int, Unit] = dict(_U)


# ============================================================ TSS-Berechnung (identisch zur Oberfläche)
def interval_minutes(iv: dict | None) -> float | None:
    """Gesamtdauer (min) einer Intervallstruktur: Einlaufen + Auslaufen + Wiederholungen × Belastung + Pausen dazwischen."""
    if not iv or not iv.get("on"):
        return None
    reps = max(int(iv.get("reps") or 0), 0)
    work, rest = float(iv.get("work_s") or 0), float(iv.get("rest_s") or 0)
    body = reps * work + max(reps - 1, 0) * rest
    return float(iv.get("warm") or 0) + float(iv.get("cool") or 0) + body / 60


def compute(item: dict, lib: dict[int, dict] | None = None) -> dict:
    """Dauer und TSS eines Planeintrags berechnen.
    item: duration (min), rate (eigene TSS/h, optional), tss_override (fester TSS, optional), iv (Intervallstruktur, optional), lib_id.
    Rückgabe: duration, rate_used, tss (None = offen)."""
    lib = lib or {}
    dur = interval_minutes(item.get("iv"))
    if dur is None:
        dur = float(item.get("duration") or 0)
    lb = lib.get(item.get("lib_id")) if item.get("lib_id") is not None else None
    if item.get("tss_override") is not None:
        return dict(duration=dur, rate_used=None, tss=float(item["tss_override"]))
    rate = item.get("rate")
    if rate is None and lb:
        rate = lb.get("rate")
    if rate is None:
        return dict(duration=dur, rate_used=None, tss=None)
    return dict(duration=dur, rate_used=float(rate), tss=float(rate) * dur / 60)


def library_json(custom: list[dict] | None = None) -> list[dict]:
    out = [u.to_json() for u in UNITS]
    for c in custom or []:
        out.append(c)
    return out


def custom_unit(cid: int, title: str, sport: str, duration: int, rate: float | None, tss: float | None, note: str = "") -> dict:
    d = Unit(1000 + cid, "C" if sport == "Cycling" else "A", sport, title, int(duration), rate, tss, hint=note).to_json()
    d["group_name"] = "Eigene Einheiten"
    d["group"] = "E"
    d["custom"] = True
    d["id"] = 1000 + cid
    return d


def _normalise_ids(lst: list[dict]) -> list[dict]:
    for d in lst:
        d.setdefault("id", d["no"])
    return lst


LIBRARY_JSON = _normalise_ids(library_json())
LIB_BY_ID = {d["id"]: d for d in LIBRARY_JSON}
