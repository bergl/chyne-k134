# Parked cars found in the 0.5 m orthophoto along the streets, in the car parks and on the driveways -> gis/cars.json
#   c: [x dm, z dm, heading mrad, length dm, width dm, colour index]
# 1. Parking spaces: cadastral parcels of 9–45 m², a 2.2–3.6 m × 4.2–7 m rectangle with no building (the estate's bays in front
#    of the houses) and OSM parking_space areas get a car, along their long side, where the photo shows one inside them.
# 2. Elsewhere, within reach of a street (not on the through roads' lanes, where cars move), a car is a compact blob 3.4–5.6 m ×
#    1.4–2.4 m that stands out from the local background (brighter, darker or coloured) on ground that is not green and not a
#    building, or a row of them nose to tail along the kerb. A dark blob right beside a bright one is its shadow and is dropped.
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
W = sys.argv[1] if len(sys.argv) > 1 else '.'
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
DET = AF[0]*AF[4] - AF[1]*AF[3]; E0, N0, HALF, PX = -756647.335, -1044345.051, 2000, .5
toP = lambda e, n: (e*AF[0] + n*AF[1] + AF[2], e*AF[3] + n*AF[4] + AF[5])
def toS(x, y): dx, dy = x - AF[2], y - AF[5]; return ((AF[4]*dx - AF[1]*dy)/DET, (-AF[3]*dx + AF[0]*dy)/DET)
def pix(x, y): e, n = toS(x, y); return ((e - (E0 - HALF))/PX - .5, (N0 + HALF - n)/PX - .5)
def plan_of(c, r): return toP(E0 - HALF + (c + .5)*PX, N0 + HALF - (r + .5)*PX)
R = float(os.environ.get('CARS_R', 1700))       # metres round the plot
c0, r0 = pix(0, 0); lo = int(min(c0, r0) - R/PX*1.45); hi = int(max(c0, r0) + R/PX*1.45)
lo, hi = max(0, lo), min(8000, hi); NP = hi - lo
O = np.load(os.path.join(W, 'ortho05.npy'), mmap_mode='r')
rgb = np.asarray(O[lo:hi, lo:hi], np.float32)
o = json.load(open(os.path.join(W, 'osm.json'))); B = json.load(open(os.path.join(W, 'bld.json')))
src = open(os.path.join(REPO, 'src', 'index.html'), encoding='utf-8').read()
import re
CITY = json.loads(re.search(r'^const CITY = (\{.*?\});$', src, re.M).group(1)); GF = json.loads(re.search(r'^const GF_POLY = (\[.*?\]);', src, re.M).group(1))
def P(x, y): c, r = pix(x, y); return (c - lo, r - lo)
near = Image.new('L', (NP, NP), 0); g = ImageDraw.Draw(near)
lanes = Image.new('L', (NP, NP), 0); gl = ImageDraw.Draw(lanes)
WID = {'residential':5.5, 'living_street':5, 'service':3.5, 'unclassified':5.5, 'tertiary':6.5, 'secondary':7.5, 'motorway':11}
for w in o['ways']:
    h = w['t'].get('highway')
    if h not in WID or len(w['g']) < 2: continue
    pts = [P(*p) for p in w['g']]
    if h in ('tertiary', 'secondary', 'motorway'):
        gl.line(pts, fill=255, width=int((WID[h] - 1)/PX))             # their lanes: cars there are driving
        g.line(pts, fill=255, width=int((WID[h] + 6)/PX))
    elif h != 'motorway': g.line(pts, fill=255, width=int((WID[h] + 13)/PX))   # kerbside and the front of the plots
for a in o['areas']:
    if a['t'].get('amenity') in ('parking', 'parking_space') or a['t'].get('parking'):
        for ring in a['outer']: g.polygon([P(*p) for p in ring], fill=255)
bm = Image.new('L', (NP, NP), 0); gb = ImageDraw.Draw(bm)
for b in B: gb.polygon([P(*p) for p in b['outer']], fill=255)
for a, b_, c, d, tx, ty in CITY['h']: gb.polygon([P(a*x + b_*y + tx, c*x + d*y + ty) for x, y in GF], fill=255)
PLOT = [[21.40,-1.99],[21.18,12.25],[14.63,12.05],[4.55,13.64],[-10.64,13.03],[-11.89,14.93],[-25.61,6.40],[-20.88,-2.50]]
gb.polygon([P(*p) for p in PLOT], fill=255)
bld = ndi.binary_dilation(np.array(bm) > 0, iterations=2)
Rr, Gg, Bb = rgb[..., 0], rgb[..., 1], rgb[..., 2]
L = .3*Rr + .59*Gg + .11*Bb; C = rgb.max(-1) - rgb.min(-1); EXG = 2*Gg - Rr - Bb
veg = ndi.binary_opening(EXG > 14, iterations=1)
area = (np.array(near) > 0) & ~bld & ~(np.array(lanes) > 0)
print('mask px', area.sum())
bgL = ndi.median_filter(L, size=31); bgC = ndi.median_filter(C, size=31)
D = L - bgL
cand = area & ~veg & ((np.abs(D) > 24) | ((C - bgC) > 28))
cand = ndi.binary_opening(cand, structure=np.ones((2, 2)))
# parking spaces
import glob
from shapely.geometry import Polygon
spaces = []
for f in sorted(glob.glob(os.path.join(W, 'raw', 'cp', 'cp_*.xml'))):
    t = open(f, encoding='utf-8').read()
    for m in re.finditer(r'<cp:areaValue uom="m2">(\d+)</cp:areaValue>.*?<gml:posList>([^<]+)</gml:posList>', t, re.S):
        if not (9 <= int(m.group(1)) <= 45): continue
        v = list(map(float, m.group(2).split())); spaces.append(Polygon([toP(v[i], v[i+1]) for i in range(0, len(v), 2)]))
for a in o['areas']:
    if a['t'].get('amenity') == 'parking_space':
        for ring in a['outer']: spaces.append(Polygon(ring))
seen, placed = set(), []
for sp in spaces:
    key = tuple(round(c, 1) for c in sp.centroid.coords[0])
    if key in seen or not sp.is_valid: continue
    seen.add(key)
    rr = sp.minimum_rotated_rectangle; cs = list(rr.exterior.coords)[:4]
    e1 = math.dist(cs[0], cs[1]); e2 = math.dist(cs[1], cs[2]); lw, sw = max(e1, e2), min(e1, e2)
    if not (4.2 <= lw <= 7.2 and 2.1 <= sw <= 3.8) or sp.area/rr.area < .8: continue
    poly = [P(*q) for q in sp.exterior.coords]
    xs0 = [q[0] for q in poly]; ys0 = [q[1] for q in poly]; c0_, c1_, r0_, r1_ = int(min(xs0)), int(max(xs0)) + 1, int(min(ys0)), int(max(ys0)) + 1
    if c0_ < 0 or r0_ < 0 or c1_ >= NP or r1_ >= NP: continue
    mk = Image.new('L', (c1_ - c0_, r1_ - r0_), 0); ImageDraw.Draw(mk).polygon([(x - c0_, y - r0_) for x, y in poly], fill=255)
    sub = ndi.binary_erosion(np.array(mk) > 0)
    if sub.sum() < 8 or bld[r0_:r1_, c0_:c1_][sub].mean() > .3: continue
    Ls = L[r0_:r1_, c0_:c1_][sub]                                  # paved (light, not green) and busy inside: a car stands there
    if Ls.mean() < 120 or EXG[r0_:r1_, c0_:c1_][sub].mean() > 10 or Ls.std() < 22: continue
    a0, a1 = (cs[0], cs[1]) if e1 >= e2 else (cs[1], cs[2])
    ang = math.atan2(a1[1] - a0[1], a1[0] - a0[0]); cx, cz = sp.centroid.x, sp.centroid.y
    pc, pr = P(cx, cz); ci, ri = int(pc), int(pr)
    Lp = L[ri-2:ri+3, ci-2:ci+3].ravel(); pxs = rgb[ri-2:ri+3, ci-2:ci+3].reshape(-1, 3); top = Lp >= np.percentile(Lp, 40)
    placed.append((cx, cz, ang, pxs[top].mean(0)))
print('parking spaces', len(seen), 'with a car', len(placed))
lab, n = ndi.label(cand); print('blobs', n)
objs = ndi.find_objects(lab)
RW = {}
for w in o['ways']:
    if w['t'].get('highway') in WID and len(w['g']) > 1:
        for p in w['g'][::3] + [w['g'][-1]]: RW.setdefault((int(p[0]//50), int(p[1]//50)), []).append(w['g'])
def roads_near(x, y):
    out = []
    for i in (-1, 0, 1):
        for j in (-1, 0, 1): out += RW.get((int(x//50) + i, int(y//50) + j), [])
    return out
cars = []
for i, sl in enumerate(objs, 1):
    m = lab[sl] == i; k = m.sum()
    if not (12 <= k <= 600): continue
    ys, xs = np.nonzero(m); ys = ys + sl[0].start; xs = xs + sl[1].start
    cx, cy = xs.mean(), ys.mean(); cov = np.cov(np.vstack([xs - cx, ys - cy])); ev, evec = np.linalg.eigh(cov)
    a_ = math.sqrt(12*max(ev[1], 1e-6))*PX; b_ = math.sqrt(12*max(ev[0], 1e-6))*PX
    fill = k*PX*PX/(a_*b_)
    if fill < .5: continue
    vx, vy = evec[:, 1]
    if not (1.4 <= b_ <= 2.4 and 3.4 <= a_ <= 30 and fill > .6): continue     # one car, or a row nose to tail along the kerb
    n = max(1, round(a_/4.9)); each = a_/n; head = (vx, vy); across = False
    if n == 1 and not (a_ <= 5.6 and a_/b_ > 1.6): continue
    if n > 1:
        gx, gy = plan_of(cx + lo, cy + lo); best = None
        for w in roads_near(gx, gy):
            for (ax, ay), (bx, by) in zip(w, w[1:]):
                dx, dy = bx - ax, by - ay; l2 = dx*dx + dy*dy
                if not l2: continue
                tt = max(0, min(1, ((gx - ax)*dx + (gy - ay)*dy)/l2)); dd = math.hypot(ax + tt*dx - gx, ay + tt*dy - gy)
                if best is None or dd < best[0]: best = (dd, dx/math.sqrt(l2), dy/math.sqrt(l2))
        hx, hy = plan_of(cx + lo + vx, cy + lo + vy); hx -= gx; hy -= gy; hl = math.hypot(hx, hy) or 1
        if not best or abs((hx*best[1] + hy*best[2])/hl) < .94: continue
    d = D[ys, xs]; bright = d.mean() > 0
    t = (xs - cx)*vx + (ys - cy)*vy
    for j in range(n):
        lo_t, hi_t = -a_/PX/2 + j*each/PX, -a_/PX/2 + (j + 1)*each/PX; sel = (t >= lo_t) & (t < hi_t)
        if sel.sum() < 6: continue
        px_ = rgb[ys[sel], xs[sel]]; Lp = L[ys[sel], xs[sel]]; top = Lp >= np.percentile(Lp, 40)
        cc, rr = xs[sel].mean(), ys[sel].mean()
        cars.append(dict(c=cc, r=rr, vx=head[0], vy=head[1], a=(b_ if across else each), b=(each if across else b_), bright=bright, col=px_[top].mean(0), dark=not bright, row=n > 1))
print('car-like', len(cars))
# shadows: a dark blob within 2.6 m of a bright one, same heading
keep = []
for cr in cars:
    if cr['dark'] and not cr['row']:
        if any((not o2['dark']) and math.hypot(o2['c'] - cr['c'], o2['r'] - cr['r'])*PX < 2.6 and abs(o2['vx']*cr['vx'] + o2['vy']*cr['vy']) > .85 for o2 in cars): continue
    keep.append(cr)
# overlapping duplicates
out, used = [], []
for cr in sorted(keep, key=lambda c: -c['a']):
    if any(math.hypot(u[0] - cr['c'], u[1] - cr['r'])*PX < 2.2 for u in used): continue
    used.append((cr['c'], cr['r'])); out.append(cr)
PAL = [(235, 235, 232), (180, 182, 185), (120, 122, 125), (40, 42, 46), (35, 60, 120), (150, 30, 32), (60, 90, 60), (200, 185, 150), (110, 20, 25), (70, 110, 160)]
def pal(c):
    c = np.array(c); best = min(range(len(PAL)), key=lambda i: ((np.array(PAL[i]) - c*1.15)**2).sum()); return best
res = []
for cx, cz, ang, col in placed:
    if math.hypot(cx, cz) <= R: res.append([round(cx*10), round(cz*10), round(ang*1000), 46, 18, pal(col)])
for cr in out:
    if any(math.hypot(plan_of(cr['c'] + lo, cr['r'] + lo)[0] - q[0], plan_of(cr['c'] + lo, cr['r'] + lo)[1] - q[1]) < 3 for q in placed): continue
    x, z = plan_of(cr['c'] + lo, cr['r'] + lo)
    x1, z1 = plan_of(cr['c'] + lo + cr['vx'], cr['r'] + lo + cr['vy'])
    ang = math.atan2(z1 - z, x1 - x)
    if math.hypot(x, z) > R: continue
    res.append([round(x*10), round(z*10), round(ang*1000), round(min(5.2, max(3.8, cr['a']))*10), round(min(2.0, max(1.7, cr['b']))*10), pal(cr['col'])])
PITCH = [a['outer'][0] for a in o['areas'] if a['t'].get('leisure') in ('pitch', 'track', 'playground')]
def in_ring(x, y, ring):
    c = False
    for i in range(len(ring)):
        x1, y1 = ring[i]; x2, y2 = ring[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1)*(y - y1)/(y2 - y1) + x1: c = not c
    return c
n0 = len(res); res = [r for r in res if not any(in_ring(r[0]/10, r[1]/10, g) for g in PITCH)]; print('cars on pitches and playgrounds dropped:', n0 - len(res))
dst = os.path.join(REPO, 'gis', 'cars.json'); json.dump({'c': res}, open(dst, 'w'), separators=(',', ':'))
print(dst, len(res), os.path.getsize(dst))
# a check picture round the plot
S = 500; c0, r0 = pix(0, 0); c0 -= lo; r0 -= lo
crop = Image.fromarray(rgb[int(r0 - S/2):int(r0 + S/2), int(c0 - S/2):int(c0 + S/2)].astype(np.uint8)).resize((S*2, S*2)); gd = ImageDraw.Draw(crop)
for cr in out:
    u, v = (cr['c'] - (c0 - S/2))*2, (cr['r'] - (r0 - S/2))*2
    if 0 <= u < S*2 and 0 <= v < S*2:
        du, dv = cr['vx']*cr['a']/PX, cr['vy']*cr['a']/PX; gd.line([u - du, v - dv, u + du, v + dv], fill=(255, 0, 255) if cr['bright'] else (0, 255, 255), width=2)
for cx, cz, ang, col in placed:
    pc, pr = P(cx, cz); u, v = (pc - (c0 - S/2))*2, (pr - (r0 - S/2))*2
    if 0 <= u < S*2 and 0 <= v < S*2: gd.ellipse([u - 5, v - 5, u + 5, v + 5], outline=(255, 255, 0), width=2)
crop.save(os.path.join(W, 'cars_check.png'))
