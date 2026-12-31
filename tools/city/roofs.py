# Roofs as simplified surface meshes of the measured roof (DMP OK 0.5 m over today's ground), constrained to the footprint:
# greedy insertion until the mesh is within TOL of the cleaned surface. Trees over roofs (green in the orthophoto) are left out,
# the smeared edge band is replaced by local plane fits, so eaves stand straight above the walls.
import numpy as np, json, math, sys, triangle
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from shapely.geometry import Polygon, Point
from shapely.validation import make_valid
E0, N0 = -756647.335, -1044345.051
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
DET = AF[0]*AF[4] - AF[1]*AF[3]
toS = lambda x, y: ((AF[4]*(x-AF[2]) - AF[1]*(y-AF[5]))/DET, (-AF[3]*(x-AF[2]) + AF[0]*(y-AF[5]))/DET)
toPlan = lambda e, n: (e*AF[0] + n*AF[1] + AF[2], e*AF[3] + n*AF[4] + AF[5])
DMP = np.load('dmp.npy', mmap_mode='r'); ORT = np.load('ortho05.npy', mmap_mode='r')
B = json.load(open('bld.json'))
RMAX = 2400; TOL = .28
def pix(x, y):
    e, n = toS(x, y); return (e - (E0 - 2000))/.5 - .5, (N0 + 2000 - n)/.5 - .5        # column, row of pixel centres
def tin(boundary_rings, zb, cand, zc, tol, max_int=45, max_bnd=40):
    """boundary_rings: list of arrays (k,2) closed implicitly; zb: list of arrays of z at a dense boundary sampling (every ~0.5 m):
       each ring is given densely; we keep the ring's original corners + inserted samples. cand (m,2) interior candidates with zc."""
    rings_keep = []   # for each ring: boolean mask of kept dense samples
    for R, Z, corner in boundary_rings: rings_keep.append(corner.copy())
    ins = []          # interior inserted indices into cand
    def build():
        V, S, Zs, off = [], [], [], 0
        for (R, Z, corner), keep in zip(boundary_rings, rings_keep):
            idx = np.nonzero(keep)[0]; V.append(R[idx]); Zs.append(Z[idx]); n = len(idx)
            S += [[off + i, off + (i + 1) % n] for i in range(n)]; off += n
        if ins: V.append(cand[ins]); Zs.append(zc[ins])
        V = np.concatenate(V); Zs = np.concatenate(Zs)
        A = dict(vertices=V, segments=np.array(S))
        holes = [Polygon(R[k]).representative_point().coords[0] for (R, Z, c), k in list(zip(boundary_rings, rings_keep))[1:]]
        if holes: A['holes'] = np.array(holes)
        T = triangle.triangulate(A, 'p')
        return T['vertices'], np.concatenate([Zs, np.zeros(len(T['vertices']) - len(Zs))]) if len(T['vertices']) > len(Zs) else Zs, T['triangles']
    def interp(V, Zv, T, P):
        out = np.full(len(P), np.nan)
        for t in T:
            a, b, c = V[t]; d = (b[1]-c[1])*(a[0]-c[0]) + (c[0]-b[0])*(a[1]-c[1])
            if abs(d) < 1e-9: continue
            l1 = ((b[1]-c[1])*(P[:,0]-c[0]) + (c[0]-b[0])*(P[:,1]-c[1]))/d; l2 = ((c[1]-a[1])*(P[:,0]-c[0]) + (a[0]-c[0])*(P[:,1]-c[1]))/d; l3 = 1 - l1 - l2
            m = (l1 > -1e-6) & (l2 > -1e-6) & (l3 > -1e-6) & np.isnan(out)
            out[m] = l1[m]*Zv[t[0]] + l2[m]*Zv[t[1]] + l3[m]*Zv[t[2]]
        return out
    for it in range(max_int + max_bnd):
        V, Zv, T = build()
        # boundary error: along each ring, linear interpolation between kept samples
        worst = (tol, None)
        nb_ins = sum(int(k.sum() - c.sum()) for (R, Z, c), k in zip(boundary_rings, rings_keep))
        if nb_ins < max_bnd:
            for ri, ((R, Z, corner), keep) in enumerate(zip(boundary_rings, rings_keep)):
                idx = np.nonzero(keep)[0]; n = len(R)
                for a_, b_ in zip(idx, np.roll(idx, -1)):
                    span = (b_ - a_) % n
                    if span < 2: continue
                    js = (a_ + np.arange(1, span)) % n; t = np.arange(1, span)/span
                    e = np.abs(Z[js] - (Z[a_]*(1 - t) + Z[b_]*t)); k = int(np.argmax(e))
                    if e[k] > worst[0]: worst = (e[k], ('b', ri, js[k]))
        if len(ins) < max_int and len(cand):
            zi = interp(V, Zv, T, cand); e = np.abs(np.nan_to_num(zi - zc, nan=0)); e[ins] = 0; k = int(np.argmax(e))
            if e[k] > worst[0]*1.15: worst = (e[k], ('i', k))
        if worst[1] is None: break
        if worst[1][0] == 'b': rings_keep[worst[1][1]][worst[1][2]] = True
        else: ins.append(worst[1][1])
    V, Zv, T = build()
    return V, Zv, T, rings_keep, ins
def ring_dense(R, step=.5):
    """resample a ring every ~step metres keeping its corners; returns points (k,2) and corner mask"""
    pts, corner = [], []
    for i in range(len(R)):
        a, b = np.array(R[i]), np.array(R[(i + 1) % len(R)]); L = np.linalg.norm(b - a); n = max(1, int(L/step))
        for j in range(n): pts.append(a + (b - a)*j/n); corner.append(j == 0)
    return np.array(pts), np.array(corner)
def local_plane(Zf, valid, r, c, rad=4):
    r0, r1, c0, c1 = max(0, r - rad), r + rad + 1, max(0, c - rad), c + rad + 1
    m = valid[r0:r1, c0:c1]
    if m.sum() < 6: return None
    jj, ii = np.nonzero(m); z = Zf[r0:r1, c0:c1][m]
    A = np.stack([np.ones(len(z)), ii + c0, jj + r0], 1); p, *_ = np.linalg.lstsq(A, z, rcond=None)
    return p
out = []; stat = {'tin':0, 'fallback':0, 'skip':0}
sel = [b for b in B if np.hypot(*np.mean(b['outer'], 0)) < RMAX]
for bi, b in enumerate(sel):
    poly = make_valid(Polygon(b['outer'], b['inner']))
    if poly.geom_type != 'Polygon': poly = max(getattr(poly, 'geoms', [poly]), key=lambda g: g.area if g.geom_type == 'Polygon' else 0)
    if poly.geom_type != 'Polygon' or poly.area < 4: stat['skip'] += 1; continue
    poly = poly.simplify(.05)
    ext = np.array(poly.exterior.coords)[:-1]
    if Polygon(ext).exterior.is_ccw is False: ext = ext[::-1]
    ints = [np.array(r.coords)[:-1] for r in poly.interiors]
    rec = {'id': b['id'], 't': b['type'], 'o': ext.round(2).tolist()}
    have = b.get('g') is not None and 'zp' in b
    if have:
        cs, rs = zip(*[pix(x, y) for x, y in ext]); c0, c1, r0, r1 = int(min(cs)) - 6, int(max(cs)) + 7, int(min(rs)) - 6, int(max(rs)) + 7
        have = c0 >= 0 and r0 >= 0 and c1 <= 8000 and r1 <= 8000
    if have:
        Z = np.array(DMP[r0:r1, c0:c1], np.float64) - b['g']; O = np.array(ORT[r0:r1, c0:c1], np.float32)
        mk = Image.new('L', (c1 - c0, r1 - r0), 0); d = ImageDraw.Draw(mk); d.polygon([(c - c0 + .5, r - r0 + .5) for c, r in zip(cs, rs)], fill=1)
        for R in ints: d.polygon([(pix(x, y)[0] - c0 + .5, pix(x, y)[1] - r0 + .5) for x, y in R], fill=0)
        IN = np.array(mk, bool); din = ndi.distance_transform_edt(IN)*.5
        exg = 2*O[..., 1] - O[..., 0] - O[..., 2]; veg = (exg > 28) & (O[..., 1] > 55)
        veg = ndi.binary_opening(veg, iterations=1)
        valid = IN & ~veg & (din >= .75) & np.isfinite(Z)
        if valid.sum() < 8: valid = IN & ~veg & (din >= .25)
        frac = valid.sum()/max(1, IN.sum())
        zin = Z[valid]
        if valid.sum() < 6 or frac < .25 or np.median(zin) < 1.2: have = False
    if have:
        # clean: median 3×3 over valid pixels (invalid filled from the nearest valid first)
        _, (ir, ic) = ndi.distance_transform_edt(~valid, return_indices=True); Zf = Z[ir, ic]
        Zf = ndi.median_filter(Zf, 3)
        # the edge band and the outside: local planes from the valid pixels nearby
        band = ~valid; Zx = Zf.copy()
        for r, c in zip(*np.nonzero(band & (ndi.distance_transform_edt(~IN) <= 3))):
            p = local_plane(Zf, valid, ir[r, c], ic[r, c])
            if p is not None:
                z = p[0] + p[1]*c + p[2]*r; z1 = Zf[ir[r, c], ic[r, c]]
                Zx[r, c] = min(max(z, z1 - 2.5), z1 + 1.0)
        zfun = lambda P: ndi.map_coordinates(Zx, [[pix(x, y)[1] - r0 for x, y in P], [pix(x, y)[0] - c0 for x, y in P]], order=1, mode='nearest')
        rings = []
        for R in [ext] + ints:
            D, corner = ring_dense(R); rings.append((D, zfun(D), corner))
        # interior candidates: a grid inside, coarser for big buildings
        step = 1.0 if poly.area < 400 else (2.0 if poly.area < 2500 else 4.0)
        x0, y0, x1, y1 = poly.bounds; gx, gy = np.meshgrid(np.arange(x0 + step/2, x1, step), np.arange(y0 + step/2, y1, step))
        P = np.stack([gx.ravel(), gy.ravel()], 1); Pin = poly.buffer(-.4)
        P = np.array([p for p in P if Pin.contains(Point(p))]) if len(P) else np.zeros((0, 2))
        zc = zfun(P) if len(P) else np.zeros(0)
        V, Zv, T, keeps, ins = tin(rings, None, P if len(P) else np.zeros((0, 2)), zc, TOL)
        col = O[valid & IN]; lum = col @ [.3, .59, .11]; lo, hi = np.percentile(lum, [20, 85]); s2 = (lum >= lo) & (lum <= hi)
        rec['c'] = [int(q) for q in np.median(col[s2] if s2.sum() > 3 else col, 0)]
        rec['src'] = 'dmp'; stat['tin'] += 1
    else:
        # no surface data: a flat roof (levels × 3 m) or, for houses, a 35° gable along the long side
        lv = float(b['lv']) if (b.get('lv') or '').replace('.', '').isdigit() else (1 if b['type'] in ('house', 'detached', 'residential', 'semidetached_house') else 1)
        kind = b['type'] or 'yes'
        eave = (2.6 if kind in ('garage', 'garages', 'shed', 'carport') else 3.0*lv + .3)
        cx, cy, ang, L, W = b['rect']; ca, sa = math.cos(ang), math.sin(ang)
        pitched = kind in ('house', 'detached', 'residential', 'semidetached_house', 'farm', 'barn') and poly.area < 400
        def zf(P):
            P = np.asarray(P); v = -(P[:, 0] - cx)*sa + (P[:, 1] - cy)*ca
            return eave + (np.maximum(0, W - np.abs(v))*.7 if pitched else np.zeros(len(P)))
        rings = []
        for R in [ext] + ints:
            D, corner = ring_dense(R); rings.append((D, zf(D), corner))
        P = np.array([[cx, cy]]) if pitched else np.zeros((0, 2))
        if pitched:
            P = np.array([[cx + ca*t, cy + sa*t] for t in np.linspace(-L + W*.0, L - W*.0, 9)]); P = np.array([p for p in P if poly.contains(Point(p))]) if len(P) else P
        V, Zv, T, keeps, ins = tin(rings, None, P if len(P) else np.zeros((0, 2)), zf(P) if len(P) else np.zeros(0), .15, 12, 12)
        rec['c'] = None; rec['src'] = 'lv'; stat['fallback'] += 1
    # export: boundary rings (kept samples) with z, interior points, triangles over [ring0..., ring1..., interior...]
    rec['r'] = []; off = 0
    for (D, Zr, corner), k in zip(rings, keeps):
        idx = np.nonzero(k)[0]; rec['r'].append([[round(float(D[i][0]), 2), round(float(D[i][1]), 2), round(float(Zr[i]), 2)] for i in idx]); off += len(idx)
    nI = len(V) - off
    rec['p'] = [[round(float(V[off + i][0]), 2), round(float(V[off + i][1]), 2), round(float(Zv[off + i]), 2)] for i in range(nI)]
    rec['f'] = T.tolist(); rec['g'] = b.get('g')
    out.append(rec)
    if bi % 200 == 0: print(bi, len(sel), stat, flush=True)
json.dump(out, open('roofs.json', 'w')); print(stat, len(out))
print('verts', sum(sum(len(r) for r in o['r']) + len(o['p']) for o in out), 'tris', sum(len(o['f']) for o in out))
