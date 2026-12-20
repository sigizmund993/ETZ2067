import math, Part, FreeCAD as App
from PySide import QtCore
V = App.Vector
ns = {'__name__': 'prov'}
exec(compile(open('/home/semen/ETZ2067/proverka_etz.FCMacro', encoding='utf-8').read(), 'p', 'exec'), ns)

def job():
    out = open('/home/semen/ETZ2067/.prof/park_search2.txt', 'w', buffering=1)
    try:
        e = ns['D']().getObject("Etz"); fz = e.FloorZ.Value
        g = ns['geom']()
        o = ns['robot_xy'](0, 0); z0 = fz - 1; h = 400
        mk = lambda x0, x1, y0, y1: Part.makeBox(x1 - x0, y1 - y0, h, V(o.x + x0, o.y + y0, z0))
        z1 = [mk(-700, 0, -700, 1300), mk(350, 1300, -700, 1300), mk(0, 350, -700, 0), mk(0, 350, 500, 1300)]
        old = ns['set_magnet'](38.6); P = ns['parts'](); ns['set_magnet'](old)
        res = []
        for t1 in range(10, 181, 5):
            for q2 in range(56, 157, 6):
                Pp = ns['pose'](P, g, t1, t1 + q2)
                sh = list(Pp.values())
                if ns['forb_volume'](sh, z1, stop=ns['TOL']) > ns['TOL']:
                    continue
                mv = [x for n, x in Pp.items() if ns['group_of'](n) != 'static']
                dd = ns['forb_dist'](mv, z1)
                bad = ns['_cross'](Pp, ("shoulder", "lever", "forearm", "rod"))
                if bad:
                    continue
                res.append((dd, t1, q2))
                out.write("cand t1=%d q2=%d margin %.1f\n" % (t1, q2, dd))
        res.sort(reverse=True)
        for dd, t1, q2 in res[:8]:
            Pp = ns['pose'](P, g, t1, t1 + q2)
            out.write("TOP t1=%d q2=%d margin %.1f\n" % (t1, q2, dd))
    except Exception:
        import traceback; traceback.print_exc(file=out)
    out.write("ГОТОВО\n"); out.close()

QtCore.QTimer.singleShot(200, job)
