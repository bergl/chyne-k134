# Today's ground: DMR 5G (lidar 2009–13) corrected by DMP OK where the surface is bare ground.  -> ground2.npy (2 m, ±2 km), dmp.npy (0.5 m)
import numpy as np, json, sys; sys.path.insert(0, '.')
from mosaic import mosaic
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
DMP, w, n, px = mosaic('raw/dmp', 500, .5, half=2000); print('dmp', DMP.shape, np.isnan(DMP).sum())
np.save('dmp.npy', DMP)
DMR = np.load('dmr.npy')            # 2 m, ±3 km
R = DMR[500:2500, 500:2500]         # ±2 km
# DMP to 2 m: 25th percentile of each 4×4 block (low surfaces win, noise spikes lose)
B = DMP.reshape(2000, 4, 2000, 4).transpose(0, 2, 1, 3).reshape(2000, 2000, 16)
P25 = np.nanpercentile(B, 25, axis=2).astype(np.float32)
D = P25 - R
# buildings off: footprints dilated by 2 m
o = json.load(open('osm.json'))
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
DET = AF[0]*AF[4] - AF[1]*AF[3]
def toS(x, y): dx, dy = x - AF[2], y - AF[5]; return ((AF[4]*dx - AF[1]*dy)/DET, (-AF[3]*dx + AF[0]*dy)/DET)
E0, N0 = -756647.335, -1044345.051
def pix(x, y, half=2000, p=2.0):
    e, nn = toS(x, y); return ((e - (E0 - half))/p, (N0 + half - nn)/p)
mk = Image.new('L', (2000, 2000), 0); g = ImageDraw.Draw(mk)
for a in o['areas']:
    if 'building' in a['t']: g.polygon([pix(*p) for p in a['outer'][0]], fill=255)
bld = ndi.binary_dilation(np.array(mk) > 0, iterations=1)
np.save('bldmask2.npy', np.array(mk) > 0)
rough = ndi.generic_filter(P25, np.ptp, size=3) if False else (ndi.maximum_filter(P25, 3) - ndi.minimum_filter(P25, 3))
ok = (np.abs(D) < 1.5) & ~bld & (rough < 1.0) & np.isfinite(D)
print('ground fraction', ok.mean())
def nfill(s):
    Wt = ndi.gaussian_filter(ok.astype(np.float32), s); V = ndi.gaussian_filter(np.where(ok, D, 0).astype(np.float32), s); return V/np.maximum(Wt, 1e-6), Wt
c3, w3 = nfill(3); c12, w12 = nfill(12); c40, w40 = nfill(40)
C = np.where(w3 > .15, c3, np.where(w12 > .05, c12, np.where(w40 > .01, c40, 0)))
C = np.clip(C, -4, 4)
# feather to 0 at the edge of the DMP square
yy, xx = np.mgrid[0:2000, 0:2000]; edge = np.minimum.reduce([xx, yy, 1999-xx, 1999-yy])*2.0
C *= np.clip(edge/150, 0, 1)
G = (R + C).astype(np.float32)
np.save('ground2.npy', G)
print('corr pct', np.percentile(C, [1, 5, 50, 95, 99]).round(2))
c = G[1000-50:1000+51, 1000-50:1000+51]; print(np.round(c[::10, ::10], 1))
print('plot G', G[1000, 1000], 'R', R[1000, 1000])
