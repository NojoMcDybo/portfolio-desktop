"""Erfundene Aufnahmen für die GemX-Vergleich-Demo im Portfolio: ausgedachte Bewegungen, keine Messdaten und keine Videos
echter Personen. Die Xsens-Seite ist ein Skelett aus 15 Gelenken (60 Hz). Die GemX-Seite ist dieselbe Bewegung, wie eine
Kamera-Schätzung sie typischerweise verfehlt. Verglichen wird mit dem echten Code des Programms (vergleich_app.compare_record).

Aufruf (Python mit numpy, z. B. predimo-sync/.venv-soma):
  python gen.py <Quellordner eines GemX-Vergleich-Release> <Zielordner>
Ziel im Portfolio: apps/gemx. Schreibt <Ziel>/index.html (Programmseite mit shim/app-gemx.js), library.json, groups.json und rec/<key>.json. Deterministisch (fester Seed)."""
import json, math, sys
from pathlib import Path

import numpy as np

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(SRC))
import compare as c  # noqa: E402
import vergleich_app as va  # noqa: E402

RNG = np.random.default_rng(20261125)
XS_HZ = 60

# ---------- Skelett (Meter, Welt: x vorne, y links, z oben) ----------
PELVIS_H, HIP_W, THIGH, SHANK = 0.98, 0.095, 0.44, 0.43
TRUNK, NECK_HEAD, SHOULDER_W, UPPER, FORE = 0.52, 0.21, 0.185, 0.29, 0.26


def rot_z(a):
    ca, sa = math.cos(a), math.sin(a)
    return np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]])


def limb(root, down, fwd, side, flex1, abd, flex2, l1, l2, bend_dir=1):
    """Zwei Glieder ab root: flex1 dreht von 'down' nach 'fwd', abd nach 'side', flex2 knickt das zweite Glied
    (bend_dir = +1 Knie nach hinten / -1 Ellbogen nach vorn). Rückgabe: Mittelgelenk, Endpunkt."""
    d1 = down * math.cos(flex1) * math.cos(abd) + fwd * math.sin(flex1) * math.cos(abd) + side * math.sin(abd)
    perp = fwd * math.cos(flex1) - down * math.sin(flex1)
    d2 = d1 * math.cos(flex2) - bend_dir * perp * math.sin(flex2)
    mid = root + l1 * d1
    return mid, mid + l2 * d2


def pose(p):
    """p: Bewegungsparameter eines Bilds -> (15, 3) in compare.NAMES-Reihenfolge."""
    R = rot_z(p.get("yaw", 0.0))
    fwd, left, up = R @ [1, 0, 0], R @ [0, 1, 0], np.array([0, 0, 1.0])
    pel = np.array([p.get("x", 0.0), p.get("y", 0.0), p.get("z", PELVIS_H)])
    lean = p.get("lean", 0.0)
    trunk_dir = up * math.cos(lean) + fwd * math.sin(lean)
    neck = pel + TRUNK * trunk_dir
    head = neck + NECK_HEAD * (trunk_dir * 0.95 + fwd * 0.12)
    J = {"pelvis": pel, "neck": neck, "head": head}
    for s, sgn in (("r", -1), ("l", 1)):
        hip = pel + sgn * HIP_W * left
        knee, ankle = limb(hip, -up, fwd, sgn * left, p.get(f"{s}hip", 0), p.get(f"{s}habd", 0), p.get(f"{s}knee", 0), THIGH, SHANK, 1)
        sh = neck + sgn * SHOULDER_W * left - 0.04 * trunk_dir
        tdown = -trunk_dir
        tfwd = fwd * math.cos(lean) - up * math.sin(lean)
        elb, wri = limb(sh, tdown, tfwd, sgn * left, p.get(f"{s}sh", 0.1), p.get(f"{s}sabd", 0.12), p.get(f"{s}elb", 0.25), UPPER, FORE, -1)
        J.update({f"{s}_hip": hip, f"{s}_knee": knee, f"{s}_ankle": ankle, f"{s}_shoulder": sh, f"{s}_elbow": elb, f"{s}_wrist": wri})
    # Füße auf dem Boden halten (außer im Sprung): Becken so weit absenken, dass der tiefere Knöchel bei 0,08 m steht
    if not p.get("air"):
        low = min(J["r_ankle"][2], J["l_ankle"][2])
        for k in J:
            J[k] = J[k] + np.array([0, 0, 0.08 - low])
    else:
        for k in J:
            J[k] = J[k] + np.array([0, 0, p["air"]])
    return np.array([J[n] for n in c.NAMES])


def smooth01(x):
    return 0.5 - 0.5 * math.cos(math.pi * min(1, max(0, x)))


# ---------- Bewegungen: Parameter als Funktion der Zeit (s) ----------
def squat(t, reps=3, period=3.2):
    ph = (t % period) / period if t < reps * period else 0
    a = math.sin(math.pi * ph) ** 2
    return {"rhip": 1.6 * a, "lhip": 1.6 * a, "rknee": 2.0 * a, "lknee": 2.0 * a, "lean": 0.55 * a,
            "rsh": 0.1 + 1.45 * a, "lsh": 0.1 + 1.45 * a, "relb": 0.15, "lelb": 0.15}


def cmj(t, reps=3, period=3.4):
    ph = (t % period) / period if t < reps * period else 0.99
    dip = math.sin(math.pi * min(1, ph / 0.35)) ** 2 if ph < 0.35 else 0
    fly = ph >= 0.35 and ph < 0.52
    h = 0.34 * math.sin(math.pi * (ph - 0.35) / 0.17) if fly else 0
    land = math.sin(math.pi * (ph - 0.52) / 0.2) ** 2 * 0.6 if 0.52 <= ph < 0.72 else 0
    k = dip + land
    swing = -0.6 * dip + (2.6 if fly else 0) * math.sin(math.pi * (ph - 0.35) / 0.17) if ph < 0.52 else 0.3 * land
    return {"rhip": 1.2 * k, "lhip": 1.2 * k, "rknee": 1.6 * k, "lknee": 1.6 * k, "lean": 0.4 * k,
            "rsh": swing, "lsh": swing, "relb": 0.3, "lelb": 0.3, "air": h if fly else 0}


def lunge(t, side="l", reps=3, period=3.6):
    ph = (t % period) / period if t < reps * period else 0
    a = math.sin(math.pi * ph) ** 2
    f, b = side, "r" if side == "l" else "l"
    return {f + "hip": 1.35 * a, f + "knee": 1.55 * a, b + "hip": -0.45 * a, b + "knee": 1.5 * a, "lean": 0.08 * a,
            "rsh": 0.05, "lsh": 0.05, "rsabd": 0.35, "lsabd": 0.35, "relb": 1.4, "lelb": 1.4, "x": 0.25 * a}


def jack(t, reps=8, period=1.15):
    ph = (t % period) / period if t < reps * period else 0
    a = math.sin(math.pi * ph) ** 2
    hop = 0.07 * abs(math.sin(2 * math.pi * ph)) if t < reps * period else 0
    return {"rhabd": 0.32 * a, "lhabd": 0.32 * a, "rsabd": 0.15 + 2.75 * a, "lsabd": 0.15 + 2.75 * a,
            "relb": 0.15, "lelb": 0.15, "rknee": 0.15 * (1 - a), "lknee": 0.15 * (1 - a), "rhip": 0.08, "lhip": 0.08, "air": hop}


def arm_circles(t, period=1.6):
    w = 2 * math.pi * t / period
    return {"rsh": 1.4 + 1.3 * math.sin(w), "lsh": 1.4 + 1.3 * math.sin(w + math.pi), "rsabd": 0.4 + 0.3 * math.cos(w),
            "lsabd": 0.4 + 0.3 * math.cos(w + math.pi), "relb": 0.1, "lelb": 0.1}


def walk(t, speed=1.15, cad=1.85):
    w = 2 * math.pi * cad / 2 * t
    turn = smooth01((t - 4.2) / 1.4) * math.pi  # nach 4 s umdrehen und zurück
    x = speed * (min(t, 4.2) - max(0.0, t - 5.6)) - 2.0
    return {"x": x, "yaw": turn, "rhip": 0.42 * math.sin(w), "lhip": -0.42 * math.sin(w),
            "rknee": 0.55 * max(0, math.sin(w - 1.2)) + 0.1, "lknee": 0.55 * max(0, math.sin(w + math.pi - 1.2)) + 0.1,
            "rsh": -0.35 * math.sin(w), "lsh": 0.35 * math.sin(w), "relb": 0.35, "lelb": 0.35}


def turn_jump(t, reps=2, period=4.0):
    ph = (t % period) / period if t < reps * period else 0.99
    p = cmj(ph * 3.4, reps=1)
    p["yaw"] = (2 * math.pi * smooth01((ph - 0.35) / 0.17) if ph >= 0.35 else 0) + 2 * math.pi * int(t // period) * (t < reps * period)
    return p


# (Nr, Datum, Name, Ansicht, Bewegung, Dauer s, Schwierigkeit: Tiefe, Verdeckung, Seitentausch)
RECS = [
    (101, "20261103", "Kniebeuge", "Vorne", squat, 10.5, 1.0, 0.2, 0),
    (102, "20261103", "Kniebeuge", "Seite", squat, 10.5, 1.2, 0.9, 0),
    (103, "20261103", "Countermovement Sprung", "Vorne", cmj, 11.0, 1.3, 0.3, 0),
    (104, "20261103", "Countermovement Sprung", "Seite", cmj, 11.0, 1.5, 1.0, 0.02),
    (105, "20261104", "Ausfallschritt L", "Vorne", lambda t: lunge(t, "l"), 11.5, 1.1, 0.4, 0),
    (106, "20261104", "Ausfallschritt R", "Seite", lambda t: lunge(t, "r"), 11.5, 1.3, 1.0, 0.03),
    (107, "20261104", "Hampelmann", "Vorne", jack, 9.5, 0.9, 0.2, 0),
    (108, "20261104", "Hampelmann", "Hinten", jack, 9.5, 1.1, 0.5, 0.04),
    (109, "20261105", "Armkreisen", "Vorne", arm_circles, 8.0, 0.8, 0.3, 0),
    (110, "20261105", "Gehstrecke", "Seite", walk, 9.0, 1.6, 0.8, 0.05),
    (111, "20261105", "Drehsprung", "Vorne", turn_jump, 8.5, 1.8, 0.7, 0.08),
]
GROUPS = [("g1", "Sprünge", 0, (103, 104, 111)), ("g2", "Kniebeugen und Ausfallschritte", 3, (101, 102, 105, 106)),
          ("g3", "Seitenansicht", 6, (102, 104, 106, 110))]


def camera(view):
    """Kamera 3,6 m entfernt in 1,1 m Höhe; Rückgabe: Position, rechts, unten, vorwärts (Kameraachsen in Weltkoordinaten)."""
    ang = {"Vorne": 0.0, "Seite": math.pi / 2, "Hinten": math.pi}[view] + 0.12
    pos = np.array([3.6 * math.cos(ang), 3.6 * math.sin(ang), 1.1])
    f = -pos * np.array([1, 1, 0]); f = f / np.linalg.norm(f)
    right = np.cross(f, [0, 0, 1.0]); right /= np.linalg.norm(right)
    return pos, right, -np.array([0, 0, 1.0]), f


def ar1(n, rho, sd):
    x = np.zeros(n)
    e = RNG.normal(0, sd * math.sqrt(1 - rho * rho), n)
    for i in range(1, n):
        x[i] = rho * x[i - 1] + e[i]
    return x


def make(nr, date, name, view, move, dur, depth, occl, swap):
    pre, post = 1.4 + 0.4 * RNG.random(), 1.0
    # Xsens: 60 Hz, startet vor dem Video
    tx = np.arange(0, pre + dur + post, 1 / XS_HZ)
    xs = np.array([pose(move(max(0.0, t - pre))) for t in tx])
    xs += RNG.normal(0, 0.002, xs.shape)  # Sensorrauschen
    # GemX: 30 Hz ab dem Videostart; Beugungen werden in der Tiefe unterschätzt (8–12 %)
    tg = np.arange(0, dur, 1 / c.FPS)
    under = 0.9 - 0.03 * depth

    def gpose(t):
        p = dict(move(t))
        for k in list(p):
            if k.endswith(("knee", "hip", "elb")) and isinstance(p[k], float):
                p[k] *= under
        return pose(p)

    g = np.array([gpose(t) for t in tg])
    n, J = g.shape[0], g.shape[1]
    # feste Versätze je Gelenk (Modellskelett ≠ Xsens-Segmente): Kopf/Nacken deutlich, Hüfte mittel
    off = {"head": [-0.05, 0, -0.11], "neck": [-0.03, 0, -0.06], "r_hip": [0, -0.03, 0.04], "l_hip": [0, 0.03, 0.04],
           "pelvis": [0, 0, 0.03], "r_shoulder": [0, 0.02, -0.02], "l_shoulder": [0, -0.02, -0.02]}
    for k, v in off.items():
        g[:, c.IDX[k]] += v
    cpos, right, down, fwd = camera(view)
    # in Kamerakoordinaten (x rechts, y unten, z vorwärts)
    rel = g - cpos
    cam = np.stack([rel @ right, rel @ down, rel @ fwd], -1)
    # Fehler: ganzer Körper wandert in der Tiefe, Gelenke zittern (in der Tiefe stärker), verdeckte Seite schlechter
    cam[:, :, 2] += ar1(n, 0.985, 0.045 * depth)[:, None] + 0.03 * depth
    cam[:, :, :2] += ar1(n, 0.95, 0.008)[:, None, None]
    far = [c.IDX[x] for x in c.NAMES if x.startswith("l_" if view == "Seite" else "r_" if view == "Hinten" else "-")]
    jit = np.ones(J) * 1.0
    jit[far] += 1.5 * occl
    cam[:, :, :2] += RNG.normal(0, 0.009, (n, J, 2)) * jit[None, :, None]
    cam[:, :, 2] += RNG.normal(0, 0.028 * depth, (n, J)) * jit[None, :]
    cam *= 0.975  # GemX zeichnet die Person etwas kleiner
    # Seitentausch der Beine für kurze Stücke
    if swap:
        i = 0
        while i < n:
            if RNG.random() < swap * 0.35:
                L = int(RNG.integers(4, 12))
                for a, b in c.SWAPS["Beine"]:
                    ia, ib = c.IDX[a], c.IDX[b]
                    cam[i:i + L, [ia, ib]] = cam[i:i + L, [ib, ia]]
                i += L + 30
            i += 1
    m = {"segments": [s for _, s in c.JOINTS], "frames": [{"t": float(t), "position": f.reshape(-1).tolist()} for t, f in zip(tx, xs)]}
    stem = f"{nr}_{date}_Demo_{name.replace(' ', '')}_{view}"
    rec = va.compare_record(m, cam, stem)
    return stem, rec, len(tx), n


OUT.mkdir(parents=True, exist_ok=True)
(OUT / "rec").mkdir(exist_ok=True)
items = []
for r in RECS:
    stem, rec, nx, ng = make(*r)
    key = va.rec_key(stem)
    (OUT / "rec" / f"{key}.json").write_text(json.dumps(rec, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    name, view, date = c.display_name(stem)
    items.append({"key": key, "nr": key[:3], "stem": stem, "name": name, "view": view, "date": date,
                  "has": {"mvnx": True, "gemx": True, "video": False},
                  # Größen wie bei echten Dateien dieser Länge (MVNX ~ 9 kB je Bild, hpe_results.pt ~ 2,3 kB je Bild)
                  "size": {"mvnx": nx * 9100, "gemx": ng * 2300}, "card": va.card(rec)})
    s = rec["summary"]
    print(f"{key} {name:26} {view:6} PA {s['pa_mpjpe_mm']:6.1f} mm  Knie R {s['angle_rmse_deg']['Knie R']:4.1f}°  sync {rec['sync']}")
(OUT / "library.json").write_text(json.dumps({"root": "C:\\Users\\Demo\\Bewegungsdaten", "items": items}, ensure_ascii=False), encoding="utf-8")
keys = {int(it["nr"]): it["key"] for it in items}
groups = {"groups": [{"id": i, "name": n, "color": col} for i, n, col, _ in GROUPS], "members": {}}
for i, _, _, nrs in GROUPS:
    for nr in nrs:
        groups["members"].setdefault(keys[nr], []).append(i)
(OUT / "groups.json").write_text(json.dumps(groups, ensure_ascii=False), encoding="utf-8")
page = c.page(dict(c.meta(), recordings=[], app=True))
(OUT / "index.html").write_text(page.replace("<head>", '<head>
<script src="../../shim/app-gemx.js"></script>', 1), encoding="utf-8")  # Attrappe statt Python-Server
print(len(items), "Aufnahmen")
