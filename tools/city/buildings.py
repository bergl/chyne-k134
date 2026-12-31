# Every OSM building: base and roof from the ČÚZK surface model DMP OK (0.5 m) over today's ground, roof shape fitted,
# roof colour from the 0.5 m orthophoto.  -> bld.json (analysis) 
import numpy as np, json, math, sys
from shapely.geometry import Polygon, MultiPolygon, Point
from shapely.validation import make_valid
from shapely.ops import unary_union
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
E0, N0 = -756647.335, -1044345.051
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
DET = AF[0]*AF[4] - AF[1]*AF[3]
toS = lambda x, y: ((AF[4]*(x-AF[2]) - AF[1]*(y-AF[5]))/DET, (-AF[3]*(x-AF[2]) + AF[0]*(y-AF[5]))/DET)
toPlan = lambda e, n: (e*AF[0] + n*AF[1] + AF[2], e*AF[3] + n*AF[4] + AF[5])
DMP = np.load('dmp.npy', mmap_mode='r'); ORT = np.load('ortho05.npy', mmap_mode='r'); G = np.load('ground2.npy')
REF = 378.0
def gAt(x, y):
    e, n = toS(x, y); c = (e - (E0 - 2000))/2 - .5; r = (N0 + 2000 - n)/2 - .5
    if not (0 <= c < 1999 and 0 <= r < 1999): return None
    return float(ndi.map_coordinates(G, [[r], [c]], order=1)[0])
osm = json.load(open('osm.json')); old = json.load(open('city_old.json'))
GF = json.load(open('GF_POLY.json'))
# K-134 and its 120 copies are drawn by the app itself: leave out the OSM outlines they cover
nbp = [Polygon(GF)]
for a, b, c, d, tx, ty in old['h']: nbp.append(Polygon([(a*x + b*y + tx, c*x + d*y + ty) for x, y in GF]))
nbU = unary_union(nbp)
LEVELS_H = 3.0
def fitroof(u, v, z, L, W):
    """least squares z = a + b·f for the roof families; trimmed twice. Returns dict name -> (a, b, rms)"""
    feats = {'flat': None, 'gable_u': np.abs(v), 'gable_v': np.abs(u), 'shed_v': v, 'shed_u': u}
    if L > W*1.08: feats['hip'] = np.maximum(np.abs(v), np.abs(u) - (L - W))
    else: feats['pyramid'] = np.maximum(np.abs(u), np.abs(v))
    out = {}
    for k, f in feats.items():
        m = np.ones(len(z), bool)
        for it in range(3):
            if f is None: a = np.median(z[m]); b = 0.; pred = np.full(len(z), a)
            else:
                A = np.stack([np.ones(m.sum()), f[m]], 1); (a, b), *_ = np.linalg.lstsq(A, z[m], rcond=None); pred = a + b*f
            res = z - pred; mad = np.median(np.abs(res[m])) + .05; m = np.abs(res) < 3*mad
            if m.sum() < 6: break
        out[k] = (float(a), float(b), float(np.sqrt(np.mean(res[m]**2))), float(m.mean()))
    return out
res = []; stats = {'nodata':0, 'kept':0, 'nb':0}
for a in osm['areas']:
    t = a['t']
    if 'building' not in t or t.get('building') in ('construction', 'proposed', 'ruins', 'no', 'roof'): 
        if t.get('building') != 'roof': continue
    try:
        P = Polygon(a['outer'][0], [r for r in a['inner']]) if len(a['outer']) == 1 else MultiPolygon([Polygon(o) for o in a['outer']])
        P = make_valid(P)
    except Exception: continue
    if P.area < 4: continue
    if P.intersection(nbU).area > .3*P.area: stats['nb'] += 1; continue
    polys = [g for g in (P.geoms if hasattr(P, 'geoms') else [P]) if g.geom_type == 'Polygon' and g.area > 2]
    for poly in polys:
        rec = {'id': a['id'], 'type': t.get('building'), 'lv': t.get('building:levels'), 'rs': t.get('roof:shape'), 'rl': t.get('roof:levels'),
               'h_osm': t.get('height'), 'rc': t.get('roof:colour'), 'name': t.get('name'), 'amen': t.get('amenity')}
        ext = list(poly.exterior.coords)[:-1]; ints = [list(r.coords)[:-1] for r in poly.interiors]
        rec['outer'] = [[round(x, 2), round(y, 2)] for x, y in ext]; rec['inner'] = [[[round(x, 2), round(y, 2)] for x, y in r] for r in ints]
        rec['area'] = poly.area
        mr = poly.minimum_rotated_rectangle; mc = list(mr.exterior.coords)[:4]
        e1 = np.subtract(mc[1], mc[0]); e2 = np.subtract(mc[2], mc[1]); l1, l2 = np.linalg.norm(e1), np.linalg.norm(e2)
        ax = e1/l1 if l1 >= l2 else e2/l2; L, W = max(l1, l2)/2, min(l1, l2)/2
        cen = np.mean(mc, 0); rec['rect'] = [round(float(cen[0]), 2), round(float(cen[1]), 2), round(float(math.atan2(ax[1], ax[0])), 4), round(L, 2), round(W, 2)]
        rec['fill'] = poly.area/mr.area if mr.area > 0 else 0
        # ground: along the outline, every metre
        bd = poly.exterior; gs = [gAt(*bd.interpolate(s).coords[0]) for s in np.arange(0, bd.length, 1.0)]
        gs = [g for g in gs if g is not None]
        if not gs:
            rec['g'] = None; res.append(rec); stats['nodata'] += 1; continue
        rec['g'] = float(np.median(gs)); rec['gmin'] = float(min(gs)); rec['gmax'] = float(max(gs))
        # surface pixels inside (eroded half a metre)
        S = [toS(x, y) for x, y in ext]; cs = [(e - (E0 - 2000))/.5 for e, n in S]; rs = [(N0 + 2000 - n)/.5 for e, n in S]
        c0, c1, r0, r1 = int(min(cs)) - 3, int(max(cs)) + 4, int(min(rs)) - 3, int(max(rs)) + 4
        if c0 < 0 or r0 < 0 or c1 > 8000 or r1 > 8000: res.append(rec); stats['nodata'] += 1; continue
        mk = Image.new('L', (c1 - c0, r1 - r0), 0); dr = ImageDraw.Draw(mk)
        dr.polygon([(c - c0, r - r0) for c, r in zip(cs, rs)], fill=1)
        for ring in ints:
            SS = [toS(x, y) for x, y in ring]; dr.polygon([((e - (E0 - 2000))/.5 - c0, (N0 + 2000 - n)/.5 - r0) for e, n in SS], fill=0)
        M = np.array(mk, bool); Me = ndi.binary_erosion(M, iterations=1)
        if Me.sum() >= 8: M = Me
        jj, ii = np.nonzero(M)
        z = np.array(DMP[r0:r1, c0:c1])[M] - rec['g']
        col = np.array(ORT[r0:r1, c0:c1])[M].astype(np.float32)
        E = E0 - 2000 + (ii + c0 + .5)*.5; N = N0 + 2000 - (jj + r0 + .5)*.5
        X, Y = toPlan(E, N); dx, dy = X - cen[0], Y - cen[1]; u = dx*ax[0] + dy*ax[1]; v = -dx*ax[1] + dy*ax[0]
        rec['n'] = int(len(z)); rec['zp'] = [round(float(q), 2) for q in np.percentile(z, [10, 50, 90, 98])]
        if len(z) >= 8: rec['fit'] = fitroof(u, v, z, L, W)
        lum = col @ [.3, .59, .11]; lo, hi = np.percentile(lum, [20, 85]); sel = (lum >= lo) & (lum <= hi)
        rec['col'] = [int(q) for q in np.median(col[sel] if sel.sum() > 3 else col, 0)]
        res.append(rec); stats['kept'] += 1
json.dump(res, open('bld.json', 'w')); print(stats, len(res))
