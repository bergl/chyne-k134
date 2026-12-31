# Land-use pictures for the terrain when the photo base map is off: OpenStreetMap land use, water, roads and rails,
# built-up gardens where buildings stand close together; fields elsewhere.  -> gis/r/landuse_in.png (±1040 m), landuse_out.png (±4160 m)
import json, numpy as np, sys
import os; REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))   # outputs go to the repository's gis/
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'gis', 'r')
o = json.load(open('osm.json'))
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
DET = AF[0]*AF[4] - AF[1]*AF[3]; E0, N0 = -756647.335, -1044345.051
def toS(x, y): dx, dy = x - AF[2], y - AF[5]; return ((AF[4]*dx - AF[1]*dy)/DET, (-AF[3]*dx + AF[0]*dy)/DET)
C = dict(field=0xa9a274, meadow=0x8c9d68, grass=0x7c9b55, garden=0x86996a, res=0x93a07f, forest=0x4f6a3a, scrub=0x6d7f47, water=0x5f7d8c,
         wetland=0x6f8a6a, industrial=0xa09d94, rail=0x6e6a64, orchard=0x86a05a, cemetery=0x7f9566, construction=0xa79a80, parking=0x8e8f8c,
         farmyard=0x9d957d, pitch=0x6f9a4f, paved=0xa3a199, road=0x5c5f61, track=0x9b8b6f, path=0xb3ab98, building=0x8a8780, sand=0xc9b98f)
rgb = lambda h: (h >> 16 & 255, h >> 8 & 255, h & 255)
def cls(t):
    lu, na, le, am, wa = t.get('landuse'), t.get('natural'), t.get('leisure'), t.get('amenity'), t.get('water')
    if na == 'water' or wa or lu in ('reservoir', 'basin') or le == 'swimming_pool' or am == 'fountain': return 'water', 9
    if na == 'wetland': return 'wetland', 3
    if lu == 'forest' or na == 'wood': return 'forest', 3
    if na == 'scrub': return 'scrub', 3
    if na == 'beach' or le == 'track': return 'sand', 6
    if lu == 'farmland': return 'field', 1
    if lu in ('meadow', 'greenfield') or na == 'grassland': return 'meadow', 2
    if lu in ('grass', 'village_green') or le in ('park', 'garden', 'dog_park'): return 'grass', 5
    if lu in ('orchard', 'plant_nursery', 'allotments'): return 'orchard', 3
    if lu in ('industrial', 'commercial', 'retail', 'railway', 'military', 'landfill') or t.get('man_made') in ('wastewater_plant', 'works', 'water_works'): return 'industrial', 4
    if lu == 'cemetery' or am == 'grave_yard': return 'cemetery', 4
    if lu in ('construction', 'brownfield'): return 'construction', 4
    if lu in ('farmyard', 'animal_keeping'): return 'farmyard', 4
    if am in ('parking', 'parking_space', 'bicycle_parking') or t.get('highway') == 'pedestrian': return 'parking', 7
    if le in ('pitch', 'stadium', 'sports_centre', 'playground', 'fitness_station'): return 'pitch', 6
    if am in ('school', 'kindergarten'): return 'grass', 4
    if lu == 'residential': return 'res', 2
    return None, 0
ROAD = {'motorway':(13,'road'), 'trunk':(11,'road'), 'primary':(9,'road'), 'secondary':(8,'road'), 'tertiary':(7,'road'), 'tertiary_link':(6,'road'),
        'unclassified':(5.5,'road'), 'residential':(6,'road'), 'living_street':(5.5,'road'), 'service':(4,'road'), 'pedestrian':(4,'paved'),
        'track':(3,'track'), 'footway':(2,'path'), 'path':(1.6,'track'), 'cycleway':(2.5,'path'), 'steps':(2,'path')}
def render(half, npx, name):
    p = 2*half/npx
    def pix(x, y): e, n = toS(x, y); return ((e - (E0 - half))/p, (N0 + half - n)/p)
    S = 2                                                   # drawn at twice the size, then reduced: smooth edges
    W = npx*S; im = Image.new('RGB', (W, W), rgb(C['field'])); g = ImageDraw.Draw(im)
    P = lambda ring: [(a*S, b*S) for a, b in (pix(*q) for q in ring)]
    # built-up: buildings close together -> gardens
    bm = Image.new('L', (W, W), 0); gb = ImageDraw.Draw(bm)
    for a in o['areas']:
        if 'building' in a['t']:
            for r in a['outer']: gb.polygon(P(r), fill=255)
    B = np.array(bm) > 0
    rad = max(1, int(28/(p/S)))
    built = ndi.gaussian_filter(B.astype(np.float32), rad) > .045
    built = ndi.binary_closing(built, iterations=max(1, int(10/(p/S))))
    arr = np.array(im); arr[built] = rgb(C['garden']); im = Image.fromarray(arr); g = ImageDraw.Draw(im)
    areas = []
    for a in o['areas']:
        if 'building' in a['t']: continue
        k, pr = cls(a['t'])
        if k: areas.append((pr, a, k))
    areas.sort(key=lambda z: z[0])
    for pr, a, k in areas:
        for r in a['outer']: g.polygon(P(r), fill=rgb(C[k]))
        for r in a.get('inner', []): g.polygon(P(r), fill=rgb(C['garden'] if pr < 3 else C['field']))
    for w in o['ways']:
        t = w['t']
        if t.get('waterway') in ('stream', 'ditch', 'drain', 'river', 'canal'): g.line(P(w['g']), fill=rgb(C['water']), width=max(1, int(2.5/p*S)))
    for w in o['ways']:
        t = w['t']
        if t.get('railway') in ('rail', 'disused'): g.line(P(w['g']), fill=rgb(C['rail']), width=max(1, int(4/p*S)))
    order = ['track', 'path', 'footway', 'cycleway', 'steps', 'service', 'pedestrian', 'living_street', 'residential', 'unclassified', 'tertiary_link', 'tertiary', 'secondary', 'primary', 'trunk', 'motorway']
    ways = sorted([w for w in o['ways'] if w['t'].get('highway') in ROAD and w['t'].get('area') != 'yes'], key=lambda w: order.index(w['t']['highway']) if w['t']['highway'] in order else 0)
    for w in ways:
        wd, k = ROAD[w['t']['highway']]; pts = P(w['g']); wpx = max(1, int(round(wd/p*S)))
        g.line(pts, fill=rgb(C[k]), width=wpx)
        if wpx > 3:
            for q in pts: g.ellipse([q[0]-wpx/2, q[1]-wpx/2, q[0]+wpx/2, q[1]+wpx/2], fill=rgb(C[k]))
    for a in o['areas']:
        if 'building' in a['t']:
            for r in a['outer']: g.polygon(P(r), fill=rgb(C['building']))
    im = im.resize((npx, npx), Image.LANCZOS)
    # beyond the mapped square (OSM was fetched for ±2.5 km): fields, faded in
    q = im.convert('P', palette=Image.ADAPTIVE, colors=96)
    q.save(f'{OUT}/{name}.png', optimize=True)
    import os; print(name, os.path.getsize(f'{OUT}/{name}.png'))
render(1040, 2048, 'landuse_in')
render(4160, 2048, 'landuse_out')
