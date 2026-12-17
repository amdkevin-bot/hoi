# Kapelle Kerkplein 65 - VO ontwerp, genereert primitieven (mm, lokaal assenstelsel).
# X = noord -> zuid langs Kerkplein, Y = straat (0) -> hof. z = 0 = maaiveld / peil BG.
import json, os, math, sys

P = []  # primitives

def box(path, mat, x0, y0, z0, x1, y1, z1):
    x0, x1 = min(x0, x1), max(x0, x1); y0, y1 = min(y0, y1), max(y0, y1); z0, z1 = min(z0, z1), max(z0, z1)
    if x1 - x0 < 1 or y1 - y0 < 1 or z1 - z0 < 1: return
    P.append({'t': 'b', 'p': path, 'm': mat, 'v': [round(v) for v in (x0, y0, z0, x1, y1, z1)]})

def area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))) / 2

def ext(path, mat, poly, z0, z1):
    if area(poly) < 0: poly = poly[::-1]
    P.append({'t': 'e', 'p': path, 'm': mat, 'poly': [[round(a), round(b)] for a, b in poly], 'z': [round(z0), round(z1)]})

def prof(path, mat, axis, poly, c0, c1):
    # axis 'x': poly in (Y,Z) extruded along X c0..c1 ; axis 'y': poly in (X,Z) extruded along Y c0..c1
    if area(poly) < 0: poly = poly[::-1]
    P.append({'t': 'p', 'p': path, 'm': mat, 'ax': axis, 'poly': [[round(a), round(b)] for a, b in poly], 'c': [round(c0), round(c1)]})

def rbox(path, mat, o, ang, s0, s1, n0, n1, z0, z1):
    P.append({'t': 'r', 'p': path, 'm': mat, 'o': [round(o[0]), round(o[1])], 'a': ang, 'v': [round(s0), round(n0), round(z0), round(s1), round(n1), round(z1)]})

def solid(path, mat, pts, faces):
    P.append({'t': 'f', 'p': path, 'm': mat, 'pts': [[round(c, 1) for c in q] for q in pts], 'f': faces})

def hexa(path, mat, c):
    # c: 8 hoekpunten, volgorde (s0,a),(s1,a),(s1,b),(s0,b) onder en daarna boven (zelfde volgorde)
    solid(path, mat, c, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])

def room(nr, name, poly, z):
    if area(poly) < 0: poly = poly[::-1]
    P.append({'t': 'room', 'nr': nr, 'name': name, 'poly': [[round(a), round(b)] for a, b in poly], 'z': z + 12})

def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

# ---------------- window / door types: (width, sill, head) ----------------
WT = {
    'R': (1100, 600, 2500),    # raam slaapkamer
    'F': (1100, 0, 2500),      # frans raam / deur buiten
    'G': (2400, 0, 2500),      # pui woonkamer
    'G16': (1600, 0, 2500),
    'K': (700, 1500, 2300),    # klein raam badkamer/hal
    'D': (1000, 0, 2300),      # voordeur
    'P': (1900, 0, 2700),      # trappenhuispui (vol)
    'L': (2100, 0, 2500),
    'F95': (950, 0, 2500),
    'L17': (1700, 0, 2500),
    'L20': (2000, 0, 2500),      # loggiapui
    'G15': (1520, 0, 2500),      # v32: smalle pui voorgevel (schets Kevin)
    'G21': (2100, 0, 2500),      # v32
    'RB': (1100, 850, 2500),
    'F12': (1200, 0, 2500),
    'LD': (1000, 0, 2300),       # v38: liftdeur (doorloop), RVS telescoopdeur      # v34: rechterzijgevel A     # v32: raam aan de galerij, borstwering 850
}
# v32/v33 (schetsen Kevin): (lijn, as 0=x/1=y, oud midden, lagen, [nieuwe middens] of None = zelfde, type of None = dicht metselwerk)
WOVR = [(0, 0, 4901, (0, 1, 2), None, 'F'), (0, 0, 11692, (0, 1, 2), None, 'G21'),
        (15, 0, 1517, (0, 1, 2), [1750], 'F'),
        (4, 0, 23929, (0,), None, None), (4, 0, 23929, (1, 2), [23285], 'G21'), (4, 0, 27914, (0, 1, 2), None, 'F'),
        (13, 0, 2793, (0, 1, 2), None, None),
        # v33 linkerzijgevel: F twee ramen i.p.v. een pui, E midden smal raam
        (14, 1, 14815, (0, 1, 2), [15920, 13830], 'G16'), (14, 1, 4484, (0, 1, 2), [4070], 'F'), (14, 1, 7220, (0,), None, 'F'),
        # v34 rechterzijgevel A: twee gelijke ramen tot de vloer (v36: standaard 1100)
        (6, 1, 5665, (0, 1, 2), [6500], 'F'), (6, 1, 9098, (0, 1, 2), None, 'F')]
NOHEK = {'B_W', 'AB2_Loggia', 'F_LoggiaA', 'E2_Terras', 'E_LoggiaA', 'D_LoggiaA'}           # puien naar balkon/terras: geen frans balkon
NOOML = {'B_W', 'AB2_Loggia', 'F_LoggiaA', 'E_LoggiaA', 'D_LoggiaA', 'E2_Terras'}   # geen omlijsting (balkon-/loggiavlak)
KW = 'Kozijn_Antraciet'
HG = 'Hout_Grijs'   # v9: grijs hout achter/onder de galerij, BG t/m 2e, tot maaiveld
def spijlen(path, mat, a0, a1, t0, t1, z0, z1, along, hoh=120, d=20):
    n = max(1, int((a1 - a0) // hoh))
    st = (a1 - a0) / n
    for j in range(1, n):
        c = a0 + j * st
        if along == 'x': box(f'{path}/Spijl_{j}', mat, c - d / 2, t0, z0, c + d / 2, t1, z1)
        else: box(f'{path}/Spijl_{j}', mat, t0, c - d / 2, z0, t1, c + d / 2, z1)

FR = 120   # neg (kozijn achter buitenvlak)
FD = 70    # kozijndiepte

wid = [0]
FACS = []
def facade(name, mat, x0, y0, x1, y1, z0, z1, out, ops, lvl):
    """Exterior wall (axis aligned) with openings. out in '-x','+x','-y','+y'. ops: list of (type, center)."""
    along = 'x' if (x1 - x0) >= (y1 - y0) else 'y'
    a0, a1 = (x0, x1) if along == 'x' else (y0, y1)
    t0, t1 = (y0, y1) if along == 'x' else (x0, x1)
    path = f'Casco/Gevel_{name}/{lvl}'
    H = z1 - z0
    opens = []
    for typ, c in ops:
        if typ == 'VG':   # v16: volglazen pui over de hele wand, vloer tot plafond; c = positie schuifpui
            opens.append((a0, a1, 0, H, typ)); vg_c = c; continue
        w, s, h = WT[typ]
        h = min(h, H)
        opens.append((c - w / 2, c + w / 2, s, h, typ))
    opens.sort()
    FACS.append(dict(name=name, mat=mat, along=along, a0=a0, a1=a1, t0=t0, t1=t1, out=out, z0=z0, z1=z1, opens=list(opens), lvl=lvl))
    def piece(k, b0, b1, zz0, zz1):
        if along == 'x': box(f'{path}/Deel_{k}', mat, b0, t0, zz0, b1, t1, zz1)
        else: box(f'{path}/Deel_{k}', mat, t0, b0, zz0, t1, b1, zz1)
    cur = a0; k = 0
    for o0, o1, s, h, typ in opens:
        if o0 > cur: piece(k, cur, o0, z0, z1); k += 1
        if s > 0: piece(k, o0, o1, z0, z0 + s); k += 1
        if z0 + h < z1: piece(k, o0, o1, z0 + h, z1); k += 1
        cur = o1
        # kozijn
        wid[0] += 1
        kp = f'Kozijnen/{name}_{lvl}_{wid[0]:03d}'
        outer = t0 if out[0] == '-' else t1
        sg = 1 if out[0] == '-' else -1   # direction from outer face inward
        def slab(nm, m, b0, b1, d0, d1, zz0, zz1):
            n0, n1 = outer + sg * d0, outer + sg * d1
            if along == 'x': box(f'{kp}/{nm}', m, b0, n0, zz0, b1, n1, zz1)
            else: box(f'{kp}/{nm}', m, n0, b0, zz0, n1, b1, zz1)
        if typ == 'VG':
            # v16: volglazen pui, vakken ~900 mm, antraciete stijlen, 1 schuifdeel
            slab('Kozijn', KW, o0, o1, FR, FR + FD, z0, z0 + h)
            slab('Glas', 'Glas', o0 + 60, o1 - 60, FR - 10, FR, z0 + 60, z0 + h - 60)
            w = o1 - o0
            nv = max(1, round(w / 900))
            st = w / nv
            for i in range(1, nv):
                m = o0 + i * st
                slab(f'Stijl_{i - 1}', KW, m - 35, m + 35, FR - 30, FR - 10, z0 + 60, z0 + h - 60)
            j = min(nv - 1, max(0, int((vg_c - o0) // st)))
            v0, v1 = o0 + j * st + (35 if j > 0 else 60), o0 + (j + 1) * st - (35 if j < nv - 1 else 60)
            slab('Schuifpui/Stijl_L', KW, v0, v0 + 50, FR - 50, FR - 30, z0 + 60, z0 + h - 60)
            slab('Schuifpui/Stijl_R', KW, v1 - 50, v1, FR - 50, FR - 30, z0 + 60, z0 + h - 60)
            slab('Schuifpui/Onderregel', KW, v0 + 50, v1 - 50, FR - 50, FR - 30, z0 + 60, z0 + 130)
            slab('Schuifpui/Bovenregel', KW, v0 + 50, v1 - 50, FR - 50, FR - 30, z0 + h - 130, z0 + h - 60)
            g = v0 + 50 + 30 if (vg_c - o0) < w / 2 else v1 - 50 - 50
            slab('Schuifpui/Greep', 'Staal_Antraciet', g, g + 20, FR - 80, FR - 50, z0 + 900, z0 + 1300)
        elif typ == 'D':
            slab('Kozijn', KW, o0, o1, FR, FR + FD, z0 + h - 70, z0 + h)
            slab('Kozijn_L', KW, o0, o0 + 70, FR, FR + FD, z0, z0 + h - 70)
            slab('Kozijn_R', KW, o1 - 70, o1, FR, FR + FD, z0, z0 + h - 70)
            # v37: voordeur zwart met een verticale glasstrook aan de slotzijde
            slab('Voordeur', KW, o0 + 70, o1 - 70, FR + 10, FR + 60, z0, z0 + h - 70)
            slab('Voordeur_Glasstrook', 'Glas', o1 - 70 - 330, o1 - 70 - 150, FR, FR + 10, z0 + 300, z0 + h - 300)
        else:
            slab('Kozijn', KW, o0, o1, FR, FR + FD, z0 + s, z0 + h)
            slab('Glas', 'Glas', o0 + 60, o1 - 60, FR - 10, FR, z0 + s + 60, z0 + h - 60)
            w = o1 - o0
            ns = 0 if w < 900 else (1 if w < 2000 else 2)
            for i in range(ns):
                m = o0 + w * (i + 1) / (ns + 1)
                slab(f'Stijl_{i}', KW, m - 35, m + 35, FR - 30, FR - 10, z0 + s + 60, z0 + h - 60)
            if typ not in ('K', 'P'):
                zr = z0 + s + 0.27 * (h - s)
                slab('Regel', KW, o0 + 60, o1 - 60, FR - 30, FR - 10, zr - 35, zr + 35)
            if s == 0 and z0 >= 2900 and typ in ('F', 'F95', 'G', 'G16') and name not in NOHEK:
                slab('Frans_Balkon/Leuning', 'Staal_Antraciet', o0 + 30, o1 - 30, 30, 70, z0 + 960, z0 + 1000)
                slab('Frans_Balkon/Onderregel', 'Staal_Antraciet', o0 + 30, o1 - 30, 35, 65, z0 + 100, z0 + 130)
                n0, n1 = outer + sg * 40, outer + sg * 60
                spijlen(f'{kp}/Frans_Balkon', 'Staal_Antraciet', o0 + 30, o1 - 30, min(n0, n1), max(n0, n1), z0 + 100, z0 + 960, along)
        if False and name not in NOOML and typ != 'P':   # v11: geen omlijstingen meer
            bg = lvl == 'BG'
            kw, km = (150, 'Omlijsting_Antraciet') if bg else (80, 'Omlijsting_Antraciet')
            zb = z0 + s - kw if s > 0 else z0
            zt_ = min(z0 + h + kw, z1)
            slab('Omlijsting_L', km, o0 - kw, o0, -20, 0, zb, zt_)
            slab('Omlijsting_R', km, o1, o1 + kw, -20, 0, zb, zt_)
            if z0 + h < z1: slab('Omlijsting_B', km, o0, o1, -20, 0, z0 + h, zt_)
            if s > 0: slab('Omlijsting_O', km, o0, o1, -20, 0, zb, z0 + s)
    if cur < a1: piece(k, cur, a1, z0, z1)

def iwall(path, mat, x0, y0, x1, y1, z0, z1, doors=(), dw=850, head=2300, leaf=True):
    """Interior wall with door openings (centers along the long axis)."""
    along = 'x' if (x1 - x0) >= (y1 - y0) else 'y'
    a0, a1 = (x0, x1) if along == 'x' else (y0, y1)
    t0, t1 = (y0, y1) if along == 'x' else (x0, x1)
    def piece(k, b0, b1, zz0, zz1):
        if along == 'x': box(f'{path}_{k}', mat, b0, t0, zz0, b1, t1, zz1)
        else: box(f'{path}_{k}', mat, t0, b0, zz0, t1, b1, zz1)
    cur = a0; k = 0
    for c in sorted(doors):
        o0, o1 = c - dw / 2, c + dw / 2
        if o0 > cur: piece(k, cur, o0, z0, z1); k += 1
        piece(k, o0, o1, z0 + head, z1); k += 1
        cur = o1
        if leaf:
            mid0, mid1 = (t0 + t1) / 2 - 20, (t0 + t1) / 2 + 20
            nm = path.split('/')[-1]
            lp = f'Inrichting/Binnendeuren/Deur_{nm}_{k}'
            if along == 'x': box(lp, 'Deur_Wit', o0 + 10, mid0, z0, o1 - 10, mid1, z0 + head - 10)
            else: box(lp, 'Deur_Wit', mid0, o0 + 10, z0, mid1, o1 - 10, z0 + head - 10)
    if cur < a1: piece(k, cur, a1, z0, z1)

def rails(path, pts, z0, h=1000):
    """Hekwerk along polyline pts at floor z0: top rail + posts."""
    for i in range(len(pts) - 1):
        (xa, ya), (xb, yb) = pts[i], pts[i + 1]
        L = math.hypot(xb - xa, yb - ya)
        if abs(ya - yb) < 1:
            box(f'{path}/Leuning_{i}', 'Staal_Antraciet', xa, ya - 25, z0 + h - 50, xb, ya + 25, z0 + h)
            box(f'{path}/Onderregel_{i}', 'Staal_Antraciet', xa, ya - 15, z0 + 80, xb, ya + 15, z0 + 120)
            spijlen(f'{path}/Spijlen_{i}', 'Staal_Antraciet', min(xa, xb), max(xa, xb), ya - 10, ya + 10, z0 + 120, z0 + h - 50, 'x')
        else:
            box(f'{path}/Leuning_{i}', 'Staal_Antraciet', xa - 25, ya, z0 + h - 50, xa + 25, yb, z0 + h)
            box(f'{path}/Onderregel_{i}', 'Staal_Antraciet', xa - 15, ya, z0 + 80, xa + 15, yb, z0 + 120)
            spijlen(f'{path}/Spijlen_{i}', 'Staal_Antraciet', min(ya, yb), max(ya, yb), xa - 10, xa + 10, z0 + 120, z0 + h - 50, 'y')
        n = max(1, int(L // 1500))
        for j in range(n + 1):
            t = j / n
            x, y = xa + (xb - xa) * t, ya + (yb - ya) * t
            box(f'{path}/Staander_{i}_{j}', 'Staal_Antraciet', x - 25, y - 25, z0, x + 25, y + 25, z0 + h)

# ---------------- materials per volume ----------------
MAT = {'E': 'MW2_Rozerood', 'E2': 'Zink_Licht', 'F': 'MW3_Oranjerood', 'D': 'MW1_Aubergine', 'C': 'MW5_Roodbruin', 'B': 'MW3_Oranjerood', 'A': 'MW5_Rood', 'K': 'Beton_Kelder'}
LV = {0: 'BG', 1: '1e', 2: '2e'}
FH = 3000

# v30: kelder vervallen (Kevin)

def flight(path, y0, d, n, z0, r, x0, x1):
    """n treads of 240 starting at Y=y0 (floor of the flight at z0) going in direction d (+1/-1)."""
    pts = [(y0, z0)]
    for k in range(1, n + 1):
        pts += [(y0 + d * 240 * (k - 1), z0 + k * r), (y0 + d * 240 * k, z0 + k * r)]
    ye = y0 + d * 240 * n
    pts += [(ye, z0 + n * r - 250), (y0 + d * 300, z0)]
    prof(path, 'Trap_Beton', 'x', pts, x0, x1)

# spiltrappen Ø2000 aan de uiteinden van de galerij: (cx, cy, galerijrand y, hoogste niveau)
SPIL = {'W': (10900, 13626, 12626, 2)}   # v24: spiltrap O (bij A) vervalt
def sector(cx, cy, r0, r1, a0, a1, n=4):
    pts = [(cx + r1 * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r1 * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    pts += [(cx + r0 * math.cos(math.radians(a1 - (a1 - a0) * i / n)), cy + r0 * math.sin(math.radians(a1 - (a1 - a0) * i / n))) for i in range(n + 1)]
    return pts
def spiltrap(key):
    cx, cy, ey, top = SPIL[key]
    base = f'Buitentrap/Spiltrap_{key}'
    R, r0, NT, rr = 1000, 90, 15, FH / 16
    ext(f'{base}/Spil', 'Staal_Antraciet', [(cx + r0 * math.cos(2 * math.pi * i / 16), cy + r0 * math.sin(2 * math.pi * i / 16)) for i in range(16)], 0, top * FH + 1000)
    for lv in range(top):
        z = lv * FH
        for k in range(1, NT + 1):
            a0 = -45 + (k - 1) * 18; a1 = a0 + 18; h = z + k * rr
            ext(f'{base}/Treden_{lv}/Trede_{k:02d}', 'Staal_Antraciet', sector(cx, cy, r0, R, a0, a1), h - 40, h)
            ext(f'{base}/Leuning_{lv}/Leuning_{k:02d}', 'Staal_Antraciet', sector(cx, cy, R - 40, R, a0, a1), h + 900, h + 940)
            ca, sa = math.cos(math.radians(a1)), math.sin(math.radians(a1))
            box(f'{base}/Leuning_{lv}/Baluster_{k:02d}', 'Staal_Antraciet', cx + (R - 20) * ca - 15, cy + (R - 20) * sa - 15, h, cx + (R - 20) * ca + 15, cy + (R - 20) * sa + 15, h + 900)
        zl = (lv + 1) * FH
        d = R * math.sqrt(0.5)
        ext(f'{base}/Bordes_{lv + 1}', 'Staal_Antraciet', [(cx, cy), (cx + d, cy - d), (cx + d, ey), (cx - d, ey), (cx - d, cy - d)], zl - 40, zl)
        if lv + 1 == top:
            rails(f'Hekwerken/Spiltrap_{key}_Bordes', [(cx + d, ey), (cx + d, cy - d)], zl)

# ================= v25: BG + 1e volgens de schets van Kevin (nieuwe_schets_indeling.dxf) =================
# contour, wanden en ruimtes komen uit schets_plan.py; gevels per contourlijn (ook schuin) met hexa/rbox.
sys.path.insert(0, os.path.dirname(os.path.abspath(globals().get('__file__', sys.argv[0]))))
import schets_plan as SPL
from shapely.geometry import Polygon as SPoly, LineString as SLine, Point as SPt, MultiPolygon as SMPoly, box as SBox
from shapely.ops import unary_union as SU, substring as SSub
from shapely.geometry.polygon import orient as SOrient

def _polys(g):
    if g is None or g.is_empty: return []
    if isinstance(g, SPoly): return [g]
    return [q for q in getattr(g, 'geoms', []) if isinstance(q, SPoly)]
def _pl(p): return [(round(x), round(y)) for x, y in list(p.exterior.coords)[:-1]]

C25 = SOrient(SPL.C, 1)                 # tegen de klok in: binnen = links
CIN25 = SPL.CIN
GW25 = SPL.GW
GAL25 = SPL.GAL

# ---------------- ruimtes opschonen
_rooms = []
_seen = set()
for r in SPL.ROOMS:
    k = (r['naam'], tuple(round(v, -1) for v in r['poly'].bounds))
    if k in _seen: continue
    _seen.add(k); _rooms.append(dict(r))
EXTRA_W = []
for r in list(_rooms):
    if r['blok'] == 'A' and r['naam'] == 'woonkamer':
        wk = r['poly']
        r['poly'] = max(_polys(wk.difference(SBox(0, 6636, 99999, 99999))), key=lambda q: q.area)
        tk = max(_polys(wk.intersection(SBox(0, 6736, 99999, 99999))), key=lambda q: q.area)
        _rooms.append(dict(naam='techniek', extra=[], poly=tk, blok='A'))
        EXTRA_W.append(SBox(25550, 6636, 25820, 6736))
    if r['blok'] == 'B' and r['naam'] == 'toilet':
        st = r['poly']; wl = SBox(24340, 10018, 25640, 10152)
        EXTRA_W.append(wl)
        parts = sorted(_polys(st.difference(wl)), key=lambda q: q.centroid.y)
        r['poly'] = parts[-1]                                 # toilet aan de galerijkant
        _rooms.append(dict(naam='berging', extra=[], poly=parts[0], blok='B'))
    if r['blok'] == 'F' and r['naam'] in ('toilet', 'techniek'):
        r['blok'] = 'E'                                       # bereikbaar vanuit de gang van E
for r in _rooms:
    if r['blok'] == 'C':
        r['naam'] = 'lift' if r['poly'].area < 4e6 else 'trappenhuis'
    elif r['naam'] == 'woonkamer':
        r['naam'] = 'woonkamer/keuken'
# v29: blok A (schets Kevin): straatloggia vervalt, woonkamer loopt door tot de straatgevel (raam);
# nieuwe hoekloggia op de 45-gradenhoek: 2400 breed, 800 in de gevel, 900 uitkragend (4,1 m2), op alle lagen
H5P, H5Q = (29978, 2080), (32300, 4430)
_L5 = math.hypot(H5Q[0] - H5P[0], H5Q[1] - H5P[1])
H5U = ((H5Q[0] - H5P[0]) / _L5, (H5Q[1] - H5P[1]) / _L5); H5N = (-H5U[1], H5U[0])
HK_S0, HK_S1, HK_IN, HK_UIT = (_L5 - 2400) / 2, (_L5 + 2400) / 2, 800, 900
def h5(s, n): return (H5P[0] + H5U[0] * s + H5N[0] * n, H5P[1] + H5U[1] * s + H5N[1] * n)
HK_REC = SPoly([h5(HK_S0, -5), h5(HK_S1, -5), h5(HK_S1, HK_IN), h5(HK_S0, HK_IN)])
HK_LOG = SPoly([h5(HK_S0, -HK_UIT), h5(HK_S1, -HK_UIT), h5(HK_S1, HK_IN), h5(HK_S0, HK_IN)])
_wkA = next(r for r in _rooms if r['blok'] == 'A' and r['naam'] == 'woonkamer/keuken')
_lgA = next(r for r in _rooms if r['blok'] == 'A' and r['naam'] == 'loggia')
A_MERGE = SU([_wkA['poly'], _lgA['poly']]).buffer(260, join_style=2).buffer(-260, join_style=2).intersection(CIN25)
A_MERGE = max(_polys(A_MERGE), key=lambda g: g.area)
_wkA['poly'] = max(_polys(A_MERGE.difference(HK_REC.buffer(100, join_style=2))), key=lambda g: g.area)
_lgA['poly'] = HK_LOG
_lgA['hoek'] = True
LOGGIAS = [r for r in _rooms if r['naam'] == 'loggia']
LOGU = SU([r['poly'] for r in LOGGIAS])
BANDE = C25.difference(CIN25).difference(LOGU)             # buitengevel (zonder loggia's)

# v38: ruimtes die elkaar zonder wand raken (na het rechtzetten): wand van 100 in de kleinste ruimte
for _i, _a in enumerate(_rooms):
    for _b in _rooms[_i + 1:]:
        if 'loggia' in (_a['naam'], _b['naam']) or _a['poly'].distance(_b['poly']) > 20: continue
        _c = _a['poly'].buffer(25, join_style=2).intersection(_b['poly'].buffer(25, join_style=2))
        if _c.area < 25 * 2 * 300: continue
        _sm = _a if _a['poly'].area < _b['poly'].area else _b
        _band = _c.buffer(100, join_style=2).intersection(_sm['poly'])
        EXTRA_W.append(_band.buffer(0))
        _sm['poly'] = max(_polys(_sm['poly'].difference(_band.buffer(1, join_style=2))), key=lambda g: g.area)
        print('wand toegevoegd', _sm['blok'], _sm['naam'], [round(v) for v in _band.bounds])
# ---------------- binnenwanden (uit de schets), los per wandstuk
_iw = []
for w in SPL.WALLS_RAW + EXTRA_W + SPL.SLIV:
    g = w.intersection(C25).difference(BANDE.buffer(1))
    for q in _polys(g):
        if q.area > 4e3: _iw.append(q.buffer(0))
# v29: wanden tussen de oude straatloggia en de woonkamer van A vervallen; wanden rond de hoekloggia erbij
_iw = [w for w in _iw if w.difference(A_MERGE.buffer(5)).area > 0.25 * w.area and w.intersection(HK_REC.buffer(50)).area < 0.3 * w.area]
for q in _polys(HK_REC.buffer(100, join_style=2).difference(HK_REC).intersection(C25).difference(BANDE.buffer(1))):
    if q.area > 4e3: _iw.append(q.buffer(0))
APP = {'F': 0, 'E': 1, 'D': 2, 'B': 3, 'A': 4}
_NRS = [(l_, b_) for l_ in (0, 1, 2) for b_ in 'FEDBA' if (l_, b_) != (0, 'B')]
def nr_of(blok, lvl): return _NRS.index((lvl, blok)) + 1
def is_berg(blok, lvl): return lvl == 0 and blok == 'B'

def _neigh(q, d=70):
    return [r for r in _rooms if r['poly'].distance(q) < d]

# kern: wand tussen trap en looppad, trapgat
KX0, KX1 = 16993, 19855          # binnenzijde kern
KY0, KY1 = 2445 + GW25, 12150 - GW25
TX0 = 18655                      # trap 18655..19855 (1200), looppad 16993..18555
TY0 = KY0 + 1200                 # voorbordes 1200
NTR = 17; RTR = FH / NTR
TY1 = TY0 + 240 * NTR            # einde trap
LIFTX = (16993 + 18440) / 2
VOID = SBox(TX0, TY0, KX1, TY1)

# ---------------- deuren tussen ruimtes
def _shared(a, b, w=None, mingap=0):
    gap = max(a.distance(b), mingap) + 40
    seg = a.exterior.intersection(b.buffer(gap, join_style=2))
    segs = [s for s in getattr(seg, 'geoms', [seg]) if s.geom_type == 'LineString']
    if not segs: return None
    # langste rechte stuk
    best = None
    for s in segs:
        cs = list(s.coords)
        for i in range(len(cs) - 1):
            L_ = SLine(cs[i:i + 2])
            if best is None or L_.length > best.length: best = L_
    return best, gap

DOORS = []   # (lijn-stuk deuropening aan de kant van ruimte a, diepte, breedte, label, blad)
def add_door(a, b, width=850, at=None, leaf=True, label='', mingap=0):
    if a['poly'].distance(b['poly']) > 260: return False
    sh = _shared(a['poly'], b['poly'], mingap=mingap)
    if sh is None: return False
    seg, gap = sh
    L_ = seg.length
    if L_ < width + 100: return False
    if at is None: c = L_ / 2
    else:
        c0 = seg.project(SPt(at)); c = min(max(c0, width / 2 + 150), L_ - width / 2 - 150)
    piece = SSub(seg, c - width / 2, c + width / 2)
    # rechthoek over de wand naar b
    best = None
    for side in ('left', 'right'):
        cut = piece.buffer(gap + 30, single_sided=True, cap_style=2) if side == 'left' else piece.buffer(-(gap + 30), single_sided=True, cap_style=2)
        sc = cut.intersection(b['poly'].buffer(60)).area
        if best is None or sc > best[0]: best = (sc, cut)
    DOORS.append(dict(cut=best[1].buffer(-2), seg=piece, gap=gap, leaf=leaf, label=label))
    return True

ROOMS_BY = {}
for r in _rooms: ROOMS_BY.setdefault(r['blok'], []).append(r)

# voordeuren: hal aan een galerijgevel
def _gal_edge_pt(r):
    q = r['poly'].buffer(GW25 + 40, join_style=2).intersection(GAL25.buffer(30))
    return q.centroid if not q.is_empty else None
VOORDEUR = {}
for b_, rs in ROOMS_BY.items():
    if b_ == 'C': continue
    halls = sorted([r for r in rs if r['naam'] == 'hal'], key=lambda r: -r['poly'].area)
    for h in halls:
        p = _gal_edge_pt(h)
        if p is not None: VOORDEUR[b_] = (h, p); break

ORDER = ['hal', 'woonkamer/keuken']
# F: deuren opgeschoven zodat de meterkast in de hoek van de hal past
AT_OVR = {'F_woonkamer/keuken': ((5600, 12100), 850), 'F_slaapkamer': ((7550, 13600), 850)}
for b_, rs in ROOMS_BY.items():
    if b_ == 'C': continue
    hal = VOORDEUR.get(b_, (None, None))[0]
    vp = VOORDEUR.get(b_, (None, None))[1]
    wk = next((r for r in rs if r['naam'] == 'woonkamer/keuken'), None)
    for r in rs:
        if r is hal or r['naam'] == 'loggia': continue
        cands = []
        if r['naam'] == 'woonkamer/keuken': cands = [hal]
        else: cands = [hal, wk] + [q for q in rs if q['naam'] == 'badkamer' and q is not r]
        for t in cands:
            if t is None or t is r: continue
            at = None
            if t is hal and vp is not None and r['naam'] != 'woonkamer/keuken':
                at = None
            lab = f'{b_}_{r["naam"]}'
            w_ = 930 if r['naam'] == 'woonkamer/keuken' else 850
            if lab in AT_OVR: at, w_ = AT_OVR[lab]
            if add_door(r, t, width=w_, at=at, label=lab):
                break
        else:
            # v38: tweede poging over de wand (raakt de hal alleen op een hoek/kopse kant)
            if not any(t is not None and t is not r and add_door(r, t, width=850, label=f'{b_}_{r["naam"]}', mingap=110) for t in cands):
                print('GEEN DEUR', b_, r['naam'], round(r['poly'].area / 1e6, 1))
# kern: liftdeur (voorzijde) naar het looppad
_lift = next(r for r in _rooms if r['naam'] == 'lift'); _th = next(r for r in _rooms if r['naam'] == 'trappenhuis')
LIFT_Y0 = 9877                    # v38: voorwand schacht (binnenzijde)
DOORS.append(dict(cut=SBox(LIFTX - 500, LIFT_Y0 - 140, LIFTX + 500, LIFT_Y0 + 20), seg=SLine([(LIFTX - 500, LIFT_Y0), (LIFTX + 500, LIFT_Y0)]), gap=107, leaf=False, label='lift'))

# ---------------- meterkasten 450 x 750 uitwendig (eis gebruiker), in de hal, deur 600 vanuit de hal
MKS = []
_tA = next(r for r in _rooms if r['blok'] == 'A' and r['naam'] == 'toilet')['poly'].bounds
MKA_X0, MKA_Y0, MKA_X2 = _tA[0], _tA[3] + 100, _tA[2]
def mk_slaapkamer(b_, rs, hal, vp):
    # v38 (Kevin): meterkast in de hoek van een slaapkamer aan de hal, deur door de halwand
    best = None
    for r in rs:
        if r['naam'] != 'slaapkamer' or r['poly'].distance(hal['poly']) > 260: continue
        sh = _shared(r['poly'], hal['poly'])
        if sh is None: continue
        seg, gap = sh
        L_ = seg.length
        if L_ < 900: continue
        (x0, y0), (x1, y1) = seg.coords[0], seg.coords[-1]
        ux, uy = (x1 - x0) / L_, (y1 - y0) / L_
        if min(abs(ux), abs(uy)) > 0.02: continue                       # alleen haakse wanden
        nx_, ny_ = -uy, ux
        if not r['poly'].contains(SPt((x0 + x1) / 2 + nx_ * 50, (y0 + y1) / 2 + ny_ * 50)): nx_, ny_ = -nx_, -ny_
        P_ = lambda s_, n_: (x0 + ux * s_ + nx_ * n_, y0 + uy * s_ + ny_ * n_)
        rdoors = [d for d in DOORS if d['cut'].distance(r['poly']) < 80]
        hdoors = [d for d in DOORS if d['cut'].distance(hal['poly']) < 80]
        t = 0.0
        while t + 750 <= L_ + 1:
            R = SPoly([P_(t, 0), P_(t + 750, 0), P_(t + 750, 450), P_(t, 450)])
            dc = SPoly([P_(t + 75, 0), P_(t + 675, 0), P_(t + 675, -(gap + 30)), P_(t + 75, -(gap + 30))])
            ok = r['poly'].buffer(5).contains(R)
            ok = ok and all(R.distance(d['cut']) > 100 and R.intersection(d['seg'].buffer(900, cap_style=2)).area < 1 for d in rdoors)
            ok = ok and all(dc.distance(d['cut']) > 150 for d in hdoors)
            ok = ok and (vp is None or dc.distance(vp) > 400)
            fz = SPoly([P_(t + 100, -(gap + 10)), P_(t + 650, -(gap + 10)), P_(t + 650, -(gap + 900)), P_(t + 100, -(gap + 900))])
            ok = ok and fz.intersection(hal['poly']).area > 0.9 * fz.area      # vrije ruimte voor de meterkastdeur
            if ok:
                rest = r['poly'].difference(R).buffer(-400)
                ok = (not rest.is_empty) and rest.geom_type == 'Polygon'
            if ok:
                sc = (dc.distance(vp) if vp is not None else 0) + 0.5 * min(t, L_ - 750 - t) - r['poly'].area / 1e4
                if best is None or sc < best[0]: best = (sc, r, (x0, y0), (ux, uy), (nx_, ny_), t, R, dc, gap)
            t += 50
    if best is None: return False
    sc, r, o, u, n, t, R, dc, gap = best
    MKS.append(dict(blok=b_, mode='slk', o=o, u=u, n=n, t=t, R=R, gap=gap))
    r['poly'] = max(_polys(r['poly'].difference(R)), key=lambda g: g.area)
    DOORS.append(dict(cut=dc.buffer(-2), seg=SLine([R.exterior.coords[0], R.exterior.coords[1]]), gap=gap, leaf=False, label=f'MK_{b_}'))
    print('MK slaapkamer', b_, [round(v) for v in R.bounds])
    return True

MK_A = SBox(MKA_X0, MKA_Y0, MKA_X0 + 750, MKA_Y0 + 450)   # v38: x 750 langs de toiletwand, y 450 diep, deur naar de hal (+y)
JUNK_A = SBox(MKA_X0 - 60, MKA_Y0 + 15, MKA_X2 - 10, 12145)    # schuine restwanden boven het toilet van A vervallen
for b_, rs in ROOMS_BY.items():
    if b_ == 'C': continue
    hal, vp = VOORDEUR.get(b_, (None, None))
    if b_ == 'A':
        MKS.append(dict(blok='A', o=(MKA_X0, MKA_Y0), ang=0.0, t=0.0, R=MK_A))
        hal['poly'] = SU([hal['poly'], SBox(MKA_X0, MKA_Y0, MKA_X2 + 120, 12200)]).difference(MK_A)
        hal['poly'] = max(_polys(hal['poly']), key=lambda g: g.area)
        print('MK A recht', [round(v) for v in MK_A.bounds]); continue
    if hal is None: hal = max([r for r in rs if r['naam'] == 'hal'], key=lambda r: r['poly'].area)
    if mk_slaapkamer(b_, rs, hal, vp): continue
    if hal is None:
        hal = max([r for r in rs if r['naam'] == 'hal'], key=lambda r: r['poly'].area)
    hp = SOrient(hal['poly'].simplify(5), 1)
    dz = [d['cut'] for d in DOORS if d['cut'].distance(hp) < 60]
    swing = [d['seg'].buffer(850, cap_style=2).union(d['cut'].buffer(100)).intersection(hp) for d in DOORS if d['cut'].distance(hp) < 60]
    if vp is not None: swing.append(vp.buffer(750).intersection(hp))
    SW = SU(swing) if swing else SPoly()
    cs = list(hp.exterior.coords)
    best = None
    for a_, b2 in zip(cs, cs[1:]):
        L_ = math.hypot(b2[0] - a_[0], b2[1] - a_[1])
        if L_ < 760: continue
        ux, uy = (b2[0] - a_[0]) / L_, (b2[1] - a_[1]) / L_; nx_, ny_ = -uy, ux
        t = 0.0
        while t + 750 <= L_ + 1:
            def P_(s, n): return (a_[0] + ux * s + nx_ * n, a_[1] + uy * s + ny_ * n)
            R = SPoly([P_(t, 0), P_(t + 750, 0), P_(t + 750, 450), P_(t, 450)])
            ok = hp.buffer(5).contains(R) and R.intersection(SW).area < 1e4
            if ok:
                rest = hp.difference(R).buffer(-400)
                ok = (not rest.is_empty) and rest.geom_type == 'Polygon' and all(rest.distance(c) < 500 for c in dz)
            if ok:
                sc = R.distance(vp) if vp is not None else 0
                if best is None or sc < best[0]: best = (sc, a_, (ux, uy), t, R)
            t += 50
    if best is None:
        tk_ = next((r for r in rs if r['naam'] == 'techniek'), None)
        if tk_ is not None: tk_['naam'] = 'meterkast/techniek'
        print('MK in techniek' if tk_ else 'GEEN MK', b_); continue
    sc, a_, (ux, uy), t, R = best
    MKS.append(dict(blok=b_, o=a_, ang=math.degrees(math.atan2(uy, ux)), t=t, R=R))
    hal['poly'] = hal['poly'].difference(R)
    print('MK', b_, [round(v) for v in R.bounds])

def meterkasten(lvl):
    z = lvl * FH; zt = z + 2700
    for k, mk in enumerate(MKS):
        if is_berg(mk['blok'], lvl): continue
        nr = nr_of(mk['blok'], lvl); p = f'Binnenwanden/Woning_{nr:02d}/MK'
        if mk.get('mode') == 'slk':
            (ox, oy), (ux, uy), (nx_, ny_), t, gap = mk['o'], mk['u'], mk['n'], mk['t'], mk['gap']
            P_ = lambda s_, n_: (ox + ux * s_ + nx_ * n_, oy + uy * s_ + ny_ * n_)
            def q(s0, s1, n0, n1): return [P_(s0, n0), P_(s1, n0), P_(s1, n1), P_(s0, n1)]
            ext(f'{p}_Z1', 'Binnenwand', q(t, t + 100, 0, 450), z, zt)
            ext(f'{p}_Z2', 'Binnenwand', q(t + 650, t + 750, 0, 450), z, zt)
            ext(f'{p}_A', 'Binnenwand', q(t + 100, t + 650, 350, 450), z, zt)
            ext(f'Inrichting/Binnendeuren/Deur_MK_{nr:02d}', 'Deur_Wit', q(t + 85, t + 665, -gap / 2 - 20, -gap / 2 + 20), z, z + 2290)
            room(f'{nr:02d}.MK', 'meterkast', q(t + 100, t + 650, 0, 350), z)
            continue
        o, ang, t = mk['o'], mk['ang'], mk['t']
        rbox(f'{p}_Z1', 'Binnenwand', o, ang, t, t + 100, 0, 350, z, zt)
        rbox(f'{p}_Z2', 'Binnenwand', o, ang, t + 650, t + 750, 0, 350, z, zt)
        if mk['blok'] == 'A': box(f'{p}_Vul', 'Binnenwand', MKA_X0 + 750, MKA_Y0, z, MKA_X2 + 60, MKA_Y0 + 450, zt)   # v38: aansluiting op de halwand
        rbox(f'{p}_V1', 'Binnenwand', o, ang, t, t + 75, 350, 450, z, zt)
        rbox(f'{p}_V2', 'Binnenwand', o, ang, t + 675, t + 750, 350, 450, z, zt)
        rbox(f'{p}_L', 'Binnenwand', o, ang, t + 75, t + 675, 350, 450, z + 2300, zt)
        rbox(f'Inrichting/Binnendeuren/Deur_MK_{nr:02d}', 'Deur_Wit', o, ang, t + 85, t + 665, 380, 420, z, z + 2290)
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang)); nx_, ny_ = -uy, ux
        P_ = lambda s, n: (o[0] + ux * s + nx_ * n, o[1] + uy * s + ny_ * n)
        room(f'{nr:02d}.MK', 'meterkast', [P_(t + 100, 0), P_(t + 650, 0), P_(t + 650, 350), P_(t + 100, 350)], z)

# ---------------- loggiapuien (volglazen) tussen loggia en woonkamer/slaapkamer
PUIEN = []
for lg in LOGGIAS:
    best = None
    for r in ROOMS_BY[lg['blok']]:
        if r['naam'] not in ('woonkamer/keuken', 'slaapkamer'): continue
        if lg['poly'].distance(r['poly']) > 300: continue
        sh = _shared(lg['poly'], r['poly'])
        if sh and (best is None or sh[0].length > best[0].length): best = (sh[0], sh[1], r)
    if best:
        seg, gap, r = best
        cut = None
        for sgn in (1, -1):
            c_ = seg.buffer(sgn * (gap + 30), single_sided=True, cap_style=2)
            if cut is None or c_.intersection(r['poly'].buffer(60)).area > cut.intersection(r['poly'].buffer(60)).area: cut = c_
        PUIEN.append(dict(seg=seg, gap=gap, cut=cut.buffer(-2).union(seg.buffer(15, cap_style=2)), blok=lg['blok'], log=lg))

# ---------------- gevels langs de contour
CC = list(C25.exterior.coords)[:-1]
NV = len(CC)
def _off_line(p, q, d):
    ux, uy = q[0] - p[0], q[1] - p[1]; L_ = math.hypot(ux, uy); ux /= L_; uy /= L_
    nx_, ny_ = -uy, ux
    return (p[0] + nx_ * d, p[1] + ny_ * d), (ux, uy)
def _isect(p1, d1, p2, d2):
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-9: return p2
    t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
    return (p1[0] + d1[0] * t, p1[1] + d1[1] * t)
INNER = []
for i in range(NV):
    a, b, c = CC[i - 1], CC[i], CC[(i + 1) % NV]
    o1, d1 = _off_line(a, b, GW25); o2, d2 = _off_line(b, c, GW25)
    INNER.append(_isect(o1, d1, o2, d2))

def blok_at(x, y):
    p = SPt(x, y)
    best = min(_rooms, key=lambda r: r['poly'].distance(p))
    return best['blok']

# v29 (model Kevin): bredere eindmuurtjes = smallere loggia-opening in het gevelvlak (wereldcoordinaten)
OPEN_CLIP = {'E': ((7526, 0), (9836, 0)), 'F': ((0, 8832), (0, 11985)), 'D': ((13382, 0), (16275, 0)), 'B': ((20366, 0), (21938, 0))}
def clip_gap(p, ux, uy, a, b, lg):
    c = OPEN_CLIP.get(lg['blok'])
    if not c or lg.get('hoek'): return a, b
    s0, s1 = sorted((x - p[0]) * ux + (y - p[1]) * uy for x, y in c)
    return max(a, s0), min(b, s1)
# doorsnijdingen: loggia open tot de lucht, daklijn ligt achter de loggia (geen borstwering/balk ervoor)
def is_open(lg): return lg['blok'] in ('E', 'F') or lg.get('hoek', False)
OPENLOG = [lg for lg in LOGGIAS if is_open(lg)]
KERN_E = next(i for i in range(NV) if CC[i] == (16990, 2445) and CC[(i + 1) % NV] == (19850, 2445))
# plat-dakbeeindiging achterhoek A (kleine slaapkamer): gemetseld volume tot +9670
HBOX = SPoly([(26342, 10814), (25347, 14478), (29514, 15611), (30510, 11946)])
H_TOP = 3670
# v30 (Kevin): penant E/D (9836..WSW) in D-metselwerk tot in de topgevel; penant E/F onder de mansarde van E
ZOVR = [(SBox(9836, -500, 9990, 500), 'Z'), (SBox(-500, 8240, 500, 8834), 'K')]
MOVR = [(SBox(9836, -500, 10490, 500), 'D')]
def zovr(x, y):
    for g, zz in ZOVR:
        if g.contains(SPt(x, y)): return zz
    return None

# hwa's in een sponning in het metselwerk: (lijn, positie langs de lijn, bovenkant, naam)
HWA = [(6, (11765 - CC[6][1]) / ((CC[7][1] - CC[6][1]) / math.hypot(CC[7][0] - CC[6][0], CC[7][1] - CC[6][1])), 6850, 'A'),
       (4, 6030, 6850, 'BA')]      # v37: grens B/A aan de straat

RAAMSCHUIF = []
def edge_ops(i, lvl):
    """openingen langs contourlijn i: lijst (s0, s1, typ)"""
    p, q = CC[i], CC[(i + 1) % NV]
    L_ = math.hypot(q[0] - p[0], q[1] - p[1]); ux, uy = (q[0] - p[0]) / L_, (q[1] - p[1]) / L_; nx_, ny_ = -uy, ux
    strip = SPoly([p, q, (q[0] + nx_ * (GW25 + 80), q[1] + ny_ * (GW25 + 80)), (p[0] + nx_ * (GW25 + 80), p[1] + ny_ * (GW25 + 80))])
    ops = []
    def sproj(g):
        ss = [ (x - p[0]) * ux + (y - p[1]) * uy for x, y in (g.exterior.coords if g.geom_type == 'Polygon' else []) ]
        return (max(0, min(ss)), min(L_, max(ss))) if ss else None
    for r in _rooms:
        g = r['poly'].intersection(strip)
        if g.is_empty or g.area < 1e4: continue
        for gg in _polys(g):
            iv = sproj(gg)
            if not iv or iv[1] - iv[0] < 300: continue
            s0, s1 = iv; Lr = s1 - s0; nm = r['naam']
            if nm == 'loggia': continue
            if r['blok'] == 'C':
                continue
            if nm == 'woonkamer/keuken':
                if Lr >= 6500: ops += [((s0 + Lr * 0.27), 'G'), ((s0 + Lr * 0.73), 'G')]
                elif Lr >= 3000: ops.append((s0 + Lr / 2, 'G'))
                elif Lr >= 2100: ops.append((s0 + Lr / 2, 'G16'))
                elif Lr >= 1400: ops.append((s0 + Lr / 2, 'F'))
            elif nm == 'slaapkamer':
                if Lr >= 1500: ops.append((s0 + Lr / 2, 'R' if lvl == 0 else 'F'))
            elif nm in ('badkamer', 'toilet'):
                if Lr >= 1000: ops.append((s0 + Lr / 2, 'K'))
            elif nm == 'hal':
                vd = VOORDEUR.get(r['blok'])
                if vd and vd[0] is r and GAL25.buffer(GW25 + 100).intersects(gg):   # v38: ook A (hal achter de kopgevel)
                    ops.append((s0 + Lr / 2, 'D'))
    # kern: voordeur straat (BG), ramen 1e, achterzijde: lift (doorloop) + deur naar de galerij/achterterrein
    kst = SPoly([(KX0, KY0 - GW25 - 5), (KX1, KY0 - GW25 - 5), (KX1, KY0), (KX0, KY0)])
    if strip.intersection(kst).area > 1e5:
        cx_ = (KX0 + 18555) / 2
        ops.append(((cx_ - p[0]) * ux, 'D' if lvl == 0 else 'R'))
        ops.append((((TX0 + KX1) / 2 - p[0]) * ux, 'K'))
    kbk = SBox(KX0, KY1, KX1, KY1 + GW25 + 5)
    if strip.intersection(kbk).area > 1e5:
        for xx, t_ in ((LIFTX, 'LD'), ((18540 + KX1) / 2, 'D')):
            ops.append((abs((xx - p[0]) * ux + (KY1 + 100 - p[1]) * uy), t_))
    # v32: overrides uit de gevelschetsen + ramen aan de galerij met borstwering 850
    nops = []
    for c, typ in ops:
        pw = (p[0] + ux * c, p[1] + uy * c); uu = (ux, uy)
        hit = next((w for w in WOVR if w[0] == i and lvl in w[3] and abs(w[2] - pw[w[1]]) < 60), None)
        cs = [c]
        if hit:
            if hit[5] is None: continue
            if hit[4] is not None: cs = [(v - p[hit[1]]) / uu[hit[1]] for v in hit[4]]
            typ = hit[5]
        for c in cs:
            t_ = typ
            if t_ in ('R', 'F') and mat_at(p[0] + ux * c + nx_ * 10, p[1] + uy * c + ny_ * 10) == HG: t_ = 'RB'
            nops.append((c, t_))
    # v38 (Kevin): een binnenwand mag niet op een raam uitkomen: raam opschuiven
    wiv = []
    for w in _iw:
        if lvl == 0 and BB.buffer(-150).contains(w.centroid): continue     # wanden van B bestaan niet op de BG (bergingen)
        g = w.intersection(strip.buffer(80))
        if g.is_empty or g.area < 1e3: continue
        ss = [(x - p[0]) * ux + (y - p[1]) * uy for gg in _polys(g) for x, y in gg.exterior.coords]
        if max(ss) - min(ss) < 450: wiv.append((min(ss), max(ss)))
    if lvl == 0 and i == 9:      # v40: deur naar de bergingengang schuift mee met de gang
        nops = [((VX + GSHIFT - p[0]) / ux if (t_ == 'D' and abs(p[0] + ux * c - VX) < 500) else c, t_) for c, t_ in nops]
    M_ = 120
    out = []
    for c, t_ in nops:
        hw = WT[t_][0] / 2
        hit = [iv for iv in wiv if iv[0] - M_ < c + hw and iv[1] + M_ > c - hw]
        if hit:
            cands = []
            for iv in hit:
                cands += [iv[0] - M_ - hw, iv[1] + M_ + hw]
            ok_ = [cc for cc in cands if hw + 250 <= cc <= L_ - hw - 250 and not any(iv[0] - M_ < cc + hw and iv[1] + M_ > cc - hw for iv in wiv)]
            if ok_:
                cn = min(ok_, key=lambda cc: abs(cc - c))
                if abs(cn - c) < 1200: RAAMSCHUIF.append((i, lvl, t_, round(c), round(cn))); c = cn
        out.append((c, t_))
    return L_, (ux, uy), out

def vleugel(kp, o, ang, b0, b1, z0, z1, n0, n1, pw=60):
    # v30: draaiend deel: vleugelprofiel rondom het glasvak, voor het glas
    rbox(f'{kp}/Vleugel_L', KW, o, ang, b0, b0 + pw, n0, n1, z0, z1)
    rbox(f'{kp}/Vleugel_R', KW, o, ang, b1 - pw, b1, n0, n1, z0, z1)
    rbox(f'{kp}/Vleugel_O', KW, o, ang, b0 + pw, b1 - pw, n0, n1, z0, z0 + pw + 20)
    rbox(f'{kp}/Vleugel_B', KW, o, ang, b0 + pw, b1 - pw, n0, n1, z1 - pw, z1)

def kozijn(kp, o, ang, typ, o0, o1, s, h, z0):
    def sl(nm, m, b0, b1, d0, d1, zz0, zz1): rbox(f'{kp}/{nm}', m, o, ang, b0, b1, d0, d1, zz0, zz1)
    if typ == 'D':
        sl('Kozijn', KW, o0, o1, FR, FR + FD, z0 + h - 70, z0 + h)
        sl('Kozijn_L', KW, o0, o0 + 70, FR, FR + FD, z0, z0 + h - 70)
        sl('Kozijn_R', KW, o1 - 70, o1, FR, FR + FD, z0, z0 + h - 70)
        # v37: voordeur zwart met een verticale glasstrook aan de slotzijde
        sl('Voordeur', KW, o0 + 70, o1 - 70, FR + 10, FR + 60, z0, z0 + h - 70)
        sl('Voordeur_Glasstrook', 'Glas', o1 - 70 - 330, o1 - 70 - 150, FR, FR + 10, z0 + 300, z0 + h - 300)
        return
    if typ == 'LD':
        # v38: liftschachtdeur, RVS kozijn + 2 telescopische panelen (dicht)
        sl('Kozijn', 'Staal_RVS', o0, o1, FR, FR + FD, z0 + h - 200, z0 + h)
        sl('Kozijn_L', 'Staal_RVS', o0, o0 + 50, FR, FR + FD, z0, z0 + h - 200)
        sl('Kozijn_R', 'Staal_RVS', o1 - 50, o1, FR, FR + FD, z0, z0 + h - 200)
        m_ = (o0 + o1) / 2
        sl('Liftpaneel_1', 'Staal_RVS', o0 + 50, m_ + 20, FR + 10, FR + 40, z0, z0 + h - 200)
        sl('Liftpaneel_2', 'Staal_RVS', m_ - 20, o1 - 50, FR + 45, FR + 75, z0, z0 + h - 200)
        return
    sl('Kozijn', KW, o0, o1, FR, FR + FD, z0 + s, z0 + h)
    sl('Glas', 'Glas', o0 + 60, o1 - 60, FR - 10, FR, z0 + s + 60, z0 + h - 60)
    w = o1 - o0
    ns = 0 if w < 900 else (1 if w < 2000 else 2)
    for k in range(ns):
        m = o0 + w * (k + 1) / (ns + 1)
        sl(f'Stijl_{k}', KW, m - 35, m + 35, FR - 30, FR - 10, z0 + s + 60, z0 + h - 60)
    zr = None
    if typ != 'K':
        zr = z0 + s + 0.27 * (h - s)
        sl('Regel', KW, o0 + 60, o1 - 60, FR - 30, FR - 10, zr - 35, zr + 35)
    # v30: draaiende delen (Kevin): 1 draaikiepraam per raam, bij 3 vakken de twee buitenste
    cols = [o0 + 60] + [o0 + w * (k + 1) / (ns + 1) for k in range(ns)] + [o1 - 60]
    vz0 = (zr + 35) if zr else z0 + s + 60
    for k in ([0] if ns < 2 else [0, ns]):
        c0 = cols[k] + (35 if k else 0); c1 = cols[k + 1] - (35 if k + 1 <= ns else 0)
        vleugel(f'{kp}/Draaidelen_{k}', o, ang, c0, c1, vz0, z0 + h - 60, FR - 50, FR - 10)
    if s == 0 and z0 >= 2900 and typ in ('F', 'F95', 'G', 'G16', 'G15', 'G21', 'F12') and not any(kp.startswith(f'Kozijnen/G{e_:02d}_') for e_ in (6, 14)):   # v37: zijgevels zonder frans balkon (hoekraam E houdt het, hoort bij de voorgevel)
        sl('Frans_Balkon/Leuning', 'Staal_Antraciet', o0 + 30, o1 - 30, 30, 70, z0 + 960, z0 + 1000)
        sl('Frans_Balkon/Onderregel', 'Staal_Antraciet', o0 + 30, o1 - 30, 35, 65, z0 + 100, z0 + 130)
        n_ = max(1, int((o1 - o0 - 60) // 120))
        for j in range(1, n_):
            c = o0 + 30 + j * (o1 - o0 - 60) / n_
            sl(f'Frans_Balkon/Spijl_{j}', 'Staal_Antraciet', c - 10, c + 10, 40, 60, z0 + 130, z0 + 960)

def mat_at(x, y):
    for g, b_ in MOVR:
        if g.contains(SPt(x, y)): return MAT[b_]
    if GAL25.distance(SPt(x, y)) < 40: return HG
    return MAT[blok_at(x, y)]

def gevels(lvl):
    z = lvl * FH; zt = z + 2700; tag = LV[lvl]
    for i in range(NV):
        KR = kranges(i) if lvl == 2 else []
        inK = lambda sv: any(a <= sv <= b for a, b in KR)
        p, q = CC[i], CC[(i + 1) % NV]
        L_, (ux, uy), ops = edge_ops(i, lvl)
        nx_, ny_ = -uy, ux
        ang = math.degrees(math.atan2(uy, ux))
        # loggia-gaten in deze lijn
        gaps = []
        strip = SPoly([p, q, (q[0] + nx_ * (GW25 - 20), q[1] + ny_ * (GW25 - 20)), (p[0] + nx_ * (GW25 - 20), p[1] + ny_ * (GW25 - 20))])
        for lg in LOGGIAS:
            if is_berg(lg['blok'], lvl): continue
            g = lg['poly'].intersection(strip)
            if g.area < 1e4: continue
            ss = [(x - p[0]) * ux + (y - p[1]) * uy for gg in _polys(g) for x, y in gg.exterior.coords]
            a_, b_ = clip_gap(p, ux, uy, max(0, min(ss)), min(L_, max(ss)), lg)
            if b_ - a_ > 300: gaps.append((a_, b_, lg))
        gaps_all = list(gaps)
        opens = []
        for c, typ in ops:
            w, s, h = WT[typ]
            opens.append((c - w / 2, c + w / 2, s, min(h, 2700), typ))
        opens.sort()
        if KR:
            gaps = [g_ for g_ in gaps if not inK((g_[0] + g_[1]) / 2)]
            opens = [o_ for o_ in opens if not inK((o_[0] + o_[1]) / 2)]
        if i == KERN_E:
            # v29: kern aan de straat: volglazen pui over drie lagen aan de binnenzijde van de gevel, entree op de BG
            opens = []; gaps = [(0, L_, None)]
            kp = f'Kozijnen/Kern_Pui_{tag}'
            def kp_(nm, m, b0, b1, n0, n1, z0_, z1_): rbox(f'{kp}/{nm}', m, p, ang, b0, b1, n0, n1, z0_, z1_)
            kp_('Kader_Onder', KW, 0, L_, GW25, GW25 + 70, z, z + 60)
            kp_('Kader_Boven', KW, 0, L_, GW25, GW25 + 70, zt - 60, zt)
            kp_('Kader_L', KW, 0, 60, GW25, GW25 + 70, z, zt)
            kp_('Kader_R', KW, L_ - 60, L_, GW25, GW25 + 70, z, zt)
            dx0 = (KX0 + 18555) / 2 - 600 - p[0]; dx1 = dx0 + 1200
            for k_, (b0, b1) in enumerate([(60, L_ - 60)] if lvl else [(60, dx0), (dx1, L_ - 60)]):
                kp_(f'Glas_{k_}', 'Glas', b0, b1, GW25 + 30, GW25 + 40, z + 60, zt - 60)
            for k_, sv in enumerate((L_ / 4, L_ / 2, 3 * L_ / 4)):
                if lvl == 0 and dx0 - 60 < sv < dx1 + 60: continue
                kp_(f'Stijl_{k_}', KW, sv - 30, sv + 30, GW25, GW25 + 70, z + 60, zt - 60)
            if lvl == 0:
                kp_('Deur_Kozijn_L', KW, dx0 - 60, dx0, GW25, GW25 + 70, z, zt)
                kp_('Deur_Kozijn_R', KW, dx1, dx1 + 60, GW25, GW25 + 70, z, zt)
                kp_('Deur_Kalf', KW, dx0, dx1, GW25, GW25 + 70, z + 2300, z + 2360)
                kp_('Voordeur', 'Voordeur_Hout', dx0 + 10, dx1 - 10, GW25 + 20, GW25 + 60, z, z + 2290)
                kp_('Bovenlicht', 'Glas', dx0, dx1, GW25 + 30, GW25 + 40, z + 2360, zt - 60)
        # stukken (s0, s1, z0, z1)
        cuts = [(a, b) for a, b, *_ in gaps] + [(o0, o1) for o0, o1, *_ in opens]
        for he, HWA_S, HWA_TOP, hn_ in HWA:
            if he != i: continue
            # v34/v37 (Kevin): hwa in een sponning die de blokken los snijdt in het metselwerk
            ha, hb = HWA_S - 100, HWA_S + 100
            cuts.append((ha, hb))
            rbox(f'Casco/Gevel_{i:02d}/{tag}/Sponning_HWA_{hn_}', mat_at(p[0] + ux * HWA_S + nx_ * 10, p[1] + uy * HWA_S + ny_ * 10), p, ang, ha, hb, 100, GW25, z - 300 if lvl else z, zt)
            if lvl == 0:
                rbox(f'Casco/HWA/HWA_{hn_}_Pijp', 'Zink_Middengrijs', p, ang, HWA_S - 40, HWA_S + 40, 10, 90, -1000, HWA_TOP)
                rbox(f'Casco/HWA/HWA_{hn_}_Beugel_0', 'Zink_Middengrijs', p, ang, HWA_S - 50, HWA_S + 50, 5, 100, 1500, 1540)
                rbox(f'Casco/HWA/HWA_{hn_}_Beugel_1', 'Zink_Middengrijs', p, ang, HWA_S - 50, HWA_S + 50, 5, 100, 4500, 4540)
        cuts.sort()
        pieces = []
        cur = 0.0
        zb0 = z - 300 if lvl else z       # v29: metselwerk loopt voor de vloerrand door (geen horizontale banden)
        for a, b in cuts:
            if a > cur + 1: pieces.append((cur, a, zb0, zt))
            cur = max(cur, b)
        if cur < L_ - 1: pieces.append((cur, L_, zb0, zt))
        for o0, o1, s, h, typ in opens:
            if s > 0: pieces.append((o0, o1, zb0, z + s))
            elif lvl: pieces.append((o0, o1, zb0, z))
            if z + h < zt: pieces.append((o0, o1, z + h, zt))
        if KR:
            # stukken binnen de mansarde-zone vervallen (die doet kap25)
            NK = []; c_ = 0.0
            for a, b in KR:
                if a > c_ + 1: NK.append((c_, a))
                c_ = max(c_, b)
            if c_ < L_ - 1: NK.append((c_, L_))
            pieces = [(max(a, n0), min(b, n1), za, zb) for a, b, za, zb in pieces for n0, n1 in NK if min(b, n1) - max(a, n0) > 1]
        # materiaal per stuk: in stukken knippen op blokgrens / galerij
        def mat_s(sv):
            x, y = p[0] + ux * sv + nx_ * 10, p[1] + uy * sv + ny_ * 10
            return mat_at(x, y)
        def inner(sv):
            if sv <= 1: return INNER[i]
            if sv >= L_ - 1: return INNER[(i + 1) % NV]
            return (p[0] + ux * sv + nx_ * GW25, p[1] + uy * sv + ny_ * GW25)
        k = 0
        for a, b, za, zb in pieces:
            # knip op materiaalwissel
            marks = [a]
            prev = mat_s(a + 5)
            sv = a + 100
            while sv < b:
                m_ = mat_s(sv)
                if m_ != prev: marks.append(sv - 50); prev = m_
                sv += 100
            marks.append(b)
            for a2, b2 in zip(marks, marks[1:]):
                if b2 - a2 < 2: continue
                m_ = mat_s((a2 + b2) / 2)
                o_a = (p[0] + ux * a2, p[1] + uy * a2); o_b = (p[0] + ux * b2, p[1] + uy * b2)
                i_a, i_b = inner(a2), inner(b2)
                c4 = [o_a, o_b, i_b, i_a]
                hexa(f'Casco/Gevel_{i:02d}/{tag}/Deel_{k}', m_, [(x, y, za) for x, y in c4] + [(x, y, zb) for x, y in c4])
                k += 1
        if lvl == 2:
            # opstand boven de 2e: tot de goot van het zadeldak (+9000), dakrand plat dak (+9200) of kapkant (+9500)
            TOPZ = {'Z': z + 3000, 'P': z + 3200, 'PB': z + 3800, 'KG': z + KAP_TOP, 'H': z + H_TOP}
            rr = []
            for a, b, zz in ZR_[i]:
                if zz == 'K': continue
                cur = a
                for g0, g1, lg in sorted(gaps_all, key=lambda t: t[0]):
                    if lg is not None and not is_open(lg) and i != KERN_E: continue
                    if g1 <= cur or g0 >= b: continue
                    if g0 > cur: rr.append((cur, g0, zz))
                    cur = max(cur, g1)
                if cur < b: rr.append((cur, b, zz))
            for t_, (a, b, zz) in enumerate(rr):
                if b - a < 2: continue
                o_a = (p[0] + ux * a, p[1] + uy * a); o_b = (p[0] + ux * b, p[1] + uy * b)
                c4 = [o_a, o_b, inner(b), inner(a)]
                hexa(f'Casco/Gevel_{i:02d}/{tag}/Opstand_{t_}', mat_s((a + b) / 2), [(x, y, zt) for x, y in c4] + [(x, y, TOPZ[zz]) for x, y in c4])
        for j, (o0, o1, s, h, typ) in enumerate(opens):
            kozijn(f'Kozijnen/G{i:02d}_{tag}_{j:02d}', p, ang, typ, o0, o1, s, h, z)
        # v29: hoekloggia A: uitkragende plaat + hekwerk rondom (ook op de BG: maaiveld ca. 1,3 m lager)
        for a, b, lg in gaps_all:
            if lg is None or not lg.get('hoek'): continue
            rbox(f'Casco/Balkons/Hoek_A_{tag}/Balkonplaat', 'Vloer_Beton', p, ang, a, b, -HK_UIT, 0, z - 300, z)
            hk_ = f'Hekwerken/Hoekloggia_A_{tag}'
            for nm_, s0_, s1_, n0_, n1_ in (('V', a + 20, b - 20, -HK_UIT + 20, -HK_UIT + 60), ('L', a + 20, a + 60, -HK_UIT + 20, 0), ('R', b - 60, b - 20, -HK_UIT + 20, 0)):
                rbox(f'{hk_}/Leuning_{nm_}', 'Staal_Antraciet', p, ang, s0_, s1_, n0_, n1_, z + 960, z + 1000)
                rbox(f'{hk_}/Onderregel_{nm_}', 'Staal_Antraciet', p, ang, s0_, s1_, n0_, n1_, z + 80, z + 110)
            nsp = int((b - a - 80) // 110)
            for jj in range(1, nsp):
                sv = a + 40 + jj * (b - a - 80) / nsp
                rbox(f'{hk_}/Spijl_V{jj}', 'Staal_Antraciet', p, ang, sv - 10, sv + 10, -HK_UIT + 30, -HK_UIT + 50, z + 110, z + 960)
            for side, sv in (('L', a + 40), ('R', b - 40)):
                for jj in range(1, 8):
                    nn = -HK_UIT + 40 + jj * (HK_UIT - 40) / 8
                    rbox(f'{hk_}/Spijl_{side}{jj}', 'Staal_Antraciet', p, ang, sv - 10, sv + 10, nn - 10, nn + 10, z + 110, z + 960)
        # hekwerk voor loggia's op de 1e (v29: ook op de 2e bij de open doorsnijdingen)
        if lvl >= 1:
            for a, b, lg in [g_ for g_ in gaps_all if g_[2] is not None and not g_[2].get('hoek') and (g_ in gaps or is_open(g_[2]))]:
                if i == 4 and lg['blok'] == 'B':
                    # v32 (schets Kevin): balkonplaat 300 uit de gevel onder de loggia van B
                    rbox(f'Casco/Balkons/Loggia_B_{tag}/Balkonplaat', 'Vloer_Beton', p, ang, a, b, -300, 0, z - 300, z)
                hn = -260 if (i == 4 and lg['blok'] == 'B') else 40     # v35: B op de rand van de balkonplaat
                pa = (p[0] + ux * (a + 30) + nx_ * hn, p[1] + uy * (a + 30) + ny_ * hn)
                pb = (p[0] + ux * (b - 30) + nx_ * hn, p[1] + uy * (b - 30) + ny_ * hn)
                if hn < 0:
                    # zijkanten van de plaat terug naar de gevel
                    for sd, sv in (('L', a + 30), ('R', b - 30)):
                        hb_ = f'Hekwerken/Loggia_B_{tag}_{i}_{sd}'
                        rbox(f'{hb_}/Leuning', 'Staal_Antraciet', p, ang, sv - 25 if sd == 'R' else sv, sv if sd == 'R' else sv + 25, -285, 0, z + 950, z + 1000)
                        rbox(f'{hb_}/Onderregel', 'Staal_Antraciet', p, ang, sv - 15 if sd == 'R' else sv, sv if sd == 'R' else sv + 15, -285, 0, z + 80, z + 120)
                        rbox(f'{hb_}/Spijl_1', 'Staal_Antraciet', p, ang, sv - 20 if sd == 'R' else sv, sv if sd == 'R' else sv + 20, -150, -130, z + 120, z + 950)
                rbox(f'Hekwerken/Loggia_{lg["blok"]}_{tag}_{i}/Leuning', 'Staal_Antraciet', pa, ang, 0, b - a - 60, -25, 25, z + 950, z + 1000)
                rbox(f'Hekwerken/Loggia_{lg["blok"]}_{tag}_{i}/Onderregel', 'Staal_Antraciet', pa, ang, 0, b - a - 60, -15, 15, z + 80, z + 120)
                n_ = max(1, int((b - a - 60) // 120))
                for jj in range(1, n_):
                    sv = jj * (b - a - 60) / n_
                    rbox(f'Hekwerken/Loggia_{lg["blok"]}_{tag}_{i}/Spijl_{jj}', 'Staal_Antraciet', pa, ang, sv - 10, sv + 10, -10, 10, z + 120, z + 950)

def trim_stub(w, nb, lvl):
    # v38 (Kevin: wanden niet laten doorschieten): een haakse wand loopt alleen zo ver als er aan weerszijden
    # een ruimte ligt (overlap van de projecties), verlengd met de wanddikte voor de aansluiting op de dwarswand
    if lvl == 0 and any(r['blok'] == 'B' for r in nb): return w
    x0, y0, x1, y1 = w.bounds
    if w.area < 0.9 * (x1 - x0) * (y1 - y0): return w                  # geen rechte rechthoek: laten staan
    ax = 0 if (x1 - x0) >= (y1 - y0) else 1
    t = min(x1 - x0, y1 - y0)
    near = SBox(x0 - 200, y0 - 200, x1 + 200, y1 + 200) if False else w.buffer(200, join_style=2)
    ivs = []
    for r in _rooms + [dict(poly=mk['R']) for mk in MKS]:
        if r['poly'].distance(w) > 175: continue
        g = r['poly'].intersection(near)
        if g.is_empty: continue
        b = g.bounds
        ivs.append((b[0], b[2]) if ax == 0 else (b[1], b[3]))
    ok = []
    for a in range(len(ivs)):
        for b in range(a + 1, len(ivs)):
            lo, hi = max(ivs[a][0], ivs[b][0]), min(ivs[a][1], ivs[b][1])
            if hi - lo > 50: ok.append((lo - t - 5, hi + t + 5))
    if not ok:
        STUBLOG.append((lvl, [round(v) for v in w.bounds], 'weg')); return None
    boxes = [SBox(lo, y0 - 1, hi, y1 + 1) if ax == 0 else SBox(x0 - 1, lo, x1 + 1, hi) for lo, hi in ok]
    keep = w.intersection(SU(boxes))
    if keep.area < w.area - 3e3: STUBLOG.append((lvl, [round(v) for v in w.bounds], round((w.area - keep.area) / 1e3)))
    gs = [g for g in _polys(keep) if g.area > 2e3]
    return SU(gs) if gs else None
STUBLOG = []

def binnenwanden(lvl):
    z = lvl * FH; zt = z + 2700; tag = LV[lvl]
    cuts = [d['cut'] for d in DOORS] + [pu['cut'] for pu in PUIEN]
    if lvl == 0: cuts.append(KERNDEUR_B)
    CU = SU(cuts)
    k = 0
    for w in _iw + ([SBox(18555, TY0, TX0, TY1)] if True else []):
        nb = _neigh(w)
        bl = {r['blok'] for r in nb}
        if lvl == 0 and bl == {'B'}: k += 1; continue
        if JUNK_A.contains(w.centroid): k += 1; continue
        if 'C' not in bl:
            w = trim_stub(w, nb, lvl)
            if w is None: k += 1; continue
        if lvl == 0 and 'B' in bl and BB.buffer(-150).contains(w.centroid): k += 1; continue

        wb = bl - {'C'}
        logf = w.boundary.intersection(LOGU.buffer(90)).length / max(w.boundary.length, 1)
        if 'C' in bl: path, m = f'Casco/Trappenhuis_Wanden/W_{tag}_{k}', 'KZS_Trappenhuis'
        elif len(wb) >= 2: path, m = f'Binnenwanden/WSW_{tag}/W_{k}', 'Woningscheidend'
        elif logf > 0.4 and any(r['naam'] == 'loggia' for r in nb): path, m = f'Casco/Gevel_Loggia/{tag}_{k}', MAT[next(r['blok'] for r in nb if r['naam'] == 'loggia')]
        elif len(bl) >= 2: path, m = f'Binnenwanden/WSW_{tag}/W_{k}', 'Woningscheidend'
        else:
            b_ = next(iter(bl)) if bl else 'E'
            path, m = f'Binnenwanden/Woning_{nr_of(b_, lvl):02d}/W_{k}', 'Binnenwand'
        rest = w.difference(CU).buffer(-4, join_style=2).buffer(4, join_style=2)   # v38: reepjes naast deurgaten weg
        for j, g in enumerate(_polys(rest)):
            if g.area < 2e3 or 2 * g.area / g.length < 30: continue
            if lvl == 2:
                ext(f'{path}_{j}', m, _pl(g), z, z + 2150)
                for j2, g2 in enumerate(_polys(g.intersection(KAPIN))):
                    if g2.area > 2e3: ext(f'{path}_{j}_B{j2}', m, _pl(g2), z + 2150, zt)
            else:
                ext(f'{path}_{j}', m, _pl(g), z, zt)
        for j, g in enumerate(_polys(w.intersection(CU))):
            if g.area < 2e3 or 2 * g.area / g.length < 30: continue
            # boven deuren: latei; boven puien: geen (pui tot plafond)
            if any(pu['cut'].intersects(g) and pu['cut'].intersection(g).area > 0.5 * g.area for pu in PUIEN): continue
            ext(f'{path}_L{j}', m, _pl(g), z + 2300, zt)
        k += 1
    # deurbladen
    for n_, d in enumerate(DOORS):
        if not d['leaf']: continue
        if lvl == 0 and d['label'].startswith('B_'): continue
        (x0, y0), (x1, y1) = d['seg'].coords[0], d['seg'].coords[-1]
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
        # midden van de wand: naar de doelkant verschuiven
        cx, cy = d['cut'].centroid.x, d['cut'].centroid.y
        ux, uy = (x1 - x0) / d['seg'].length, (y1 - y0) / d['seg'].length
        nx_, ny_ = -uy, ux
        nmid = (cx - x0) * nx_ + (cy - y0) * ny_
        rbox(f'Inrichting/Binnendeuren/Deur_{tag}_{n_:02d}', 'Deur_Wit', (x0, y0), ang, 10, d['seg'].length - 10, nmid - 20, nmid + 20, z, z + 2290)
    # loggiapuien
    for n_, pu in enumerate(PUIEN):
        if is_berg(pu['blok'], lvl): continue
        (x0, y0), (x1, y1) = pu['seg'].coords[0], pu['seg'].coords[-1]
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0)); L_ = pu['seg'].length
        ux, uy = (x1 - x0) / L_, (y1 - y0) / L_; nx_, ny_ = -uy, ux
        cx, cy = pu['cut'].centroid.x, pu['cut'].centroid.y
        nmid = (cx - x0) * nx_ + (cy - y0) * ny_
        kp = f'Kozijnen/Loggia_{pu["blok"]}_{tag}'
        o = (x0, y0)
        rbox(f'{kp}/Kozijn', KW, o, ang, 0, L_, nmid - 35, nmid + 35, z, zt)
        # v30: glas aan de loggiazijde (bij A zat het aan de kamerkant: zwart vlak)
        lc = pu['log']['poly'].centroid
        sg = -1 if ((lc.x - x0) * nx_ + (lc.y - y0) * ny_) < nmid else 1
        nn = lambda d0, d1: (nmid + sg * d0, nmid + sg * d1) if sg > 0 else (nmid - d1, nmid - d0)
        rbox(f'{kp}/Glas', 'Glas', o, ang, 60, L_ - 60, *nn(35, 45), z + 60, zt - 60)
        nv = max(1, round(L_ / 900))
        for j in range(1, nv):
            m = L_ * j / nv
            rbox(f'{kp}/Stijl_{j}', KW, o, ang, m - 35, m + 35, *nn(45, 65), z + 60, zt - 60)
        # v30: draaiende balkondeur in het middelste vak (zichtbaar in de loggia-opening, niet achter een penant)
        kd = nv // 2
        vleugel(f'{kp}/Balkondeur', o, ang, (60 if kd == 0 else L_ * kd / nv + 35), (L_ - 60 if kd == nv - 1 else L_ * (kd + 1) / nv - 35), z + 60, zt - 60, *nn(45, 85))

def ruimtes(lvl):
    z = lvl * FH
    for b_, rs in ROOMS_BY.items():
        if b_ == 'C':
            for r in rs:
                room(f'{lvl}.{"L" if r["naam"] == "lift" else "T"}', r['naam'], _pl(r['poly']), z)
            continue
        if is_berg(b_, lvl): continue
        nr = nr_of(b_, lvl)
        rs2 = sorted(rs, key=lambda r: (r['naam'] != 'woonkamer/keuken', r['naam'] == 'loggia', -r['poly'].area))
        for k, r in enumerate(rs2):
            room(f'{nr:02d}.{k + 1}', r['naam'], _pl(r['poly']), z)

def _rect_frame(poly):
    mr = poly.minimum_rotated_rectangle
    cs = list(mr.exterior.coords)[:4]
    return cs

def inrichting(lvl):
    z = lvl * FH
    dpts = [d['cut'].centroid for d in DOORS]
    for b_, rs in ROOMS_BY.items():
        if b_ == 'C' or is_berg(b_, lvl): continue
        base = f'Inrichting/Woning_{nr_of(b_, lvl):02d}'
        for r in rs:
            x0, y0, x1, y1 = r['poly'].bounds
            dp = min(dpts, key=lambda p: p.distance(r['poly'])) if dpts else SPt(x0, y0)
            far = max([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], key=lambda c: SPt(c).distance(dp))
            fx, fy = far
            sx = 1 if fx == x0 else -1; sy = 1 if fy == y0 else -1
            if r['naam'] == 'badkamer':
                box(f'{base}/Sanitair/Douchebak', 'Sanitair_Wit', fx, fy, z, fx + sx * 900, fy + sy * 900, z + 40)
                # toilet en wastafel langs de lange wand vanaf de douche
                if (x1 - x0) >= (y1 - y0):
                    tx = fx + sx * 1100
                    box(f'{base}/Sanitair/Toiletpot', 'Sanitair_Wit', tx, fy, z, tx + sx * 380, fy + sy * 600, z + 400)
                    wx = fx + sx * 1650
                    if abs(wx + sx * 600 - fx) < (x1 - x0) - 200:
                        box(f'{base}/Sanitair/Wastafel', 'Sanitair_Wit', wx, fy, z + 780, wx + sx * 600, fy + sy * 450, z + 900)
                else:
                    ty = fy + sy * 1100
                    box(f'{base}/Sanitair/Toiletpot', 'Sanitair_Wit', fx, ty, z, fx + sx * 600, ty + sy * 380, z + 400)
                    wy = fy + sy * 1650
                    if abs(wy + sy * 600 - fy) < (y1 - y0) - 200:
                        box(f'{base}/Sanitair/Wastafel', 'Sanitair_Wit', fx, wy, z + 780, fx + sx * 450, wy + sy * 600, z + 900)
            elif r['naam'] == 'toilet':
                if (x1 - x0) >= (y1 - y0):
                    cy_ = (y0 + y1) / 2
                    box(f'{base}/Sanitair/Toiletpot', 'Sanitair_Wit', fx, cy_ - 190, z, fx + sx * 600, cy_ + 190, z + 400)
                else:
                    cx_ = (x0 + x1) / 2
                    box(f'{base}/Sanitair/Toiletpot', 'Sanitair_Wit', cx_ - 190, fy, z, cx_ + 190, fy + sy * 600, z + 400)
            elif r['naam'] == 'woonkamer/keuken':
                # keuken langs de langste binnenwand van de woonkamer
                cs = list(SOrient(r['poly'], 1).exterior.coords)
                best = None
                for a_, b_2 in zip(cs, cs[1:]):
                    L_ = math.hypot(b_2[0] - a_[0], b_2[1] - a_[1])
                    if L_ < 2000: continue
                    mx, my = (a_[0] + b_2[0]) / 2, (a_[1] + b_2[1]) / 2
                    ux, uy = (b_2[0] - a_[0]) / L_, (b_2[1] - a_[1]) / L_
                    # buitenkant van de ruimte = rechts (ruimte tegen de klok in)
                    po = SPt(mx + uy * 200, my - ux * 200)
                    if BANDE.contains(po) or LOGU.buffer(150).contains(po) or not C25.contains(po): continue
                    # v38 (Kevin): keuken niet voor deuren: vrije stukken van de wand tussen de deuren
                    bl_ = []
                    for d in DOORS + PUIEN:
                        if SLine([a_, b_2]).distance(d['cut']) > 150: continue
                        ss = [(x - a_[0]) * ux + (y - a_[1]) * uy for x, y in d['cut'].exterior.coords]
                        bl_.append((min(ss) - 100, max(ss) + 100))
                    free, cur = [], 200
                    for lo, hi in sorted(bl_):
                        if lo > cur: free.append((cur, min(lo, L_ - 200)))
                        cur = max(cur, hi)
                    if cur < L_ - 200: free.append((cur, L_ - 200))
                    free = [f for f in free if f[1] - f[0] >= 1800]
                    if not free: continue
                    f0, f1 = max(free, key=lambda f: f[1] - f[0])
                    if best is None or f1 - f0 > best[0]: best = (f1 - f0, a_, b_2, f0, f1)
                if best:
                    L_, a_, b_2, f0, f1 = best
                    ang = math.degrees(math.atan2(b_2[1] - a_[1], b_2[0] - a_[0]))
                    kl = min(3000, f1 - f0)
                    rbox(f'{base}/Keuken/Onderkasten', 'Keuken_Wit', a_, ang, f0, f0 + kl, 0, 600, z, z + 900)
                else:
                    print('GEEN KEUKEN', r['blok'], lvl)

# ---------------- kern: trap, vloeren
def kern_trap(z, tag):
    flight(f'Trappenhuis/Trap_{tag}/Trap_Arm1', TY0, +1, NTR, z, RTR, TX0, KX1)

def vloeren(lvl):
    z = lvl * FH; tag = LV.get(lvl, 'Kelder')
    poly = C25.buffer(-30, join_style=2) if lvl == 0 else C25.difference(VOID).buffer(-30, join_style=2)
    for j, g in enumerate(_polys(poly)):
        ext(f'Casco/Vloeren/Vloer_{tag}' + (f'_{j}' if j else ''), 'Vloer_Beton', _pl(g), z - 300, z)

# ---------------- v25: 2e verdieping onder een rondlopende mansardekap (stille kap, als E/AB in v24) ----------------
KAP_HELLING = 75
KAP_T = 300 / math.sin(math.radians(KAP_HELLING))
KAP_TAN = math.tan(math.radians(KAP_HELLING))
KAP_TOP = 3500       # schild tot 3500 boven de vloer van de 2e (+9500), plat dak +9000
KAP_VOET = 850       # dakrand 850 boven de vloer van de 2e

def kap_seg(i, PL):
    (ax, ay), (bx, by) = PL[i], PL[i + 1]
    L = math.hypot(bx - ax, by - ay); u = ((bx - ax) / L, (by - ay) / L)
    return (ax, ay), u, (-u[1], u[0]), L

def kap_pt(i, s, n, z, PL):
    A, u, nv, L = kap_seg(i, PL)
    j = None
    if s <= 0.01 and i > 0: j = i - 1
    if s >= L - 0.01 and i < len(PL) - 2: j = i + 1
    if j is not None:
        V = A if s <= 0.01 else (A[0] + u[0] * L, A[1] + u[1] * L)
        n2 = kap_seg(j, PL)[2]; k = n / (1 + nv[0] * n2[0] + nv[1] * n2[1])
        return (V[0] + k * (nv[0] + n2[0]), V[1] + k * (nv[1] + n2[1]), z)
    return (A[0] + u[0] * s + nv[0] * n, A[1] + u[1] * s + nv[1] * n, z)

def kap_vol(path, mat, i, s0, s1, quad, PL):
    c = [kap_pt(i, s0, n, z, PL) for n, z in quad] + [kap_pt(i, s1, n, z, PL) for n, z in quad]
    solid(path, mat, c, [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]])

def kap_poly(path, mat, i, s0, s1, poly, PL):
    N = len(poly)
    c = [kap_pt(i, s0, n, z, PL) for n, z in poly] + [kap_pt(i, s1, n, z, PL) for n, z in poly]
    f = [list(range(N)), list(range(2 * N - 1, N - 1, -1))] + [[k, N + k, N + (k + 1) % N, (k + 1) % N] for k in range(N)]
    solid(path, mat, c, f)

def kap_out(z, z0):
    return (z - z0) / KAP_TAN

# galerijgevels blijven recht opgaand; alle andere contourlijnen krijgen op de 2e de kap
GALE = [GAL25.distance(SLine([CC[i], CC[(i + 1) % NV]]).interpolate(0.5, normalized=True)) < 400 for i in range(NV)]
RUNS = []
_st = next(i for i in range(NV) if GALE[i])
_cur = []
for k_ in range(1, NV + 1):
    i_ = (_st + k_) % NV
    if GALE[i_]:
        if _cur: RUNS.append(_cur); _cur = []
    else: _cur.append(i_)
if _cur: RUNS.append(_cur)
# v27: alleen de hoekblokken E en A onder een mansarde; D en F doorgemetseld met zadeldak + topgevel,
# B en kern doorgemetseld met plat dak en gemetselde dakrand (oude opzet v24, opgeknipt per volume)
KAPB = ('E', 'A')
F_ZY = 12150                      # F: zadeldak over het deel achter de galerijlijn (y > 12150)
D_X0, D_X1 = 9836, 16990          # D: zadeldak tussen WSW E/D en de kern
def zone_at(i, sv):
    p, q = CC[i], CC[(i + 1) % NV]
    L_ = math.hypot(q[0] - p[0], q[1] - p[1]); ux, uy = (q[0] - p[0]) / L_, (q[1] - p[1]) / L_
    nx_, ny_ = -uy, ux
    ex, ey = p[0] + ux * sv + nx_ * 10, p[1] + uy * sv + ny_ * 10
    if HBOX.contains(SPt(ex, ey)): return 'H'
    zo = zovr(ex, ey)
    if zo: return zo
    if ex < 9200 and ey > F_ZY - 50: return 'Z'
    b = blok_at(p[0] + ux * sv + nx_ * 600, p[1] + uy * sv + ny_ * 600)
    if b in KAPB: return 'K' if not GALE[i] else ('KG' if b == 'A' else 'P')
    if b == 'D': return 'Z'
    if b == 'B' and not GALE[i]: return 'PB'          # v30: dakrand plat dak B 600 hoger (niet aan de galerijzijde)
    return 'P'
def zranges(i):
    p, q = CC[i], CC[(i + 1) % NV]
    L_ = math.hypot(q[0] - p[0], q[1] - p[1])
    out = []; prev = zone_at(i, 5); s0 = 0.0; sv = 100
    while sv < L_:
        zz = zone_at(i, sv)
        if zz != prev:
            lo, hi = sv - 100, sv            # v30: grens nauwkeurig (op 1 mm) bepalen
            while hi - lo > 1:
                mid = (lo + hi) / 2
                if zone_at(i, mid) == prev: lo = mid
                else: hi = mid
            sb = round(hi)
            out.append((s0, sb, prev)); s0 = sb; prev = zz
        sv += 100
    out.append((s0, L_, prev))
    return out
ZR_ = {i_: zranges(i_) for i_ in range(NV)}
def kranges(i): return [(a, b) for a, b, zz in ZR_[i] if zz == 'K']
# binnenwanden op de 2e: boven 2150 niet door het schild steken (alleen waar de mansarde zit)
_strips = []
for i_ in range(NV):
    if GALE[i_]: continue
    p_, q_ = CC[i_], CC[(i_ + 1) % NV]
    L0 = math.hypot(q_[0] - p_[0], q_[1] - p_[1]); ux0, uy0 = (q_[0] - p_[0]) / L0, (q_[1] - p_[1]) / L0; nx0, ny0 = -uy0, ux0
    for a_, b_ in kranges(i_):
        pa = (p_[0] + ux0 * a_, p_[1] + uy0 * a_); pb = (p_[0] + ux0 * b_, p_[1] + uy0 * b_)
        _strips.append(SPoly([pa, pb, (pb[0] + nx0 * 840, pb[1] + ny0 * 840), (pa[0] + nx0 * 840, pa[1] + ny0 * 840)]).buffer(1))
KAPIN = C25.difference(SU(_strips))

def kap25(z):
    tag = '2e'
    zt = z + 3000
    ZB = z + KAP_VOET
    ZS, ZH, ZR = ZB + 150, z + 2550, z + 2800
    ZK = z + KAP_TOP
    DF = kap_out(ZS, ZB)
    band = lambda za, zb: [(kap_out(za, ZB), za), (kap_out(za, ZB) + KAP_T, za), (kap_out(zb, ZB) + KAP_T, zb), (kap_out(zb, ZB), zb)]
    for ri, run in enumerate(RUNS):
        PL = [CC[i] for i in run] + [CC[(run[-1] + 1) % NV]]
        for j, i in enumerate(run):
            A, u, nv, L = kap_seg(j, PL)
            p = CC[i]
            L_, (ux, uy), ops = edge_ops(i, 2)
            KR = kranges(i)
            if not KR: continue
            inK = lambda sv: any(a_ <= sv <= b_ for a_, b_ in KR)
            strip = SPoly([p, (p[0] + ux * L, p[1] + uy * L), (p[0] + ux * L + nv[0] * (GW25 - 20), p[1] + uy * L + nv[1] * (GW25 - 20)), (p[0] + nv[0] * (GW25 - 20), p[1] + nv[1] * (GW25 - 20))])
            gaps = []
            for lg in LOGGIAS:
                g = lg['poly'].intersection(strip)
                if g.area < 1e4: continue
                ss = [(x - p[0]) * ux + (y - p[1]) * uy for gg in _polys(g) for x, y in gg.exterior.coords]
                a_, b_ = clip_gap(p, ux, uy, max(0, min(ss)), min(L, max(ss)), lg)
                if b_ - a_ > 300: gaps.append((a_, b_, 'lg', lg))
            dks = []
            for c, typ in ops:
                if typ == 'D': continue
                w = min(WT[typ][0], 1400)
                a, b = c - w / 2 - 100, c + w / 2 + 100
                if a < 250 or b > L - 250: continue
                if any(a < g1 + 150 and b > g0 - 150 for g0, g1, *_ in gaps + dks): continue
                dks.append((a, b, 'dk', w))
            gaps_raw = list(gaps)
            gaps = [g_ for g_ in gaps if inK((g_[0] + g_[1]) / 2)]
            dks = [d_ for d_ in dks if any(a_ + (300 if a_ > 1 else 0) <= d_[0] and d_[1] <= b_ - (300 if b_ < L - 1 else 0) for a_, b_ in KR)]
            cuts = sorted(gaps + dks, key=lambda t: t[0])
            k = 0
            base = f'Dak/Kap_{ri}'
            # v25b: hoekblokken A en E strak: pan in gevelkleur, verholen goot, kaderdakkapellen
            def hk(sv):
                if zovr(p[0] + ux * sv + nv[0] * 10, p[1] + uy * sv + nv[1] * 10) == 'K': return True
                return blok_at(p[0] + ux * sv + nv[0] * 600, p[1] + uy * sv + nv[1] * 600) in ('A', 'E')
            def pan(sv):
                return 'Dakpan_Antraciet'          # v29: ook E en A antraciet (keuze Kevin)
            def dakvlak(s0, s1, quad):
                nonlocal k
                marks = [s0]; prev = pan(s0 + 5); sv = s0 + 100
                while sv < s1:
                    m2 = pan(sv)
                    if m2 != prev: marks.append(sv - 50); prev = m2
                    sv += 100
                marks.append(s1)
                for b0, b1 in zip(marks, marks[1:]):
                    if b1 - b0 < 2: continue
                    kap_vol(f'{base}/Dakvlak_{j}_{k}', pan((b0 + b1) / 2), j, b0, b1, quad, PL); k += 1
            for r0, r1 in KR:
                cur = r0
                for a, b, kind, extra in [c_ for c_ in cuts if r0 <= (c_[0] + c_[1]) / 2 <= r1]:
                    if a > cur + 1:
                        dakvlak(cur, a, band(ZB, ZK))
                    if kind == 'dk' and hk((a + b) / 2):
                        # v28: doorschietende dakkapel: kader van de vloer door de goot heen tot ca. +9300,
                        # zinken wangen in het dakvlak, glazen frans balkon (voorbeeld Kevin)
                        ZT = z + 2895                       # v29: lager (Kevin): dakje tot +9000, gelijk met het platte dak
                        F0 = DF - 150                       # voorvlak kader (steekt voor de gevel uit)
                        ins = lambda zz: kap_out(zz, ZB) + KAP_T
                        dakvlak(a, b, band(ZT + 105, ZK))
                        dk = f'{base}/Dakkapel_{j}_{k}'
                        kap_poly(f'{dk}/Kader_L', KW, j, a, a + 90, [(F0, z), (F0 + 90, z), (F0 + 90, ZT), (F0, ZT)], PL)
                        kap_poly(f'{dk}/Kader_R', KW, j, b - 90, b, [(F0, z), (F0 + 90, z), (F0 + 90, ZT), (F0, ZT)], PL)
                        kap_poly(f'{dk}/Kader_Boven', KW, j, a + 90, b - 90, [(F0, ZT - 90), (F0 + 90, ZT - 90), (F0 + 90, ZT), (F0, ZT)], PL)
                        kap_poly(f'{dk}/Kader_Onder', KW, j, a + 90, b - 90, [(F0, z), (F0 + 90, z), (F0 + 90, z + 60), (F0, z + 60)], PL)
                        # dagkanten: binnen de borstwering metselwerk, daarboven zinken wangen tot het dakvlak
                        mb = MAT[blok_at(p[0] + ux * (a + b) / 2 + nv[0] * 600, p[1] + uy * (a + b) / 2 + nv[1] * 600)]
                        for nm_, s0_, s1_ in (('L', a, a + 90), ('R', b - 90, b)):
                            kap_poly(f'{dk}/Wang_{nm_}', 'Zink_Middengrijs', j, s0_, s1_, [(F0 + 90, ZB), (ins(ZB), ZB), (ins(ZT), ZT), (F0 + 90, ZT)], PL)
                        kap_poly(f'{dk}/Dak', 'Zink_Middengrijs', j, a - 40, b + 40, [(F0 - 40, ZT), (ins(ZT + 105), ZT), (ins(ZT + 105), ZT + 105), (F0 - 40, ZT + 105)], PL)
                        kap_poly(f'Casco/Gevel_Kap_Borstwering/2e/Band_Dakkapel_{i}_{k}', MAT[blok_at(p[0] + ux * (a + b) / 2 + nv[0] * 600, p[1] + uy * (a + b) / 2 + nv[1] * 600)], j, a, b, [(0, z - 300), (350, z - 300), (350, z), (0, z)], PL)
                        kp = f'Kozijnen/K{i:02d}_2e_Dakkapel_{k}'
                        kap_poly(f'{kp}/Glas', 'Glas', j, a + 90, b - 90, [(F0 + 60, z + 60), (F0 + 70, z + 60), (F0 + 70, ZT - 90), (F0 + 60, ZT - 90)], PL)
                        kap_poly(f'{kp}/Tussenregel', KW, j, a + 90, b - 90, [(F0 + 10, ZB), (F0 + 80, ZB), (F0 + 80, ZB + 80), (F0 + 10, ZB + 80)], PL)
                        if b - a > 1300:
                            kap_poly(f'{kp}/Stijl', KW, j, (a + b) / 2 - 30, (a + b) / 2 + 30, [(F0 + 10, z + 60), (F0 + 80, z + 60), (F0 + 80, ZT - 90), (F0 + 10, ZT - 90)], PL)
                        # v30: draaiend deel boven de tussenregel (linker vak)
                        v0, v1 = a + 90, ((a + b) / 2 - 30) if b - a > 1300 else b - 90
                        vz0, vz1 = ZB + 80, ZT - 90
                        rect_ = lambda za, zb_: [(F0 + 15, za), (F0 + 58, za), (F0 + 58, zb_), (F0 + 15, zb_)]
                        kap_poly(f'{kp}/Draaidelen/Vleugel_L', KW, j, v0, v0 + 60, rect_(vz0, vz1), PL)
                        kap_poly(f'{kp}/Draaidelen/Vleugel_R', KW, j, v1 - 60, v1, rect_(vz0, vz1), PL)
                        kap_poly(f'{kp}/Draaidelen/Vleugel_O', KW, j, v0 + 60, v1 - 60, rect_(vz0, vz0 + 80), PL)
                        kap_poly(f'{kp}/Draaidelen/Vleugel_B', KW, j, v0 + 60, v1 - 60, rect_(vz1 - 60, vz1), PL)
                        # frans balkon: gelaagd glas voor het kader, bovenkant 1000 boven de vloer
                        hb = f'Hekwerken/Dakkapel_{i}_{k}'
                        kap_poly(f'{kp}/Valbeveiliging_Glas', 'Glas', j, a + 120, b - 120, [(F0 - 60, z + 100), (F0 - 45, z + 100), (F0 - 45, z + 1000), (F0 - 60, z + 1000)], PL)
                        kap_poly(f'{hb}/Leuning', 'Staal_Antraciet', j, a + 100, b - 100, [(F0 - 70, z + 1000), (F0 - 35, z + 1000), (F0 - 35, z + 1040), (F0 - 70, z + 1040)], PL)
                        k += 1
                    elif kind == 'dk':
                        dakvlak(a, b, band(ZB, ZS))
                        dakvlak(a, b, band(ZR, ZK))
                        dk = f'{base}/Dakkapel_{j}_{k}'
                        wang = [(DF, ZS), (kap_out(ZS, ZB) + KAP_T, ZS), (kap_out(ZR, ZB) + KAP_T, ZR), (DF, ZR)]
                        kap_vol(f'{dk}/Wang_L', 'Zink_Middengrijs', j, a, a + 100, wang, PL)
                        kap_vol(f'{dk}/Wang_R', 'Zink_Middengrijs', j, b - 100, b, wang, PL)
                        kap_vol(f'{dk}/Boeiboord', 'Zink_Middengrijs', j, a + 100, b - 100, [(DF, ZH), (DF + 100, ZH), (DF + 100, ZR), (DF, ZR)], PL)
                        kap_vol(f'{dk}/Dak', 'Zink_Middengrijs', j, a - 50, b + 50, [(DF - 80, ZR), (kap_out(ZR, ZB) + KAP_T, ZR), (kap_out(ZR, ZB) + KAP_T, ZR + 120), (DF - 80, ZR + 120)], PL)
                        kp = f'Kozijnen/K{i:02d}_2e_Dakkapel_{k}'
                        kap_vol(f'{kp}/Kozijn', KW, j, a + 100, b - 100, [(DF + 20, ZS), (DF + 90, ZS), (DF + 90, ZH), (DF + 20, ZH)], PL)
                        kap_vol(f'{kp}/Glas', 'Glas', j, a + 160, b - 160, [(DF + 10, ZS + 60), (DF + 20, ZS + 60), (DF + 20, ZH - 60), (DF + 10, ZH - 60)], PL)
                    elif extra.get('hoek'):
                        # v30: hoekloggia A op de 2e als dakkapel uit de doorlopende mansarde (kader door de goot, zinken wangen)
                        ZT = z + 2895
                        F0 = DF - 150
                        ins = lambda zz: kap_out(zz, ZB) + KAP_T
                        dakvlak(a, b, band(ZT + 105, ZK))
                        dk = f'{base}/Dakloggia_{j}_{k}'
                        kap_poly(f'{dk}/Kader_L', KW, j, a, a + 90, [(F0, z), (F0 + 90, z), (F0 + 90, ZT), (F0, ZT)], PL)
                        kap_poly(f'{dk}/Kader_R', KW, j, b - 90, b, [(F0, z), (F0 + 90, z), (F0 + 90, ZT), (F0, ZT)], PL)
                        kap_poly(f'{dk}/Kader_Boven', KW, j, a + 90, b - 90, [(F0, ZT - 90), (F0 + 90, ZT - 90), (F0 + 90, ZT), (F0, ZT)], PL)
                        for nm_, s0_, s1_ in (('L', a, a + 90), ('R', b - 90, b)):
                            kap_poly(f'{dk}/Wang_{nm_}', 'Zink_Middengrijs', j, s0_, s1_, [(F0 + 90, ZB), (ins(ZB), ZB), (ins(ZT), ZT), (F0 + 90, ZT)], PL)
                        kap_poly(f'{dk}/Dak', 'Zink_Middengrijs', j, a - 40, b + 40, [(F0 - 40, ZT), (ins(ZT + 105), ZT), (ins(ZT + 105), ZT + 105), (F0 - 40, ZT + 105)], PL)
                        k += 1
                    elif is_open(extra):
                        # v29: doorsnijding: kap houdt op aan weerszijden, wangen in pannen tot achter in de loggia
                        dep = max(((x - p[0]) * nv[0] + (y - p[1]) * nv[1]) for x, y in extra['poly'].exterior.coords)
                        dep = max(1300, min(dep, 2600))
                        insk = lambda zz: kap_out(zz, ZB) + KAP_T
                        for nm_, s0_, s1_ in (('L', a - 250, a), ('R', b, b + 250)):
                            if s0_ < r0 - 1 or s1_ > r1 + 1: continue
                            kap_vol(f'Dak/Wang_Loggia/Wang_{i}_{k}_{nm_}', 'Dakpan_Antraciet', j, s0_, s1_, [(insk(ZB), ZB), (dep, ZB), (dep, ZK), (insk(ZK), ZK)], PL)
                        k += 1
                    else:
                        # dakloggia: schild boven de opening, gemetselde borstwering 1000
                        a2, b2 = max(a, cur), b
                        dakvlak(a2, b2, band(ZR, ZK))
                        m_ = MAT[extra['blok']]
                        kap_vol(f'Casco/Gevel_Kap_Loggia/2e/Borstwering_{i}_{k}', m_, j, a2, b2, [(0, z), (300, z), (300, z + 1000), (0, z + 1000)], PL)
                        if not hk((a2 + b2) / 2):
                            kap_vol(f'Casco/Gevel_Kap_Loggia_Metselwerk/2e/Rollaag_{i}_{k}', m_ + '_Staand', j, a2, b2, [(-10, z + 790), (0, z + 790), (0, z + 1000), (-10, z + 1000)], PL)
                    cur = max(cur, b)
                if cur < r1 - 1:
                    dakvlak(cur, r1, band(ZB, ZK))
            # kopse kant van de mansarde waar hij midden op een gevel ophoudt (naast een doorgemetseld volume)
            for r0, r1 in KR:
                for sb, sa in ((r0, r0 + 250), (r1 - 250, r1)):
                    if (sb == r0 and r0 > 1) or (sa == r1 and r1 < L - 1):
                        # v30: geen kop in een open loggia (E/D: penant D loopt door tot in de topgevel)
                        if any(g0 - 1 < sb and sa < g1 + 1 for g0, g1, *_ in gaps): continue
                        if any(g1 >= sa - 1 and g0 <= sb + 1 for g0, g1, *_ in gaps): continue
                        nb = [g_ for g_ in gaps_raw if is_open(g_[3]) and (abs(g_[1] - sb) < 300 if sb == r0 else abs(g_[0] - sa) < 300)]
                        if nb:
                            # v30 (Kevin): kap strak afgesneden naast de loggia: kantpan + metselwerk wang
                            lgn = nb[0][3]
                            dep = max(((x - p[0]) * nv[0] + (y - p[1]) * nv[1]) for x, y in lgn['poly'].exterior.coords)
                            dep = max(1300, min(dep, 2600))
                            insk = lambda zz: kap_out(zz, ZB) + KAP_T
                            e0, e1 = (r0, r0 + 250) if sb == r0 else (r1 - 250, r1)
                            mw = mat_at(p[0] + ux * (e0 + e1) / 2 + nv[0] * 10, p[1] + uy * (e0 + e1) / 2 + nv[1] * 10)
                            kap_vol(f'Casco/Gevel_Kap_Kop/2e/Wang_{i}_{int(e0)}', mw, j, e0, e1, [(insk(ZB), ZB), (dep, ZB), (dep, ZK), (insk(ZK), ZK)], PL)
                            k0, k1 = (r0, r0 + 60) if sb == r0 else (r1 - 60, r1)
                            kap_vol(f'Dak/Kantpan/Kantpan_{i}_{int(k0)}', 'Dakpan_Antraciet', j, k0, k1, [(kap_out(ZB, ZB) - 40, ZB), (insk(ZB), ZB), (insk(ZK), ZK), (kap_out(ZK, ZB) - 40, ZK)], PL)
                            continue
                        mb = MAT[blok_at(p[0] + ux * (sb + sa) / 2 + nv[0] * 600, p[1] + uy * (sb + sa) / 2 + nv[1] * 600)]
                        kap_vol(f'Casco/Gevel_Kap_Kop/2e/Kop_{i}_{int(sb)}', mb, j, sb, sa, [(0, ZB), (1300, ZB), (1300, ZK), (kap_out(ZK, ZB), ZK)], PL)
            # borstwering tot de dakrand (materiaal van de gevel eronder), rollaag, zinken goot
            segs = []
            for r0, r1 in KR:
                cur = r0
                for a, b, kind, extra in sorted(gaps + [d_ for d_ in dks if hk((d_[0] + d_[1]) / 2)], key=lambda t: t[0]):
                    if not (r0 <= (a + b) / 2 <= r1): continue
                    if a > cur + 1: segs.append((cur, a))
                    cur = max(cur, b)
                if cur < r1 - 1: segs.append((cur, r1))
            for q_, (s0, s1) in enumerate(segs):
                marks = [s0]; prev = None; sv = s0 + 50
                def ms(sv_): return mat_at(p[0] + ux * sv_ + nv[0] * 10, p[1] + uy * sv_ + nv[1] * 10)
                prev = ms(s0 + 5)
                while sv < s1:
                    m2 = ms(sv)
                    if m2 != prev: marks.append(sv - 25); prev = m2
                    sv += 50
                marks.append(s1)
                for t_, (b0, b1) in enumerate(zip(marks, marks[1:])):
                    if b1 - b0 < 2: continue
                    m_ = ms((b0 + b1) / 2)
                    kap_vol(f'Casco/Gevel_Kap_Borstwering/2e/Deel_{i}_{q_}_{t_}', m_, j, b0, b1, [(0, z - 300), (350, z - 300), (350, ZB), (0, ZB)], PL)
                    if m_.startswith('MW') and not hk((b0 + b1) / 2):
                        kap_vol(f'Casco/Gevel_Kap_Borstwering_Metselwerk/2e/Rollaag_{i}_{q_}_{t_}', m_ + '_Staand', j, b0, b1, [(-10, ZB - 210), (0, ZB - 210), (0, ZB), (-10, ZB)], PL)
                # zinken goot alleen buiten de hoekblokken (daar verholen goot)
                gm = [s0]; prev = hk(s0 + 5); sv = s0 + 100
                while sv < s1:
                    h2 = hk(sv)
                    if h2 != prev: gm.append(sv - 50); prev = h2
                    sv += 100
                gm.append(s1)
                for t_, (b0, b1) in enumerate(zip(gm, gm[1:])):
                    if b1 - b0 > 2 and not hk((b0 + b1) / 2):
                        kap_vol(f'{base}/Goot_{j}_{q_}_{t_}', 'Zink_Middengrijs', j, b0, b1, [(-150, ZB), (150, ZB), (150, ZB + 150), (-150, ZB + 150)], PL)
    # plat dak achter de kap (+9000)
    # v30: dakvloer niet door het kapvlak: langs de mansarde 700 terug (binnen het dakpakket)
    _ks = []
    for i_ in range(NV):
        p_, q_ = CC[i_], CC[(i_ + 1) % NV]
        L0 = math.hypot(q_[0] - p_[0], q_[1] - p_[1]); ux0, uy0 = (q_[0] - p_[0]) / L0, (q_[1] - p_[1]) / L0; nx0, ny0 = -uy0, ux0
        for a_, b_ in kranges(i_):
            pa = (p_[0] + ux0 * a_, p_[1] + uy0 * a_); pb = (p_[0] + ux0 * b_, p_[1] + uy0 * b_)
            _ks.append(SPoly([pa, pb, (pb[0] + nx0 * 700, pb[1] + ny0 * 700), (pa[0] + nx0 * 700, pa[1] + ny0 * 700)]).buffer(1, join_style=2))
    PLAT = C25.buffer(-400, join_style=2).difference(SU(_ks)).difference(SU([lg['poly'].buffer(30, join_style=2) for lg in OPENLOG if not lg.get('hoek')]))
    for n_, g in enumerate(_polys(PLAT)):
        if g.area < 1e4: continue
        ext(f'Dak/Plat/Dakvlak_Plat_{n_}', 'Dak_Plat', _pl(g), zt - 300, zt)
    # v29: achterhoek A: gemetseld volume met plat dak tot +9670 (dakrand rondom, binnenzijde boven het platte dak)
    HV = HBOX.intersection(C25)
    ring = HV.difference(HV.buffer(-GW25, join_style=2))
    inner_ring = ring.difference(C25.buffer(-GW25, join_style=2).boundary.buffer(0)).difference(SU([SPoly([CC[i], CC[(i + 1) % NV], INNER[(i + 1) % NV], INNER[i]]) for i in range(NV)]).buffer(1))
    for n_, g in enumerate(_polys(inner_ring)):
        if g.area > 1e4: ext(f'Casco/Volume_A_Hoek/Dakrand_{n_}', MAT['A'], _pl(g), zt - 300, z + H_TOP)
    for n_, g in enumerate(_polys(HV.buffer(-GW25, join_style=2))):
        ext(f'Dak/Plat_A_Hoek/Dakvlak_{n_}', 'Dak_Plat', _pl(g), z + H_TOP - 300, z + H_TOP - 100)

# ---------------- v27: zadeldaken op D (topgevel naar het Kerkplein) en F (topgevel naar de zijstraat)
ZD_SLOPE = math.tan(math.radians(25.5))     # helling als v24 (D: goot +9000, nok ca. +10,7 m)
ZD_T = 300                                  # dakpakket (verticaal)
def _ylin(p, q, x): return p[1] + (x - p[0]) * (q[1] - p[1]) / (q[0] - p[0])
def _xlin(p, q, y): return p[0] + (y - p[1]) * (q[0] - p[0]) / (q[1] - p[1])
def _slab(path, mat, bot):
    hexa(path, mat, [(x, y, zz) for x, y, zz in bot] + [(x, y, zz + ZD_T) for x, y, zz in bot])
def _gable(path, mat, o0, o1, apex_o, i0, i1, apex_i):
    solid(path, mat, [o0, o1, apex_o, i0, i1, apex_i], [[0, 2, 1], [3, 4, 5], [0, 1, 4, 3], [1, 2, 5, 4], [2, 0, 3, 5]])
def zadeldaken(z):
    ZE = z + 3000
    # D: nok evenwijdig aan Y, goten op x = D_X0 / D_X1
    ys = lambda x: _ylin(CC[15], CC[0], x) if x < CC[15][0] else _ylin(CC[0], CC[1], x)
    yh = 12150
    xm = (D_X0 + D_X1) / 2; ZN = ZE + (xm - D_X0) * ZD_SLOPE
    _slab('Dak/Kap_D/Dakvlak_W', 'Dakpan_Antraciet', [(D_X0, ys(D_X0), ZE), (D_X0, yh, ZE), (xm, yh, ZN), (xm, ys(xm), ZN)])
    _slab('Dak/Kap_D/Dakvlak_O', 'Dakpan_Antraciet', [(xm, ys(xm), ZN), (xm, yh, ZN), (D_X1, yh, ZE), (D_X1, ys(D_X1), ZE)])
    m = MAT['D']
    _gable('Casco/Gevel_D_Top/Straat', m, (D_X0, ys(D_X0), ZE), (D_X1, ys(D_X1), ZE), (xm, ys(xm), ZN),
           (D_X0, ys(D_X0) + 350, ZE), (D_X1, ys(D_X1) + 350, ZE), (xm, ys(xm) + 350, ZN))
    _gable('Casco/Gevel_D_Top/Hof', HG,        # v37: lichtgrijs hout boven de galerij
           (D_X0, yh, ZE), (D_X1, yh, ZE), (xm, yh, ZN),
           (D_X0, yh - 350, ZE), (D_X1, yh - 350, ZE), (xm, yh - 350, ZN))
    # F: nok evenwijdig aan X, goten op y = F_ZY en langs de achtergevel (lijn 13)
    p13, q13 = CC[13], CC[14]                       # (9150,18090) -> (-180,17900)
    y13 = lambda x: _ylin(p13, q13, x)
    xw = lambda y: _xlin(CC[14], CC[15], y)         # zijstraatgevel
    XE = CC[12][0]                                  # 9150
    yr = (F_ZY + (y13(xw(17900)) + y13(XE)) / 2) / 2
    ZNF = ZE + (yr - F_ZY) * ZD_SLOPE
    zf = lambda y: ZNF - abs(y - yr) * ZD_SLOPE
    x0a, x0b = xw(F_ZY), xw(yr)
    _slab('Dak/Kap_F/Dakvlak_Z', 'Dakpan_Antraciet', [(x0a, F_ZY, ZE), (XE, F_ZY, ZE), (XE, yr, ZNF), (x0b, yr, ZNF)])
    y0n, y1n = y13(xw(y13(0))), y13(XE)
    x0n = xw(y0n)
    _slab('Dak/Kap_F/Dakvlak_N', 'Dakpan_Antraciet', [(x0b, yr, ZNF), (XE, yr, ZNF), (XE, y1n, zf(y1n)), (x0n, y0n, zf(y0n))])
    m = MAT['F']
    _gable('Casco/Gevel_F_Top/Zijstraat', m, (x0a, F_ZY, ZE), (x0n, y0n, zf(y0n)), (x0b, yr, ZNF),
           (x0a + 350, F_ZY, ZE), (x0n + 350, y0n, zf(y0n)), (x0b + 350, yr, ZNF))
    _gable('Casco/Gevel_F_Top/Hof', m, (XE, F_ZY, ZE), (XE, y1n, zf(y1n)), (XE, yr, ZNF),
           (XE - 350, F_ZY, ZE), (XE - 350, y1n, zf(y1n)), (XE - 350, yr, ZNF))
    # latei boven het galerij-einde onder de kap van F
    box('Casco/Gevel_F_Top/Latei_Galerij_O', m, XE - 350, F_ZY, ZE - 300, XE, CC[11][1], ZE)

# ---------------- v25: BG blok B = bergingen (gang vanaf de kern en vanaf de hof)
BB = SU([r['poly'].buffer(90, join_style=2) for r in ROOMS_BY['B']] + [mk['R'].buffer(90, join_style=2) for mk in MKS if mk['blok'] == 'B']).buffer(-90, join_style=2).intersection(CIN25)
VX = round(VOORDEUR['B'][1].x)
GSHIFT = -440
KERNDEUR_B = SBox(19800, 8300, 20060, 9300)
def bergingen_bg():
    z, zt = 0, 2700
    W = 'Binnenwand'; P_ = 'Binnenwanden/Bergingen_BG'
    gx0, gx1 = VX - 650 + GSHIFT, VX + 650 + GSHIFT     # v40: gang richting kern, bergingen in balans
    bx0, by0, bx1, by1 = BB.bounds
    def cl(path, poly, z0=z, z1=zt):
        for j, g in enumerate(_polys(poly.intersection(BB))):
            if g.area > 2e3: ext(f'{path}_{j}', W, _pl(g), z0, z1)
    def wall_y(path, x0, x1, y0, y1, doors):     # wand langs y (dun in x) met deuren (centra in y)
        body = SBox(x0, y0, x1, y1)
        gaps = [SBox(x0 - 1, c - 425, x1 + 1, c + 425) for c in doors]
        cl(path, body.difference(SU(gaps)) if gaps else body)
        for k, gp in enumerate(gaps):
            cl(f'{path}_Latei{k}', gp, z + 2300, zt)
            box(f'Inrichting/Binnendeuren/Deur_Berging_{path[-2:]}_{k}', 'Deur_Wit', (x0 + x1) / 2 - 20, doors[k] - 415, z, (x0 + x1) / 2 + 20, doors[k] + 415, z + 2290)
    # gang 1 (kern -> gang 2) en gang 2 (straat -> hof)
    cl(f'{P_}/G1_Z', SBox(bx0, 8050, gx0 - 100, 8150))
    cl(f'{P_}/G1_N', SBox(bx0, 9450, gx0 - 100, 9550))
    WS = [(bx0, -1e5, 3350), (bx0, 3450, 5680), (bx0, 5780, 8050)]
    wall_y(f'{P_}/G2_W', gx0 - 100, gx0, by0 - 200, 8050, [((max(y0_, 1400) + y1_) / 2) for _, y0_, y1_ in WS])
    wall_y(f'{P_}/G2_WN', gx0 - 100, gx0, 9550, by1, [(9550 + by1) / 2])
    ES = [(-1e5, 4950), (5050, 8350), (8450, by1)]
    wall_y(f'{P_}/G2_O', gx1, gx1 + 100, by0 - 200, by1, [((max(y0_, 2100) + y1_) / 2) for y0_, y1_ in ES])
    for k, yy in enumerate((3400, 5730)): cl(f'{P_}/W_{k}', SBox(bx0, yy - 50, gx0 - 100, yy + 50))
    for k, yy in enumerate((5000, 8400)): cl(f'{P_}/O_{k}', SBox(gx1 + 100, yy - 50, bx1 + 10, yy + 50))
    box('Inrichting/Binnendeuren/Deur_Kern_BG', 'Deur_Wit', 19905, 8310, z, 19945, 9290, z + 2290)
    gang = SU([SBox(bx0, 8150, gx0, 9450), SBox(gx0, -1e5, gx1, by1)]).intersection(BB)
    room('0.B0', 'gang bergingen', _pl(max(_polys(gang), key=lambda g: g.area)), z)
    cells = [SBox(x0_, y0_, gx0 - 100, y1_) for x0_, y0_, y1_ in WS] + [SBox(bx0, 9550, gx0 - 100, by1)] + [SBox(gx1 + 100, y0_, bx1 + 10, y1_) for y0_, y1_ in ES]
    for k, c in enumerate(cells):
        g = max(_polys(c.intersection(BB)), key=lambda g: g.area)
        room(f'0.B{k + 1}', 'berging', _pl(g), z)

def lift_deuren(lvl):
    # v38: schachtdeur voorzijde (naar het looppad): RVS kozijn + 2 telescopische panelen
    z = lvl * FH; tag = LV[lvl]; p_ = f'Inrichting/Lift/Schachtdeur_{tag}'
    y1 = LIFT_Y0
    box(f'{p_}/Kozijn_L', 'Staal_RVS', LIFTX - 500, y1 - 107, z, LIFTX - 450, y1, z + 2300)
    box(f'{p_}/Kozijn_R', 'Staal_RVS', LIFTX + 450, y1 - 107, z, LIFTX + 500, y1, z + 2300)
    box(f'{p_}/Kozijn_Boven', 'Staal_RVS', LIFTX - 450, y1 - 107, z + 2100, LIFTX + 450, y1, z + 2300)
    box(f'{p_}/Liftpaneel_1', 'Staal_RVS', LIFTX - 450, y1 + 5, z, LIFTX + 20, y1 + 35, z + 2100)
    box(f'{p_}/Liftpaneel_2', 'Staal_RVS', LIFTX - 20, y1 + 40, z, LIFTX + 450, y1 + 70, z + 2100)

for lvl in (0, 1, 2):
    z = lvl * FH
    lift_deuren(lvl)
    vloeren(lvl)
    gevels(lvl)
    binnenwanden(lvl)
    ruimtes(lvl)
    inrichting(lvl)
    meterkasten(lvl)
    if lvl < 2: kern_trap(z, LV[lvl])
bergingen_bg()
print('STUBS', STUBLOG)
print('RAAMSCHUIF', sorted(set(RAAMSCHUIF)))
kap25(2 * FH); zadeldaken(2 * FH)
# galerij 1e + spiltrap
SPIL = {'W': (10900, 13485 + 1000, 13485, 2)}
ext('Casco/Vloeren/Vloer_1e_Galerij', 'Vloer_Beton', _pl(GAL25), FH - 250, FH)
room('1.G', 'galerij', _pl(GAL25), FH)
_gw = SPIL['W'][0]
rails('Hekwerken/Galerij_1e', [(7900, 13460), (_gw - 707, 13460)], FH)
rails('Hekwerken/Galerij_1e_1', [(_gw + 707, 13460), (25530, 13460)], FH)
ext('Casco/Vloeren/Vloer_2e_Galerij', 'Vloer_Beton', _pl(GAL25), 2 * FH - 250, 2 * FH)
room('2.G', 'galerij', _pl(GAL25), 2 * FH)
rails('Hekwerken/Galerij_2e', [(7900, 13460), (_gw - 707, 13460)], 2 * FH)
rails('Hekwerken/Galerij_2e_1', [(_gw + 707, 13460), (25530, 13460)], 2 * FH)
spiltrap('W')
# v30: liftopbouw (doorloop) door het dak: schacht tot ca. +9.900, dakje tot +10.100 (uit het hoofd, graag controleren)
LO = rect(16829, 9670, 18640, 12150)
LOI = rect(16993, 9877, 18440, 11800)
for n_, g in enumerate(_polys(SPoly(LO).difference(SPoly(LOI)))):
    ext(f'Casco/Liftopbouw/Wand_{n_}', MAT['C'], _pl(g), 2 * FH + 2700, 2 * FH + 3900)
ext('Casco/Liftopbouw/Dak', 'Dak_Plat', rect(16779, 9620, 18690, 12200), 2 * FH + 3900, 2 * FH + 4100)
ext('Casco/Liftopbouw/Daktrim', 'Zink_Middengrijs', rect(16759, 9600, 18710, 12220), 2 * FH + 4100, 2 * FH + 4160)

# ---------------- v18: maaiveld (AHN) en plint tot onder maaiveld ----------------
# peil (BG-vloer) = NAP +2,30; maaiveld uit AHN4 DTM (PDOK), in mm t.o.v. peil
MVJ = json.load(open(os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__', sys.argv[0]))), 'maaiveld_ahn.json')))
mvp, mvf = [], []
nx_ = len(MVJ['xs'])
for j, y in enumerate(MVJ['ys']):
    for i, x in enumerate(MVJ['xs']): mvp.append((x, y, MVJ['z'][j][i]))
for j in range(len(MVJ['ys']) - 1):
    for i in range(nx_ - 1):
        a_, b_, c_, d_ = j * nx_ + i, j * nx_ + i + 1, (j + 1) * nx_ + i + 1, (j + 1) * nx_ + i
        mvf += [[a_, b_, c_], [a_, c_, d_]]
solid('Maaiveld/AHN_DTM', 'Maaiveld', mvp, mvf)

# plint: per contourlijn, 350 dik, van -1500 tot 0
for i in range(NV):
    p, q = CC[i], CC[(i + 1) % NV]
    c4 = [p, q, INNER[(i + 1) % NV], INNER[i]]
    mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    hexa(f'Casco/Gevel_Plint_Onder/P_{i:02d}', MAT[blok_at(mx, my)] + '_Plint', [(x, y, -1500) for x, y in c4] + [(x, y, 0) for x, y in c4])

json.dump(P, open(sys.argv[1], 'w'))
from collections import Counter
print(len(P), Counter(p['t'] for p in P), len(json.dumps(P)))
