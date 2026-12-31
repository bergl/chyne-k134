# roofs.json -> gis/city.bin
# layout (little endian): magic 'CYB1', u32 nBuildings, then per building a header record, then the streams:
#  header (12 B each): u8 type, u8 r, u8 g, u8 b (roof colour; r=g=b=0 → none), u16 nOuter, u16 nInnerTotal, u16 nInterior, u16 nTri
#  then u8 nInnerRings + u16 sizes per inner ring follow in a separate 'rings' stream
#  X stream: int16 dm (plan x) for all vertices in order [outer, inner rings..., interior] of every building
#  Y stream: int16 dm (plan y); Z stream: int16 cm above the building's ground; T stream: u16 vertex indices (per building, local)
import json, numpy as np, struct
import os; REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))   # outputs go to the repository's gis/
R = json.load(open('roofs.json'))
TYPES = ['other', 'house', 'garage', 'industrial', 'barn', 'civic', 'apartments', 'shed', 'church']
def tcode(t):
    t = (t or 'yes')
    if t in ('house', 'detached', 'residential', 'semidetached_house', 'terrace', 'bungalow', 'villa', 'farm'): return 1
    if t in ('apartments', 'dormitory', 'hotel'): return 6
    if t in ('garage', 'garages', 'carport'): return 2
    if t in ('industrial', 'warehouse', 'commercial', 'retail', 'service', 'transportation', 'office', 'manufacture', 'supermarket', 'hangar', 'train_station', 'greenhouse'): return 3
    if t in ('barn', 'farm_auxiliary', 'cowshed', 'stable', 'sty', 'silo', 'agricultural'): return 4
    if t in ('church', 'chapel', 'cathedral', 'religious', 'shrine'): return 8
    if t in ('civic', 'school', 'kindergarten', 'government', 'public', 'hospital', 'college', 'university', 'townhall', 'castle', 'sports_hall', 'fire_station'): return 5
    if t in ('shed', 'hut', 'cabin', 'allotment_house', 'roof', 'toilets', 'kiosk'): return 7
    return 0
hdr, rings, X, Y, Z, T = [], [], [], [], [], []
for r in R:
    outer = r['r'][0]; inner = r['r'][1:]; P = r['p']
    V = outer + [q for ring in inner for q in ring] + P
    if len(V) > 65535 or not r['f']: continue
    c = r.get('c') or [0, 0, 0]
    hdr.append(struct.pack('<BBBBHHHH', tcode(r['t']), *[min(255, max(0, int(q))) for q in c], len(outer), sum(len(q) for q in inner), len(P), len(r['f'])))
    rings.append(struct.pack('<B', len(inner)) + b''.join(struct.pack('<H', len(q)) for q in inner))
    for x, y, z in V: X.append(int(round(x*10))); Y.append(int(round(y*10))); Z.append(int(round(max(-30, min(300, z))*100)))
    for t in r['f']: T.extend(t)
X = np.array(X, np.int16); Y = np.array(Y, np.int16); Z = np.array(Z, np.int16); T = np.array(T, np.uint16)
out = b'CYB1' + struct.pack('<IIII', len(hdr), len(X), len(T), len(b''.join(rings))) + b''.join(hdr) + b''.join(rings)
pad = (-len(out)) % 2; out += b'\0'*pad
out += X.tobytes() + Y.tobytes() + Z.tobytes() + T.tobytes()
open(os.path.join(REPO, 'gis', 'city.bin'), 'wb').write(out)
import gzip; print(len(hdr), 'buildings', len(X), 'verts', len(T)//3, 'tris', len(out), 'bytes', len(gzip.compress(out)), 'gz')
