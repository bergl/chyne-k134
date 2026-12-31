# gis/*.bin -> gis/*.json  {"gz": base64(gzip(bytes))}: JSON is served to everyone by every host the app lives on
# (a claude.ai artifact serves .bin files as downloads, which public-link visitors do not get); the page unpacks it
# with DecompressionStream('gzip').
import base64, gzip, json, os, sys
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
for name in sys.argv[1:] or ['terrain', 'city', 'trees']:
    src = os.path.join(REPO, 'gis', name + '.bin'); raw = open(src, 'rb').read()
    out = os.path.join(REPO, 'gis', name + '.json')
    json.dump({'gz': base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode()}, open(out, 'w'))
    print(out, len(raw), '->', os.path.getsize(out))
