# dmp.npy + ground2.npy + ortho05.npy -> gis/shrubs.json: the shrubs and small trees of the gardens (0.7–2.8 m), which the tree
# step (from 2.6 m) leaves out. Vegetation height = DMP − ground; a shrub is a local top of it in that range, green in the
# orthophoto, not on or beside a building (2 m), not within 1.5 m of a crown over 3 m, not part of a hedge line (elongated).
#   {s: [x0, z0, h0, r0, c0,  dx, dz, h, r, c, ...]}  plan dm (the first absolute, then deltas), height and radius dm, colour 0–7
# Run from the work folder: python3 shrubs.py [radius m]
import json, math, os, sys
import numpy as np
from scipy import ndimage as ndi
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
E0, N0, HALF, PX = -756647.335, -1044345.051, 2000, .5
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
def toP(e, n): return (e*AF[0] + n*AF[1] + AF[2], e*AF[3] + n*AF[4] + AF[5])
RAD = float(sys.argv[1]) if len(sys.argv) > 1 else 1500
D = np.load('dmp.npy', mmap_mode='r'); G = np.load('ground2.npy'); O = np.load('ortho05.npy', mmap_mode='r'); B = np.load('bldmask2.npy')
NP = D.shape[0]; half_px = int(RAD/PX); c0 = NP//2 - half_px; c1 = NP//2 + half_px
PAL = np.array([[62, 84, 40], [48, 70, 34], [78, 96, 46], [40, 58, 30], [92, 104, 56], [56, 80, 52], [70, 76, 40], [36, 50, 34]], np.float32)
out = []; TILE = 1000
for ti in range(c0, c1, TILE):
    for tj in range(c0, c1, TILE):
        r0, r1, q0, q1 = ti - 8, min(c1, ti + TILE) + 8, tj - 8, min(c1, tj + TILE) + 8
        d = np.asarray(D[r0:r1, q0:q1], np.float32)
        g = ndi.zoom(G[r0//4 - 1:r1//4 + 2, q0//4 - 1:q1//4 + 2], 4, order=1)
        off_r, off_c = r0 - (r0//4 - 1)*4, q0 - (q0//4 - 1)*4; g = g[off_r:off_r + (r1 - r0), off_c:off_c + (q1 - q0)]
        h = np.nan_to_num(d - g, nan=0)
        rgb = np.asarray(O[r0:r1, q0:q1], np.float32); exg = 2*rgb[..., 1] - rgb[..., 0] - rgb[..., 2]
        bld = ndi.zoom(B[r0//4 - 1:r1//4 + 2, q0//4 - 1:q1//4 + 2].astype(np.uint8), 4, order=0)[off_r:off_r + (r1 - r0), off_c:off_c + (q1 - q0)] > 0
        bld = ndi.binary_dilation(bld, iterations=4)
        tall = ndi.binary_dilation(h > 3.0, iterations=3)
        veg = (h > .7) & (h < 2.8) & (exg > 12) & ~bld & ~tall
        veg = ndi.binary_opening(veg, iterations=1)
        lab, n = ndi.label(veg)
        if not n: continue
        hs = ndi.gaussian_filter(h, .8)
        mx = (ndi.maximum_filter(np.where(veg, hs, 0), size=5) == hs) & veg
        for i, sl in enumerate(ndi.find_objects(lab), 1):
            comp = lab[sl] == i; a = comp.sum()
            if a < 6: continue
            rr, cc = np.nonzero(comp)
            if a > 20:                                             # hedge lines: long and thin
                C = np.cov(np.c_[rr, cc].T); w = np.linalg.eigvalsh(C)
                if w[1] > 9*max(w[0], .1) and math.sqrt(w[1])*PX*4 > 6: continue
            tops = np.nonzero(mx[sl] & comp)
            k = max(1, min(len(tops[0]), round(a*.25/3.5)))          # about one shrub per 3.5 m²
            idx = np.argsort(-hs[sl][tops])[:k]
            rad = min(2., max(.45, math.sqrt(a*.25/k/math.pi)*1.1))
            for j in idx:
                r_, c_ = tops[0][j] + sl[0].start, tops[1][j] + sl[1].start
                if not (8 <= r_ < r1 - r0 - 8 and 8 <= c_ < q1 - q0 - 8): continue
                col = rgb[max(0, r_-1):r_+2, max(0, c_-1):c_+2].reshape(-1, 3).mean(0)
                ci = int(np.argmin(((PAL - col*.75)**2).sum(1)))
                x, z = toP(E0 - HALF + (c_ + q0 + .5)*PX, N0 + HALF - (r_ + r0 + .5)*PX)
                out.append((round(x*10), round(z*10), round(h[r_, c_]*10), round(rad*10), ci))
# nothing grows on sports pitches: raised spots there are goals, nets or people in the photo
PITCH = [a['outer'][0] for a in json.load(open('osm.json'))['areas'] if a['t'].get('leisure') in ('pitch', 'track')]
def in_ring(x, y, ring):
    c = False
    for i in range(len(ring)):
        x1, y1 = ring[i]; x2, y2 = ring[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1)*(y - y1)/(y2 - y1) + x1: c = not c
    return c
out = [t for t in out if not any(in_ring(t[0]/10, t[1]/10, g) for g in PITCH)]
out.sort(key=lambda t: (t[1]//500, t[0]))
flat = []; px_, pz_ = 0, 0
for k, (x, z, hh, rr, ci) in enumerate(out):
    flat += [x - px_, z - pz_, hh, rr, ci]; px_, pz_ = x, z
json.dump({'s': flat}, open(os.path.join(REPO, 'gis', 'shrubs.json'), 'w'), separators=(',', ':'))
print(len(out), 'shrubs', os.path.getsize(os.path.join(REPO, 'gis', 'shrubs.json')), 'bytes')
