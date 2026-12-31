# Tile lists for fetch_tiles.py, the mosaics the other steps read, and the two wide orthophoto squares.
#   python3 prep.py lists      -> tiles_dmr.txt (DMR 5G 2 m, ±3 km), tiles_dmp.txt (DMP OK 0.5 m, ±2 km), tiles_dmr8.txt (8 m, ±4.2 km)
#   python3 prep.py mosaics    -> dmr.npy (3000², 2 m), ortho05.npy (8000² × RGB, 0.5 m, from fetch_ortho.py's tiles)
#   python3 prep.py wide       -> gis/r/ortho_y.jpg (±2080 m), gis/r/ortho_z.jpg (±4160 m), 2048 px each, ČÚZK orthophoto WMS
import sys, os, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(__file__))
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
E0, N0 = -756647.335, -1044345.051                  # the map squares' centre (C5), S-JTSK
step = sys.argv[1] if len(sys.argv) > 1 else ''
if step == 'lists':
    for name, half, n, px in [('dmr', 3000, 12, 2), ('dmp', 2000, 16, .5), ('dmr8', 4200, 6, 8)]:
        tp = int(2*half/n/px)
        with open(f'tiles_{name}.txt', 'w') as f:
            for j in range(n):
                for i in range(n): f.write(f'{i} {j} {E0 - half + i*tp*px} {N0 + half - j*tp*px}\n')
        print(f'tiles_{name}.txt: {n*n} tiles of {tp} px  ->  python3 fetch_tiles.py <service> {px} {tp} raw/{name} tiles_{name}.txt 6')
    print('services: dmr5g for tiles_dmr*, dmp for tiles_dmp')
elif step == 'mosaics':
    from mosaic import mosaic
    from PIL import Image
    A, *_ = mosaic('raw/dmr', 250, 2, half=3000); np.save('dmr.npy', A); print('dmr.npy', A.shape)
    O = np.zeros((8000, 8000, 3), np.uint8)
    for j in range(8):
        for i in range(8): O[j*1000:(j+1)*1000, i*1000:(i+1)*1000] = np.array(Image.open(f'raw/ortho05/{i}_{j}.jpg').convert('RGB'))
    np.save('ortho05.npy', O); print('ortho05.npy', O.shape)
elif step == 'wide':
    for t, half in [('y', 2080), ('z', 4160)]:
        url = (f'https://ags.cuzk.cz/arcgis1/services/ORTOFOTO/MapServer/WMSServer?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=0&STYLES=&CRS=EPSG:5514'
               f'&BBOX={E0-half},{N0-half},{E0+half},{N0+half}&WIDTH=2048&HEIGHT=2048&FORMAT=image/jpeg')
        out = os.path.join(REPO, 'gis', 'r', f'ortho_{t}.jpg'); subprocess.run(['curl', '-s', '-m', '600', '-o', out, url], check=True); print(out, os.path.getsize(out))
else: print(__doc__ or open(__file__).read().split('import')[0])
