#!/usr/bin/env python3
"""Сводка sim/itogi/*.json"""
import json, glob, sys, os
H = os.path.dirname(os.path.abspath(__file__)); v = "-v" in sys.argv; ok = n = 0; E = []; T = []; G = []
for f in sorted(glob.glob(H + "/itogi/*.json")):
    r = json.load(open(f)); n += 1; ok += r["ok"]; E += [e["oshibka"] for e in r.get("tochnost", [])]; G += [abs(e["ugol"]) for e in r.get("tochnost", []) if "ugol" in e]; T += r.get("na_perestanovku", [])
    print("%-12s лист %-16s %s  %5.1f с  %s %s" % (os.path.basename(f)[:-5], ",".join("%g" % x for x in r.get("off", [])), "OK " if r["ok"] else "НЕТ", r.get("vremya_vsego", 0), [e["oshibka"] for e in r.get("tochnost", [])], r["zamechaniya"] or ""))
    if v: print("    " + "\n    ".join(r.get("log", [])))
if E: print("ИТОГ %d из %d; ошибка установки: средняя %.2f, худшая %.2f мм; угол: худшая %.2f°; на шашку %.1f с" % (ok, n, sum(E) / len(E), max(E), max(G or [0]), sum(T) / len(T)))
