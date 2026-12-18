# Scene-export voor de three.js-render: model v40 + 3D BAG-omgeving + terrein ingekleurd volgens BGT/situatie.
# Uitvoer: scene.bin (Float32) + scene.json (groepen). three.js: (x, y, z) = (X, Z, -Y) / 1000
import json, random, numpy as np, mapbox_earcut as ec
from shapely.geometry import Polygon, Point, shape
from shapely.strtree import STRtree
from shapely.ops import unary_union

S = '/tmp/claude-0/s/854340232046/scratchpad/'
PJ = json.load(open('/home/user/hoi/situatie_kapelle/project.json'))
LR = PJ['lokaal_rd']; O = np.array(LR['oorsprong_rd']); M = np.array([LR['as_x'], LR['as_y']]).T
def rd2loc(c): return np.linalg.solve(M, np.array(c) - O)

groups = {}
def add(g, tris):        # tris: (n,3,3) lokale mm
    groups.setdefault(g, []).append(np.asarray(tris, float).reshape(-1, 3, 3))

# ---------------------------------------------------------------- model
SKIP = {'Binnenwand', 'Woningscheidend', 'Keuken_Wit', 'Sanitair_Wit', 'Deur_Wit', 'Trap_Beton', 'KZS_Trappenhuis'}
L = open(S + 'render/faces40.txt').read().split('\n'); mats = eval(L[0][5:]); inv = {v: k for k, v in mats.items()}
mv_tris = []
rnd = random.Random(7)
def tri_poly(P):
    if len(P) == 3: return P[None]
    n = np.zeros(3)
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        n += [(a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]), (a[0] - b[0]) * (a[1] + b[1])]
    ax = int(np.argmax(abs(n))); keep = [i for i in range(3) if i != ax]
    idx = ec.triangulate_float64(P[:, keep].astype(float), np.array([len(P)], np.uint32))
    return P[idx.reshape(-1, 3)]
for l in L[1:]:
    if not l: continue
    m, p, pts = l.split('|'); name = inv[int(m)]
    if name in SKIP: continue
    P = np.array([[float(c) for c in q.split(',')] for q in pts.split(';')])
    T = tri_poly(P)
    if name == 'Maaiveld': mv_tris.append(T); continue
    if name == 'Glas':
        name = 'Glas_lit' if rnd.random() < 0.38 else 'Glas'
    add(name, T)

# ---------------------------------------------------------------- terreinklassen (BGT + situatie op de kavel)
W = S + 'sitwork/w/'
def feats(c): return [f for f in json.load(open(W + f'bgt_{c}.json'))['features'] if not f['properties'].get('eind_registratie')]
cls_polys, cls_names = [], []
def addcls(geom_rd, name):
    try: g = shape(geom_rd)
    except Exception: return
    if g.is_empty: return
    for q in (g.geoms if hasattr(g, 'geoms') else [g]):
        if q.geom_type != 'Polygon': continue
        loc = Polygon([rd2loc(c) for c in q.exterior.coords]).buffer(0)
        if not loc.is_empty: cls_polys.append(loc); cls_names.append(name)
for f in feats('wegdeel'):
    fn = f['properties'].get('functie', '')
    addcls(f['geometry'], 'asfalt' if fn.startswith('rijbaan') else ('parkeer' if fn == 'parkeervlak' else 'klinker'))
for f in feats('onbegroeidterreindeel'):
    fv = f['properties'].get('fysiek_voorkomen', '')
    addcls(f['geometry'], 'erf' if fv in ('erf', 'onverhard', 'half verhard') else 'klinker')
for f in feats('ondersteunendwegdeel'):
    addcls(f['geometry'], 'gras' if f['properties'].get('fysiek_voorkomen') == 'groenvoorziening' else 'klinker')
for f in feats('begroeidterreindeel'): addcls(f['geometry'], 'gras')
for f in feats('waterdeel'): addcls(f['geometry'], 'water')
tree = STRtree(cls_polys)
KAV = Polygon([rd2loc(c) for c in json.load(open(W + 'kavel.json'))]).buffer(0)
GEB = Polygon([(3090, -310), (16990, -180), (16990, 2445), (19850, 2445), (19850, 380), (29978, 2080), (32300, 4430), (29318, 15407),
               (25530, 14418), (25530, 12150), (7900, 12150), (7900, 13620), (9150, 13620), (9150, 18090), (-180, 17900), (-60, 2751)])
PARK = Polygon([(33284, 2016), (43292, 4086), (36136, 34434), (25454, 31327), (27793, 21953)]).union(
       Polygon([(24231, 15197), (29600, 16470), (28600, 21650), (23038, 20258)]))
PAVE = unary_union([Polygon([(7900, 12150), (25530, 12150), (25530, 14685), (7900, 14685)]),       # galerij + strook
                    Polygon([(13000, 14685), (22600, 14685), (22600, 16185), (13000, 16185)]),     # pad bergingen
                    Polygon([(16990, -400), (19850, -400), (19850, 2445), (16990, 2445)]),          # entree
                    Polygon([(17774 - 900, -7000), (17774 + 900, -7000), (17774 + 900, 0), (17774 - 900, 0)]),
                    GEB.buffer(500, join_style=2).difference(GEB)])                                 # stoeprand rondom
def classify(cx, cy):
    p = Point(cx, cy)
    if KAV.buffer(-0.01).contains(p):
        if PARK.contains(p): return 'parkeer'
        if PAVE.contains(p): return 'klinker'
        return 'gras'
    for i in tree.query(p):
        if cls_polys[i].contains(p): return cls_names[i]
    return None
KREG = [(KAV.intersection(PARK), 'parkeer'), (KAV.intersection(PAVE).difference(PARK), 'klinker'), (KAV, 'gras')]
CAM = np.array([46000.0, -7500.0])
def rings_tris(poly):
    rings = [np.array(poly.exterior.coords)[:-1]] + [np.array(r.coords)[:-1] for r in poly.interiors]
    V = np.concatenate(rings); ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    if len(V) < 3: return np.zeros((0, 3, 2))
    idx = ec.triangulate_float64(V[:, :2].astype(float), ends)
    return V[idx.reshape(-1, 3), :2]
def add_terrain(T, default):
    buckets = {}
    for t in T:
        c = t.mean(axis=0)
        A = np.c_[t[:, :2], np.ones(3)]
        near = np.hypot(*(c[:2] - CAM)) < 220000 and abs(np.linalg.det(A)) > 1.0
        if not near:
            buckets.setdefault(classify(c[0], c[1]) or default, []).append(t); continue
        abc = np.linalg.solve(A, t[:, 2])
        rem = Polygon(t[:, :2])
        if not rem.is_valid or rem.area < 1: buckets.setdefault(classify(c[0], c[1]) or default, []).append(t); continue
        regs = [(g, n) for g, n in KREG if g.intersects(rem)] + [(cls_polys[i], cls_names[i]) for i in sorted(tree.query(rem))]
        for g, n in regs:
            if rem.is_empty: break
            try:
                piece = rem.intersection(g)
                if piece.is_empty: continue
                rem = rem.difference(g)
            except Exception: continue
            for q in getattr(piece, 'geoms', [piece]):
                if q.geom_type != 'Polygon' or q.area < 1: continue
                for tr in rings_tris(q):
                    z = tr @ abc[:2] + abc[2]
                    buckets.setdefault(n, []).append(np.c_[tr, z])
        for q in getattr(rem, 'geoms', [rem]):
            if q.is_empty or q.geom_type != 'Polygon' or q.area < 1: continue
            for tr in rings_tris(q):
                buckets.setdefault(default, []).append(np.c_[tr, tr @ abc[:2] + abc[2]])
    for k, v in buckets.items(): add('T_' + k, np.array(v))
add_terrain(np.concatenate(mv_tris), 'gras')
OM = json.load(open(S + 'bag3d/omgeving.json'))
DEF = {(0.75, 0.85, 0.71): 'erf', (0.8, 0.94, 0.52): 'gras', (0.72, 0.73, 0.72): 'asfalt', (0.71, 0.58, 0.49): 'klinker', (0.02, 1.0, 0.96): 'water'}
for t in OM['terrein']:
    if not t['t']: continue
    add_terrain(np.array(t['t'], float), DEF.get(tuple(round(c, 2) for c in t['col'][:3]), 'erf'))
# panden: gevels / daken op normaal
for pd in OM['panden']:
    T = np.array(pd['t'], float)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nz = abs(n[:, 2]) / (np.linalg.norm(n, axis=1) + 1e-9)
    if (nz > 0.5).any(): add('B_dak', T[nz > 0.5])
    if (nz <= 0.5).any(): add('B_gevel', T[nz <= 0.5])

# ---------------------------------------------------------------- maaiveldhoogte (voor lijnen, bergingen, bomen)
MV = np.concatenate([np.concatenate(mv_tris)] + [np.array(t['t'], float) for t in OM['terrein'] if t['t']])
MVc = MV.mean(axis=1)
def zat(x, y):
    k = np.argsort(np.hypot(MVc[:, 0] - x, MVc[:, 1] - y))[:6]
    for i in k:
        a, b, c = MV[i]
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9: continue
        w0 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
        w1 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
        w2 = 1 - w0 - w1
        if min(w0, w1, w2) > -0.05: return w0 * a[2] + w1 * b[2] + w2 * c[2]
    return MVc[k[0], 2]

def box(x0, y0, x1, y1, z0, z1):
    v = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]])
    f = [(4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    return v[np.array(f)]
# parkeervakken (schets-DXF, lokale mm), witte belijning
LIJN = [((38171, 4007), (43037, 5155)), ((37574, 6538), (42441, 7685)), ((36978, 9068), (41844, 10216)), ((36381, 11599), (41247, 12746)),
        ((35784, 14130), (40651, 15277)), ((35188, 16660), (40054, 17808)), ((34591, 19191), (39457, 20338)), ((33994, 21721), (38861, 22869)),
        ((33398, 24252), (38264, 25400)), ((32801, 26783), (37667, 27930)), ((32204, 29313), (37071, 30461)), ((31608, 31844), (36474, 32991)),
        ((24231, 15197), (28766, 16266)), ((23634, 17727), (28501, 18875)), ((23038, 20258), (27904, 21405))]
for (ax_, ay_), (bx_, by_) in LIJN:
    d = np.array([bx_ - ax_, by_ - ay_], float); d /= np.linalg.norm(d); nrm = np.array([-d[1], d[0]]) * 50
    q = [np.array([ax_, ay_]) + nrm, np.array([bx_, by_]) + nrm, np.array([bx_, by_]) - nrm, np.array([ax_, ay_]) - nrm]
    q = np.array([[p[0], p[1], zat(p[0], p[1]) + 25] for p in q])
    add('Lijn', np.array([[q[0], q[1], q[2]], [q[0], q[2], q[3]]]))
# 5 buitenbergingen (situatie): hout, plat dak
for i in range(5):
    x0 = 13300 + i * 1800; z0 = zat(x0 + 900, 17600)
    add('Hout_Grijs', box(x0 + 15, 16185, x0 + 1785, 18985, z0, z0 + 2450))
    add('Dak_Plat', box(x0 - 30, 16135, x0 + 1830, 19035, z0 + 2450, z0 + 2550))

# ---------------------------------------------------------------- bomen (BGT + hof)
bomen = json.load(open(S + 'render/bomen.json')) + [[11000, 17000]]
bomen = [[x, y, zat(x, y)] for x, y in bomen if not GEB.buffer(1500).contains(Point(x, y))]

# ---------------------------------------------------------------- schrijven
buf = bytearray(); meta = []
for g, parts in groups.items():
    T = np.concatenate(parts)
    P = T[:, :, [0, 2, 1]] * np.array([1, 1, -1]) / 1000.0        # (X, Z, -Y) m
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); ln = np.linalg.norm(n, axis=1, keepdims=True)
    ok = ln[:, 0] > 1e-9; P, n, ln = P[ok], n[ok], ln[ok]; n = n / ln
    # uv: u horizontaal langs het vlak, v in het vlak (helling / verticaal), in meters
    up = np.array([0, 1, 0.])
    t = np.cross(up, n); tl = np.linalg.norm(t, axis=1, keepdims=True)
    t = np.where(tl > 1e-3, t / np.maximum(tl, 1e-9), np.array([1, 0, 0.]))
    b = np.cross(n, t)
    b = np.where((tl > 1e-3), b, np.array([0, 0, 1.]))
    uv = np.stack([np.einsum('nvk,nk->nv', P, t), np.einsum('nvk,nk->nv', P, b)], axis=2)
    N = np.repeat(n[:, None, :], 3, axis=1)
    off = len(buf)
    for arr in (P, N, uv):
        a = np.ascontiguousarray(arr, np.float32).tobytes(); buf += a
    meta.append(dict(name=g, off=off, n=int(len(P) * 3)))
    print(g, len(P))
open(S + 'render/scene.bin', 'wb').write(bytes(buf))
json.dump(dict(groups=meta, bomen=[[x / 1000, z / 1000, -y / 1000] for x, y, z in bomen]), open(S + 'render/scene.json', 'w'))
print('MB', len(buf) / 1e6, 'bomen', len(bomen))
