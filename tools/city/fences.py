# Fences, walls and hedges round the gardens of the village, from the cadastral parcels (raw/cp, fetch_parcels.py) and the
# building outlines: a yard is a parcel (not a road) with a house on it or next to the house's own footprint parcel; a fence runs
# where a yard meets another yard (garden fence), a road parcel (street front) or open land (wire fence), never along a wall.
# What stands on each stretch is read from the surface model and the orthophoto: 0.9–3.5 m above the ground and green is a
# hedge (with its measured height), not green is a solid wall or panel fence; nothing seen (wire, mesh, slats) gets a
# see-through type chosen per yard.  -> gis/fences.json
#   f: [type, height cm, x0 dm, z0 dm, dx1, dz1, ...]   plan decimetres, deltas
#   types: 0 wire mesh (green), 1 welded mesh panels (anthracite), 2 concrete panels, 3 wooden slats, 4 metal slats,
#          5 rendered wall with a cap, 6 street front: block pillars with slats between, 7 hedge (thuja), 8 hedge (hornbeam, privet)
import glob, json, math, os, re, sys, collections
import numpy as np
from scipy import ndimage as ndi
from shapely.geometry import Polygon, LineString, MultiLineString, Point
from shapely.ops import unary_union, linemerge
from shapely.strtree import STRtree
from shapely.validation import make_valid
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
W = sys.argv[1] if len(sys.argv) > 1 else '.'
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
DET = AF[0]*AF[4] - AF[1]*AF[3]; E0, N0, HALF, PX = -756647.335, -1044345.051, 2000, .5
toP = lambda e, n: (e*AF[0] + n*AF[1] + AF[2], e*AF[3] + n*AF[4] + AF[5])
def toS(x, y): dx, dy = x - AF[2], y - AF[5]; return ((AF[4]*dx - AF[1]*dy)/DET, (-AF[3]*dx + AF[0]*dy)/DET)
def pix(x, y): e, n = toS(x, y); return ((e - (E0 - HALF))/PX - .5, (N0 + HALF - n)/PX - .5)

# parcels
P = {}
for f in sorted(glob.glob(os.path.join(W, 'raw', 'cp', 'cp_*.xml'))):
    t = open(f, encoding='utf-8').read()
    for m in re.finditer(r'<cp:CadastralParcel gml:id="([^"]+)">(.*?)</cp:CadastralParcel>', t, re.S):
        pid, body = m.group(1), m.group(2)
        if pid in P: continue
        rings = []
        for tag in ('exterior', 'interior'):
            for r in re.findall(r'<gml:%s>\s*<gml:LinearRing>\s*<gml:posList>([^<]+)</gml:posList>' % tag, body):
                v = list(map(float, r.split())); rings.append((tag, [toP(v[i], v[i+1]) for i in range(0, len(v), 2)]))
        ext = [r for tg, r in rings if tg == 'exterior']
        if not ext: continue
        poly = Polygon(ext[0], [r for tg, r in rings if tg == 'interior'])
        if not poly.is_valid: poly = make_valid(poly).buffer(0)
        if poly.area > 1: P[pid] = poly
ids = list(P); polys = [P[i] for i in ids]; tree = STRtree(polys)
print('parcels', len(ids))

# buildings and roads
B = json.load(open(os.path.join(W, 'bld.json'))); o = json.load(open(os.path.join(W, 'osm.json')))
RES = {'house', 'residential', 'yes', 'detached', 'semidetached_house', 'terrace', 'bungalow', 'apartments', 'farm'}
bpolys, bres = [], []
for b in B:
    try: g = Polygon(b['outer']); g = g if g.is_valid else g.buffer(0)
    except Exception: continue
    if g.area < 4: continue
    bpolys.append(g); bres.append(b['type'] in RES and 40 < g.area < 900)
# the estate's houses of the same type as K-134 are drawn from the app's own list (CITY.h × GF_POLY), not from OSM
src = open(os.path.join(REPO, 'src', 'index.html'), encoding='utf-8').read()
CITY = json.loads(re.search(r'^const CITY = (\{.*?\});$', src, re.M).group(1)); GF = json.loads(re.search(r'^const GF_POLY = (\[.*?\]);', src, re.M).group(1))
for a, b_, c, d, tx, ty in CITY['h']:
    bpolys.append(Polygon([(a*x + b_*y + tx, c*x + d*y + ty) for x, y in GF]).buffer(0)); bres.append(True)
print('buildings', len(bpolys), 'of them K-134 type', len(CITY['h']))
btree = STRtree(bpolys)
HW = {'motorway':6, 'secondary':4, 'tertiary':3.5, 'unclassified':3, 'residential':3, 'living_street':3, 'service':2, 'pedestrian':2, 'footway':1, 'cycleway':1.2, 'track':1.5}
roadg = [LineString(w['g']).buffer(HW[w['t']['highway']] + .5) for w in o['ways'] if w['t'].get('highway') in HW and len(w['g']) > 1]
roads = unary_union(roadg); print('roads buffered')

kind = {}                                    # pid -> 'road' | 'bp' (footprint parcel of a house) | 'yard' | 'other'
cover, resb = {}, {}
for pid, g in zip(ids, polys):
    a = g.area; cov = 0; rb = []
    for k in btree.query(g):
        inter = g.intersection(bpolys[k]).area
        if inter > .5: cov += inter; rb.append((k, inter)) if bres[k] else None
    cover[pid] = cov/a; resb[pid] = rb
    rf = g.intersection(roads).area/a if a < 60000 else 0
    if rf > .35 and cov/a < .3: kind[pid] = 'road'
    elif a < 60 and cov/a < .3: kind[pid] = 'small'               # parking spaces and strips in front of the houses: open to the street
    elif cov/a > .6 and rb: kind[pid] = 'bp'
    elif rb and sum(i for _, i in rb) > 15 and a < 5000: kind[pid] = 'yard'
    else: kind[pid] = 'other'
# gardens next to a house's footprint parcel are yards too (the house's own garden)
idx = {pid: i for i, pid in enumerate(ids)}
def neighbours(pid):
    g = P[pid]
    for k in tree.query(g.buffer(.2)):
        q = ids[k]
        if q != pid and g.distance(P[q]) < .15: yield q
for pid in ids:
    if kind[pid] == 'other' and P[pid].area < 3000 and cover[pid] < .3:
        if any(kind[q] == 'bp' for q in neighbours(pid)): kind[pid] = 'yard'
print(collections.Counter(kind.values()))

# rasters for what stands on each stretch
DMP = np.load(os.path.join(W, 'dmp.npy'), mmap_mode='r'); G2 = np.load(os.path.join(W, 'ground2.npy')); ORT = np.load(os.path.join(W, 'ortho05.npy'), mmap_mode='r')
def probe(line):
    """per 0.5 m sample along the line: height above ground (max across ±0.5 m) and greenness"""
    L = line.length; n = max(2, int(L/.5)); out = []
    for k in range(n + 1):
        p = line.interpolate(L*k/n); c, r = pix(p.x, p.y); ci, ri = int(round(c)), int(round(r))
        if not (2 <= ci < DMP.shape[1] - 2 and 2 <= ri < DMP.shape[0] - 2): out.append((0, 0)); continue
        s = np.asarray(DMP[ri-1:ri+2, ci-1:ci+2], np.float32); gr = G2[min(G2.shape[0]-1, ri//4), min(G2.shape[1]-1, ci//4)]
        h = float(np.nanmax(s) - gr) if np.isfinite(s).any() else 0
        o3 = np.asarray(ORT[ri-1:ri+2, ci-1:ci+2], np.float32).reshape(-1, 3).mean(0); exg = 2*o3[1] - o3[0] - o3[2]
        out.append((h, exg > 6 or (o3.sum() < 190 and o3[1] >= o3[0] - 4)))
    return out

PLOT = Polygon([[21.40,-1.99],[21.18,12.25],[14.63,12.05],[4.55,13.64],[-10.64,13.03],[-11.89,14.93],[-25.61,6.40],[-20.88,-2.50]]).buffer(1.5)
def lines_of(g):
    if g.is_empty: return []
    if g.geom_type == 'LineString': return [g]
    if g.geom_type in ('MultiLineString', 'GeometryCollection'):
        ls = [x for x in getattr(g, 'geoms', []) if x.geom_type == 'LineString']
        m = linemerge(ls) if ls else g
        return [m] if m.geom_type == 'LineString' else [x for x in getattr(m, 'geoms', []) if x.geom_type == 'LineString']
    return []
def h32(s): return int.from_bytes(__import__('hashlib').md5(s.encode()).digest()[:4], 'little')/2**32

walls = unary_union([g.buffer(.45) for g in bpolys])
out, done, stats = [], set(), collections.Counter()
for pid in ids:
    if kind[pid] != 'yard': continue
    g = P[pid]; ring = g.exterior
    street_ok = h32(pid + 's') < .55                              # about half the yards have a street fence
    for q in neighbours(pid):
        kq = kind[q]
        if kq == 'bp' and any(k for k, _ in resb[q] if any(k == kk for kk, _ in resb[pid])): continue   # the house's own footprint parcel
        pair = tuple(sorted((pid, q)))
        if pair in done: continue
        done.add(pair)
        shared = ring.intersection(P[q].exterior.buffer(.12))
        for ln in lines_of(shared.difference(walls).difference(PLOT) if not shared.is_empty else shared):
            if ln.length < 1.5: continue
            if kq in ('road', 'small'):
                if not street_ok: continue
                base = [6, 6, 6, 4, 4, 1, 3, 5][int(h32(pid + 'st')*8)]; role = 's'
            elif kq == 'yard' or kq == 'bp': base = [0, 0, 0, 2, 2, 1, 3][int(h32(pair[0] + pair[1])*7)]; role = 'g'
            else: base = 0; role = 'o'
            # what the surface model and photo see, in runs of at least 3 m
            pr = probe(ln); n = len(pr); cls = []
            for h, green in pr: cls.append(('h' if green else 'w') if .9 < h < 3.6 else '-')
            sm = [max(set(cls[max(0, i-3):i+4]), key=cls[max(0, i-3):i+4].count) for i in range(n)]
            i = 0
            while i < n - 1:
                j = i
                while j + 1 < n and sm[j+1] == sm[i]: j += 1
                if j == i: i += 1; continue
                seg = LineString([ln.interpolate(ln.length*k/(n-1)) for k in (i, j)]) if (j - i) < 2 else \
                      LineString([ln.interpolate(ln.length*k/(n-1)).coords[0] for k in range(i, j + 1, 2)] + [ln.interpolate(ln.length*j/(n-1)).coords[0]])
                hs = sorted(pr[k][0] for k in range(i, j + 1))
                if sm[i] == 'h': t, hh = (7 if h32(pid + 'hg') < .65 else 8), min(3.5, max(1.2, hs[int(len(hs)*.8)]))
                elif sm[i] == 'w': t, hh = (5 if role == 's' and base in (5, 6) else 2), min(2.4, max(1.2, hs[int(len(hs)*.7)]))
                else: t = base if base not in (5,) else 6; hh = {0:1.5, 1:1.5, 2:1.8, 3:1.6, 4:1.6, 6:1.5}[t]
                if seg.length >= 1.2:
                    s = LineString(seg.coords).simplify(.15)
                    out.append((t, round(hh*100), list(s.coords))); stats[(role, t)] += s.length
                i = j + 1

def enc(g):
    q = [(round(x*10), round(y*10)) for x, y in g]; r = [q[0][0], q[0][1]]
    for (x0, y0), (x1, y1) in zip(q, q[1:]):
        if (x1, y1) != (x0, y0): r += [x1-x0, y1-y0]
    return r
J = {'f': [[t, h] + enc(c) for t, h, c in out]}
dst = os.path.join(REPO, 'gis', 'fences.json'); json.dump(J, open(dst, 'w'), separators=(',', ':'))
print(dst, os.path.getsize(dst), 'runs', len(out), 'km', round(sum(v for v in stats.values())/1000, 1))
for k, v in sorted(stats.items()): print(' ', k, round(v))
