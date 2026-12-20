import time
ns = {'__name__': 'prov'}
exec(compile(open('/home/semen/ETZ2067/proverka_etz.FCMacro', encoding='utf-8').read(), 'p', 'exec'), ns)
def go(out):
    f = open(out, 'w', encoding='utf-8', buffering=1)
    t = time.time(); ns['mass'](report=False); f.write("mass %.1f\n" % (time.time() - t))
    P = ns['parts']()
    orig_h = ns['_holder']; T = {}
    def holder(P_, n, sh):
        t = time.time(); r = orig_h(P_, n, sh); T[n] = time.time() - t; return r
    ns['_holder'] = holder
    import collections
    C = collections.defaultdict(float)
    oc = Part.Shape.common
    t = time.time(); ns['nuts'](report=False); f.write("nuts %.1f holder %.1f\n" % (time.time() - t, sum(T.values())))
    for n, v in sorted(T.items(), key=lambda x: -x[1])[:6]:
        f.write("  holder %.2f %s\n" % (v, n))
    f.write("ГОТОВО\n"); f.close()
