import os, subprocess
from concurrent.futures import ThreadPoolExecutor
E0, N0 = -756647.335, -1044345.051
os.makedirs('raw/ortho05', exist_ok=True)
def get(ij):
    i, j = ij; w = E0 - 2000 + i*500; n = N0 + 2000 - j*500; f = f'raw/ortho05/{i}_{j}.jpg'
    if os.path.exists(f) and os.path.getsize(f) > 10000: return f + ' cached'
    url = f"https://ags.cuzk.cz/arcgis1/services/ORTOFOTO/MapServer/WMSServer?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=0&STYLES=&CRS=EPSG:5514&BBOX={w},{n-500},{w+500},{n}&WIDTH=1000&HEIGHT=1000&FORMAT=image/jpeg"
    for k in range(5):
        r = subprocess.run(['curl', '-s', '-m', '120', '-o', f, '-w', '%{http_code}', url], capture_output=True, text=True)
        if r.stdout == '200' and os.path.getsize(f) > 10000: break
    return f + ' ' + r.stdout
with ThreadPoolExecutor(4) as ex:
    for r in ex.map(get, [(i, j) for j in range(8) for i in range(8)]): print(r, flush=True)
print('DONE')
