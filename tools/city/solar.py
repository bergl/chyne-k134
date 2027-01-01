# roofs.json + ortho05.npy -> gis/solar.json: photovoltaic arrays on the village roofs, found in the 0.5 m orthophoto.
# A panel field is a patch inside a roof outline clearly darker than the rest of that roof (neutral to bluish; rows of panels on
# flat roofs are merged), of at least 3.5 m², fairly rectangular and not a strip along the outline (the shadow of a higher part);
# it is given as its oriented rectangle, the corners lifted onto the roof mesh + 12 cm.
#   {p: [[bx, bz, x0, z0, y0, x1, z1, y1, x2, z2, y2, x3, z3, y3], ...]}   plan dm, height cm above the building's ground (as city.json),
#   whose centre (the mean of its outline points in dm, as the page computes it) is bx, bz
# Run from the work folder: python3 solar.py [radius m]
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
DET = AF[0]*AF[4] - AF[1]*AF[3]; E0, N0, HALF, PX = -756647.335, -1044345.051, 2000, .5
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
def toS(x, y): dx, dy = x - AF[2], y - AF[5]; return ((AF[4]*dx - AF[1]*dy)/DET, (-AF[3]*dx + AF[0]*dy)/DET)
def toP(e, n): return (e*AF[0] + n*AF[1] + AF[2], e*AF[3] + n*AF[4] + AF[5])
def pix(x, y): e, n = toS(x, y); return ((e - (E0 - HALF))/PX - .5, (N0 + HALF - n)/PX - .5)
def plan_of(c, r): return toP(E0 - HALF + (c + .5)*PX, N0 + HALF - (r + .5)*PX)
RAD = float(sys.argv[1]) if len(sys.argv) > 1 else 2000
O = np.load('ortho05.npy', mmap_mode='r'); DMP = np.load('dmp.npy', mmap_mode='r')
R = json.load(open('roofs.json'))
def zAt(r, x, y):                                          # height on the roof mesh (barycentric in the triangle below), None if outside
    V = r['r'][0] + [q for ring in r['r'][1:] for q in ring] + r['p']
    for a, b, c in r['f']:
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = V[a], V[b], V[c]
        d = (y2 - y3)*(x1 - x3) + (x3 - x2)*(y1 - y3)
        if abs(d) < 1e-9: continue
        l1 = ((y2 - y3)*(x - x3) + (x3 - x2)*(y - y3))/d; l2 = ((y3 - y1)*(x - x3) + (x1 - x3)*(y - y3))/d; l3 = 1 - l1 - l2
        if min(l1, l2, l3) >= -.02: return l1*z1 + l2*z2 + l3*z3
    return None
out, chk = [], []
nb = 0
for r in R:
    o = r['r'][0]; cx = sum(p[0] for p in o)/len(o); cy = sum(p[1] for p in o)/len(o)
    if math.hypot(cx, cy) > RAD or len(o) < 3: continue
    P = [pix(p[0], p[1]) for p in o]; xs = [p[0] for p in P]; ys = [p[1] for p in P]
    c0, c1, r0, r1 = int(min(xs)) - 1, int(max(xs)) + 2, int(min(ys)) - 1, int(max(ys)) + 2
    if c0 < 0 or r0 < 0 or c1 >= O.shape[1] or r1 >= O.shape[0]: continue
    mk = Image.new('L', (c1 - c0, r1 - r0), 0); ImageDraw.Draw(mk).polygon([(x - c0, y - r0) for x, y in P], fill=255)
    m = ndi.binary_erosion(np.array(mk) > 0, iterations=1)
    if m.sum() < 30: continue
    rgb = np.asarray(O[r0:r1, c0:c1], np.float32); L = .3*rgb[..., 0] + .59*rgb[..., 1] + .11*rgb[..., 2]
    baseL = np.median(L[m])
    dark = m & (L < min(baseL - 30, 115)) & (rgb[..., 2] >= rgb[..., 0] - 6) & (rgb[..., 1] - rgb[..., 0] < 16)
    cand = ndi.binary_closing(dark, iterations=2) & m
    dist = ndi.distance_transform_edt(m)
    lab, n = ndi.label(cand)
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        comp = lab[sl] == i; a = comp.sum()
        if a < 14: continue
        rr, cc = np.nonzero(comp); rr = rr + sl[0].start; cc = cc + sl[1].start
        if dist[rr, cc].mean() < 2.3: continue                     # hugging the outline: a shadow
        dm = np.zeros_like(m); dm[rr, cc] = True; dm = ndi.binary_dilation(dm, iterations=1) & m    # a shadow lies beside a step in the roof:
        qr, qc = np.nonzero(dm); zz = np.asarray(DMP[r0:r1, c0:c1], np.float32)[qr, qc]; ok = np.isfinite(zz)   # heights off one plane
        if ok.sum() > 10:
            A_ = np.c_[qc[ok], qr[ok], np.ones(ok.sum())]; coef, *_ = np.linalg.lstsq(A_, zz[ok], rcond=None)
            if np.sqrt(np.mean((A_ @ coef - zz[ok])**2)) > .42: continue
        a = dark[rr, cc].sum()
        pts = np.array([plan_of(c + c0, q + r0) for q, c in zip(rr, cc)])
        mu = pts.mean(0); C = np.cov((pts - mu).T); w, v = np.linalg.eigh(C); ax1 = v[:, 1]; ax2 = v[:, 0]
        # align to the nearest outline edge direction (panels follow the roof)
        best = None
        for k in range(len(o)):
            ex, ey = o[(k + 1) % len(o)][0] - o[k][0], o[(k + 1) % len(o)][1] - o[k][1]; el = math.hypot(ex, ey)
            if el < 2: continue
            cs = abs((ex*ax1[0] + ey*ax1[1])/el)
            if best is None or cs > best[0]: best = (cs, ex/el, ey/el)
        if best and best[0] > .9: ax1 = np.array([best[1], best[2]]); ax2 = np.array([-best[2], best[1]])
        u = (pts - mu) @ ax1; vv = (pts - mu) @ ax2
        u0, u1 = np.percentile(u, [2, 98]); v0, v1 = np.percentile(vv, [2, 98]); u0 -= .25; u1 += .25; v0 -= .25; v1 += .25
        if (u1 - u0)*(v1 - v0) < 3.5 or a*.25/((u1 - u0)*(v1 - v0)) < .42 or min(u1 - u0, v1 - v0) < 1.4: continue
        cor = [mu + ax1*uu + ax2*vq for uu, vq in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
        zs = [zAt(r, q[0], q[1]) for q in cor]
        if any(z is None for z in zs):
            zc = zAt(r, mu[0], mu[1])
            if zc is None: continue
            zs = [z if z is not None else zc for z in zs]
        rec = [round(sum(round(q[0]*10) for q in o)/len(o)), round(sum(round(q[1]*10) for q in o)/len(o))]
        for q, z in zip(cor, zs): rec += [round(q[0]*10), round(q[1]*10), round((z + .12)*100)]
        out.append(rec); chk.append(cor)
    nb += 1
json.dump({'p': out}, open(os.path.join(REPO, 'gis', 'solar.json'), 'w'), separators=(',', ':'))
print(nb, 'roofs looked at,', len(out), 'panel fields,', round(sum(abs((c[1][0]-c[0][0])*(c[3][1]-c[0][1]) - (c[1][1]-c[0][1])*(c[3][0]-c[0][0])) for c in chk)), 'm²')
# check picture: 250 m round the plot
S = 1000; c0p, r0p = pix(0, 0); cc0, rr0 = int(c0p - S/2), int(r0p - S/2)
im = Image.fromarray(np.asarray(O[rr0:rr0+S, cc0:cc0+S], np.uint8)); g = ImageDraw.Draw(im)
for cor in chk:
    q = [pix(p[0], p[1]) for p in cor]; q = [(x - cc0, y - rr0) for x, y in q]
    if all(0 <= x < S and 0 <= y < S for x, y in q): g.polygon(q, outline=(255, 255, 0))
im.save('solar_check.png')
