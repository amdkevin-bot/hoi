"""v25: plattegrond BG/1e uit de schets van Kevin (nieuwe_schets_indeling.dxf), lokale mm.
Leest schets_lokaal.json (hatches = ruimtes + wanden, teksten = ruimtenamen), maakt de geometrie schoon
en levert: contour C (buitenkant gevel), galerij, wanden, ruimtes (met naam/woning), hallen."""
import json, math, os
from shapely.geometry import Polygon, MultiPolygon, Point, box as sbox, LineString
from shapely.ops import unary_union
from shapely import set_precision

HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, 'schets_lokaal.json')))

def polys(g):
    if g is None or g.is_empty: return []
    if isinstance(g, Polygon): return [g]
    return [q for q in getattr(g, 'geoms', []) if isinstance(q, Polygon)]

def clean(p, tol=12):
    p = p.buffer(0).simplify(tol, preserve_topology=True)
    return set_precision(p, 1)

# ---------------- classificatie
HAT = [clean(Polygon(h)) for h in D['hatch'] if len(h) >= 3]

# ---------------- v38 (Kevin): wanden recht t.o.v. elkaar. Bijna haakse randen (< ANG_TOL graden) worden
# exact horizontaal/verticaal; gelijke wandvlakken (binnen SNAP mm) krijgen een gemeenschappelijke coordinaat.
# Randen langs de gevel blijven zoals ze zijn (worden toch door de gevel afgesneden).
C_RECT = Polygon([(3090, -310), (16990, -180), (16990, 2445), (19850, 2445), (19850, 380), (29978, 2080), (32300, 4430),
             (29318, 15407), (25530, 14418), (25530, 12150), (7900, 12150), (7900, 13620), (9150, 13620), (9150, 18090),
             (-180, 17900), (-60, 2751)])
ANG_TOL, SNAP = 8.0, 45.0
def _edge_kind(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    if L < 1: return None
    ang = math.degrees(math.atan2(abs(dy), abs(dx)))
    mid = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    if C_RECT.exterior.distance(mid) < 350 + 120: return None          # langs de gevel: niet aanpassen
    if ang < ANG_TOL: return 'h'
    if ang > 90 - ANG_TOL: return 'v'
    return None
def _clusters(vals):
    vals = sorted(vals); out = []
    for v, w in vals:
        if out and v - out[-1][0] <= SNAP and v - out[-1][3] <= 1.5 * SNAP:
            g = out[-1]; g[1] += v * w; g[2] += w; g[0] = v
        else: out.append([v, v * w, w, v])
    return [(g[3], g[0], g[1] / g[2]) for g in out]       # (van, tot, gewogen gemiddelde)
_vx, _hy = [], []
for h in HAT:
    if h.geom_type != 'Polygon': continue
    cs = list(h.exterior.coords)
    for a, b in zip(cs, cs[1:]):
        k = _edge_kind(a, b); L = math.hypot(b[0] - a[0], b[1] - a[1])
        if k == 'v': _vx.append(((a[0] + b[0]) / 2, L))
        if k == 'h': _hy.append(((a[1] + b[1]) / 2, L))
CLX, CLY = _clusters(_vx), _clusters(_hy)
def _snapv(v, cl):
    for lo, hi, m in cl:
        if lo - 1 <= v <= hi + 1: return round(m)
    return round(v)
def _isect(l1, l2, fallback):
    (p1, d1), (p2, d2) = l1, l2
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-9: return None
    t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
    return (p1[0] + d1[0] * t, p1[1] + d1[1] * t)
def rectify(poly):
    if poly.geom_type != 'Polygon' or poly.interiors: return poly
    cs = list(poly.exterior.coords)[:-1]; n = len(cs)
    if n < 3: return poly
    lines = []
    for i in range(n):
        a, b = cs[i], cs[(i + 1) % n]
        k = _edge_kind(a, b)
        if k == 'v': x = _snapv((a[0] + b[0]) / 2, CLX); lines.append(((x, a[1]), (0.0, 1.0), k, x))
        elif k == 'h': y = _snapv((a[1] + b[1]) / 2, CLY); lines.append(((a[0], y), (1.0, 0.0), k, y))
        else: lines.append((a, (b[0] - a[0], b[1] - a[1]), None, None))
    pts = []
    for i in range(n):
        l1, l2 = lines[i - 1], lines[i]          # vertex i ligt tussen rand i-1 en rand i
        q = _isect(l1[:2], l2[:2], cs[i])
        if q is None:
            if l1[2] and l1[2] == l2[2] and abs(l1[3] - l2[3]) > 0.5:   # trapje tussen twee evenwijdige vlakken
                if l1[2] == 'v': pts += [(l1[3], cs[i][1]), (l2[3], cs[i][1])]
                else: pts += [(cs[i][0], l1[3]), (cs[i][0], l2[3])]
            elif l1[2]: pts.append((l1[3], cs[i][1]) if l1[2] == 'v' else (cs[i][0], l1[3]))
            else: pts.append(cs[i])
        else:
            if math.hypot(q[0] - cs[i][0], q[1] - cs[i][1]) > 400: q = cs[i]
            pts.append(q)
    try:
        g = Polygon(pts).buffer(0)
    except Exception:
        return poly
    if g.is_empty or g.area < 0.3 * poly.area or g.area > 2.0 * poly.area: return poly
    g = max(polys(g), key=lambda q: q.area)
    return set_precision(g.simplify(2), 1)
HAT = [rectify(h) for h in HAT]
NAMEFIX = {'slapakamer': 'slaapkamer', 'toiklet': 'toilet', 'Zone 7': 'hal'}
labels = []
for t in D['tekst']:
    nm = t['t'].split('\n')[0].strip()
    labels.append((NAMEFIX.get(nm, nm), Point(t['p'])))
lab_of = {}
for i, h in enumerate(HAT):
    for nm, pt in labels:
        if h.contains(pt): lab_of.setdefault(i, []).append(nm)
GAL_I = max(range(len(HAT)), key=lambda i: HAT[i].area if i not in lab_of else 0)   # grootste ongelabelde = galerij
GAL_RAW = HAT[GAL_I]
ROOMS_RAW = []
WALLS_RAW = []
for i, h in enumerate(HAT):
    if i == GAL_I or h.area < 2e4: continue
    if i in lab_of: ROOMS_RAW.append((lab_of[i], h))
    elif h.area > 3.0e6: ROOMS_RAW.append((['badkamer'], h))          # ongelabeld vlak 4,4 m2 in A = badkamer (afgesproken)
    else: WALLS_RAW.append(h)

# ---------------- contour (buitenkant gevel): handmatig gladgestreken uit de schets, binnen de kavelgrens
C = Polygon([(3090, -310), (16990, -180), (16990, 2445), (19850, 2445), (19850, 380), (29978, 2080), (32300, 4430),
             (29318, 15407), (25530, 14418), (25530, 12150), (7900, 12150), (7900, 13620), (9150, 13620), (9150, 18090),
             (-180, 17900), (-60, 2751)])
GW = 350                                     # gevel (metselwerk) dikte
CIN = C.buffer(-GW, join_style=2)
GAL = Polygon([(7900, 12150), (25530, 12150), (25530, 13485), (7900, 13485)])

def region(pt):
    x, y = pt.x, pt.y
    if x < 9300 and y > 8150: return 'F'
    if x < 9950: return 'E'
    if x < 16990: return 'D'
    if x < 19850: return 'C'
    if x < 25600: return 'B'
    return 'A'

LOG = [clean(h.intersection(C)) for nm, h in ROOMS_RAW if nm[0] == 'loggia']
INTW = unary_union([w.intersection(C) for w in WALLS_RAW])
WALLS = unary_union([C.difference(CIN).difference(unary_union(LOG)), INTW])
ROOMS = []
for nm, h in ROOMS_RAW:
    r = h.intersection(C) if nm[0] == 'loggia' else h.intersection(CIN)
    r = clean(r.difference(WALLS) if nm[0] != 'loggia' else r)
    r = max(polys(r), key=lambda q: q.area)
    ROOMS.append(dict(naam=nm[0], extra=nm[1:], poly=r, blok=region(r.representative_point())))
REST = CIN.difference(unary_union([r['poly'] for r in ROOMS])).difference(WALLS)
HALLS, SLIV = [], []
for q in polys(REST):
    (HALLS if q.area > 0.6e6 else SLIV).append(q)
WALLS = unary_union([WALLS] + SLIV)
for q in HALLS:
    ROOMS.append(dict(naam='hal', extra=[], poly=clean(q), blok=region(q.representative_point())))

if __name__ == '__main__':
    print('contour', round(C.area / 1e6, 1), 'm2,', len(C.exterior.coords) - 1, 'hoekpunten')
    print([(round(x), round(y)) for x, y in C.exterior.coords])
    print('galerij', [round(v) for v in GAL.bounds], round(GAL.area / 1e6, 1))
    for r in sorted(ROOMS, key=lambda r: (r['blok'], r['naam'])):
        print(r['blok'], r['naam'], r['extra'], round(r['poly'].area / 1e6, 2), [round(v) for v in r['poly'].bounds])
    print('wanden', round(WALLS.area / 1e6, 1), len(polys(WALLS)))
