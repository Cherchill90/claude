const DAY = 86400000;
const dayAt = (year, month, day) => Date.UTC(year, month - 1, day) / DAY;
const FORMATS = new Map(), formatOf = (locale, options) => { const key = locale + JSON.stringify(options); if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(locale, options)); return FORMATS.get(key); };
const dayOf = (when, zone) => {
  if (typeof when === "string" && /^\d{4}-\d{2}-\d{2}([T ][\d:.]+)?$/.test(when)) return dayAt(+when.slice(0, 4), +when.slice(5, 7), +when.slice(8, 10));
  if (typeof when === "number" && Math.abs(when) < 1e7) return when;
  const date = new Date(typeof when === "number" && when >= 1e9 && when < 4e9 ? when * 1000 : when ?? NaN), p = {};
  if (isNaN(date)) return NaN;
  for (const { type, value } of formatOf("en-US", { timeZone: zone, year: "numeric", month: "numeric", day: "numeric" }).formatToParts(date)) p[type] = +value;
  return dayAt(p.year, p.month, p.day);
};
const partsOf = day => { const d = new Date(day * DAY); return { year: d.getUTCFullYear(), month: d.getUTCMonth() + 1, n: d.getUTCDate(), weekday: d.getUTCDay() }; };
const sayDay = (day, locale, options) => formatOf(locale, { ...options, timeZone: "UTC" }).format(new Date(day * DAY));
const midnights = (now, n = 3) => Array.from({ length: n }, (_, i) => { const d = new Date(now); return { at: new Date(d.getFullYear(), d.getMonth(), d.getDate() + i + 1).getTime() + 1000, state: {} }; });

const P = (light, dark) => ({ light, dark });
const GROUND = P("#2046B4", "#132D77"), INK = "#FFFFFF", GRAY = P("#FFFFFFC7", "#FFFFFFB8"), GOLD = "#F6DA6F";
const LEFT = { maxWidth: "infinity", frameAlign: "leading" };
const t = (s, font, weight = "regular", o = {}) => Text(String(s), { font, weight, color: INK, lineLimit: 1, ...o });
const soft = (s, font = 15, o = {}) => t(s, font, "regular", { color: GRAY, ...o });
const settingsOf = ctx => ctx.settings ?? Object.fromEntries(Object.entries(widget.settings).map(([key, s]) => [key, s.default]));

// Two interlocked wedding rings
const rings = d => ZStack({ align: "leading", width: Math.round(d * 1.62), height: d, frameAlign: "leading", accentable: true, label: "Zwei Eheringe" },
  Circle({ stroke: GOLD, lineWidth: Math.max(3, d * 0.11), width: d, height: d }),
  Circle({ stroke: GOLD, lineWidth: Math.max(3, d * 0.11), width: d, height: d, offset: { x: Math.round(d * 0.62) } }));

const infoOf = ctx => {
  const { title, date } = settingsOf(ctx), name = String(title || "").trim() || "Hochzeit";
  const today = dayOf(ctx.now, ctx.timeZone), day = date ? dayOf(date, ctx.timeZone) : NaN;
  if (isNaN(day)) return { name, empty: true, today, diff: 1, past: false, days: 0, months: "–", weeks: "–", rest: "–", saturdays: "–", date: "Datum fehlt", long: "Widget bearbeiten", label: name, value: "–", unit: "Tage", num: () => "–", day: NaN };
  const diff = day - today, past = diff < 0, days = Math.abs(diff), from = past ? day : today, to = past ? today : day;
  const a = partsOf(from), b = partsOf(to);
  let months = (b.year - a.year) * 12 + b.month - a.month;
  if (b.n < a.n) months--;
  let saturdays = 0;
  for (let d = from; d < to && d < from + 3700; d++) if (partsOf(d).weekday === 6) saturdays++;
  const num = (d) => sayDay(d, "de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });
  return {
    name, day, today, diff, past, days, months: Math.max(0, months), weeks: Math.floor(days / 7), rest: days % 7, saturdays,
    date: num(day), num,
    long: sayDay(day, "de-DE", { weekday: "short", day: "numeric", month: "long", year: "numeric" }),
    label: diff === 0 ? name : past ? "Verheiratet seit" : "Noch",
    value: diff === 0 ? "Heute" : String(days),
    unit: diff === 0 ? "" : days === 1 ? (past ? "Tag" : "Tag") : past ? "Tagen" : "Tage",
  };
};
const short = i => (i.empty ? "Datum fehlt" : i.diff === 0 ? "Heute: " + i.name : i.past ? "Seit " + i.days + (i.days === 1 ? " Tag" : " Tagen") : "Noch " + i.days + (i.days === 1 ? " Tag" : " Tage"));

const count = (i, font, unitFont = 17) => HStack({ align: "baseline", spacing: 6 },
  t(i.value, font, "bold", { contentTransition: "numericText", accentable: true, minScale: 0.7 }),
  i.unit ? soft(i.unit, unitFont) : null);
const hero = (i, font) => i.empty ? VStack({ align: "leading", spacing: 6, ...LEFT },
  soft(i.name, 15, { minScale: 0.85 }), t("Datum fehlt", 28, "bold", { accentable: true }), soft("Widget bearbeiten", 15)) : VStack({ align: "leading", spacing: 2, ...LEFT },
  soft(i.diff === 0 ? i.name : i.past ? "Verheiratet seit" : i.name + " in", 15, { minScale: 0.85 }),
  count(i.past || i.diff === 0 ? i : { ...i, unit: i.days === 1 ? "Tag" : "Tagen" }, font),
  soft(i.long, 15, { minScale: 0.85 }));
const row = (label, value, h = 30) => HStack({ spacing: 8, height: h },
  soft(label, 15, LEFT), t(value, 15, "semibold", { monospacedDigit: true }));
const facts = i => VStack({ spacing: 0 },
  row(i.past ? "Wochen seitdem" : "Wochen und Tage", i.empty ? "–" : i.weeks + " W " + i.rest + " T", 28),
  row(i.past ? "Volle Monate seitdem" : "Volle Monate", i.months, 28),
  row(i.past ? "Samstage seitdem" : "Samstage davor", i.saturdays, 28));
// One dot for each week, 52 at most
const dotsOf = (i, width) => {
  const n = i.empty ? 0 : Math.min(52, i.weeks);
  return Dots({ data: Array.from({ length: 52 }, (_, k) => (k < n ? 1 : 0)), columns: 13, gap: 0.55, color: GOLD, empty: { color: INK, opacity: 0.18 }, width, height: Math.round(width * 4 / 13), label: i.empty ? "Wochen" : n + " Wochen" });
};
const weekField = (i, width) => VStack({ align: "leading", spacing: 8, ...LEFT },
  soft(i.past ? "Wochen seit der Hochzeit" : i.weeks > 52 ? "Wochen (höchstens 52 Punkte)" : "Wochen bis zur Hochzeit", 13),
  dotsOf(i, width));
const milestones = i => {
  const a = partsOf(i.empty ? i.today : i.day);
  const list = i.diff > 0
    ? [["100 Tage vorher", i.day - 100], ["30 Tage vorher", i.day - 30], ["7 Tage vorher", i.day - 7], ["Hochzeitstag", i.day]]
    : [["Hochzeit", i.day], ["100 Tage verheiratet", i.day + 100], ["1. Jahrestag", dayAt(a.year + 1, a.month, a.n)], ["1000 Tage verheiratet", i.day + 1000]];
  return VStack({ align: "leading", spacing: 0 },
    t("Etappen", 17, "semibold", { height: 28, ...LEFT }),
    list.map(([label, d]) => row(label, i.empty ? "–" : d < i.today ? "✓ " + i.num(d) : i.num(d), 28)));
};
widget = {
  layout: 2,
  settings: {
    title: { title: "Titel", type: "text", default: "Hochzeit" },
    date: { title: "Hochzeitsdatum", type: "date", default: null },
  },
  initialState: {},
  refreshMinutes: 720,
  timeline(ctx) { return midnights(ctx.now); },
  render(ctx) {
    const i = infoOf(ctx), f = ctx.family, W = ctx.width;
    const root = { containerBackground: { linear: [GROUND, GROUND] }, color: INK, tint: GOLD, design: "rounded", padding: 4, maxWidth: "infinity", maxHeight: "infinity" };
    if (f === "small") return VStack({ ...root, align: "leading", spacing: 0 },
      rings(32), Spacer({ minLength: 6 }),
      soft(i.diff === 0 || i.empty ? i.name : i.label, 15, { minScale: 0.85 }),
      i.empty ? t("Datum fehlt", 20, "bold") : count(i, i.diff === 0 ? 28 : 34, 15),
      i.empty ? soft("Bearbeiten", 15, { padding: { top: 6 } }) : soft(i.date, 13));
    if (f === "medium") return HStack({ ...root, spacing: 18, align: "center" },
      VStack({ align: "leading", spacing: 2, width: 112, frameAlign: "leading" }, rings(36), Spacer({ minLength: 6 }),
        soft(i.diff === 0 || i.empty ? i.name : i.label, 15, { minScale: 0.8 }),
        i.empty ? t("Datum fehlt", 20, "bold", { minScale: 0.8 }) : count(i, i.diff === 0 ? 28 : 34, 15)),
      VStack({ align: "leading", spacing: 6, ...LEFT },
        t(i.empty ? "Widget bearbeiten" : i.date, 15, "semibold"),
        soft(i.empty ? "Wochen: –" : i.past ? "Wochen seither: " + i.weeks : "Wochen bis dahin: " + i.weeks, 13),
        dotsOf(i, 160)));
    const top = HStack({ spacing: 18, height: 100 }, rings(60), hero(i, i.diff === 0 ? 34 : 48));
    if (f === "large") return VStack({ ...root, spacing: 12, align: "leading" }, top, facts(i), weekField(i, 234));
    if (f === "extraWide") return HStack({ ...root, spacing: 32, align: "top" },
      VStack({ spacing: 40, align: "leading", ...LEFT }, top, weekField(i, 300)),
      VStack({ spacing: 40, align: "leading", ...LEFT }, facts(i), milestones(i)));
    return VStack({ ...root, spacing: 18, align: "leading" }, top, facts(i), weekField(i, W - 56), milestones(i));
  },
  extraWide: ctx => widget.render(ctx),
  lockScreen: {
    circular: ctx => {
      const i = infoOf(ctx);
      return VStack({ spacing: 0 },
        t(i.empty ? "?" : i.diff === 0 ? "♥" : i.days, 17, "bold", { color: "primary", minScale: 0.6 }),
        t(i.empty ? "Datum" : i.diff === 0 ? "Heute" : "Tage", 13, "regular", { color: "secondary", minScale: 0.8 }));
    },
    rectangular: ctx => {
      const i = infoOf(ctx);
      return VStack({ align: "leading", spacing: 0, ...LEFT },
        t(i.name, 15, "semibold", { color: "primary", minScale: 0.8 }),
        t(short(i), 15, "regular", { color: "primary", minScale: 0.7 }),
        t(i.empty ? "Widget bearbeiten" : i.date, 15, "regular", { color: "secondary" }));
    },
    inline: ctx => Text(short(infoOf(ctx))),
  },
};
