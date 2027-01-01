# ČÚZK INSPIRE cadastral parcels (WFS, open data, CC BY 4.0) for ±1.75 km round the plot, in 500 m squares -> raw/cp/*.xml
import os, sys, time, urllib.request
E0, N0, H, S = -756647.335, -1044345.051, 1750, 500
out = os.path.join(sys.argv[1] if len(sys.argv) > 1 else '.', 'raw', 'cp'); os.makedirs(out, exist_ok=True)
URL = ('https://services.cuzk.cz/wfs/inspire-cp-wfs.asp?service=WFS&version=2.0.0&request=GetFeature&typeNames=CP:CadastralParcel'
       '&srsName=urn:ogc:def:crs:EPSG::5514&bbox={},{},{},{},urn:ogc:def:crs:EPSG::5514')
n = 0
for i in range(-H, H, S):
    for j in range(-H, H, S):
        f = os.path.join(out, f'cp_{i}_{j}.xml')
        if os.path.exists(f) and os.path.getsize(f) > 1000: continue
        u = URL.format(E0 + i, N0 + j, E0 + i + S, N0 + j + S)
        for k in range(4):
            try:
                req = urllib.request.Request(u, headers={'User-Agent': 'chyne-3d-model/1.0'})
                d = urllib.request.urlopen(req, timeout=120).read(); open(f, 'wb').write(d); n += 1; break
            except Exception as e: print('retry', i, j, e); time.sleep(3 + 5*k)
        time.sleep(.5)
print('fetched', n)
