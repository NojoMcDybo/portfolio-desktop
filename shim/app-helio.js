/* Helio (echte Oberfläche aus dem Helio-Repo): Health-Seiten bekommen die Ansichten, die Helios eigene Rust-Auswertung aus
   erfundenen Health-Werten gerechnet hat (shim/helio-demo.json, erzeugt von tools/helio-demo/). Der Live-Puls des Bands ist
   eine erfundene, gleichbleibende Kurve. Keine echten Gesundheitsdaten.
   Die Demo-Daten enden an einem festen Tag; damit „heute“ dazu passt, läuft die Uhr dieser Seite um ganze Tage versetzt. */
(() => {
  const P = window.__PORTFOLIO__;
  P.version = "0.15.0";
  P.name = "Helio";

  const DAY = 86_400_000;
  const DEMO_TODAY = "2026-11-30"; // muss zu tools/helio-demo (HELIO_DEMO_TODAY) passen
  // Uhr versetzen: Tageszeit bleibt echt, das Datum ist der Demo-Tag
  const RealDate = Date;
  const realNow = RealDate.now();
  const local0 = (t) => { const d = new RealDate(t); return new RealDate(d.getFullYear(), d.getMonth(), d.getDate()).getTime(); };
  const [y, m, d] = DEMO_TODAY.split("-").map(Number);
  const OFF = Math.round((local0(realNow) - new RealDate(y, m - 1, d).getTime()) / DAY) * DAY;
  class DemoDate extends RealDate {
    constructor(...a) { if (a.length === 0) super(RealDate.now() - OFF); else super(...a); }
    static now() { return RealDate.now() - OFF; }
  }
  window.Date = DemoDate;

  const data = fetch(new URL("../../shim/helio-demo.json", location.href)).then((r) => r.json());

  // ---------- Band: erfundener Puls ----------
  // Getragen 7–23 Uhr; Mo/Mi/Fr 18 Uhr und So 10:30 Training (wie im erfundenen Health-Verlauf)
  const hash = (n) => { let x = Math.imul(n ^ 0x9e3779b9, 0x85ebca6b); x ^= x >>> 13; x = Math.imul(x, 0xc2b2ae35); return ((x ^ (x >>> 16)) >>> 0) / 4294967296; };
  const workout = (t) => {
    const dt = new RealDate(t), wd = dt.getDay(), h = dt.getHours() + dt.getMinutes() / 60;
    const plan = { 1: [18, 38, 150], 3: [18, 32, 162], 5: [18, 75, 145], 0: [10.5, 62, 146] }[wd];
    if (!plan || hash(Math.floor(t / DAY)) > 0.85) return null;
    const p = (h - plan[0]) / (plan[1] / 60);
    return p >= 0 && p < 1 ? { p, hr: plan[2], intervals: wd === 3 } : null;
  };
  const worn = (t) => { const h = new RealDate(t).getHours(); return h >= 7 && h < 23; };
  const bpmAt = (t) => {
    const s = Math.floor(t / 1000);
    const w = workout(t);
    if (w) return Math.round(w.hr * (0.82 + 0.18 * Math.min(1, w.p * 4)) + (w.intervals ? 14 * Math.sin(w.p * 40) : 0) + (hash(s) - 0.5) * 6);
    const h = new RealDate(t).getHours() + new RealDate(t).getMinutes() / 60;
    const bump = 9 * Math.max(0, Math.sin(((h - 7) / 16) * Math.PI)) + 7 * Math.sin(s / 517) * Math.sin(s / 89);
    return Math.round(64 + bump + (hash(s) - 0.5) * 5);
  };
  const STRAP_DAYS = 21; // so lange trägt die erfundene Person das Band schon
  const first = () => local0(Date.now()) - STRAP_DAYS * DAY + 7 * 3600e3;

  const series = ({ from, to, bucket }) => {
    const b = Math.max(1000, bucket), out = [];
    const lo = Math.max(from, first()), hi = Math.min(to, Date.now());
    for (let t = Math.floor(lo / b) * b; t < hi; t += b) {
      const step = Math.max(1000, Math.floor(b / 6));
      const v = [];
      for (let u = t; u < t + b && u < hi; u += step) if (worn(u)) v.push(bpmAt(u));
      if (v.length) out.push({ t, avg: v.reduce((a, x) => a + x, 0) / v.length, min: Math.min(...v), max: Math.max(...v) });
    }
    return out;
  };
  const stats = ({ from, to, hrmax }) => {
    const h = Math.max(100, hrmax), lo = Math.max(from, first()), hi = Math.min(to, Date.now()), STEP = 10_000;
    const zones = [0, 0, 0, 0, 0, 0];
    let n = 0, sum = 0, min = null, max = null, rest = null;
    for (let w = Math.floor(lo / 300_000) * 300_000; w < hi; w += 300_000) {
      let wn = 0, ws = 0;
      for (let t = Math.max(w, lo); t < Math.min(w + 300_000, hi); t += STEP) {
        if (!worn(t)) continue;
        const v = bpmAt(t);
        wn++; ws += v; n++; sum += v;
        min = min === null ? v : Math.min(min, v);
        max = max === null ? v : Math.max(max, v);
        zones[v < h * 0.5 ? 0 : v < h * 0.6 ? 1 : v < h * 0.7 ? 2 : v < h * 0.8 ? 3 : v < h * 0.9 ? 4 : 5] += STEP / 1000;
      }
      if (wn * (STEP / 1000) >= 240) rest = rest === null ? ws / wn : Math.min(rest, ws / wn);
    }
    return { count: n * (STEP / 1000), min, max, avg: n ? sum / n : null, rest, zones };
  };
  const ble = () => (worn(Date.now()) ? { state: "live", device: "Helio Strap (Demo)", detail: null } : { state: "suche", device: null, detail: "Band nicht in der Nähe" });
  setInterval(() => { if (worn(Date.now())) P.emit("hr", { ts: Date.now(), bpm: bpmAt(Date.now()) }); }, 1000);

  // ---------- Health: fertige Ansichten aus Helios Auswertung ----------
  let marks = null;
  let chat = false;
  P.handlers = {
    snapshot: () => ({ status: ble(), notch: false }),
    range: () => [first(), Date.now()],
    series,
    stats,
    today_view: () => data.then((x) => x.today_view),
    load_view: () => data.then((x) => x.load_view),
    rhythm_view: () => data.then((x) => x.rhythm_view),
    longterm_view: () => data.then((x) => x.longterm_view),
    forecast_view: () => data.then((x) => x.forecast_view),
    daily_range: () => data.then((x) => x.range),
    daily_day: ({ day }) => data.then((x) => x.days[day] ?? []),
    health_status: () => data.then((x) => x.status),
    health_sync: () => { data.then((x) => setTimeout(() => P.emit("health", { ...x.import, added: 0 }), 600)); return null; },
    marks: () => data.then((x) => [...(marks ??= new Set(x.marks))]),
    mark_sick: ({ day, sick }) => data.then((x) => { marks ??= new Set(x.marks); sick ? marks.add(day) : marks.delete(day); P.emit("marks", null); return null; }),
    notch_today: () => false,
    // Fragen: startet in der App das installierte Claude Code – im Browser gibt es das nicht
    chat_status: () => ({ enabled: chat, claude: false, running: false }),
    chat_enable: ({ on }) => { chat = !!on; return null; },
    chat_ask: () => Promise.reject("In der Demo nicht verfügbar: Fragen beantwortet in der App das installierte Claude Code."),
    chat_stop: () => null,
    chat_reset: () => null,
    update_state: () => ({ status: "idle", current: P.version }),
    update_check: () => ({ status: "current", current: P.version }),
    update_install: () => null,
  };
})();
