# Ponds and pools (OSM water areas) and power lines (OSM power=line/minor_line; their vertices are the towers and poles),
# clipped to the terrain square (±4.1 km round C5). -> gis/extras.json
import json, os, numpy as np
from shapely.geometry import Polygon, LineString, box
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))   # outputs go to the repository's gis/
o = json.load(open('osm.json'))
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
DET = AF[0]*AF[4] - AF[1]*AF[3]; E0, N0 = -756647.335, -1044345.051
def toS(x, y): dx, dy = x - AF[2], y - AF[5]; return ((AF[4]*dx - AF[1]*dy)/DET, (-AF[3]*dx + AF[0]*dy)/DET)
def inside(p, half): e, n = toS(*p); return abs(e - E0) < half and abs(n - N0) < half
PLOT = Polygon([[21.40,-1.99],[21.18,12.25],[14.63,12.05],[4.55,13.64],[-10.64,13.03],[-11.89,14.93],[-25.61,6.40],[-20.88,-2.50]]).buffer(1)
r1 = lambda ring: [[round(x, 1), round(y, 1)] for x, y in ring]
water = []
for a in o['areas']:
    t = a['t']
    isw = t.get('natural') == 'water' or 'water' in t or t.get('landuse') in ('reservoir', 'basin') or t.get('leisure') == 'swimming_pool' or t.get('amenity') == 'fountain'
    if not isw or 'building' in t: continue
    for k, ring in enumerate(a['outer']):
        P = Polygon(ring)
        if not P.is_valid or P.area < 4 or P.intersects(PLOT) or not inside(P.centroid.coords[0], 4000): continue
        holes = [h for h in a.get('inner', []) if Polygon(h).within(P)]
        water.append({'o': r1(ring), 'h': [r1(h) for h in holes], 'k': 'pool' if t.get('leisure') == 'swimming_pool' else 'pond'})
power = []
for w in o['ways']:
    t = w['t']
    if t.get('power') not in ('line', 'minor_line'): continue
    kv = max(int(v) for v in str(t.get('voltage', '22000')).split(';') if v.isdigit())//1000
    g = w['g']; run = []
    for p in g:
        if inside(p, 4100): run.append(r1([p])[0])
        else:
            if len(run) > 1: power.append({'kv': kv, 'c': int(t.get('cables', 3)), 'p': run})
            run = []
    if len(run) > 1: power.append({'kv': kv, 'c': int(t.get('cables', 3)), 'p': run})
# the same support shared by several ways: a 110 kV way of 2–4 points next to a substation are spans into it: keep
json.dump({'water': water, 'power': power}, open(os.path.join(REPO, 'gis', 'extras.json'), 'w'), separators=(',', ':'))
print(len(water), 'water', sum(1 for w in water if w['k'] == 'pool'), 'pools;', len(power), 'power runs', sum(len(p['p']) for p in power), 'supports', os.path.getsize(os.path.join(REPO, 'gis', 'extras.json')), 'bytes')
