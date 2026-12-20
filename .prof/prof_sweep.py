import time, collections, sys
ns = {'__name__': 'prov'}
exec(compile(open('/home/semen/ETZ2067/proverka_etz.FCMacro', encoding='utf-8').read(), 'p', 'exec'), ns)
T = collections.defaultdict(float); C = collections.Counter(); HIT = collections.Counter()
def collide(sa, sb, skip_allowed=True):
    bad = []
    for na, a in sa.items():
        for nb, b in sb.items():
            if na >= nb and sa is sb: continue
            if na == nb: continue
            if skip_allowed and ns['allowed'](na, nb): continue
            if not ns['bb_hit'](a, b):
                continue
            t = time.time()
            try: v = a.common(b).Volume
            except Exception: v = -1
            dt = time.time() - t
            k = tuple(sorted((na, nb)))
            T[k] += dt; C[k] += 1
            if v > 1e-6: HIT[k] += 1
            if v > ns['TOL'] or v < 0: bad.append((na, nb, v))
    return bad
ns['collide'] = collide
def go(out):
    f = open(out, 'w', encoding='utf-8', buffering=1)
    t0 = time.time()
    tp = time.time(); g = ns['geom'](); ns['set_magnet'](38.6); base = ns['parts'](); f.write("parts %.1f\n" % (time.time()-tp))
    tp = time.time()
    for i in range(10): ns['pose'](base, g, -50, 40)
    f.write("pose x10 %.1f\n" % (time.time()-tp))
    ns['sweep']((-60, -40, 10), (56, 156, 8), report=False)
    tot = time.time() - t0
    f.write("total %.1f pairs %d calls %d common %.1f\n" % (tot, len(T), sum(C.values()), sum(T.values())))
    for k, v in sorted(T.items(), key=lambda x: -x[1])[:30]:
        f.write("%.2f %d %d %s\n" % (v, C[k], HIT[k], k))
    f.write("ГОТОВО\n"); f.close()
