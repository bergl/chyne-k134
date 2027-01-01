# osm.json -> gis/leisure.json: sports pitches and playgrounds of the village, in the plan frame.
#   pitches:     [x, z, length, width, angle (rad, of the long side from plan +x toward +z), sport code, surface code]
#                sport 0 other/multi, 1 soccer, 2 tennis, 3 basketball, 4 volleyball/beach, 5 athletics track
#                surface 0 grass, 1 artificial turf, 2 clay, 3 hard court (acrylic/asphalt), 4 sand, 5 tartan
#   playgrounds: [x, z, [[x, z] equipment spots], radius] – spots spread over the area at least 5 m apart
#   fences:      [x, z, length, width, angle] – chain-link round tennis courts and clubs
# The rectangle of a pitch is its outline's smallest bounding rectangle; larger pitches come first. Run from the work folder: python3 leisure.py
import json, math, os
import numpy as np
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
o = json.load(open('osm.json'))
SPORT = {'soccer': 1, 'football': 1, 'tennis': 2, 'basketball': 3, 'volleyball': 4, 'beachvolleyball': 4, 'athletics': 5, 'running': 5}
SURF = {'grass': 0, 'artificial_turf': 1, 'clay': 2, 'acrylic': 3, 'asphalt': 3, 'concrete': 3, 'tartan': 5, 'sand': 4, 'paving_stones': 3, 'rubber': 5}
def min_rect(pts):
    P = np.array(pts, float); best = None
    for i in range(len(P) - 1):
        e = P[i + 1] - P[i]; L = np.hypot(*e)
        if L < 1e-6: continue
        u = e/L; v = np.array([-u[1], u[0]]); a, b = P @ u, P @ v
        area = (a.max() - a.min())*(b.max() - b.min())
        if best is None or area < best[0]: best = (area, u, v, a.min(), a.max(), b.min(), b.max())
    _, u, v, a0, a1, b0, b1 = best; c = u*(a0 + a1)/2 + v*(b0 + b1)/2; L, W = a1 - a0, b1 - b0
    ang = math.atan2(u[1], u[0])
    if W > L: L, W = W, L; ang += math.pi/2
    return float(c[0]), float(c[1]), float(L), float(W), ang
def inside(x, y, ring):
    c = False
    for i in range(len(ring)):
        x1, y1 = ring[i]; x2, y2 = ring[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1)*(y - y1)/(y2 - y1) + x1: c = not c
    return c
pitches, plays = [], []
for a in o['areas']:
    t = a['t']; ring = a['outer'][0]
    if t.get('leisure') == 'pitch' or (t.get('leisure') == 'track' and t.get('sport') in ('athletics', 'running')):
        sp = SPORT.get((t.get('sport') or '').split(';')[0], 0)
        if t.get('leisure') == 'track': sp = 5
        x, z, L, W, ang = min_rect(ring)
        if L*W < 60 or L > 140: continue
        su = SURF.get(t.get('surface', ''), None)
        if su is None: su = {1: 0, 2: 2, 3: 3, 4: 4, 5: 5}.get(sp, 3)
        if sp == 1 and L < 50 and 'surface' not in t: su = 1                      # small village football pitches: mostly artificial turf
        pitches.append([round(x, 2), round(z, 2), round(L, 2), round(W, 2), round(ang, 4), sp, su])
    elif t.get('leisure') == 'playground':
        xs, ys = zip(*ring); x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); spots = []
        for gx in np.arange(x0 + 2.5, x1 - 2, 5.5):
            for gy in np.arange(y0 + 2.5, y1 - 2, 5.5):
                if inside(gx, gy, ring) and all(inside(gx + dx, gy + dy, ring) for dx, dy in ((1.8, 0), (-1.8, 0), (0, 1.8), (0, -1.8))): spots.append([round(float(gx), 1), round(float(gy), 1)])
        if not spots: spots = [[round(sum(xs)/len(xs), 1), round(sum(ys)/len(ys), 1)]]
        cx, cy = np.mean([s[0] for s in spots]), np.mean([s[1] for s in spots])
        plays.append([round(float(cx), 1), round(float(cy), 1), spots[:9], round(float(max(x1 - x0, y1 - y0)/2), 1)])
for n in o['nodes']:
    if n.get('t', {}).get('leisure') == 'playground':
        x, y = n['p'] if 'p' in n else (n['x'], n['y'])
        if all(math.hypot(x - p[0], y - p[1]) > 25 for p in plays): plays.append([round(x, 1), round(y, 1), [[round(x - 2.5, 1), round(y, 1)], [round(x + 3, 1), round(y + 1, 1)]], 6])
# a multi-use area round other pitches is only their surround; large multi-use or grass areas are played as football
def contains(P, x, z):
    u, v = x - P[0], z - P[1]; c, s_ = math.cos(P[4]), math.sin(P[4]); a, b = u*c + v*s_, -u*s_ + v*c
    return abs(a) < P[2]/2 and abs(b) < P[3]/2
pitches = [P for P in pitches if not (P[5] == 0 and any(Q is not P and Q[2]*Q[3] < P[2]*P[3] and contains(P, Q[0], Q[1]) for Q in pitches))]
for P in pitches:
    if P[5] == 0 and (P[2] > 45 or (P[6] == 0 and P[2] > 30)): P[5] = 1
# a tennis club's area: one court per 36 × 18 m
out, fences = [], []
for P in pitches:
    if P[5] != 2: out.append(P); continue
    nL, nW = max(1, round(P[2]/36)), max(1, round(P[3]/18)); c, s_ = math.cos(P[4]), math.sin(P[4])
    if P[2] >= 28 and P[3] >= 14: fences.append(P[:5])
    for i in range(nL):
        for k in range(nW):
            a, b = (i + .5)*P[2]/nL - P[2]/2, (k + .5)*P[3]/nW - P[3]/2
            out.append([round(P[0] + a*c - b*s_, 2), round(P[1] + a*s_ + b*c, 2), round(P[2]/nL, 2), round(P[3]/nW, 2), P[4], 2, P[6]])
pitches = sorted(out, key=lambda P: -P[2]*P[3])                          # larger first: the page lifts each later one a little over the others
json.dump({'pitches': pitches, 'playgrounds': plays, 'fences': fences}, open(os.path.join(REPO, 'gis', 'leisure.json'), 'w'), separators=(',', ':'))
from collections import Counter
print(len(pitches), 'pitches', Counter(p[5] for p in pitches), 'surfaces', Counter(p[6] for p in pitches), ';', len(plays), 'playgrounds,', sum(len(p[2]) for p in plays), 'spots')
