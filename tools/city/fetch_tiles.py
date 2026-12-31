# ČÚZK ImageServer exportImage → float32 tiles, several at once.
# usage: python3 fetch_tiles.py <service> <pixel m> <tile px> <outdir> <tiles.txt with "i j E_west N_north" per line> [workers]
import sys, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
svc, px, tp, out, lst = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5]
W = int(sys.argv[6]) if len(sys.argv) > 6 else 4
os.makedirs(out, exist_ok=True)
jobs = [l.split() for l in open(lst) if l.strip()]
def get(job):
    i, j, w, n = job[0], job[1], float(job[2]), float(job[3])
    f = f"{out}/{i}_{j}.tif"
    if os.path.exists(f) and os.path.getsize(f) > tp*tp*3: return f + ' cached'
    bb = f"{w},{n - tp*px},{w + tp*px},{n}"
    url = f"https://ags.cuzk.cz/arcgis2/rest/services/{svc}/ImageServer/exportImage?bbox={bb}&bboxSR=5514&imageSR=5514&size={tp},{tp}&format=tiff&pixelType=F32&noData=-9999&interpolation=RSP_BilinearInterpolation&compression=None&f=image"
    t0 = time.time()
    for k in range(6):
        r = subprocess.run(['curl','-s','-m','600','-o',f + '.part','-w','%{http_code}',url], capture_output=True, text=True)
        if r.stdout == '200' and os.path.exists(f + '.part') and os.path.getsize(f + '.part') > tp*tp*3: os.replace(f + '.part', f); break
        time.sleep(10*(k+1))
    return f"{f} {os.path.getsize(f) if os.path.exists(f) else 'FAIL'} {time.time()-t0:.0f}s"
with ThreadPoolExecutor(W) as ex:
    for r in ex.map(get, jobs): print(r, flush=True)
print('DONE', flush=True)
