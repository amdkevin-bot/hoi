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
