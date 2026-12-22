"""ETZ_Robot.FCStd -> сетки звеньев для Webots (sim/meshes/*.stl, zvenya.json).

flatpak run --env=ETZ_DOC=/путь/ETZ_Robot.FCStd --command=FreeCADCmd org.freecad.FreeCAD /путь/sim/export_webots.py
Каждое звено — в своей СК (м): начало на оси шарнира, поворот снят. Цвет —
отдельная сетка. Массы — из proverka_etz (MASS_FIXED, RHO)."""
import FreeCAD as App, os, sys, io, json, math, re
import Part, Mesh, MeshPart
V = App.Vector
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = App.openDocument(os.environ.get("ETZ_DOC", os.path.join(R, "ETZ_Robot.FCStd")))
src = io.open(os.path.join(R, "proverka_etz.FCMacro"), encoding="utf-8").read()
ns = {"__name__": "p", "__file__": os.path.join(R, "proverka_etz.FCMacro")}
exec(compile(src, "p", "exec"), ns)
D, E, P = d.getObject("Drive"), d.getObject("Etz"), d.getObject("Poza")

def gl(o):
    s = Part.getShape(o, "", needSubElement=False, transform=True).copy()
    p = App.Placement(); q = o.getParentGeoFeatureGroup()
    while q: p = q.Placement.multiply(p); q = q.getParentGeoFeatureGroup()
    s.Placement = p.multiply(s.Placement); return s

S = V(D.PulleyAxisX.Value, D.ArmAxisY.Value, 0)
t1, q2 = P.ShoulderAngle.Value, P.Tube2Angle.Value
t2 = t1 + q2
fl = E.FloorZ.Value
def pol(r, a): return V(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), 0)
EL = S + pol(D.PivotX.Value, t1)
LV = S + pol(D.LeverLen.Value, P.LeverAngle.Value)
boom = d.getObject("Part_CamBoom").Placement.Base
mz = E.MagnetZ.Value
SPIN = ("CR_GearSp", "CR_Ext", "CR_InnerSp", "CR_CupHolder", "CR_HolderNut", "CR_Cup1", "CR_Screw")
tip = EL + pol(156.0, t2)
# звено -> (начало, поворот)
FR = {"base": (V(S.x, S.y, fl), 0), "shoulder": (V(S.x, S.y, fl), t1), "lever": (V(S.x, S.y, fl), P.LeverAngle.Value),
      "forearm": (V(EL.x, EL.y, fl), t2), "rod": (V(LV.x, LV.y, fl), t1),
      "carriage": (V(EL.x, EL.y, fl + mz), t2), "spindle": (V(tip.x, tip.y, fl + mz), t2),
      "boom": (V(boom.x, boom.y, fl), E.CamAngle.Value)}
carr = {o.Name for o in d.getObject("Part_Carr").Group}
bm = {o.Name for o in d.getObject("Part_CamBoom").Group}
def link(n):
    if n in SPIN: return "spindle"
    if n in carr: return "carriage"
    if n in bm or n == "DK_CAM_HubCap": return "boom"
    g = ns["group_of"](n); return "base" if g == "static" else g
BLK, ORG, ALU, STL, PLY, BRS, DRK = "black", "orange", "alu", "steel", "ply", "brass", "dark"
def color(n, lab):
    if n.startswith("DK_") and n != "DK_MotorCap" or n in ("EF_GearZ", "CR_GearSp", "CR_GearRt", "CAM_GearSv", "PW_SpOut"): return ORG
    if n in ("Body", "Body001"): return DRK
    if n.startswith(("Body_Tube", "CAM_Mast", "CAM_Boom", "Pulley", "Driver2", "PR_Up", "PV_SpIn")) and n != "CAM_BoomX": return ALU
    if "анера" in lab: return PLY
    if n.startswith(("FR_Std", "EL_PcbStd")) or "ставка" in lab: return BRS
    if n == "EL_Board": return "pcb"
    if n == "EL_Estop": return "red"
    if n.startswith("EL_Breadboard"): return "white"
    if "SG90" in lab and "Серво" in lab: return "servo"
    if n.startswith(("BRG", "RD_", "EF_Rail", "CR_Block", "CR_Brg", "PV_", "CAM_Wash", "CAM_StudNut", "CAM_Brg")) or "айка" in lab or "айба" in lab: return STL
    if "инт" in lab or n.startswith(("FR_Belt", "EL_", "CR_Cup1", "CAM_Lens", "CAM_Board")): return DRK
    return BLK
def mass(n, s):
    if n in ns["MASS_FIXED"]: return ns["MASS_FIXED"][n]
    for pr, rho in ns["RHO"]:
        if n.startswith(pr): return s.Volume / 1000 * rho
    if n in ("Pulley", "Driver2"): return 8.0
    return s.Volume / 1000 * 7.85
out = {k: dict(m=0.0, c=[0, 0, 0], mesh=[], pts=[]) for k in FR}; acc = {}
for o in d.Objects:
    if o.TypeId not in ("PartDesign::Body", "Part::Feature", "App::Link"): continue
    if o.Name.startswith("PG_") or o.TypeId == "PartDesign::Body" and not o.Group: continue
    if o.TypeId == "Part::Feature" and o.getParentGeoFeatureGroup() is None: continue
    try: s = gl(o)
    except Exception as e: print("пропуск", o.Name, e); continue
    if s.isNull() or not s.Faces: continue
    l = link(o.Name); b, a = FR[l]
    m = mass(o.Name, s); c = s.BoundBox.Center if o.Name == "EL_Board" else s.CenterOfGravity if hasattr(s, "CenterOfGravity") else s.BoundBox.Center
    inv = App.Placement(b, App.Rotation(V(0, 0, 1), a)).inverse(); c = inv.multVec(c)
    r = out[l]; r["m"] += m; r["c"] = [r["c"][i] + m * c[i] for i in range(3)]
    bb = s.BoundBox; r["pts"].append((m, tuple(c), (bb.XLength, bb.YLength, bb.ZLength)))
    if o.Name == "EL_Board":
        s = Part.makeCompound([x for x in s.Solids if x.BoundBox.DiagonalLength > 3.0])
    me = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.15, AngularDeflection=0.6)
    mt = inv.toMatrix(); me.transform(mt)
    acc.setdefault((l, color(o.Name, o.Label)), []).append(me)
for (l, c), L in acc.items():
    M = Mesh.Mesh()
    for x in L: M.addMesh(x)
    M.transform(App.Matrix(*[(.001 if i in (0, 5, 10) else 1. if i == 15 else 0.) for i in range(16)]))
    f = "%s_%s.stl" % (l, c); M.write(os.path.join(R, "sim", "meshes", f)); out[l]["mesh"].append([c, f, M.CountFacets])
for r in out.values(): r["c"] = [x / max(r["m"], 1e-9) / 1000 for x in r["c"]]; r["m"] /= 1000
# инерция относительно центра масс звена: детали — бруски по габаритам + Штейнер, кг·м2
for r in out.values():
    I = [0.0] * 6
    for m, c, b in r.pop("pts"):
        m /= 1000.; x, y, z = [c[i] / 1000 - r["c"][i] for i in range(3)]; bx, by, bz = [v / 1000 for v in b]
        I[0] += m * (y * y + z * z + (by * by + bz * bz) / 12); I[1] += m * (x * x + z * z + (bx * bx + bz * bz) / 12); I[2] += m * (x * x + y * y + (bx * bx + by * by) / 12)
        I[3] -= m * x * y; I[4] -= m * x * z; I[5] -= m * y * z
    r["I"] = [max(v, 1e-6) for v in I[:3]] + I[3:]
lens = gl(d.getObject("CAM_Lens")).BoundBox
bi = App.Placement(*[FR["boom"][0], App.Rotation(V(0, 0, 1), FR["boom"][1])]).inverse().multVec(V(lens.Center.x, lens.Center.y, lens.ZMin))
json.dump(dict(links=out, shaft=[E.PolyShaftX.Value, E.PolyShaftY.Value], robot0=[S.x, S.y], L1=D.PivotX.Value, lev=D.LeverLen.Value, grip=156.0,
               boom=[boom.x - S.x, boom.y - S.y], lens=list(bi), camwork=E.CamWork.Value, camstow=E.CamStow.Value),
          open(os.path.join(R, "sim", "zvenya.json"), "w"), indent=1, ensure_ascii=False)
print("масса", sum(r["m"] for r in out.values()), {k: (round(r["m"], 3), r["mesh"]) for k, r in out.items()})
sys.stdout.flush(); os._exit(0)
