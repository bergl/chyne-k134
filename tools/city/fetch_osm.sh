#!/bin/bash
# OSM API map calls over a grid of small boxes (each under the 50 000-node limit)
mkdir -p raw/osm && cd raw/osm             # run from the work folder
for i in $(seq 0 13); do for j in $(seq 0 8); do
  w=$(python3 -c "print(round(14.195+$i*0.005,3))"); e=$(python3 -c "print(round(14.195+($i+1)*0.005,3))")
  s=$(python3 -c "print(round(50.038+$j*0.005,3))"); n=$(python3 -c "print(round(50.038+($j+1)*0.005,3))")
  f=t_${i}_${j}.osm; [ -s $f ] && continue
  for k in 1 2 3 4; do code=$(curl -s -m 120 -o $f -w "%{http_code}" -A "chyne-3d-model/1.0" "https://api.openstreetmap.org/api/0.6/map?bbox=$w,$s,$e,$n"); [ "$code" = 200 ] && break; echo "retry $f $code"; rm -f $f; sleep $((k*5)); done
  echo "$f $code $(stat -c %s $f 2>/dev/null)"; sleep 1
done; done
echo DONE
