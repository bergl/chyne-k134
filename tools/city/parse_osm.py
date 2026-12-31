# Merge the OSM API tiles, assemble ways and multipolygons, project to the plan frame (via S-JTSK), save osm.json
import glob, json, xml.etree.ElementTree as ET
from pyproj import Transformer
T = Transformer.from_crs(4326, 5514, always_xy=True)
AF = [0.5729026089, 0.8197040497, 1289538.1925144407, 0.819920231, -0.5732297283, 21749.3040024018]
def plan(lon, lat):
    e, n = T.transform(lon, lat); return (round(e*AF[0] + n*AF[1] + AF[2], 2), round(e*AF[3] + n*AF[4] + AF[5], 2))
nodes, ways, rels = {}, {}, {}
for f in sorted(glob.glob('raw/osm/*.osm')):
    for el in ET.parse(f).getroot():
        tags = {t.get('k'): t.get('v') for t in el.findall('tag')}
        if el.tag == 'node': nodes[el.get('id')] = (float(el.get('lon')), float(el.get('lat')), tags)
        elif el.tag == 'way': ways[el.get('id')] = ([n.get('ref') for n in el.findall('nd')], tags)
        elif el.tag == 'relation': rels[el.get('id')] = ([(m.get('type'), m.get('ref'), m.get('role')) for m in el.findall('member')], tags)
print(len(nodes), len(ways), len(rels))
P = {}
def pt(nid):
    if nid not in P: P[nid] = plan(nodes[nid][0], nodes[nid][1])
    return P[nid]
def wgeom(wid):
    refs = ways[wid][0]
    if not all(r in nodes for r in refs): return None
    return [pt(r) for r in refs]
def rings(parts):                       # join way pieces into closed rings
    parts = [p[:] for p in parts if p and len(p) > 1]; out = []
    while parts:
        r = parts.pop(0)
        while r[0] != r[-1]:
            for k, p in enumerate(parts):
                if p[0] == r[-1]: r += p[1:]; parts.pop(k); break
                if p[-1] == r[-1]: r += p[::-1][1:]; parts.pop(k); break
                if p[-1] == r[0]: r = p + r[1:]; parts.pop(k); break
                if p[0] == r[0]: r = p[::-1] + r[1:]; parts.pop(k); break
            else: break
        if r[0] == r[-1] and len(r) >= 4: out.append(r)
    return out
AREA_KEYS = ('building','landuse','natural','leisure','amenity','water','man_made','place','highway','barrier','waterway','railway','power','surface','area')
out = {'nodes':[], 'ways':[], 'areas':[]}
used_in_mp = set()
for rid, (mem, tags) in rels.items():
    if tags.get('type') not in ('multipolygon','building'): continue
    outer = [wgeom(m[1]) for m in mem if m[0]=='way' and m[2] in ('outer','') and m[1] in ways]
    inner = [wgeom(m[1]) for m in mem if m[0]=='way' and m[2]=='inner' and m[1] in ways]
    if any(g is None for g in outer): continue
    o = rings(outer); i = rings([g for g in inner if g])
    if not o: continue
    t = dict(tags)
    if not any(k in t for k in AREA_KEYS):          # old-style: tags on the outer way
        for m in mem:
            if m[0]=='way' and m[2]=='outer' and m[1] in ways: t.update(ways[m[1]][1])
    for m in mem:
        if m[0]=='way' and m[1] in ways and not any(k in ways[m[1]][1] for k in AREA_KEYS if k != 'area'): used_in_mp.add(m[1])
    out['areas'].append({'id':'r'+rid, 't':t, 'outer':o, 'inner':i})
for wid, (refs, tags) in ways.items():
    if not tags: continue
    g = wgeom(wid)
    if g is None or len(g) < 2: continue
    closed = refs[0] == refs[-1] and len(refs) >= 4
    lin = 'highway' in tags and tags.get('area') != 'yes' or 'waterway' in tags and tags['waterway'] not in ('riverbank','dock') or tags.get('barrier') in ('hedge','fence','wall','retaining_wall','guard_rail','kerb') and 'building' not in tags or tags.get('natural') in ('tree_row','cliff') or 'railway' in tags or tags.get('power') in ('line','minor_line') or tags.get('man_made') in ('embankment','pipeline')
    if closed and not lin: out['areas'].append({'id':'w'+wid, 't':tags, 'outer':[g], 'inner':[]})
    else: out['ways'].append({'id':'w'+wid, 't':tags, 'g':g})
for nid, (lon, lat, tags) in nodes.items():
    if tags and any(k in tags for k in ('natural','highway','amenity','barrier','power','man_made','leisure','emergency','historic','tourism','shop','place')):
        out['nodes'].append({'id':'n'+nid, 't':tags, 'p':plan(lon, lat)})
json.dump(out, open('osm.json','w'))
from collections import Counter
print('areas', len(out['areas']), 'ways', len(out['ways']), 'nodes', len(out['nodes']))
print('buildings', sum('building' in a['t'] for a in out['areas']))
print(Counter(a['t'].get('building') for a in out['areas'] if 'building' in a['t']).most_common(25))
print(Counter((k, a['t'][k]) for a in out['areas'] for k in ('landuse','natural','leisure','amenity','water') if k in a['t']).most_common(50))
print(Counter(w['t'].get('highway') for w in out['ways'] if 'highway' in w['t']).most_common(25))
print(Counter((k, w['t'][k]) for w in out['ways'] for k in ('waterway','barrier','natural','railway','power') if k in w['t']).most_common(25))
print(Counter((k, n['t'][k]) for n in out['nodes'] for k in ('natural','highway','amenity','barrier','power','man_made','leisure') if k in n['t']).most_common(30))
tg = Counter(k for a in out['areas'] if 'building' in a['t'] for k in a['t']); print(tg.most_common(40))
