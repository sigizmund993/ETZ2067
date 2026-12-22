#!/usr/bin/env python3
"""zvenya.json + meshes -> worlds/etz.wbt. Использование: make_world.py [сцена] [dx dy поворот листа] [файл]
Координаты мира = координаты полигона, м (ЕТЗ п. 2.1)."""
import json, os, sys, math
H = os.path.dirname(os.path.abspath(__file__)); Z = json.load(open(H + "/zvenya.json"))
COL = dict(black=(.045, .047, .05, .45, 0), orange=(1, .17, 0, .4, 0), alu=(.75, .76, .78, .3, 1), steel=(.55, .56, .58, .3, 1), ply=(.05, .05, .055, .7, 0),
           brass=(.8, .55, .2, .3, 1), dark=(.02, .02, .025, .5, 0), pcb=(.01, .16, .06, .4, 0), red=(.7, .01, .01, .35, 0), white=(.8, .8, .78, .6, 0), servo=(.02, .12, .5, .4, 0))
CH = dict(red=(.72, .01, .01), green=(.01, .4, .04), blue=(.01, .06, .7), yellow=(.9, .65, .01), magenta=(.6, .01, .5))
ROWS = "АБВГДЕ"
SX0, SYT = 370.0, 398.5
def cell(n):
    if n.startswith("Отбой"): X, Y = 252.0, 28.0 * int(n[5:])
    else: X, Y = 28.0 * int(n[1:]), 28.0 * (ROWS.index(n[0]) + 1)
    return SX0 + 193 - Y, SYT - 272 + X
def sheet(x, y, off):
    a = math.radians(off[2]); cx, cy = 475., 250.; dx, dy = x - cx, y - cy
    return cx + off[0] + dx * math.cos(a) - dy * math.sin(a), cy + off[1] + dx * math.sin(a) + dy * math.cos(a)
def app(c):
    r = COL[c]; return "appearance PBRAppearance { baseColor %g %g %g roughness %g metalness %g }" % r
def meshes(l):
    return "\n".join('Shape { %s geometry Mesh { url ["../meshes/%s"] } }' % (app(c), f) for c, f, _ in Z["links"][l]["mesh"])
def phys(l):
    r = Z["links"][l]; return "physics Physics { density -1 mass %.4f centerOfMass [%.4f %.4f %.4f] inertiaMatrix [%.4g %.4g %.4g, %.4g %.4g %.4g] }" % (r["m"], *r["c"], *r["I"])
def bbox(x, y, z, sx, sy, sz): return "Pose { translation %g %g %g children [ Box { size %g %g %g } ] }" % (x, y, z, sx, sy, sz)
def hinge(name, anchor, axis, end, tq, pos=0, vel=20):
    return """HingeJoint { jointParameters HingeJointParameters { axis %s anchor %g %g %g position %g }
 device [ RotationalMotor { name "%s" maxTorque %g maxVelocity %g controlPID 60 0 0 } PositionSensor { name "%s_s" } ]
 endPoint %s }""" % (axis, *anchor, pos, name, tq, vel, name, end)
def solid(l, extra="", bo="", tr=(0, 0, 0), rot=0, kind="Solid", name=None, ph=True):
    return """%s { translation %g %g %g rotation 0 0 1 %g name "%s" children [ %s %s ] %s %s }""" % (kind, *tr, rot, name or l, meshes(l), extra,
           ("boundingObject " + bo) if bo else "", phys(l) if ph else "")
def world(checkers, off=(0, 0, 0), cam=True, title="ETZ"):
    L1, lev, gr = Z["L1"] / 1000, Z["lev"] / 1000, Z["grip"] / 1000
    P = [math.radians(v) for v in (136, 100)]                    # парковка: плечо, локоть
    t2 = P[0] + P[1]; z0 = 0.0386
    # присоска: цилиндр губы; только она и шашка касаются друг друга
    spin = solid("spindle", bo="Pose { translation 0 0 0.004 children [ Cylinder { radius 0.004 height 0.008 } ] }", tr=(gr, 0, 0), kind="VacuumGripper", name="cup")
    spin = spin[:-1] + ' tensileStrength 3 shearStrength 3 contactMaterial "cup" }'
    car = solid("carriage", hinge("spin", (gr, 0, 0), "0 0 1", spin, .3), tr=(0, 0, z0))
    fore = solid("forearm", 'SliderJoint { jointParameters JointParameters { axis 0 0 1 position %g } device [ LinearMotor { name "z" maxForce 4 maxVelocity 0.12 minPosition 0 maxPosition 0 controlPID 40 0 0 } PositionSensor { name "z_s" } ] endPoint %s }' % (z0, car),
                 tr=(L1, 0, 0), rot=P[1])
    fore = fore.replace("minPosition 0 maxPosition 0 ", "")
    sh = solid("shoulder", hinge("elbow", (L1, 0, 0), "0 0 1", fore, 2.0, P[1]), rot=P[0])
    rod = solid("rod", tr=(lev, 0, 0), rot=P[0] - (t2 - math.pi))
    lv = solid("lever", hinge("rod", (lev, 0, 0), "0 0 1", rod, .5, P[0] - (t2 - math.pi)), rot=t2 - math.pi)
    bx, by = [v / 1000 for v in Z["boom"]]; ln = [v / 1000 for v in Z["lens"]]
    camn = 'Camera { translation %g %g %g rotation 0 1 0 1.5707963 name "cam" fieldOfView 1.047 width 3264 height 2448 near 0.02 far 2 noise 0.01 antiAliasing TRUE }' % (ln[0], ln[1], ln[2] - .001)
    bm = solid("boom", camn if cam else "", tr=(bx, by, 0), rot=math.radians(Z["camstow"]))
    r0 = Z["robot0"]
    bo = "Group { children [ %s %s ] }" % (bbox((38 - r0[0]) / 1000, (22.5 - r0[1]) / 1000, .003, .226, .225, .006), bbox((-125 - r0[0]) / 1000, (-115 - r0[1]) / 1000, .003, .120, .180, .006))
    rob = 'Robot { translation %g %g 0.0002 name "ETZ" controller "etz_test" supervisor TRUE children [ %s %s %s %s ] boundingObject %s contactMaterial "ply" %s }' % (
        Z["shaft"][0] / 1000, Z["shaft"][1] / 1000, meshes("base"), hinge("shoulder", (0, 0, 0), "0 0 1", sh, 1.6, P[0]), hinge("lever", (0, 0, 0), "0 0 1", lv, 1.6, t2 - math.pi),
        hinge("boom", (bx, by, 0), "0 0 1", bm, .3, math.radians(Z["camstow"])), bo, phys("base"))
    o = ['#VRML_SIM R2025a utf8', 'WorldInfo { title "%s" basicTimeStep 4 lineScale 0.05 contactProperties [ ContactProperties { material1 "ply" coulombFriction [0.35] } ContactProperties { material1 "cup" coulombFriction [0.8] softCFM 0.1 bounce 0 } ContactProperties { bounce 0 softCFM 0.0002 } ] }' % title,
         'Viewpoint { orientation -0.2144 0.0764 0.9738 2.4732 position 1.12 -0.42 0.62 fieldOfView 0.95 near 0.01 }',
         'Background { skyColor [ 0.55 0.57 0.6 ] luminosity 0.9 }',
         'DirectionalLight { direction -0.4 0.5 -1 intensity 2.2 castShadows TRUE ambientIntensity 0.4 }', 'DirectionalLight { direction 0.6 -0.2 -1 intensity 1.0 }',
         'Solid { translation 0.3 0.25 -0.02 name "stol" children [ Shape { appearance PBRAppearance { baseColor 0.55 0.55 0.55 roughness 0.8 metalness 0 } geometry DEF T Box { size 0.9 0.8 0.04 } } ] boundingObject USE T }']
    for i, (x, y, w, h, c) in enumerate(((175, 250, 350, 500, ".72 .80 .92"), (475, 460, 250, 80, ".80 .90 .74"), (475, 40, 250, 80, ".80 .90 .74"), (475, 250, 250, 330, ".85 .85 .85"))):
        o.append('Pose { translation %g %g 0.00005 children [ Shape { appearance PBRAppearance { baseColor %s roughness 0.9 metalness 0 } geometry Plane { size %g %g } } ] }' % (x / 1000, y / 1000, c, w / 1000, h / 1000))
    cx, cy = sheet(475, 250, off)
    o.append('Pose { translation %g %g 0.0001 rotation 0 0 1 %g children [ Shape { appearance PBRAppearance { baseColorMap ImageTexture { url ["../textures/list.png"] } roughness 0.9 metalness 0 } geometry Plane { size 0.21 0.297 } } ] }' % (cx / 1000, cy / 1000, math.radians(off[2])))
    cnt = {}
    for k, c in enumerate(checkers):
        n, col = c[:2]; tag = c[2] if len(c) > 2 else None; ang = c[3] if len(c) > 3 else 0.; ex, ey = (c[4], c[5]) if len(c) > 5 else (0, 0)
        lvl = cnt.get(n, 0); cnt[n] = lvl + 1
        x, y = sheet(*cell(n), off)
        top = 'Pose { translation 0 0 0.00256 children [ Shape { appearance PBRAppearance { baseColorMap ImageTexture { url ["../textures/%s.png"] } roughness 0.9 metalness 0 } geometry Plane { size 0.0167 0.0167 } } ] }' % tag if tag else ""
        o.append('DEF CH%d Solid { translation %.5f %.5f %.5f rotation 0 0 1 %.5f name "ch%d" model "%s" children [ Shape { appearance PBRAppearance { baseColor %g %g %g roughness 0.55 metalness 0 } geometry DEF C%d Cylinder { radius 0.013 height 0.005 subdivision 48 } } %s ] boundingObject USE C%d physics Physics { density -1 mass 0.0075 } }'
                 % (k, (x + ex) / 1000, (y + ey) / 1000, .0025 + .005 * lvl + .0002, math.radians(ang + off[2]), k, col, *CH[col], k, top, k))
    o.append(rob)
    return "\n".join(o)
if __name__ == "__main__":
    import importlib.util
    s = importlib.util.spec_from_file_location("sc", H + "/sceny.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    name = sys.argv[1] if len(sys.argv) > 1 else "zad1"
    off = tuple(float(v) for v in sys.argv[2:5]) if len(sys.argv) > 4 else (0, 0, 0)
    out = sys.argv[5] if len(sys.argv) > 5 else H + "/worlds/%s.wbt" % name
    open(out, "w").write(world(m.SCENY[name]["shashki"], off, title=name))
