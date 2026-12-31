# Trees for the 4 km square from the canopy height: DMP OK (0.5 m surface) − today's ground (ground2, 2 m), buildings masked,
# vegetation checked in the 0.5 m orthophoto; tree tops = local maxima with a window that grows with the height; crown radius
# from 16 rays (where the canopy falls below half the top height or rises toward a neighbouring top); colour = orthophoto crown.
# -> gis/trees.bin
import numpy as np, json, struct, time
import os; REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))   # outputs go to the repository's gis/
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
t0 = time.time()
DMP = np.load('dmp.npy', mmap_mode='r'); G2 = np.load('ground2.npy'); O = np.load('ortho05.npy', mmap_mode='r')
NPX = DMP.shape[0]; HALF = 2000; PX = .5
G = ndi.zoom(G2, 4, order=1)[:NPX, :NPX]
CHM = np.nan_to_num(np.asarray(DMP, np.float32) - G, nan=0); del G
print('chm', CHM.shape, time.time()-t0)
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
DET = AF[0]*AF[4] - AF[1]*AF[3]
E0, N0 = -756647.335, -1044345.051
def toS(x, y): dx, dy = x - AF[2], y - AF[5]; return ((AF[4]*dx - AF[1]*dy)/DET, (-AF[3]*dx + AF[0]*dy)/DET)
def toP(e, n): return (e*AF[0] + n*AF[1] + AF[2], e*AF[3] + n*AF[4] + AF[5])
def pix(x, y): e, n = toS(x, y); return ((e - (E0 - HALF))/PX, (N0 + HALF - n)/PX)
o = json.load(open('osm.json'))
mk = Image.new('L', (NPX, NPX), 0); g = ImageDraw.Draw(mk)
for a in o['areas']:
    if 'building' in a['t'] or a['t'].get('man_made') in ('silo', 'storage_tank', 'tower', 'chimney', 'water_tower'):
        for ring in a['outer']: g.polygon([pix(*p) for p in ring], fill=255)
# power lines and pylons: no trees on the wires
for w in o['ways']:
    if w['t'].get('power') in ('line', 'minor_line'): g.line([pix(*p) for p in w['g']], fill=255, width=7)
for nd in o['nodes']:
    if nd['t'].get('power') in ('tower', 'pole', 'portal') or nd['t'].get('man_made') in ('mast', 'tower'):
        cx, cy = pix(*nd['p']); rr = 10 if nd['t'].get('power') != 'pole' else 3
        g.ellipse([cx-rr, cy-rr, cx+rr, cy+rr], fill=255)
BLD = ndi.binary_dilation(np.array(mk) > 0, iterations=3); del mk
PLOT = [[21.40,-1.99],[21.18,12.25],[14.63,12.05],[4.55,13.64],[-10.64,13.03],[-11.89,14.93],[-25.61,6.40],[-20.88,-2.50]]
pm = Image.new('L', (NPX, NPX), 0); ImageDraw.Draw(pm).polygon([pix(*p) for p in PLOT], fill=255)
PLOTM = ndi.binary_dilation(np.array(pm) > 0, iterations=3); del pm
R, Gc, B = [np.asarray(O[..., i], np.float32) for i in range(3)]
EXG = 2*Gc - R - B
VEG = (EXG > 6) | ((R + Gc + B < 170) & (Gc >= R - 4))        # green, or dark (crowns in their own shade)
print('masks', time.time()-t0)
S = ndi.gaussian_filter(CHM, 1.0)
S[BLD] = 0
M7 = ndi.maximum_filter(S, 7); M11 = ndi.maximum_filter(S, 11); M17 = ndi.maximum_filter(S, 17)
win = np.where(S < 7, M7, np.where(S < 14, M11, M17))
peak = (S >= win - 1e-4) & (S >= 2.8) & VEG & ~BLD & ~PLOTM & (CHM < 45)
iy, ix = np.nonzero(peak)
print('peaks', len(iy), time.time()-t0)
# crown radius: 16 rays
ang = np.linspace(0, 2*np.pi, 16, endpoint=False); ca, sa = np.cos(ang), np.sin(ang)
h = S[iy, ix]; rmax = np.clip(.32*h + 1.5, 1.2, 8.0)
steps = np.arange(1, 17)*.5          # 0.5 … 8 m
rad = np.zeros((len(iy), 16), np.float32)
for k in range(16):
    alive = np.ones(len(iy), bool); prev = h.copy(); r = np.full(len(iy), .5, np.float32)
    for s in steps:
        yy = np.clip(np.round(iy - sa[k]*s/PX).astype(int), 0, NPX-1); xx = np.clip(np.round(ix + ca[k]*s/PX).astype(int), 0, NPX-1)
        v = S[yy, xx]
        stop = alive & ((v < np.maximum(2.0, .5*h)) | (v > prev + .35) | (s > rmax))
        r[alive & ~stop] = s; alive &= ~stop; prev = np.where(alive, v, prev)
        if not alive.any(): break
    rad[:, k] = r
cr = np.clip(np.sqrt(np.mean(rad**2, axis=1)) + .35, 1.0, 8.0)
# drop tops inside another tree's crown (smaller ones)
order = np.argsort(-h); keep = np.ones(len(iy), bool)
from scipy.spatial import cKDTree
P = np.stack([ix*PX, iy*PX], 1); kd = cKDTree(P)
for i in order:
    if not keep[i]: continue
    for j in kd.query_ball_point(P[i], cr[i]*.6):
        if j != i and keep[j] and h[j] < h[i]: keep[j] = False
iy, ix, h, cr = iy[keep], ix[keep], h[keep], cr[keep]
print('trees', len(iy), time.time()-t0)
# colour: median ortho within 0.6 r
col = np.zeros((len(iy), 3), np.uint8)
Rr = np.asarray(O[..., 0]); Gg = np.asarray(O[..., 1]); Bb = np.asarray(O[..., 2])
off = [(dy, dx) for dy in range(-6, 7) for dx in range(-6, 7)]
for n_, (y, x, r) in enumerate(zip(iy, ix, cr)):
    rr = max(1, int(r*.6/PX)); y0, y1, x0, x1 = max(0, y-rr), min(NPX, y+rr+1), max(0, x-rr), min(NPX, x+rr+1)
    c = np.stack([Rr[y0:y1, x0:x1].ravel(), Gg[y0:y1, x0:x1].ravel(), Bb[y0:y1, x0:x1].ravel()], 1)
    col[n_] = np.median(c, 0)
# conifers: the OSM needle-leaved forest, and very dark, bluish crowns that are tall and narrow
needle = Image.new('L', (NPX, NPX), 0); gn = ImageDraw.Draw(needle)
for a in o['areas']:
    if a['t'].get('leaf_type') == 'needleleaved':
        for ring in a['outer']: gn.polygon([pix(*p) for p in ring], fill=255)
NEED = np.array(needle) > 0
lum = col.astype(np.float32).mean(1)
con = NEED[iy, ix] | ((lum < 58) & (col[:, 2].astype(int) >= col[:, 0].astype(int) - 2) & (h > 3*cr + 2))
e = E0 - HALF + (ix + .5)*PX; nn = N0 + HALF - (iy + .5)*PX
x, y = toP(e, nn)
print('conifers', con.sum(), 'h pct', np.percentile(h, [5, 50, 95]).round(1), 'r pct', np.percentile(cr, [5, 50, 95]).round(1))
X = np.round(x*10).astype(np.int16); Y = np.round(y*10).astype(np.int16)
H8 = np.clip(np.round(h/.2), 0, 255).astype(np.uint8); R8 = np.clip(np.round(cr/.05), 0, 255).astype(np.uint8)
# sort into 100 m cells (row-major) so the browser can index them
cell = (np.floor(x/100).astype(int) + 40) + (np.floor(y/100).astype(int) + 40)*80
srt = np.argsort(cell, kind='stable')
X, Y, H8, R8, col, con = X[srt], Y[srt], H8[srt], R8[srt], col[srt], con[srt]
out = b'TRB1' + struct.pack('<I', len(X)) + X.tobytes() + Y.tobytes() + H8.tobytes() + R8.tobytes() + col.tobytes() + con.astype(np.uint8).tobytes()
open(os.path.join(REPO, 'gis', 'trees.bin'), 'wb').write(out)
import gzip; print('bytes', len(out), 'gz', len(gzip.compress(out)), time.time()-t0)
np.save('trees_dbg.npy', np.stack([x[srt], y[srt], h[srt], cr[srt]], 1))
