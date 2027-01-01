# The skyline beyond the terrain (4.2–32 km): ČÚZK DMR 5G at 100 m (raw/wide/*.tif, fetched with
#   python3 horizon.py lists; python3 fetch_tiles.py dmr5g 100 160 raw/wide tiles_wide.txt, 4 × 4 tiles of 16 km round C5) and the orthophoto at 50 m
#   (raw/wide/ortho_wide.jpg, one WMS GetMap of ±32 km) for the forests, which stand 20 m over the ground.
# For every direction in the plan frame (1024 of them, angle 0 = plan +x, counter-clockwise toward +z) the point that rises
# highest above the view from 10, 90 and 450 m over the plot, with the earth's curvature and refraction: its height above the plot's ground
# and its distance, and whether it is forest – the page draws that ridge in the sky, hazier the farther it is.
#   gis/horizon.json {n, alt0: the plot's ground altitude (m), eyes: [m], h: [[dm over alt0] per eye], d: [[hm]], f: [[forest %]]}
import json, glob, math, os, sys
if sys.argv[1:] == ['lists']:                           # python3 horizon.py lists -> tiles_wide.txt for fetch_tiles.py
    E0, N0 = -756647.335, -1044345.051
    open('tiles_wide.txt', 'w').write(''.join(f"{i} {j} {E0 - 32000 + i*16000} {N0 + 32000 - j*16000}\n" for i in range(4) for j in range(4))); sys.exit()
import numpy as np
import tifffile
from PIL import Image
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
DET = AF[0]*AF[4] - AF[1]*AF[3]; E0, N0 = -756647.335, -1044345.051
def toS(x, y): dx, dy = x - AF[2], y - AF[5]; return ((AF[4]*dx - AF[1]*dy)/DET, (-AF[3]*dx + AF[0]*dy)/DET)
D = np.zeros((640, 640), np.float32)
for f in glob.glob('raw/wide/*_*.tif'):
    i, j = map(int, os.path.basename(f)[:-4].split('_')); a = tifffile.imread(f).astype(np.float32)
    D[j*160:(j+1)*160, i*160:(i+1)*160] = a
D[D < -1000] = np.nan
if np.isnan(D).any():
    from scipy import ndimage as ndi
    m = np.isnan(D); idx = ndi.distance_transform_edt(m, return_distances=False, return_indices=True); D = D[tuple(idx)]
O = np.asarray(Image.open('raw/wide/ortho_wide.jpg').convert('RGB'), np.float32)
L = O.mean(-1); forest = (L < 62) & (O[..., 1] >= O[..., 0] + 2) & (O[..., 1] >= O[..., 2] - 2)
def dem(e, n):
    c = (e - (E0 - 32000))/100 - .5; r = (N0 + 32000 - n)/100 - .5
    if c < 0 or r < 0 or c >= 639 or r >= 639: return None
    c0, r0 = int(c), int(r); u, v = c - c0, r - r0
    return D[r0, c0]*(1-u)*(1-v) + D[r0, c0+1]*u*(1-v) + D[r0+1, c0]*(1-u)*v + D[r0+1, c0+1]*u*v
def isforest(e, n):
    c = int((e - (E0 - 32000))/50); r = int((N0 + 32000 - n)/50)
    return 0 <= c < 1280 and 0 <= r < 1280 and forest[r, c]
from scipy import ndimage as ndi
forest = ndi.binary_closing(ndi.binary_opening(forest, iterations=1), iterations=2)       # whole woods, not single dark pixels
g0 = dem(*toS(0, 0)); Rk = 6371000/(1 - .13)
N = 1024; EYES = (10, 90, 450)                          # the skyline from three heights over the plot: the page blends between them
prof = []
for k in range(N):
    th = k/N*2*math.pi; cx, cz = math.cos(th), math.sin(th); col = []
    for d in range(4200, 32000, 100):
        e, n = toS(cx*d, cz*d); h = dem(e, n)
        if h is None: break
        fo = isforest(e, n); col.append((d, h + (20 if fo else 0) - d*d/(2*Rk) - g0, fo))
    prof.append(col)
out = {'n': N, 'alt0': round(float(g0), 2), 'eyes': EYES, 'h': [], 'd': [], 'f': []}
for eye in EYES:
    H, Dd, F = [], [], []
    for col in prof:
        d, h, fo = max(col, key=lambda c: (c[1] - eye)/c[0])
        H.append(h); Dd.append(d); F.append(1 if fo else 0)
    # round off the woods' sides: smooth the skyline's angle across directions (σ = 1.3 of 1024), keep each ridge's distance
    A = np.arctan((np.array(H) - eye)/np.array(Dd)); A = ndi.gaussian_filter1d(A, 1.3, mode='wrap')
    # the haze and the forest tint change gently too: distance and forest smoothed wider, the height follows so the angle stays
    Dd = np.exp(ndi.gaussian_filter1d(np.log(np.array(Dd, float)), 3, mode='wrap')); F = ndi.gaussian_filter1d(np.array(F, float), 3, mode='wrap')
    H = [eye + math.tan(a)*d for a, d in zip(A, Dd)]
    out['h'].append([round(h*10) for h in H]); out['d'].append([round(d/100) for d in Dd]); out['f'].append([round(f*100) for f in F])
    H = out['h'][-1]; Dd = out['d'][-1]
    ang = [math.degrees(math.atan((h/10 - eye)/(d*100))) for h, d in zip(H, Dd)]
    jump = float(np.percentile(np.abs(np.diff(ang)), 95))
    print('eye', eye, 'm: skyline', round(min(ang), 2), 'to', round(max(ang), 2), 'deg; 95% step', round(jump, 3), 'deg; forest', round(float(np.sum(F))))
json.dump(out, open(os.path.join(REPO, 'gis', 'horizon.json'), 'w'), separators=(',', ':'))
