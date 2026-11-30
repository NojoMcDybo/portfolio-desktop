"""Erfundene Apple-Health-Werte im Format der Notch (notch/docs/health-export.md) für die Helio-Demo im Portfolio.
Eine ausgedachte Person, nichts aus echten Daten. Aufruf: python gen.py <ausgabeordner> [heute=2026-11-30] [tage=400]
Deterministisch (fester Seed), damit die Demo bei jedem Bau gleich aussieht."""
import hashlib, json, math, os, random, sys
from datetime import date, datetime, timedelta, timezone, tzinfo


class Berlin(tzinfo):
    """MEZ/MESZ ohne tzdata (fehlt unter Windows): Sommerzeit vom letzten Märzsonntag bis zum letzten Oktobersonntag."""
    @staticmethod
    def _last_sunday(y, m):
        d = date(y, m, 31)
        return d - timedelta(days=(d.weekday() + 1) % 7)

    def utcoffset(self, dt):
        y = dt.year
        a = datetime.combine(self._last_sunday(y, 3), datetime.min.time()) + timedelta(hours=2)
        b = datetime.combine(self._last_sunday(y, 10), datetime.min.time()) + timedelta(hours=3)
        return timedelta(hours=2 if a <= dt.replace(tzinfo=None) < b else 1)

    def fromutc(self, dt):
        # Umstellung jeweils um 01:00 UTC; die Standardumrechnung trifft die doppelte Stunde im Oktober falsch
        u, y = dt.replace(tzinfo=None), dt.year
        a = datetime.combine(self._last_sunday(y, 3), datetime.min.time()) + timedelta(hours=1)
        b = datetime.combine(self._last_sunday(y, 10), datetime.min.time()) + timedelta(hours=1)
        return (u + timedelta(hours=2 if a <= u < b else 1)).replace(tzinfo=self)

    def dst(self, dt):
        return self.utcoffset(dt) - timedelta(hours=1)

    def tzname(self, dt):
        return "MESZ" if self.dst(dt) else "MEZ"


assert Berlin().utcoffset(datetime(2026, 7, 1)) == timedelta(hours=2) and Berlin().utcoffset(datetime(2026, 11, 30)) == timedelta(hours=1)
# Umrechnung UTC -> Ortszeit an beiden Umstellungen (tzinfo.fromutc nutzt utcoffset/dst)
assert datetime(2026, 3, 29, 1, 30, tzinfo=timezone.utc).astimezone(Berlin()).hour == 3
assert datetime(2026, 10, 25, 1, 30, tzinfo=timezone.utc).astimezone(Berlin()).hour == 2

OUT = sys.argv[1]
TODAY = date.fromisoformat(sys.argv[2] if len(sys.argv) > 2 else "2026-11-30")
DAYS = int(sys.argv[3]) if len(sys.argv) > 3 else 400
TZ = Berlin()
R = random.Random(20261130)
NOW_H = 10.0  # „heute“ endet um 10 Uhr (Schlaf der letzten Nacht und ein Morgen)

files: dict[str, list[str]] = {}


def iso(dt: datetime) -> str:
    return dt.astimezone(TZ).isoformat(timespec="seconds")


def put(t, s, e, v, u, src, dev=None, day=None, **extra):
    s, e = s.replace(microsecond=0), e.replace(microsecond=0)
    d = day or s.astimezone(TZ).date().isoformat()
    rec = {"t": t, "s": iso(s), "e": iso(e), "day": d, "v": round(v, 3), "u": u, "src": src}
    if dev:
        rec["dev"] = dev
    rec.update(extra)
    rec["id"] = hashlib.sha1(json.dumps(rec, sort_keys=True).encode()).hexdigest()[:32].upper()
    files.setdefault(d, []).append(json.dumps(rec, ensure_ascii=False, separators=(",", ":")))


def at(d: date, h: float) -> datetime:
    """Ortszeit h Stunden nach Mitternacht, als UTC: so rechnen Dauern auch über die Zeitumstellung richtig."""
    return (datetime(d.year, d.month, d.day, tzinfo=TZ) + timedelta(hours=h)).astimezone(timezone.utc)


ZEPP, WATCH = "Zepp", "Amazfit Balance"
PHONE, PHONE_DEV = "iPhone Demo", "iPhone"
SCALE, FOOD, RUN = "Waage", "Ernährungstagebuch", "Laufapp"

start = TODAY - timedelta(days=DAYS - 1)
# zwei erfundene Infekte (Tage relativ zu heute): Nächte davor schon auffällig, dann krank
SICK = {TODAY - timedelta(days=k) for k in (214, 213, 212, 211, 47, 46, 45)}
PRE = {TODAY - timedelta(days=k) for k in (216, 215, 49, 48)}
sick_marks = sorted(d.isoformat() for d in SICK)

weight = 79.4
for i in range(DAYS):
    d = start + timedelta(days=i)
    last = d == TODAY
    frac = i / DAYS  # Fortschritt übers Jahr: Fitness steigt langsam
    wd = d.weekday()  # 0 = Montag
    season = 0.5 + 0.5 * math.sin((d.timetuple().tm_yday - 100) / 365 * 2 * math.pi)  # Sommer aktiver
    sick, pre = d in SICK, d in PRE
    drank = wd == 5 and R.random() < 0.35 and not sick  # Samstagabend
    prev_drank = (d - timedelta(days=1)).weekday() == 5 and getattr(sys.modules[__name__], "_drank_prev", False)

    # ---------- Nacht vor diesem Tag (Schlaf zählt zum Aufwachtag) ----------
    weekend_night = wd in (5, 6)  # Nacht auf Sa/So
    onset = 23.3 + (0.9 if weekend_night else 0) + R.gauss(0, 0.45) + (0.6 if prev_drank else 0)
    wake = (7.0 if not weekend_night else 8.8) + R.gauss(0, 0.35) + (0.8 if sick else 0)
    s0 = at(d - timedelta(days=1), onset)
    s1 = at(d, wake)
    t, deep_left = s0 + timedelta(minutes=R.randint(6, 18)), 1.0
    put("sleep", s0, t, 2, None, ZEPP, WATCH, day=d.isoformat(), vl="awake")
    cyc = 0
    while t < s1:
        cyc += 1
        for phase, mins in (("core", R.randint(25, 40)), ("deep", max(0, int(R.gauss(28 if cyc <= 2 else 8, 5) * (0.75 if pre or sick or prev_drank else 1)))),
                            ("core", R.randint(15, 30)), ("rem", R.randint(10, 18) + cyc * 4)):
            if mins <= 0 or t >= s1:
                continue
            e = min(s1, t + timedelta(minutes=mins))
            put("sleep", t, e, {"core": 3, "deep": 4, "rem": 5}[phase], None, ZEPP, WATCH, day=d.isoformat(), vl=phase)
            t = e
        if R.random() < (0.85 if pre or sick or prev_drank else 0.6) and t < s1:  # kurze Wachphasen zwischen den Zyklen
            e = min(s1, t + timedelta(minutes=R.randint(2, 9) + (R.randint(5, 20) if R.random() < 0.12 else 0)))
            put("sleep", t, e, 2, None, ZEPP, WATCH, day=d.isoformat(), vl="awake")
            t = e

    # Grundwerte der Nacht: Fitness senkt den Ruhepuls übers Jahr, Infekt/Alkohol heben ihn
    rhr = 56.5 - 4.5 * frac + R.gauss(0, 1.0) + (5.5 if pre else 0) + (7 if sick else 0) + (4 if prev_drank else 0)
    hrv = 52 + 9 * frac + R.gauss(0, 5) - (14 if pre else 0) - (16 if sick else 0) - (10 if prev_drank else 0)
    resp = 14.2 + R.gauss(0, 0.35) + (1.4 if pre or sick else 0)
    spo2 = 96.6 + R.gauss(0, 0.5) - (0.9 if sick else 0)
    tt = s0
    while tt < s1:
        h = (tt - s0).total_seconds() / 3600
        bpm = rhr + 3.5 * math.cos(h / 8 * math.pi) + R.gauss(0, 1.6)
        put("heartRate", tt, tt, bpm, "count/min", ZEPP, WATCH)
        tt += timedelta(minutes=5)
    for k in range(4):
        x = s0 + (s1 - s0) * (0.2 + 0.2 * k)
        put("heartRateVariabilitySDNN", x, x, max(18, hrv + R.gauss(0, 6)), "ms", ZEPP, WATCH)
    for k in range(12):
        x = s0 + (s1 - s0) * (0.05 + 0.08 * k)
        put("respiratoryRate", x, x, resp + R.gauss(0, 0.4), "count/min", ZEPP, WATCH)
    for k in range(6):
        x = s0 + (s1 - s0) * (0.1 + 0.15 * k)
        put("oxygenSaturation", x, x, min(100, spo2 + R.gauss(0, 0.8)), "%", ZEPP, WATCH)
    put("restingHeartRate", at(d, wake + 0.2), at(d, wake + 0.2), rhr, "count/min", ZEPP, WATCH)

    end_h = NOW_H if last else 24.0
    # ---------- Training (Plan: Mo Lauf, Mi Intervalle, Fr Basketball, So langer Lauf) ----------
    plan = {0: ("running", 38, 150), 2: ("running", 32, 162), 4: ("basketball", 75, 145), 6: ("running", 62, 146)}
    workout = None
    if wd in plan and not sick and not pre and R.random() < 0.82 and not last:
        kind, mins, hr_w = plan[wd]
        mins = int(mins * (0.85 + 0.3 * R.random()))
        wh = 18.0 if wd in (0, 2, 4) else 10.5
        w0, w1 = at(d, wh + R.gauss(0, 0.3)), None
        w1 = w0 + timedelta(minutes=mins)
        kcal = mins * (11.5 if kind == "running" else 9.0) * (0.9 + 0.2 * R.random())
        extra = {"wt": kind, "kcal": round(kcal)}
        if kind == "running":
            extra["dist"] = round(mins * 60 * (2.75 + 0.35 * frac + (0.25 if wd == 2 else 0)))
        put("workout", w0, w1, mins * 60, "s", ZEPP, WATCH, **extra)
        workout = (w0, w1, hr_w + 4 * (1 - frac))
    elif wd == 5 and R.random() < 0.35 * (0.4 + season) and not sick and not last:
        mins = R.randint(60, 120)
        w0 = at(d, 11 + R.random() * 3)
        w1 = w0 + timedelta(minutes=mins)
        put("workout", w0, w1, mins * 60, "s", ZEPP, WATCH, wt="cycling", kcal=round(mins * 8.5), dist=round(mins * 60 * 6.2))
        workout = (w0, w1, 132)

    # ---------- Tagespuls, Schritte, Energie ----------
    tt = s1 + timedelta(minutes=2)
    day_end = min(at(d, end_h), at(d, 23.3))
    while tt < day_end:
        lt = tt.astimezone(TZ)
        h = lt.hour + lt.minute / 60
        if workout and workout[0] <= tt < workout[1]:
            p = (tt - workout[0]).total_seconds() / max(1, (workout[1] - workout[0]).total_seconds())
            bpm = workout[2] * (0.82 + 0.18 * min(1, p * 4)) + (14 * math.sin(p * 40) if wd == 2 else 0) + R.gauss(0, 4)
            step = timedelta(seconds=10)
        else:
            active = 1 if 8 <= h <= 9 or 12 <= h <= 13 or 17 <= h <= 18.5 else 0.35
            bpm = rhr + 14 + 18 * active * R.random() + R.gauss(0, 3) + (6 if drank and h > 20 else 0)
            step = timedelta(minutes=2)
        put("heartRate", tt, tt, bpm, "count/min", ZEPP, WATCH)
        tt += step
    if workout:  # Puls fällt nach dem Training (alle 5 s, wie die Uhr nach einem Workout misst); Erholung wird übers Jahr besser
        end_bpm, drop = workout[2] * 0.98, 26 + 8 * frac + R.gauss(0, 3)
        for k in range(1, 31):
            x = workout[1] + timedelta(seconds=5 * k)
            put("heartRate", x, x, end_bpm - drop * (1 - math.exp(-5 * k / 38)) + R.gauss(0, 1.5), "count/min", ZEPP, WATCH)
    if workout:  # Erholung: Puls 1 Minute nach dem Training
        put("heartRateRecoveryOneMinute", workout[1], workout[1], 28 + 6 * frac + R.gauss(0, 3), "count/min", ZEPP, WATCH)

    steps_goal = (7200 + 3500 * season + (1800 if wd < 5 else -800)) * (0.35 if sick else 1)
    for hr in range(int(wake) + 1, int(min(end_h, 23))):
        share = {8: 1.6, 9: 0.8, 12: 1.4, 13: 1.1, 17: 1.5, 18: 1.3}.get(hr, 0.6)
        n = max(0, steps_goal / 14 * share * (0.6 + 0.8 * R.random()))
        if workout and workout[0].astimezone(TZ).hour == hr and plan.get(wd, ("",))[0] == "running":
            n += (workout[1] - workout[0]).total_seconds() / 60 * 160
        s, e = at(d, hr), at(d, hr + 0.98)
        put("stepCount", s, e, round(n), "count", PHONE, PHONE_DEV)
        put("distanceWalkingRunning", s, e, n * 0.74, "m", PHONE, PHONE_DEV)
        if R.random() < 0.25:
            put("flightsClimbed", s, e, R.randint(1, 4), "count", PHONE, PHONE_DEV)
        put("activeEnergyBurned", s, e, n * 0.045 + R.random() * 6, "kcal", ZEPP, WATCH)
    for hr in range(0, int(end_h)):
        put("basalEnergyBurned", at(d, hr), at(d, hr + 0.98), 74 + R.gauss(0, 2), "kcal", ZEPP, WATCH)
    if workout:
        put("activeEnergyBurned", workout[0], workout[1], (workout[1] - workout[0]).total_seconds() / 60 * 10, "kcal", ZEPP, WATCH)
    if not last:
        put("walkingHeartRateAverage", at(d, 20), at(d, 20), rhr + 38 + R.gauss(0, 3), "count/min", ZEPP, WATCH)
        for k in range(4):
            x = at(d, 9 + k * 3)
            put("walkingSpeed", x, x, 1.38 + R.gauss(0, 0.06), "m/s", PHONE, PHONE_DEV)
            put("walkingStepLength", x, x, 0.76 + R.gauss(0, 0.02), "m", PHONE, PHONE_DEV)
            put("walkingAsymmetry", x, x, max(0, 2.5 + R.gauss(0, 1.2)), "%", PHONE, PHONE_DEV)
            put("walkingDoubleSupport", x, x, 26.5 + R.gauss(0, 1), "%", PHONE, PHONE_DEV)
        if R.random() < 0.6:
            put("headphoneAudioExposure", at(d, 8.2), at(d, 8.9), 68 + R.gauss(0, 5), "dBASPL", PHONE, PHONE_DEV)
    if wd == 6 and not last:
        put("vo2Max", at(d, 12), at(d, 12), 48.5 + 4.2 * frac + R.gauss(0, 0.4), "ml/kg/min", ZEPP, WATCH)
        put("walkingSteadiness", at(d, 12), at(d, 12), 96 + R.gauss(0, 1.5), "%", PHONE, PHONE_DEV)

    # ---------- Waage ----------
    weight += -0.006 + R.gauss(0, 0.05)
    if R.random() < 0.45:
        x = at(d, wake + 0.3)
        put("bodyMass", x, x, weight + R.gauss(0, 0.25), "kg", SCALE)
        put("bodyFatPercentage", x, x, 15.8 - 1.5 * frac + R.gauss(0, 0.4), "%", SCALE)
        put("bodyMassIndex", x, x, weight / 1.84 ** 2, "kg/m2", SCALE)

    # ---------- Essen (nicht jeden Tag erfasst), Koffein, Wasser, Alkohol ----------
    meals = [(7.6, 520), (12.8, 780), (16.2, 260), (19.4, 830)] if R.random() < 0.7 else []
    for mh, kcal in meals:
        mh += R.gauss(0, 0.4) + (1.0 if wd >= 5 else 0)
        if mh >= end_h:
            continue
        x = at(d, mh)
        k = kcal * (0.85 + 0.3 * R.random())
        put("dietaryEnergy", x, x, k, "kcal", FOOD)
        put("dietaryProtein", x, x, k * 0.06, "g", FOOD)
        put("dietaryCarbohydrates", x, x, k * 0.12, "g", FOOD)
        put("dietaryFat", x, x, k * 0.035, "g", FOOD)
        put("dietarySugar", x, x, k * 0.025, "g", FOOD)
        put("dietaryFiber", x, x, k * 0.012, "g", FOOD)
    for ch in [7.8] + ([15.2] if R.random() < 0.35 else []):
        if ch < end_h:
            put("dietaryCaffeine", at(d, ch), at(d, ch), 95, "mg", FOOD)
    if not last:
        put("dietaryWater", at(d, 13), at(d, 13), 1400 + R.random() * 900, "mL", FOOD)
    if drank:
        put("alcoholicBeverages", at(d, 21.5), at(d, 21.5), R.randint(2, 4), "count", FOOD)
    if R.random() < 0.15 and not last:
        put("mindfulSession", at(d, 22.4), at(d, 22.6), 600, "s", PHONE, PHONE_DEV)
    sys.modules[__name__]._drank_prev = drank

os.makedirs(OUT, exist_ok=True)
for d, lines in files.items():
    with open(os.path.join(OUT, f"{d}.jsonl"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
with open(os.path.join(OUT, "_sick.json"), "w") as f:
    json.dump(sick_marks, f)
print(len(files), "Tage,", sum(len(v) for v in files.values()), "Werte")
