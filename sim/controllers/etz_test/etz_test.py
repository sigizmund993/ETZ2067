"""Программа ИСПЫТАНИЙ механики в симуляторе (не для соревнований: по ЕТЗ п. 3.4
программу участник пишет сам). Снимок камерой -> метки ArUco -> гомография ->
шашки по цвету -> перестановки -> парковка. Ground truth берётся только для отчёта."""
import sys, os, math, json, time
import numpy as np, cv2
from controller import Supervisor
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")); sys.path.insert(0, H)
import make_world as W; from sceny import SCENY
Z = W.Z
R = Supervisor()
def _bad(t, v, tb):                                          # ошибка программы — закрыть симулятор, а не ждать
    import traceback; traceback.print_exception(t, v, tb); json.dump(dict(scena=scn, off=off, ok=False, zamechaniya=['программа упала: ' + ''.join(traceback.format_exception(t, v, tb))[-600:]], log=log, vremya_vsego=0, na_perestanovku=[], tochnost=[], spolzlo=0), open(os.path.join(OUT, tag + '.json'), 'w'), ensure_ascii=False, indent=1); R.simulationQuit(1); R.step(int(R.getBasicTimeStep()))
sys.excepthook = _bad
dt = int(R.getBasicTimeStep()); DT = dt / 1000
scn = os.environ.get("ETZ_SCENE") or os.path.basename(R.getWorldPath())[:-4].split("__")[0]
off = tuple(float(v) for v in os.environ.get("ETZ_OFF", "0,0,0").split(","))
rng = np.random.default_rng(int(os.environ.get("ETZ_SEED", "1")))
ERR = float(os.environ.get("ETZ_ERR", "1"))                 # множитель ошибок механики
tag = os.environ.get("ETZ_TAG", scn); OUT = os.path.join(H, "itogi"); os.makedirs(OUT, exist_ok=True)
VMAX, AMAX = math.radians(150), math.radians(600)            # вал руки: 1.67 об/с мотора
M = {n: R.getDevice(n) for n in ("shoulder", "elbow", "lever", "rod", "boom", "z", "spin")}
SEN = {n: R.getDevice(n + "_s") for n in M}
for s in SEN.values(): s.enable(dt)
cup = R.getDevice("cup"); cam = R.getDevice("cam"); cup.enablePresence(dt)
S = np.array(Z["shaft"]); L1, G = Z["L1"], Z["grip"]
# ошибки, которых программа не знает: парковка по датчикам Холла, люфт, длины звеньев, кратность шага
e_t1, e_t2 = rng.normal(0, .15 * ERR), rng.normal(0, .15 * ERR); e_L1, e_G = rng.normal(0, .3 * ERR, 2)
q = dict(t1=136., t2=236., z=38.6, s=0., b=Z["camstow"]); log = []; vpk = 0.; tip_prev = None; tipv = 0.
me = R.getSelf(); rot0 = None; film = os.environ.get("ETZ_FILM"); fr = 0
NOI = [0., 0.]                                               # ошибка остановки (микрошаг, упругость ремня), своя в каждой точке, градусы
def apply():
    a1, a2 = q["t1"] + e_t1 + NOI[0], q["t2"] + e_t2 + NOI[1]
    M["shoulder"].setPosition(math.radians(a1)); M["elbow"].setPosition(math.radians(a2 - a1)); M["lever"].setPosition(math.radians(a2 - 180)); M["rod"].setPosition(math.radians(a1 - a2 + 180))
    M["z"].setPosition(q["z"] / 1000); M["spin"].setPosition(math.radians(q["s"])); M["boom"].setPosition(math.radians(q["b"]))
def step(n=1):
    global tip_prev, tipv, fr
    for _ in range(n):
        apply()
        if R.step(dt) == -1: sys.exit(0)
        p = cup.getSelf().getPosition() if hasattr(cup, "getSelf") else None
        if film and int(R.getTime() / DT) % 10 == 0: R.exportImage(os.path.join(film, "%05d.jpg" % fr), 92); fr += 1
def move(v=1., **to):
    """синхронная трапеция по всем осям"""
    lim = dict(t1=(math.degrees(VMAX), math.degrees(AMAX)), t2=(math.degrees(VMAX), math.degrees(AMAX)), z=(70, 600), s=(700, 6000), b=(200, 900))
    a0 = dict(q); T = 0.; n0 = list(NOI); n1 = rng.normal(0, .05 * ERR, 2) if 't1' in to else n0
    for k, x in to.items():
        d = abs(x - a0[k]); vm, am = lim[k][0] * v, lim[k][1] * v
        T = max(T, d / vm + vm / am if d > vm * vm / am else 2 * math.sqrt(d / am))
    N = max(1, int(T / DT)); 
    for i in range(1, N + 1):
        u = i / N; s = u * u * u * (10 - 15 * u + 6 * u * u)          # плавный старт и стоп
        for k, x in to.items(): q[k] = a0[k] + (x - a0[k]) * s
        NOI[:] = [a + (b - a) * s for a, b in zip(n0, n1)]
        step()
def ik(x, y):
    dx, dy = np.array([x, y]) - S; r2 = dx * dx + dy * dy
    c = (r2 - L1 * L1 - G * G) / (2 * L1 * G)
    if abs(c) > 1: raise ValueError("недостижимо %.1f %.1f" % (x, y))
    e = math.acos(c); t1 = math.atan2(dy, dx) - math.atan2(G * math.sin(e), L1 + G * math.cos(e))
    return math.degrees(t1), math.degrees(t1 + e)
def goto(x, y, z=None, v=1.):
    t1, t2 = ik(x, y); k = dict(t1=t1, t2=t2)
    if z is not None: k["z"] = z
    move(v, **k)
def true_tip():
    a1 = SEN["shoulder"].getValue(); a2 = a1 + SEN["elbow"].getValue()
    return S + [ (L1) * math.cos(a1) + G * math.cos(a2), L1 * math.sin(a1) + G * math.sin(a2)]
# ------------------------------------------------------------------- зрение
DET = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), cv2.aruco.DetectorParameters())
PPM = 8.; HL = 327.; VYS = []
MK = {27: (193., 272.), 28: None, 29: None}
def shot():
    cam.enable(dt); step(6); im = np.frombuffer(cam.getImage(), np.uint8).reshape(cam.getHeight(), cam.getWidth(), 4)[:, :, :3].copy(); cam.disable(); return im
ref = cv2.imread(H + "/textures/list.png"); kr = ref.shape[1] / 210.
rc, ri, _ = DET.detectMarkers(ref); REF = {int(i): c.reshape(4, 2) / kr for c, i in zip(rc, ri.ravel()) if i in (27, 28, 29)}
def vision(im, name=None):
    """-> гомография кадр->лист (мм страницы), список шашек [(x,y страницы, h стопки, цвет, угол, код)]"""
    c, i, _ = DET.detectMarkers(im); c = [x.reshape(4, 2) for x in c]; ids = [] if i is None else [int(v) for v in i.ravel()]
    P = [(a, b) for a, b in zip(ids, c) if a in REF]
    if len(P) < 3: cv2.imwrite(os.path.join(OUT, tag + "_oshibka.png"), cv2.resize(im, None, fx=.35, fy=.35)); print("консоль", math.degrees(SEN["boom"].getValue()), q["b"])
    if len(P) < 3: raise RuntimeError("метки поля: видно %s" % ids)
    Hm, _ = cv2.findHomography(np.vstack([b for _, b in P]).astype(np.float32), np.vstack([REF[a] for a, _ in P]).astype(np.float32), cv2.RANSAC, .6)
    rect = cv2.warpPerspective(im, np.diag([PPM, PPM, 1.]) @ Hm, (int(210 * PPM), int(297 * PPM)))
    nad = cv2.perspectiveTransform(np.float32([[[im.shape[1] / 2, im.shape[0] / 2]]]), Hm)[0, 0]      # точка под объективом
    hsv = cv2.cvtColor(rect, cv2.COLOR_BGR2HSV); sat = ((hsv[:, :, 1] > 85) & (hsv[:, :, 2] > 50)).astype(np.uint8) * 255
    sat = cv2.morphologyEx(sat, cv2.MORPH_OPEN, np.ones((9, 9))); cn, _ = cv2.findContours(sat, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    res = []; dbg = rect.copy(); VYS.clear()
    for k in cn:
        if cv2.contourArea(k) < 250 * PPM * PPM: continue
        # только оттенок верхней крышки: без рамки поля и нижних шашек стопки
        m0 = np.zeros(sat.shape, np.uint8); cv2.drawContours(m0, [k], -1, 255, -1)
        c0 = cv2.minEnclosingCircle(k)[0]; d0 = np.array(c0) - nad * PPM; c0 = np.array(c0) + d0 / (np.linalg.norm(d0) + 1e-9) * 2 * PPM
        yy, xx = np.ogrid[:sat.shape[0], :sat.shape[1]]; R0 = (xx - c0[0]) ** 2 + (yy - c0[1]) ** 2; rr0 = (R0 < (11 * PPM) ** 2) & (R0 > (9.5 * PPM) ** 2) & (hsv[:, :, 1] > 85)
        h0 = hsv[:, :, 0][rr0].astype(int) * 2; h0 = math.degrees(math.atan2(np.sin(np.radians(h0)).mean(), np.cos(np.radians(h0)).mean())) / 2
        dh = np.abs((hsv[:, :, 0].astype(int) - h0 + 90) % 180 - 90); m0[(dh > 9) | (sat == 0)] = 0
        m0 = cv2.morphologyEx(m0, cv2.MORPH_CLOSE, np.ones((5, 5))); cv2.drawContours(m0, cv2.findContours(m0, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, 255, -1); m0 = cv2.morphologyEx(m0, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))
        k = max(cv2.findContours(m0, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
        # верхняя крышка: наибольшая окружность — по радиусу видна высота стопки
        # дальняя от надира дуга — всегда край верхней крышки: по её радиусу видна высота стопки
        hull = cv2.convexHull(k).reshape(-1, 2).astype(float); (hx, hy), rr = cv2.minEnclosingCircle(hull.astype(np.float32))
        pts = k.reshape(-1, 2).astype(float); o = np.array([hx, hy]); d0 = o - nad * PPM; un = d0 / (np.linalg.norm(d0) + 1e-9); rad = rr
        o = o + un * ((hull - o) @ un).max() - un * rr
        for _ in range(12):
            v = pts - o; L = np.hypot(*v.T); g = (np.abs(L - rad) < max(2.5, .06 * rad)) & ((v @ un) > -.1 * L)
            A = np.c_[2 * pts[g], np.ones(g.sum())]; z = np.linalg.lstsq(A, (pts[g] ** 2).sum(1), rcond=None)[0]; o = z[:2]; rad = math.sqrt(z[2] + o @ o)
        h = int(np.clip(round(HL * (1 - 13. * PPM / (rad + .5)) / 5.), 1, 5)); f = HL / (HL - 5. * h); cx, cy = o + .5; px, py = (np.array([cx, cy]) / PPM - nad) / f + nad
        VYS.append(round(HL * (1 - 13. * PPM / (rad + .5)) / 5., 2))
        ring = np.zeros(sat.shape, np.uint8); cv2.circle(ring, (int(cx), int(cy)), int(rad * .92), 255, -1); cv2.circle(ring, (int(cx), int(cy)), int(rad * .76), 0, -1)
        hue = np.median(hsv[:, :, 0][ring > 0]); col = min((("red", 0), ("red", 180), ("yellow", 25), ("green", 60), ("blue", 118), ("magenta", 150)), key=lambda a: abs(a[1] - hue))[0]
        ang = code = None
        for a, b in zip(ids, c):
            if a in REF: continue
            pb = cv2.perspectiveTransform(b.reshape(-1, 1, 2), Hm).reshape(4, 2)
            if np.hypot(*(pb.mean(0) - (cx / PPM, cy / PPM))) < 6: v = pb[1] - pb[0]; ang = math.degrees(math.atan2(-v[1], v[0])); code = a
        res.append(dict(x=px, y=py, h=h, color=col, ang=ang, code=code)); cv2.circle(dbg, (int(cx), int(cy)), int(rad), (0, 0, 0), 3)
    if name:
        qr, _, _ = cv2.QRCodeDetector().detectAndDecode(im); 
        if qr: log.append("QR на шашке прочитан: %s" % qr); 
        cv2.imwrite(os.path.join(OUT, name), cv2.resize(dbg, None, fx=.4, fy=.4, interpolation=cv2.INTER_AREA)); 
    return Hm, res
def page_cell(n): x, y = W.cell(n); return np.array([x - W.SX0, W.SYT - y])
CELLS = [r + str(k) for r in W.ROWS for k in range(9)] + ["Отбой%d" % k for k in range(1, 6)]
def near(p): n = min(CELLS, key=lambda c: np.hypot(*(page_cell(c) - p))); return n, float(np.hypot(*(page_cell(n) - p)))
def page2poly(p, T): return T[0] @ np.array([p[0], -p[1]]) + T[1]
# ------------------------------------------------------------------- ход испытания
t_wall = time.time(); step(40); tr0 = np.array(me.getPosition()); alarm = []
assert not cup.getPresence()
move(b=Z["camwork"] ); step(int(.35 / DT))
im = shot(); (cv2.imwrite(os.path.join(OUT, tag + "_foto.jpg"), im), None)[1] if os.environ.get("ETZ_FOTO") else None; Hm, seen = vision(im, tag + "_kadr.png")
# лист на полигоне: камера знает своё место на роботе; в симуляторе её калибровка — кадр пустого поля без смещения
# (калиброванная на парковке точка под объективом и направление кадра)
cw = math.radians(Z["camwork"]); cp = S + Z["boom"] + np.array([Z["lens"][0] * math.cos(cw), Z["lens"][0] * math.sin(cw)])
hh, ww = im.shape[:2]; pts = np.float32([[[ww / 2, hh / 2]], [[ww / 2, hh / 2 - 800]], [[ww / 2 + 800, hh / 2]]]); pg = cv2.perspectiveTransform(pts, Hm).reshape(3, 2) * [1, -1]
u = pg[1] - pg[0]; rotA = math.atan2(math.sin(cw), math.cos(cw)) - math.atan2(u[1], u[0]) ; Rm = np.array([[math.cos(rotA), -math.sin(rotA)], [math.sin(rotA), math.cos(rotA)]])
ax = SEN["boom"].getValue(); T = (Rm, cp - Rm @ pg[0]); est = T[0] @ np.array([105, -148.5]) + T[1] - (475, 250)
log.append("лист: программа нашла сдвиг %.2f, %.2f мм, поворот %.2f°; на деле %.1f, %.1f, %.1f" % (*est, math.degrees(rotA), *off))
board = {}; log.append("высоты стопок до округления: %s" % VYS)
for r in seen:
    n, e = near(np.array([r["x"], r["y"]])); board[n] = dict(h=r["h"], color=r["color"], p=np.array([r["x"], r["y"]]), ang=r["ang"], code=r["code"], d=e)
log.append("увидела: " + ", ".join("%s %s x%d%s" % (n, b["color"], b["h"], "" if b["ang"] is None else " %.0f°" % b["ang"]) for n, b in board.items()))
real = {}
for c in SCENY[scn]["shashki"]: real[c[0]] = real.get(c[0], 0) + 1
if {n: b["h"] for n, b in board.items()} != real: alarm.append("распознано %s, на деле %s" % ({n: b["h"] for n, b in board.items()}, real))
plan = SCENY[scn]["plan"]
if plan == "dalshe":           # дальше всего вдоль одной оси
    best = max(((abs(W.ROWS.index(a[0]) - W.ROWS.index(b[0])) + abs(int(a[1]) - int(b[1])), a, b) for a in board for b in CELLS[:54] if b not in board and (a[0] == b[0] or a[1] == b[1])), key=lambda v: v[0]); plan = [(best[1], best[2], None)]
elif plan == "liniya":         # одна перестановка -> три центра на прямой вдоль оси или диагонали
    ij = lambda n: np.array([int(n[1]), W.ROWS.index(n[0])]); ok = []
    for a in board:
        o = [ij(n) for n in board if n != a]; d = o[1] - o[0]
        if d[0] and d[1] and abs(d[0]) != abs(d[1]): continue
        s = np.sign(d)
        for k in range(-8, 9):
            c = o[0] + s * k
            if 0 <= c[0] <= 8 and 0 <= c[1] <= 5: nm = W.ROWS[c[1]] + str(c[0]); ok.append((abs(c - ij(a)).sum(), a, nm)) if nm not in board else None
    plan = [(min(ok)[1], min(ok)[2], None)]
log.append("план: " + "; ".join("%s -> %s%s" % (a, b, "" if c is None else " на %.0f°" % c) for a, b, c in plan))
HI = 38.6; tm = []
def settle(): step(int(.12 / DT))
want = []
def ch_nodes(): 
    o = []
    for k in range(len(SCENY[scn]["shashki"])): o.append(np.array(R.getFromDef("CH%d" % k).getPosition()) * 1000)
    return o
for a, b, w in plan:
    t0 = R.getTime(); B = board[a]; hz = 5. * B["h"]; p = page2poly(B["p"], T); goto(*p, z=HI, v=1.); settle()
    c0 = ch_nodes(); cup.turnOn(); move(.6, z=hz + 1.5)
    while not cup.getPresence() and q["z"] > hz - 1.: q["z"] -= .1; step()       # поджатие до 1 мм, как у сильфона
    q["z"] = SEN["z"].getValue() * 1000; step(int(.25 / DT))                      # набор вакуума
    if not cup.getPresence(): alarm.append("нет контакта с шашкой %s" % a)
    move(.6, z=HI); step(int(.05 / DT))
    held = [k for k, (u, v) in enumerate(zip(c0, ch_nodes())) if v[2] - u[2] > 8]
    if len(held) != 1: alarm.append("%s: поднято шашек %d" % (a, len(held)))
    D = board.get(b); hb = D["h"] if D else 0; pb = D["p"] if D and False else page_cell(b); s = 0.
    if w is not None and B["ang"] is not None:
        # угол задан относительно листа; предплечье повернётся вместе с захватом
        t1a, t2a = q["t1"], q["t2"]; t1b, t2b = ik(*page2poly(pb, T)); s = (w - B["ang"] - (t2b - t2a) + 180) % 360 - 180
    t1b, t2b = ik(*page2poly(pb, T)); move(1., t1=t1b, t2=t2b, s=q["s"] + s); settle()
    move(.6, z=5. * (hb + 1) + .3); cup.turnOff(); step(int(.25 / DT)); move(.6, z=HI)
    if s: move(s=0.)
    if B["h"] == 1: del board[a]
    else: B["h"] -= 1
    if D: D["h"] += 1
    else: board[b] = dict(h=1, color=B["color"], p=page_cell(b), ang=w, code=None, d=0)
    want.append((held[0] if held else None, b, w)); tm.append(R.getTime() - t0)
# вернуться на парковку: сначала q2 = 100, потом плечо
move(z=HI); move(t2=q["t1"] + 100.); move(t1=136., t2=236.); im = shot(); _, seen2 = vision(im, tag + "_itog.png"); move(b=Z["camstow"]); step(100)
last = {}
for k, b, w in want: last[k] = (b, w)
errs = []; 
for k, (b, w) in last.items():
    if k is None: continue
    p = ch_nodes()[k]; t = np.array(W.sheet(*W.cell(b), off)); e = float(np.hypot(*(p[:2] - t))); r = R.getFromDef("CH%d" % k).getOrientation(); 
    d = dict(shashka=k, kletka=b, oshibka=round(e, 2), z=round(float(p[2]), 1))
    if w is not None: d["ugol"] = round((math.degrees(math.atan2(r[3], r[0])) - off[2] - w + 180) % 360 - 180, 2)
    errs.append(d)
    if e > 10: alarm.append("%s: мимо центра на %.1f мм" % (b, e))
mv = np.array(me.getPosition()); up = me.getOrientation()[8]
sl = float(np.hypot(*(mv - tr0)[:2]) * 1000)
if up < .9999: alarm.append("робот наклонился %.2f°" % math.degrees(math.acos(min(1, up))))
if sl > .3: alarm.append("основание сползло на %.2f мм" % sl)
res = dict(scena=scn, off=off, ok=not alarm, zamechaniya=alarm, vremya_vsego=round(R.getTime(), 2), na_perestanovku=[round(v, 2) for v in tm], tochnost=errs, spolzlo=round(sl, 3), log=log)
json.dump(res, open(os.path.join(OUT, tag + ".json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False)); sys.stdout.flush()
if not os.environ.get("ETZ_GUI"): R.simulationQuit(0); R.step(dt)
