import json, math, sys, os, urllib.request, pyproj
OUT = sys.argv[1]; coll = sys.argv[2]
BASE = f"https://api.pdok.nl/kadaster/3d-basisvoorziening/ogc/v1/collections/{coll}/3dtiles/"
t = pyproj.Transformer.from_crs(28992, 4326, always_xy=True)
cx, cy, R = 55704.7, 389506.5, 130
pts = [t.transform(cx+dx, cy+dy) for dx in (-R, R) for dy in (-R, R)]
W = math.radians(min(p[0] for p in pts)); E = math.radians(max(p[0] for p in pts))
S = math.radians(min(p[1] for p in pts)); N = math.radians(max(p[1] for p in pts))
def get(url):
    with urllib.request.urlopen(url, timeout=60) as r: return r.read()
def hit(bv):
    r = bv.get('region')
    if not r: return True
    return not (r[2] < W or r[0] > E or r[3] < S or r[1] > N)
leaves = []; nreq = [0]
def walk(node, base):
    if not hit(node['boundingVolume']): return
    c = node.get('content')
    kids = node.get('children', [])
    if c:
        uri = c['uri']
        if uri.endswith('.json'):
            nreq[0] += 1
            ts = json.loads(get(base + uri))
            walk(ts['root'], base)
            return
        if not kids or node.get('geometricError', 1) == 0:
            leaves.append((uri, node['geometricError'])); 
    for k in kids: walk(k, base)
ts0 = json.loads(get(BASE + "?f=json")) if False else json.loads(get(f"https://api.pdok.nl/kadaster/3d-basisvoorziening/ogc/v1/collections/{coll}/3dtiles?f=json"))
root = ts0['root']
print('root transform', root.get('transform'))
walk(root, BASE)
print('tileset requests', nreq[0], 'leaves', leaves)
os.makedirs(OUT, exist_ok=True)
for uri, ge in leaves:
    fn = os.path.join(OUT, uri.replace('/', '_'))
    data = get(BASE + uri)
    open(fn, 'wb').write(data); print(fn, len(data))
json.dump({'transform': root.get('transform'), 'leaves': leaves}, open(os.path.join(OUT, 'meta.json'), 'w'))
