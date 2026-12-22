#!/bin/bash
# zapusk.sh СЦЕНА [dx dy поворот] [seed] [множитель ошибок]  — одно испытание, итог в itogi/СЦЕНА_seed.json
cd "$(dirname "$0")"; s=$1; n=${5:-1}; export ETZ_SCENE=$s ETZ_OFF=${2:-0},${3:-0},${4:-0} ETZ_SEED=$n ETZ_ERR=${6:-1}
export ETZ_TAG=${s}_$n; w=worlds/${s}__$n.wbt; mkdir -p itogi; rm -f itogi/$ETZ_TAG.json
python3 make_world.py $s ${2:-0} ${3:-0} ${4:-0} $PWD/$w
for t in 1 2 3; do [ -f itogi/$ETZ_TAG.json ] && break   # симулятор иногда виснет на старте, если их запускают разом
# при отдельных положениях листа Webots R2025a виснет ещё при загрузке мира: повтор - с поворотом листа на 0,1 град
[ $t -gt 1 ] && ETZ_OFF=${2:-0},${3:-0},$(python3 -c "print(round(${4:-0}+0.1*($t-1),2))") && python3 make_world.py $s ${ETZ_OFF//,/ } $PWD/$w
( flock 9; sleep 3 ) 9>worlds/.start.lock                 # старты - по очереди, с шагом 3 с
timeout -k 3 ${ETZ_TMAX:-110} webots --batch --minimize --mode=fast --stdout --stderr --port=$((2000 + n * 20 + $(echo $s | cksum | cut -c1-4) % 19)) $w > itogi/$ETZ_TAG.log 2>&1 & p=$!
( sleep 30; grep -q "Starting controller" itogi/$ETZ_TAG.log || kill $p ) 2>/dev/null & g=$!
wait $p; kill $g 2>/dev/null
done
[ -f itogi/$ETZ_TAG.json ] || echo '{"scena":"'$s'","ok":false,"zamechaniya":["нет итога"]}' > itogi/$ETZ_TAG.json
