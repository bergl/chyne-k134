# Nested terrain grids aligned with S-JTSK and centred on the plot (the map squares' centre C5):
#   level k: half-size 130·2^k m, spacing 2.5·2^k m, 105 × 105 vertices, k = 0..5 (±130 m … ±4160 m)
# heights = today's ground (DMR 5G corrected by DMP OK, ±2 km), then DMR 5G 2 m (±3 km), then DMR 5G 8 m (±4.2 km);
# each level is prefiltered to its spacing; near the plot the ground is eased onto the garden's own level.
# Output: gis/terrain.bin = 6 × 105 × 105 uint16, centimetres above 300 m, row 0 = north, column 0 = west.
import numpy as np, sys, json
import os; REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))   # outputs go to the repository's gis/
sys.path.insert(0, '.')
from mosaic import mosaic
from scipy import ndimage as ndi
from shapely.geometry import Polygon, Point
E0, N0 = -756647.335, -1044345.051
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
toPlan = lambda e, n: (e*AF[0] + n*AF[1] + AF[2], e*AF[3] + n*AF[4] + AF[5])
G = np.load('ground2.npy')                       # 2 m, ±2000 m
R = np.load('dmr.npy')                           # 2 m, ±3000 m
R8, _, _, _ = mosaic('raw/dmr8', 175, 8, half=4200)  # 8 m, ±4200 m
REF, GY = 378.0, -0.215
PLOT = Polygon([[21.40,-1.99],[21.18,12.25],[14.63,12.05],[4.55,13.64],[-10.64,13.03],[-11.89,14.93],[-25.61,6.40],[-20.88,-2.50]])
def sample(A, half, px, E, N):
    c = (E - (E0 - half))/px - .5; r = (N0 + half - N)/px - .5
    ok = (c >= 0) & (r >= 0) & (c <= A.shape[1]-1) & (r <= A.shape[0]-1)
    v = ndi.map_coordinates(A, [np.clip(r, 0, A.shape[0]-1), np.clip(c, 0, A.shape[1]-1)], order=1, mode='nearest')
    return np.where(ok, v, np.nan)
levels = []
for k in range(6):
    h, s = 130*2**k, 2.5*2**k
    i = np.arange(105); E = E0 - h + i[None, :]*s; N = N0 + h - i[:, None]*s
    E, N = np.broadcast_to(E, (105, 105)), np.broadcast_to(N, (105, 105))
    sig = max(0, s/4/2)                          # prefilter in 2 m pixels
    Gf = ndi.gaussian_filter(G, sig) if sig > .3 else G
    Rf = ndi.gaussian_filter(R, sig) if sig > .3 else R
    R8f = ndi.gaussian_filter(R8, s/4/8) if s/4/8 > .3 else R8
    H = sample(Gf, 2000, 2, E, N)
    # blend G → R over the last 150 m of the G square happens inside ground.py (correction feathered to 0)
    H = np.where(np.isnan(H), sample(Rf, 3000, 2, E, N), H)
    H = np.where(np.isnan(H), sample(R8f, 4200, 8, E, N), H)
    assert not np.isnan(H).any(), k
    y = H - REF
    # ease onto the garden level near the plot
    X, Y = toPlan(E, N)
    d = np.vectorize(lambda x, yy: PLOT.distance(Point(x, yy)))(X, Y) if k <= 2 else np.full(E.shape, 1e9)
    t = np.clip((d - 10)/40, 0, 1); w = 1 - t*t*(3 - 2*t)
    y = y*(1 - w) + GY*w
    levels.append(y)
    print(k, h, s, round(float(y.min()), 2), round(float(y.max()), 2))
# where a finer level ends, its edge vertices between the coarse ones follow the coarse edge (no cracks)
for k in range(5):
    f = levels[k]
    for edge in (f[0, :], f[-1, :], f[:, 0], f[:, -1]):
        edge[1:-1:2] = (edge[0:-2:2] + edge[2::2])/2
    # and the coarse level takes the fine level's values where they coincide (inner square 26..78, every 2nd fine vertex)
    levels[k+1][26:79, 26:79] = f[::2, ::2]
out = np.stack([np.round((l + REF - 300)*100) for l in levels]).astype(np.uint16)
out.tofile(os.path.join(REPO, 'gis', 'terrain.bin')); print('bytes', out.nbytes)
np.save('levels.npy', np.stack(levels))
