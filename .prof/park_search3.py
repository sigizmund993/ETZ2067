import math, Part, FreeCAD as App
from PySide import QtCore
V = App.Vector
ns = {'__name__': 'prov'}
exec(compile(open('/home/semen/ETZ2067/proverka_etz.FCMacro', encoding='utf-8').read(), 'p', 'exec'), ns)

def job():
    out = open('/home/semen/ETZ2067/.prof/park_search3.txt', 'w', buffering=1)
    try:
        e = ns['D']().getObject("Etz"); fz = e.FloorZ.Value
        g = ns['geom']()
        forb = ns['zone_forbidden_boxes'](fz)
        old = ns['set_magnet'](38.6); Pt = ns['parts'](); ns['set_magnet'](4.0); Pb = ns['parts'](); ns['set_magnet'](old)
        MV = ("shoulder", "lever", "forearm", "rod")
        for q2 in range(56, 113, 4):
            t1 = 10
            last_ok = None
            while t1 <= 180:
                Pp = ns['pose'](Pt, g, t1, t1 + q2)
                if ns['_cross'](Pp, MV):
                    out.write("q2=%d: столкновение на t1=%d\n" % (q2, t1))
                    break
                mv = [x for n, x in Pp.items() if ns['group_of'](n) != 'static']
                if ns['forb_volume'](mv, forb, stop=ns['TOL']) <= ns['TOL']:
                    dd = ns['forb_dist'](mv, forb)
                    Pq = ns['pose'](Pb, g, t1, t1 + q2)
                    low = bool(ns['_cross'](Pq, MV))
                    out.write("  q2=%d t1=%d в зонах, запас %.1f%s\n" % (q2, t1, dd, " (магнит внизу: касание)" if low else ""))
                t1 += 3
            else:
                out.write("q2=%d: свободно до 180\n" % q2)
    except Exception:
        import traceback; traceback.print_exc(file=out)
    out.write("ГОТОВО\n"); out.close()

QtCore.QTimer.singleShot(200, job)
