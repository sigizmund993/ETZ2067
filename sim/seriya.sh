#!/bin/bash
# seriya.sh [потоков]  — серия: 5 сцен x 8 случайных положений листа (в допуске ЕТЗ) + 10 с утроенными ошибками механики
cd "$(dirname "$0")"; rm -f itogi/*_1??.json itogi/*_3??.json
python3 - <<'PY' | xargs -P ${1:-4} -L 1 ./zapusk.sh
import random
random.seed(2067)
def lst(): return "%.1f %.1f %.1f" % (random.uniform(-5, 5), random.uniform(-5, 5), random.uniform(-3, 3))
for k in range(8):
    for j, s in enumerate(("zad1", "zad2", "zad3", "stopki", "povorot")): print(s, lst(), 101 + 5 * k + j, 1)
for k in range(2):
    for j, s in enumerate(("zad1", "zad2", "zad3", "stopki", "povorot")): print(s, lst(), 301 + 5 * k + j, 3)
PY
python3 itog.py
