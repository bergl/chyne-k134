# osm.json -> gis/streets.json: roads, paths, railways, zebra crossings, parking areas and parking bays for the 3D village.
# The page builds the ribbons itself (draped on the terrain, kerbs, markings); this step classifies and compacts.
#   w: [class, surface, width dm, flags, x0, z0, dx1, dz1, ...]   plan decimetres, then deltas
#      flags: 1 bridge, 2 kerbs (built-up), 4 sidewalk left, 8 sidewalk right, 16 centre line, 32 edge lines
#   x: [x, z, road direction mrad, road width dm, band dm]          zebra crossings
#   a: [kind, x0, z0, dx1, dz1, ...]                              parking areas: kind 0 asphalt, 1 pavers, 2 gravel
#   s: [x0, z0, dx1, dz1, ...]                                    parking bays (painted outlines)
import json, math, os, sys, collections
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
W = sys.argv[1] if len(sys.argv) > 1 else '.'
o = json.load(open(os.path.join(W, 'osm.json')))
bld = json.load(open(os.path.join(W, 'bld.json')))

CLS = {'motorway':0, 'secondary':1, 'tertiary':2, 'tertiary_link':2, 'unclassified':3, 'residential':4, 'living_street':5, 'service':6,
       'track':7, 'cycleway':8, 'footway':9, 'path':10, 'steps':11, 'raceway':13, 'pedestrian':9, 'bridleway':10}
WIDTH = {0:11, 1:7.5, 2:6.5, 3:5.5, 4:5.5, 5:5, 6:3.5, 7:2.8, 8:2.5, 9:1.8, 10:1.1, 11:1.6, 12:3.4, 13:8}
SURF = {'asphalt':0, 'paving_stones':1, 'paved':1, 'concrete':2, 'concrete:plates':2, 'concrete:lanes':2, 'gravel':3, 'fine_gravel':3, 'compacted':3,
        'unpaved':4, 'dirt':4, 'ground':4, 'earth':4, 'grass':4, 'mud':4, 'sand':3, 'sett':5, 'cobblestone':5, 'unhewn_cobblestone':5, 'wood':2, 'metal':2}
DEF_SURF = {0:0, 1:0, 2:0, 3:0, 4:0, 5:1, 6:0, 7:4, 8:0, 9:1, 10:4, 11:2, 12:6, 13:0}
DRIVE = {0, 1, 2, 3, 4, 5, 6}

# built-up test: building outline points on a 20 m grid
grid = collections.defaultdict(list)
for b in bld:
    for x, y in b['outer'][::2]: grid[(int(x//20), int(y//20))].append((x, y))
def near_building(x, y, r=30):
    gx, gy = int(x//20), int(y//20)
    for i in range(gx-2, gx+3):
        for j in range(gy-2, gy+3):
            for (bx, by) in grid.get((i, j), ()):
                if (bx-x)**2 + (by-y)**2 < r*r: return True
    return False
def samples(g, step=10):
    for i in range(len(g)-1):
        (ax, ay), (bx, by) = g[i], g[i+1]; L = math.dist(g[i], g[i+1]); n = max(1, int(L//step))
        for k in range(n): t = k/n; yield ax + (bx-ax)*t, ay + (by-ay)*t
def num(s, d):
    try: return float(str(s).split(';')[0].replace(',', '.').replace('m', '').strip())
    except Exception: return d

ways, roads = [], []
for w in o['ways']:
    t, g = w['t'], w['g']
    if len(g) < 2: continue
    if t.get('tunnel') in ('yes', 'building_passage') or t.get('layer', '0').startswith('-') or t.get('area') == 'yes': continue
    h = t.get('highway'); c = CLS.get(h)
    if t.get('railway') == 'rail': c = 12
    if c is None: continue
    if c == 9 and t.get('footway') == 'crossing': continue          # drawn as the zebra on the road instead
    width = WIDTH[c]
    if c == 6: width = {'parking_aisle':5.5, 'driveway':3.0, 'alley':3.5}.get(t.get('service'), 3.5)
    if c == 9 and t.get('footway') == 'sidewalk': width = 2.0
    if 'width' in t and c != 12: width = max(1, min(14, num(t['width'], width)))
    lanes = int(num(t.get('lanes', 0), 0))
    surf = SURF.get(t.get('surface', ''), DEF_SURF[c])
    if c == 7 and t.get('tracktype') == 'grade1': surf = 0
    pts = list(samples(g, 12)); urban = sum(near_building(x, y) for x, y in pts) >= .4*len(pts)
    f = 0
    if t.get('bridge') in ('yes', 'viaduct') or t.get('layer', '0') not in ('0', ''): f |= 1 if t.get('bridge') else 0
    if urban and c in (1, 2, 3, 4): f |= 2
    sw = t.get('sidewalk', t.get('sidewalk:both', ''))
    if sw in ('both', 'left') or t.get('sidewalk:left') in ('yes', 'separate_no'): f |= 4
    if sw in ('both', 'right') or t.get('sidewalk:right') in ('yes',): f |= 8
    if c in (0, 1) or (c == 2 and (lanes >= 2 or lanes == 0) and width >= 6) or (c in (3, 4) and lanes >= 2): f |= 16
    if c == 0 or (c == 1 and not urban): f |= 32
    if c == 0: f &= ~16; f |= 16                                  # per-direction carriageway: the lane divider
    ways.append((c, surf, round(width*10), f, g))
    if c in DRIVE: roads.append((c, width, g))

# zebra crossings: footway=crossing ways and crossing nodes, where they meet a road
at = collections.defaultdict(list)                                  # road vertex -> (road width, direction)
for c, width, g in roads:
    for i, p in enumerate(g):
        a, b = g[max(0, i-1)], g[min(len(g)-1, i+1)]
        at[tuple(p)].append((width, math.atan2(b[1]-a[1], b[0]-a[0]), c))
MARKED = {'zebra', 'marked', 'uncontrolled', 'traffic_signals'}
cand = []
for w in o['ways']:
    t = w['t']
    if t.get('footway') != 'crossing' and t.get('highway') != 'crossing': continue
    m = t.get('crossing') in MARKED or t.get('crossing:markings') in ('zebra', 'yes', 'dashes')
    for p in w['g']:
        if tuple(p) in at: cand.append((tuple(p), m))
for n in o['nodes']:
    t = n['t']
    if t.get('highway') != 'crossing': continue
    m = t.get('crossing') in MARKED or t.get('crossing:markings') in ('zebra', 'yes', 'dashes')
    if tuple(n['p']) in at: cand.append((tuple(n['p']), m))
xs, seen = [], []
for p, m in cand:
    if not m or any(math.dist(p, q) < 4 for q in seen): continue
    seen.append(p); width, ang, c = max(at[p], key=lambda r: (r[2] <= 5, r[0]))
    xs.append([round(p[0]*10), round(p[1]*10), round(ang*1000), round(width*10), 40 if c <= 1 else 30])

areas, bays = [], []
for a in o['areas']:
    t = a['t']
    if t.get('amenity') == 'parking' and t.get('parking', 'surface') in ('surface', 'street_side', 'lane', 'layby'):
        k = {'paving_stones':1, 'paved':1, 'sett':1, 'gravel':2, 'dirt':2, 'unpaved':2, 'compacted':2, 'grass':2}.get(t.get('surface', ''), 1 if t.get('parking') == 'street_side' else 0)
        for r in a['outer']: areas.append((k, r))
    elif t.get('amenity') == 'parking_space':
        for r in a['outer']: bays.append(r)

def enc(g):
    q = [(round(x*10), round(y*10)) for x, y in g]; out = [q[0][0], q[0][1]]
    for (x0, y0), (x1, y1) in zip(q, q[1:]):
        if (x1, y1) != (x0, y0): out += [x1-x0, y1-y0]
    return out
J = {'w':[[c, s, wd, f] + enc(g) for c, s, wd, f, g in ways], 'x':xs, 'a':[[k] + enc(r) for k, r in areas], 's':[enc(r) for r in bays]}
out = os.path.join(REPO, 'gis', 'streets.json')
json.dump(J, open(out, 'w'), separators=(',', ':'))
cnt = collections.Counter(w[0] for w in J['w'])
print(out, os.path.getsize(out), 'ways', len(J['w']), dict(sorted(cnt.items())), 'crossings', len(xs), 'areas', len(areas), 'bays', len(bays),
      'kerbed', sum(1 for w in J['w'] if w[3] & 2), 'bridges', sum(1 for w in J['w'] if w[3] & 1))
