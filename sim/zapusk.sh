#!/bin/bash
# zapusk.sh СЦЕНА [dx dy поворот] [seed] [множитель ошибок]  — одно испытание, итог в itogi/СЦЕНА_seed.json
cd "$(dirname "$0")"; s=$1; n=${5:-1}; export ETZ_SCENE=$s ETZ_OFF=${2:-0},${3:-0},${4:-0} ETZ_SEED=$n ETZ_ERR=${6:-1}
export ETZ_TAG=${s}_$n; w=worlds/${s}__$n.wbt; mkdir -p itogi; rm -f itogi/$ETZ_TAG.json
python3 make_world.py $s ${2:-0} ${3:-0} ${4:-0} $PWD/$w
for t in 1 2; do [ -f itogi/$ETZ_TAG.json ] && break   # второй заход — если симулятор не поднялся
timeout ${ETZ_TMAX:-110} webots --batch --minimize --mode=fast --stdout --stderr --port=$((2000 + n * 20 + $(echo $s | cksum | cut -c1-4) % 19)) $w > itogi/$ETZ_TAG.log 2>&1
done
[ -f itogi/$ETZ_TAG.json ] || echo '{"scena":"'$s'","ok":false,"zamechaniya":["нет итога"]}' > itogi/$ETZ_TAG.json
