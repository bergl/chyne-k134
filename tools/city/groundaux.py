# osm.json + bld.json + ortho05.npy -> gis/r/ground_aux.png: helper channels for the ground shader, ±1040 m at 2 m (1040 px),
# on the same square as landuse_in.png (S-JTSK, north up).
#   R: contact shade – how much the buildings close by hide the sky (blurred footprints, 0 open … 255 against a wall)
#   G: farmland (OSM landuse=farmland, and open land outside the built-up area that the photo shows as a field: not green,
#      not paved) – crops and ploughing follow the season there
#   B: lawn – green in the photo inside the built-up area (gardens, parks), where grass grows in 3D near the camera
# Run from the work folder: python3 groundaux.py
import json, os
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
DET = AF[0]*AF[4] - AF[1]*AF[3]; E0, N0 = -756647.335, -1044345.051
def toS(x, y): dx, dy = x - AF[2], y - AF[5]; return ((AF[4]*dx - AF[1]*dy)/DET, (-AF[3]*dx + AF[0]*dy)/DET)
HALF, NPX = 1040, 1040; P_ = 2*HALF/NPX
def pix(x, y): e, n = toS(x, y); return ((e - (E0 - HALF))/P_, (N0 + HALF - n)/P_)
o = json.load(open('osm.json')); B = json.load(open('bld.json')); B = B if isinstance(B, list) else B['b']
S = 2; W = NPX*S
def poly_mask(rings_list):
    im = Image.new('L', (W, W), 0); g = ImageDraw.Draw(im)
    for ring in rings_list: g.polygon([(a*S, b*S) for a, b in (pix(*q) for q in ring)], fill=255)
    return np.array(im.resize((NPX, NPX), Image.BILINEAR), np.float32)/255
bl = poly_mask([b['outer'] for b in B] + [a['outer'][0] for a in o['areas'] if 'building' in a['t']])
# contact shade: the ground within ~3 m of a wall sees less sky; inside the footprint it does not matter
ao = np.clip(ndi.gaussian_filter(bl, 1.1)*1.6, 0, 1)*(1 - (bl > .5))
farm = poly_mask([r for a in o['areas'] if a['t'].get('landuse') == 'farmland' for r in a['outer']])
# the photo, reduced to 2 m on the same square
O = np.load('ortho05.npy', mmap_mode='r'); NP = O.shape[0]
# ortho05 covers ±2000 m at 0.5 m: pixel (c, r) of ours = (c*4 + off, r*4 + off) there
off = int(round((2000 - HALF)/.5))
rgb = np.asarray(O[off:off + NPX*4, off:off + NPX*4], np.float32).reshape(NPX, 4, NPX, 4, 3).mean((1, 3))
exg = 2*rgb[..., 1] - rgb[..., 0] - rgb[..., 2]; L = rgb.mean(-1)
built = ndi.binary_closing(ndi.gaussian_filter((bl > .5).astype(np.float32), 14) > .045, iterations=5)
openland = ~built
fieldlike = openland & (exg < 18) & (L > 70) & (L < 200)
farm = np.maximum(farm, ndi.binary_opening(fieldlike, iterations=3).astype(np.float32)*.9)
farm = ndi.gaussian_filter(farm, .7)
lawn = (built & (exg > 14) & (bl < .2)).astype(np.float32)
lawn = ndi.binary_opening(lawn > .5, iterations=1).astype(np.float32)
out = np.dstack([ao, np.clip(farm, 0, 1), lawn])
Image.fromarray((out*255).astype(np.uint8)).save(os.path.join(REPO, 'gis', 'r', 'ground_aux.png'), optimize=True)
print('ground_aux.png', os.path.getsize(os.path.join(REPO, 'gis', 'r', 'ground_aux.png')), 'bytes; farmland', round(float((farm > .5).mean())*100), '% lawn', round(float(lawn.mean())*100), '%')
