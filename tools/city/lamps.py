# gis/streets.json + bld.json + gis/vec.json -> gis/lamps.json: street lights for the whole village.
# Where the village's public-lighting passport has them (gis/vec.json, 217 lamps in the south-west), its positions, heights and
# sources; elsewhere a light every 30 m (36 m on the through roads) along the built-up streets, on one side, just past the kerb,
# not in a building, at least 18 m from the next one. Sodium or LED by street (the new estates have LED), 6 m poles in the
# streets, 8 m on the through roads; the arm points at the street.
#   {l: [[x dm, z dm, height dm, kind (0 sodium, 1 LED), arm direction mrad], ...]}
# Run from the work folder (bld.json): python3 lamps.py
import json, math, os, zlib
from shapely.geometry import Polygon, Point, MultiPoint
from shapely.strtree import STRtree
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
S = json.load(open(os.path.join(REPO, 'gis', 'streets.json'))); V = json.load(open(os.path.join(REPO, 'gis', 'vec.json')))
B = json.load(open('bld.json')); B = B if isinstance(B, list) else B['b']
polys = []
for b in B:
    try:
        p = Polygon(b['outer']).buffer(1.2)
        if p.is_valid and not p.is_empty: polys.append(p)
    except Exception: pass
tree = STRtree(polys)
PLOT = Polygon([[21.40,-1.99],[21.18,12.25],[14.63,12.05],[4.55,13.64],[-10.64,13.03],[-11.89,14.93],[-25.61,6.40],[-20.88,-2.50]]).buffer(2)
def dec(w):
    pts = [(w[4]/10, w[5]/10)]; x, z = w[4], w[5]
    for i in range(6, len(w) - 1, 2): x += w[i]; z += w[i+1]; pts.append((x/10, z/10))
    return pts
ways = [(w[0], w[2]/20, w[3], dec(w)) for w in S['w']]
drive = [(c, hw, f, p) for c, hw, f, p in ways if c <= 6]
def street_dir(x, z):
    best = None
    for c, hw, f, p in drive:
        for (ax, az), (bx, bz) in zip(p, p[1:]):
            if abs(ax - x) > 60 and abs(bx - x) > 60: continue
            dx, dz = bx - ax, bz - az; l2 = dx*dx + dz*dz or 1; t = max(0, min(1, ((x - ax)*dx + (z - az)*dz)/l2))
            qx, qz = ax + dx*t, az + dz*t; d = math.hypot(qx - x, qz - z)
            if best is None or d < best[0]: best = (d, math.atan2(qz - z, qx - x))
    return best[1] if best and best[0] > .3 else 0
out, placed = [], []
grid = {}
def near(x, z, r):
    for i in range(int(x//40) - 1, int(x//40) + 2):
        for j in range(int(z//40) - 1, int(z//40) + 2):
            for q in grid.get((i, j), []):
                if math.hypot(q[0] - x, q[1] - z) < r: return True
    return False
def add(x, z, h, kind, a):
    out.append([round(x*10), round(z*10), round(h*10), kind, round(a*1000)]); grid.setdefault((int(x//40), int(z//40)), []).append((x, z))
PL = V['lamps']
for l in PL:
    x, z = l['p']; src = l.get('zdroj_lam') or ''; h = float(l['vyska_sl_lam']) if (l.get('vyska_sl_lam') or '').replace('.', '').isdigit() else 6
    add(x, z, min(10, max(4, h)), 1 if ('LED' in src or 'zářivk' in src) else 0, street_dir(x, z))
hull = MultiPoint([tuple(l['p']) for l in PL]).convex_hull.buffer(30)
n_pass = len(out)
for k, (c, hw, f, p) in enumerate(ways):
    if not (1 <= c <= 5) or not (f & 2): continue
    hsh = zlib.crc32(('%d,%d' % (round(p[0][0]), round(p[0][1]))).encode())
    side = 1 if hsh & 1 else -1; step = 36 if c <= 2 else 30; h = 8 if c <= 2 else 6; kind = 1 if (hsh >> 3) % 100 < 60 else 0
    s_next = 8 + (hsh >> 8) % 12; s = 0
    for (ax, az), (bx, bz) in zip(p, p[1:]):
        L = math.hypot(bx - ax, bz - az)
        if L < .01: continue
        ux, uz = (bx - ax)/L, (bz - az)/L; nx, nz = -uz*side, ux*side
        while s_next <= s + L:
            t = s_next - s; x, z = ax + ux*t + nx*(hw + 1.), az + uz*t + nz*(hw + 1.); s_next += step
            pt = Point(x, z)
            if hull.contains(pt) or PLOT.contains(pt) or near(x, z, 18): continue
            if any(polys[i].contains(pt) for i in tree.query(pt)): continue
            add(x, z, h, kind, math.atan2(-nz, -nx))
        s += L
json.dump({'l': out}, open(os.path.join(REPO, 'gis', 'lamps.json'), 'w'), separators=(',', ':'))
print(n_pass, 'from the passport,', len(out) - n_pass, 'along the streets,', os.path.getsize(os.path.join(REPO, 'gis', 'lamps.json')), 'bytes')
