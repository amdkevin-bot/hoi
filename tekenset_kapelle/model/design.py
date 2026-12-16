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
}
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
            slab('Voordeur', 'Voordeur_Hout', o0 + 70, o1 - 70, FR + 10, FR + 60, z0, z0 + h - 70)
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

# ================= KELDER (-3000) =================
zk = -3000
# v21: kelder volgt de 45-gradenhoek van blok A (zelfde afschuining als BG/1e/kap)
_AHK = 2795; _S2 = math.sqrt(2)
_KCH = lambda x: x - (30110 - _AHK) + 1691 + 350 * _S2   # binnenzijde schuine keldermuur: y = f(x)
def _kclip(poly):
    # snij veelhoek af op het halfvlak y >= _KCH(x) (binnenzijde schuine keldermuur)
    out = []; n = len(poly)
    f = lambda p: p[1] - _KCH(p[0])
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        if f(p) >= 0: out.append(p)
        if (f(p) >= 0) != (f(q) >= 0):
            t = f(p) / (f(p) - f(q)); out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out
for nm, x0, y0, x1, y1 in [('KW', 20752, 1691, 30110 - _AHK, 2041), ('KS', 29760, 1691 + _AHK, 30110, 10974)]:
    box(f'Casco/Gevel_Kelder/{nm}', 'Beton_Kelder', x0, y0, zk, x1, y1, -300)
# v24: hofmuur kelder met deur naar de open put onder de galerij (hellingbaan vanaf het achterterrein)
KDX = 24497
iwall('Casco/Gevel_Kelder/KE', 'Beton_Kelder', 20752, 10624, 29760, 10974, zk, -300, doors=[KDX], dw=1100, leaf=False)
box('Kozijnen/Kelder_Put/Kozijn', 'Kozijn_Antraciet', KDX - 550, 10904, zk + 2230, KDX + 550, 10974, zk + 2300)
box('Kozijnen/Kelder_Put/Kozijn_L', 'Kozijn_Antraciet', KDX - 550, 10904, zk, KDX - 480, 10974, zk + 2230)
box('Kozijnen/Kelder_Put/Kozijn_R', 'Kozijn_Antraciet', KDX + 480, 10904, zk, KDX + 550, 10974, zk + 2230)
box('Kozijnen/Kelder_Put/Voordeur', 'Voordeur_Hout', KDX - 480, 10914, zk, KDX + 480, 10964, zk + 2230)
rbox('Casco/Gevel_Kelder/K_Hoek', 'Beton_Kelder', (30110 - _AHK, 1691), 45, 0, _AHK * _S2, 0, 350, zk, -300)
ext('Casco/Vloeren/Vloer_Kelder', 'Vloer_Beton', [(16910, 1691), (30110 - _AHK, 1691), (30110, 1691 + _AHK), (30110, 10974), (16910, 10974)], zk - 300, zk)
# bergingen
kn = 0
w7 = (29760 - 20752 - 600) / 7
for i in range(7):
    x0 = 20752 + i * (w7 + 100); x1 = x0 + w7
    kn += 1; room(f'K.{kn:02d}', 'berging', _kclip(rect(x0, 2041, x1, 5600)), zk)
    if i < 6: iwall(f'Binnenwanden/Kelder_Z_{i}', 'Binnenwand', x1, max(2041, _KCH(x1 + 100)), x1 + 100, 5600, zk, -300, leaf=False)
w6 = (29760 - 20752 - 500) / 6
for i in range(6):
    x0 = 20752 + i * (w6 + 100); x1 = x0 + w6
    kn += 1; room(f'K.{kn:02d}', 'entree kelder' if i == 2 else 'berging', rect(x0, 7000, x1, 10624), zk)   # v24: i=2 = doorgang vanaf de put
    if i < 5: iwall(f'Binnenwanden/Kelder_N_{i}', 'Binnenwand', x1, 7000, x1 + 100, 10624, zk, -300, leaf=False)
iwall('Binnenwanden/Kelder_Gang_Z', 'Binnenwand', 20752, 5600, 29760, 5700, zk, -300,
      doors=[20752 + i * (w7 + 100) + w7 / 2 for i in range(7)], dw=800)
iwall('Binnenwanden/Kelder_Gang_N', 'Binnenwand', 20752, 6900, 29760, 7000, zk, -300,
      doors=[20752 + i * (w6 + 100) + w6 / 2 for i in range(6)], dw=800)
room('K.20', 'gang', rect(20752, 5700, 29760, 6900), zk)

# ================= KERN (trappenhuis + lift) =================
CORE = (16910, 2691, 20627, 10973)
def core_level(z, lvl, top):
    tag = LV.get(lvl, 'Kelder')
    zt = z + (2700 if top is None else top)
    # trappenhuiswanden (party walls) - full height per level
    box(f'Casco/Trappenhuis_Wanden/Wand_D_{tag}', 'KZS_Trappenhuis', 16785, 194 if lvl is not None else 2691, z, 17035, 10973, zt)
    if lvl is None:
        iwall(f'Casco/Trappenhuis_Wanden/Wand_B_{tag}', 'KZS_Trappenhuis', 20502, 2691, 20752, 10974, z, zt, doors=[6300], dw=1100, head=2300, leaf=False)
    elif lvl == 2:
        # v19: blok A+B krijgt een 2e verdieping; oostwand kern = wand met woning 14, voordeur vanuit de kerngang
        box(f'Casco/Gevel_Kern_Loggia/{tag}', MAT['C'], 20502, 2691, z, 20752, 3891, zt)
        iwall(f'Casco/Trappenhuis_Wanden/Wand_B_{tag}', 'KZS_Trappenhuis', 20502, 3891, 20752, 10973, z, zt, doors=[7600], dw=1000, head=2300)
    else:
        box(f'Casco/Trappenhuis_Wanden/Wand_B_{tag}', 'KZS_Trappenhuis', 20502, 1691, z, 20752, 10974, zt)
    # v22b: doorloop-lift aan de westzijde (deuren straat- en hofzijde), trap ernaast (halfslag, oostzijde)
    LX1 = 18402                     # binnenzijde liftschacht oost (schacht binnen 1367 x 1938)
    if lvl in (None, 0):
        iwall(f'Casco/Trappenhuis_Wanden/Lift_Z_{tag}', 'KZS_Trappenhuis', 17035, 5130, 18552, 5280, z, zt, doors=[17719], dw=1000, head=2300, leaf=False)
    else:
        box(f'Casco/Trappenhuis_Wanden/Lift_Z_{tag}', 'KZS_Trappenhuis', 17035, 5130, z, 18552, 5280, zt)
    iwall(f'Casco/Trappenhuis_Wanden/Lift_N_{tag}', 'KZS_Trappenhuis', 17035, 7218, 18552, 7368, z, zt, doors=[17719], dw=1000, head=2300, leaf=False)
    box(f'Casco/Trappenhuis_Wanden/Lift_O_{tag}', 'KZS_Trappenhuis', LX1, 5280, z, 18552, 7218, zt)
    # wand tussen entree/vide (straatzijde, naast de lift) en de trap
    box(f'Casco/Trappenhuis_Wanden/Entree_O_{tag}', 'KZS_Trappenhuis', 18452, 2941, z, 18552, 5130, zt)
    # spilwand tussen de trapbomen
    if lvl != 2:
        box(f'Casco/Trappenhuis_Wanden/Spil_{tag}', 'KZS_Trappenhuis', 19477, 4041, z, 19577, 5721, zt)
    if lvl is None:
        box('Casco/Gevel_Kelder/Kern_W', 'Beton_Kelder', 17035, 2691, z, 20502, 2941, zt)
        box('Casco/Gevel_Kelder/Kern_O', 'Beton_Kelder', 17035, 10723, z, 20502, 10973, zt)
        iwall('Binnenwanden/Kelder_Techniek', 'Binnenwand', 17035, 9273, 19135, 9373, z, zt, doors=[18600], dw=900)
        room('K.30', 'techniek', rect(17035, 9373, 19135, 10723), z)
    else:
        mat = MAT['C']
        ops_w = [('D', 17744)] if lvl == 0 else [('R', 17744)]
        facade('Kern_W', mat, 17035, 2691, 20502, 2941, z, zt, '-y', ops_w, tag)
        facade('Kern_O', HG if lvl in (0, 1) else mat, 17035, 10723, 20502, 10973, z, zt, '+y', [('D', 17744), ('R', 19760)], tag)
    nr = {None: 'K', 0: '0', 1: '1', 2: '2'}[lvl]
    if lvl is None:
        tp = [(18552, 2941), (20502, 2941), (20502, 10723), (19135, 10723), (19135, 9273), (17035, 9273), (17035, 7368), (18552, 7368)]
        room('K.31', 'werkkast', rect(17035, 2941, 18452, 5130), z)
    else:
        tp = [(18552, 2941), (20502, 2941), (20502, 10723), (17035, 10723), (17035, 7368), (18552, 7368)]
        room(f'{nr}.E', 'entree' if lvl == 0 else 'vide', rect(17035, 2941, 18452, 5130), z)
    room(f'{nr}.T', 'trappenhuis', tp, z)
    room(f'{nr}.L', 'lift', rect(17035, 5280, LX1, 7218), z)

def flight(path, y0, d, n, z0, r, x0, x1):
    """n treads of 240 starting at Y=y0 (floor of the flight at z0) going in direction d (+1/-1)."""
    pts = [(y0, z0)]
    for k in range(1, n + 1):
        pts += [(y0 + d * 240 * (k - 1), z0 + k * r), (y0 + d * 240 * k, z0 + k * r)]
    ye = y0 + d * 240 * n
    pts += [(ye, z0 + n * r - 250), (y0 + d * 300, z0)]
    prof(path, 'Trap_Beton', 'x', pts, x0, x1)

def stair(z, tag):
    # halfslag naast de lift: arm 1 (oost) vanaf het bordes aan de hofzijde naar de straat, tussenbordes aan
    # de straatzijde, arm 2 (west, naast de lift) terug naar het verdiepingsbordes aan de hofzijde
    r = 3000 / 17
    base = f'Trappenhuis/Trap_{tag}'
    flight(f'{base}/Trap_Arm1', 5961, -1, 8, z, r, 19577, 20502)
    box(f'{base}/Trap_Bordes', 'Trap_Beton', 18552, 2941, z + 9 * r - 200, 20502, 4041, z + 9 * r)
    flight(f'{base}/Trap_Arm2', 4041, +1, 7, z + 9 * r, r, 18552, 19477)

# ================= VLOEREN =================
def core_slab(z, tag):
    zz = z
    ext(f'Casco/Vloeren/Vloer_{tag}_Kern_Bordes', 'Vloer_Beton',
        [(18552, 5721), (19577, 5721), (19577, 5961), (20627, 5961), (20627, 7218), (18552, 7218)], zz - 300, zz)
    ext(f'Casco/Vloeren/Vloer_{tag}_Kern_Hal', 'Vloer_Beton', rect(16910, 7218, 20627, 10973), zz - 300, zz)
    if tag == 'BG':
        ext(f'Casco/Vloeren/Vloer_{tag}_Kern_Gang', 'Vloer_Beton', rect(16910, 2691, 18552, 5130), zz - 300, zz)

E_POLY = [(2795, 0), (10000, 0), (10000, 8300), (8500, 8300), (8500, 10973), (10000, 10973), (10000, 8300)]
E_FOOT = [(2795, 0), (10000, 0), (10000, 10973), (8500, 10973), (8500, 8300), (0, 8300), (0, 2795)]
E2_FOOT = [(2920, 378), (6935, 378), (6935, 1959), (10000, 1959), (10000, 10973), (8500, 10973), (8500, 8300), (300, 8300), (300, 2997)]
F_FOOT = rect(0, 8300, 8500, 17612)
D_FOOT = rect(10000, 194, 16910, 10973)
# blok B naar DXF-contour schets KK: binnenwerks 4725 x 9863, hofgevel 1280 dieper
B_FOOT = [(20627, 1691), (25602, 1691), (25602, 10973), (20627, 10973)]   # v24: hofgevel B op de stramienlijn
AH = 2795   # v19: afschuining hoek A, zelfde maat als hoek E
A_FOOT = [(25602, 1691), (30110 - AH, 1691), (30110, 1691 + AH), (30110, 12626), (25377, 12626), (25377, 10973), (25602, 10973)]
AB2_FOOT = [(20627, 1691), (30110 - AH, 1691), (30110, 1691 + AH), (30110, 12626), (20502, 12626), (20502, 10973), (20627, 10973)]
GAL1 = [(8500, 10973), (25377, 10973), (25377, 12626), (8500, 12626)]   # v24: een rechte galerij, buitenrand = hofgevel A
GAL2 = [(8500, 10973), (16910, 10973), (16910, 12626), (8500, 12626)]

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

def slabs(lvl):
    z = lvl * FH; tag = 'BG' if lvl == 0 else LV[lvl]
    for nm, poly in [('E', E_FOOT), ('F', F_FOOT), ('D', D_FOOT)]:
        ext(f'Casco/Vloeren/Vloer_{tag}_{nm}', 'Vloer_Beton', poly, z - 300, z)
    if lvl < 2:
        for nm, poly in [('B', B_FOOT), ('A', A_FOOT)]:
            ext(f'Casco/Vloeren/Vloer_{tag}_{nm}', 'Vloer_Beton', poly, z - 300, z)
    else:
        ext(f'Casco/Vloeren/Vloer_{tag}_AB', 'Vloer_Beton', AB2_FOOT, z - 300, z)
    if lvl == 0:
        core_slab(0, 'BG')
    else:
        core_slab(z, tag)
    if lvl >= 1:
        # galerij
        gw = SPIL['W'][0]
        if lvl == 1:
            gp = GAL1
            rps = [[(8500, 12601), (gw - 707, 12601)], [(gw + 707, 12601), (25377, 12601)]]
        else:
            gp = GAL2
            rps = [[(8500, 12601), (gw - 707, 12601)], [(gw + 707, 12601), (16885, 12601), (16885, 10973)]]
        ext(f'Casco/Vloeren/Vloer_{tag}_Galerij', 'Vloer_Beton', gp, z - 250, z)
        for k_, rp in enumerate(rps):
            rails(f'Hekwerken/Galerij_{tag}' + (f'_{k_}' if k_ else ''), rp, z)
        room(f'{lvl}.G', 'galerij', gp, z)

# ================= WONINGEN =================
apps = {}  # nr -> list
def app_rooms(nr, z, rooms):
    for i, (name, poly) in enumerate(rooms):
        room(f'{nr:02d}.{i + 1}', name, poly, z)

def sanitair(base, items, z):
    for kind, x0, y0, x1, y1 in items:
        if kind == 'douche':
            box(f'{base}/Sanitair/Douchebak', 'Sanitair_Wit', x0, y0, z, x1, y1, z + 40)
        elif kind == 'wastafel':
            box(f'{base}/Sanitair/Wastafel', 'Sanitair_Wit', x0, y0, z + 780, x1, y1, z + 900)
        elif kind == 'toilet':
            box(f'{base}/Sanitair/Toiletpot', 'Sanitair_Wit', x0, y0, z, x1, y1, z + 400)
        elif kind == 'fontein':
            box(f'{base}/Sanitair/Fontein', 'Sanitair_Wit', x0, y0, z + 750, x1, y1, z + 850)

def kitchen(base, x0, y0, x1, y1, z):
    box(f'{base}/Keuken/Onderkasten', 'Keuken_Wit', x0, y0, z, x1, y1, z + 900)

def walls_A_v21(z, zt, tag, nr):
    b = f'Woning_{nr:02d}'
    iwall(f'Binnenwanden/{b}/A1', 'Binnenwand', 25727, 6941, 29760, 7041, z, zt, doors=[26500])
    iwall(f'Binnenwanden/{b}/A2', 'Binnenwand', 27250, 7041, 27350, 12276, z, zt, doors=[7800, 10050])
    iwall(f'Binnenwanden/{b}/A3', 'Binnenwand', 27350, 9041, 29760, 9141, z, zt)
    app_rooms(nr, z, [('woonkamer/keuken', [(25727, 2041), (27170, 2041), (29760, 4631), (29760, 6941), (25727, 6941)]),
                      ('hal', rect(25727, 7041, 27250, 12276)),
                      ('badkamer', rect(27350, 7041, 29760, 9041)),
                      ('slaapkamer', rect(27350, 9141, 29760, 12276))])
    sanitair(f'Inrichting/{b}', [('douche', 28860, 8141, 29760, 9041), ('wastafel', 27500, 7041, 28100, 7491), ('toilet', 28300, 7041, 28680, 7641)], z)
    kitchen(f'Inrichting/{b}', 27200, 6341, 29500, 6941, z)

def walls_B_v21(z, zt, tag, nr):
    # indeling volgens handschets plattegrond 4: woonkamer straatzijde, berging/techniek + badkamer,
    # slaapkamer hofzijde bij de kern, hal langs de wand met A met voordeur in de hofgevel.
    b = f'Woning_{nr:02d}'
    iwall(f'Binnenwanden/{b}/B1', 'Binnenwand', 20752, 5710, 25477, 5810, z, zt, doors=[21326, 24250])
    iwall(f'Binnenwanden/{b}/B2', 'Binnenwand', 21900, 5810, 22000, 7530, z, zt)
    iwall(f'Binnenwanden/{b}/B3', 'Binnenwand', 23600, 5810, 23700, 11904, z, zt, doors=[6235, 8200])
    iwall(f'Binnenwanden/{b}/B4', 'Binnenwand', 20752, 7530, 23600, 7630, z, zt)
    iwall(f'Binnenwanden/{b}/MK1', 'Binnenwand', 24777, 11104, 25477, 11204, z, zt)
    iwall(f'Binnenwanden/{b}/MK2', 'Binnenwand', 24777, 11204, 24877, 11904, z, zt, doors=[11554], dw=600)
    app_rooms(nr, z, [('woonkamer/keuken', rect(20752, 2041, 25477, 5710)),
                      ('berging', rect(20752, 5810, 21900, 7530)),
                      ('badkamer', rect(22000, 5810, 23600, 7530)),
                      ('slaapkamer', rect(20752, 7630, 23600, 11904)),
                      ('hal', [(23700, 5810), (25477, 5810), (25477, 11104), (24777, 11104), (24777, 11904), (23700, 11904)]),
                      ('meterkast', rect(24877, 11204, 25477, 11904))])
    sanitair(f'Inrichting/{b}', [('douche', 22700, 6630, 23600, 7530), ('wastafel', 22150, 5810, 22750, 6260), ('toilet', 22000, 7100, 22600, 7480)], z)
    kitchen(f'Inrichting/{b}', 20752, 2700, 21352, 5000, z)
    box(f'Inrichting/{b}/Kastenwand/Kasten', 'Keuken_Wit', 24877, 3800, z, 25477, 5710, z + 2400)

def walls_D_v21(z, zt, tag, nr):
    b = f'Woning_{nr:02d}'
    iwall(f'Binnenwanden/{b}/D1', 'Binnenwand', 10125, 5050, 16785, 5150, z, zt, doors=[13700])
    iwall(f'Binnenwanden/{b}/D2', 'Binnenwand', 13005, 5150, 13105, 10623, z, zt, doors=[6000, 8500])
    iwall(f'Binnenwanden/{b}/D3', 'Binnenwand', 10125, 7200, 13005, 7300, z, zt)
    iwall(f'Binnenwanden/{b}/D4', 'Binnenwand', 14505, 5150, 14605, 10623, z, zt, doors=[5800, 7050, 8900])
    iwall(f'Binnenwanden/{b}/D5', 'Binnenwand', 15605, 5150, 15705, 6450, z, zt)
    iwall(f'Binnenwanden/{b}/D6', 'Binnenwand', 14605, 6450, 15705, 6550, z, zt)
    iwall(f'Binnenwanden/{b}/D7', 'Binnenwand', 14605, 7550, 16785, 7650, z, zt)
    app_rooms(nr, z, [('woonkamer/keuken', [(10125, 544), (13105, 544), (13105, 2270), (16785, 2270), (16785, 5050), (10125, 5050)]),
                      ('hal', rect(13105, 5150, 14505, 10623)),
                      ('badkamer', rect(10125, 5150, 13005, 7200)),
                      ('slaapkamer', rect(10125, 7300, 13005, 10623)),
                      ('toilet', rect(14605, 5150, 15605, 6450)),
                      ('berging', [(14605, 6550), (15705, 6550), (15705, 5150), (16785, 5150), (16785, 7550), (14605, 7550)]),
                      ('slaapkamer', rect(14605, 7650, 16785, 10623)),
                      ('loggia', rect(13455, 194, 16336, 1920))])
    sanitair(f'Inrichting/{b}', [('douche', 10125, 6300, 11025, 7200), ('wastafel', 11300, 5150, 11900, 5600), ('toilet', 15005, 5610, 15605, 5990)], z)
    kitchen(f'Inrichting/{b}', 14300, 4450, 16700, 5050, z)

def walls_E_v21(z, zt, tag, nr, top=False):
    b = f'Woning_{nr:02d}'
    ys = 2309 if top else 2270
    xw = 650 if top else 350
    iwall(f'Binnenwanden/{b}/E1', 'Binnenwand', xw, 5250, 9875, 5350, z, zt, doors=[4000])
    iwall(f'Binnenwanden/{b}/E2', 'Binnenwand', 3400, 5350, 3500, 8175, z, zt, doors=[7600])
    iwall(f'Binnenwanden/{b}/E3', 'Binnenwand', 4500, 6975, 9875, 7075, z, zt, doors=[5075, 6125, 7400])
    iwall(f'Binnenwanden/{b}/E4', 'Binnenwand', 4500, 5350, 4600, 6975, z, zt)
    iwall(f'Binnenwanden/{b}/E5', 'Binnenwand', 5550, 5350, 5650, 6975, z, zt)
    iwall(f'Binnenwanden/{b}/E6', 'Binnenwand', 6585, ys, 6685, 6975, z, zt, doors=[4700])
    if top:
        wk = [(xw, 3142), (xw, 5250), (6585, 5250), (6585, 728), (3064, 728)]
    else:
        wk = [(350, 2940), (350, 5250), (6585, 5250), (6585, 350), (2940, 350)]
    rooms = [('woonkamer/keuken', wk),
             ('slaapkamer', rect(6685, ys, 9875, 5250)),
             ('slaapkamer', rect(xw, 5350, 3400, 8175)),
             ('hal', [(3500, 5350), (4500, 5350), (4500, 7075), (9875, 7075), (9875, 10623), (8500, 10623), (8500, 8175), (3500, 8175)]),
             ('toilet', rect(4600, 5350, 5550, 6975)),
             ('berging', rect(5650, 5350, 6585, 6975)),
             ('badkamer', rect(6685, 5350, 9875, 6975))]
    rooms.append(('dakterras', rect(6935, 350, 9875, 1959)) if top else ('loggia', rect(6935, 0, 9435, 1920)))
    app_rooms(nr, z, rooms)
    sanitair(f'Inrichting/{b}', [('douche', 8975, 6075, 9875, 6975), ('wastafel', 7300, 5350, 7900, 5800), ('toilet', 4885, 5350, 5265, 5950), ('fontein', 4600, 6500, 4850, 6850)], z)
    kitchen(f'Inrichting/{b}', 4700, 4650, 6400, 5250, z)

def walls_F_v21(z, zt, tag, nr):
    b = f'Woning_{nr:02d}'
    iwall(f'Binnenwanden/{b}/F1', 'Binnenwand', 4800, 8425, 4900, 15400, z, zt, doors=[11025, 12100])
    iwall(f'Binnenwanden/{b}/F2', 'Binnenwand', 2150, 11600, 4800, 11700, z, zt)
    iwall(f'Binnenwanden/{b}/F3', 'Binnenwand', 6950, 8425, 7050, 10400, z, zt)
    iwall(f'Binnenwanden/{b}/F4', 'Binnenwand', 4900, 10400, 8150, 10500, z, zt, doors=[5800, 7600])
    iwall(f'Binnenwanden/{b}/F5', 'Binnenwand', 4900, 12600, 8150, 12700, z, zt, doors=[5600])
    iwall(f'Binnenwanden/{b}/F6', 'Binnenwand', 4900, 15300, 8150, 15400, z, zt)
    app_rooms(nr, z, [('slaapkamer', rect(2150, 8425, 4800, 11600)),
                      ('woonkamer/keuken', [(350, 11700), (4800, 11700), (4800, 15400), (8150, 15400), (8150, 17262), (350, 17262)]),
                      ('badkamer', rect(4900, 8425, 6950, 10400)),
                      ('toilet', rect(7050, 8425, 8150, 10400)),
                      ('hal', rect(4900, 10500, 8150, 12600)),
                      ('slaapkamer', rect(4900, 12700, 8150, 15300)),
                      ('loggia', rect(0, 8650, 1800, 11350)) if nr != 11 else ('dakterras', rect(0, 8425, 1800, 11350))])
    sanitair(f'Inrichting/{b}', [('douche', 4900, 8425, 5800, 9325), ('wastafel', 6100, 8425, 6700, 8875), ('toilet', 7410, 8425, 7790, 9025), ('fontein', 7900, 9600, 8150, 9950)], z)
    kitchen(f'Inrichting/{b}', 5200, 15400, 8000, 16000, z)


# ---------------- v22: interne indeling BG + 1e volgens rode schets van Kevin (contouren v21) ----------------
# entree en halletjes max 1200 breed. De 2e verdieping (11, 12, 13) houdt de v21-indeling.
def walls_F(z, zt, tag, nr):
    if nr >= 11: return walls_F_v21(z, zt, tag, nr)
    b = f'Woning_{nr:02d}'
    iwall(f'Binnenwanden/{b}/F1', 'Binnenwand', 2150, 11600, 8150, 11700, z, zt, doors=[6100, 7400])
    iwall(f'Binnenwanden/{b}/F2', 'Binnenwand', 5550, 11700, 5650, 17262, z, zt, doors=[12300, 16630])
    iwall(f'Binnenwanden/{b}/F3', 'Binnenwand', 5650, 12900, 8150, 13000, z, zt, doors=[6900])
    iwall(f'Binnenwanden/{b}/F4', 'Binnenwand', 5650, 15900, 8150, 16000, z, zt)
    iwall(f'Binnenwanden/{b}/F5', 'Binnenwand', 6550, 8425, 6650, 11600, z, zt)
    app_rooms(nr, z, [('slaapkamer', rect(2150, 8425, 6550, 11600)),
                      ('woonkamer/keuken', rect(350, 11700, 5550, 17262)),
                      ('badkamer', rect(6650, 8425, 8150, 11600)),
                      ('hal', rect(5650, 11700, 8150, 12900)),
                      ('slaapkamer', rect(5650, 13000, 8150, 15900)),
                      ('berging', rect(5650, 16000, 8150, 17262)),
                      ('loggia', rect(0, 8650, 1800, 11350))])
    sanitair(f'Inrichting/{b}', [('douche', 7250, 8425, 8150, 9325), ('wastafel', 6650, 9600, 7100, 10200), ('toilet', 7550, 10600, 8150, 10980)], z)
    kitchen(f'Inrichting/{b}', 4950, 13300, 5550, 16300, z)

def walls_E(z, zt, tag, nr, top=False):
    if top: return walls_E_v21(z, zt, tag, nr, top=True)
    b = f'Woning_{nr:02d}'
    iwall(f'Binnenwanden/{b}/E1', 'Binnenwand', 350, 6200, 4500, 6300, z, zt, doors=[3950])
    iwall(f'Binnenwanden/{b}/E2', 'Binnenwand', 3300, 6300, 3400, 8175, z, zt, doors=[7600])
    iwall(f'Binnenwanden/{b}/E3', 'Binnenwand', 4600, 6975, 9875, 7075, z, zt, doors=[5050, 6093, 7400])
    iwall(f'Binnenwanden/{b}/E4', 'Binnenwand', 4500, 5150, 4600, 7075, z, zt)
    iwall(f'Binnenwanden/{b}/E5', 'Binnenwand', 4600, 5150, 9875, 5250, z, zt)
    iwall(f'Binnenwanden/{b}/E6', 'Binnenwand', 5500, 5250, 5600, 6975, z, zt)
    iwall(f'Binnenwanden/{b}/E7', 'Binnenwand', 6585, 5250, 6685, 6975, z, zt)
    iwall(f'Binnenwanden/{b}/E8', 'Binnenwand', 6585, 2270, 6685, 5150, z, zt, doors=[4600])
    app_rooms(nr, z, [('woonkamer/keuken', [(350, 2940), (2940, 350), (6585, 350), (6585, 5150), (4500, 5150), (4500, 6200), (350, 6200)]),
                      ('slaapkamer', rect(6685, 2270, 9875, 5150)),
                      ('slaapkamer', rect(350, 6300, 3300, 8175)),
                      ('hal', [(3400, 6300), (4500, 6300), (4500, 7075), (9875, 7075), (9875, 10623), (8500, 10623), (8500, 8175), (3400, 8175)]),
                      ('toilet', rect(4600, 5250, 5500, 6975)),
                      ('berging', rect(5600, 5250, 6585, 6975)),
                      ('badkamer', rect(6685, 5250, 9875, 6975)),
                      ('loggia', rect(6935, 0, 9435, 1920))])
    sanitair(f'Inrichting/{b}', [('douche', 8975, 6075, 9875, 6975), ('wastafel', 7300, 5250, 7900, 5700), ('toilet', 4860, 5250, 5240, 5850), ('fontein', 4600, 6500, 4850, 6850)], z)
    kitchen(f'Inrichting/{b}', 600, 5600, 3400, 6200, z)

def walls_D(z, zt, tag, nr):
    if nr >= 11: return walls_D_v21(z, zt, tag, nr)
    b = f'Woning_{nr:02d}'
    iwall(f'Binnenwanden/{b}/D1', 'Binnenwand', 10125, 5050, 16785, 5150, z, zt, doors=[13900])
    iwall(f'Binnenwanden/{b}/D2', 'Binnenwand', 13200, 5150, 13300, 10623, z, zt, doors=[6100, 8600])
    iwall(f'Binnenwanden/{b}/D3', 'Binnenwand', 10125, 7200, 13200, 7300, z, zt)
    iwall(f'Binnenwanden/{b}/D4', 'Binnenwand', 14500, 5150, 14600, 10623, z, zt, doors=[5800, 7100, 8900])
    iwall(f'Binnenwanden/{b}/D5', 'Binnenwand', 15450, 5150, 15550, 6450, z, zt)
    iwall(f'Binnenwanden/{b}/D6', 'Binnenwand', 14600, 6450, 15550, 6550, z, zt)
    iwall(f'Binnenwanden/{b}/D7', 'Binnenwand', 14600, 7650, 16785, 7750, z, zt)
    app_rooms(nr, z, [('woonkamer/keuken', [(10125, 544), (13105, 544), (13105, 2270), (16785, 2270), (16785, 5050), (10125, 5050)]),
                      ('hal', rect(13300, 5150, 14500, 10623)),
                      ('badkamer', rect(10125, 5150, 13200, 7200)),
                      ('slaapkamer', rect(10125, 7300, 13200, 10623)),
                      ('toilet', rect(14600, 5150, 15450, 6450)),
                      ('berging', [(14600, 6550), (15550, 6550), (15550, 5150), (16785, 5150), (16785, 7650), (14600, 7650)]),
                      ('slaapkamer', rect(14600, 7750, 16785, 10623)),
                      ('loggia', rect(13455, 194, 16336, 1920))])
    sanitair(f'Inrichting/{b}', [('douche', 10125, 6300, 11025, 7200), ('wastafel', 11300, 5150, 11900, 5600), ('toilet', 14850, 5700, 15450, 6080)], z)
    kitchen(f'Inrichting/{b}', 14300, 4450, 16700, 5050, z)

def walls_B(z, zt, tag, nr):
    b = f'Woning_{nr:02d}'
    iwall(f'Binnenwanden/{b}/B1', 'Binnenwand', 20752, 5710, 25477, 5810, z, zt, doors=[24877])
    iwall(f'Binnenwanden/{b}/B2', 'Binnenwand', 20752, 7630, 24177, 7730, z, zt)
    iwall(f'Binnenwanden/{b}/B3', 'Binnenwand', 24177, 5810, 24277, 9873, z, zt, doors=[6700, 9000])
    # meterkast 450 x 750 uitwendig (eis gebruiker), deur vanuit de hal; v24 mee met de hofgevel naar 10623
    iwall(f'Binnenwanden/{b}/B4', 'Binnenwand', 24177, 9873, 24277, 10623, z, zt, doors=[10273], dw=600)
    iwall(f'Binnenwanden/{b}/MK1', 'Binnenwand', 23727, 9873, 24177, 9973, z, zt)
    iwall(f'Binnenwanden/{b}/MK2', 'Binnenwand', 23727, 9973, 23827, 10623, z, zt)
    app_rooms(nr, z, [('woonkamer/keuken', rect(20752, 2041, 25477, 5710)),
                      ('badkamer', rect(20752, 5810, 24177, 7630)),
                      ('slaapkamer', [(20752, 7730), (24177, 7730), (24177, 9873), (23727, 9873), (23727, 10623), (20752, 10623)]),
                      ('hal', rect(24277, 5810, 25477, 10623)),
                      ('meterkast', rect(23827, 9973, 24177, 10623))])
    sanitair(f'Inrichting/{b}', [('douche', 23277, 6730, 24177, 7630), ('wastafel', 21300, 5810, 21900, 6260), ('toilet', 20752, 7150, 21352, 7530)], z)
    kitchen(f'Inrichting/{b}', 20752, 2700, 21352, 5000, z)

def walls_A(z, zt, tag, nr):
    b = f'Woning_{nr:02d}'
    iwall(f'Binnenwanden/{b}/A1', 'Binnenwand', 25727, 6941, 29760, 7041, z, zt, doors=[26327])
    iwall(f'Binnenwanden/{b}/A2', 'Binnenwand', 26927, 7041, 27027, 12276, z, zt, doors=[7900, 10300])
    iwall(f'Binnenwanden/{b}/A3', 'Binnenwand', 27027, 8700, 29760, 8800, z, zt)
    app_rooms(nr, z, [('woonkamer/keuken', [(25727, 2041), (27170, 2041), (29760, 4631), (29760, 6941), (25727, 6941)]),
                      ('hal', rect(25727, 7041, 26927, 12276)),
                      ('badkamer', rect(27027, 7041, 29760, 8700)),
                      ('slaapkamer', rect(27027, 8800, 29760, 12276))])
    sanitair(f'Inrichting/{b}', [('douche', 28860, 7800, 29760, 8700), ('wastafel', 27300, 7041, 27900, 7491), ('toilet', 28200, 7041, 28580, 7641)], z)
    kitchen(f'Inrichting/{b}', 27200, 6341, 29500, 6941, z)

def party(z, zt, tag, lvl):
    box(f'Binnenwanden/WSW_{tag}/D_E', 'Woningscheidend', 9875, 194 if lvl < 2 else 1959, z, 10125, 10973, z + (3000 if lvl == 2 else 2700))
    box(f'Binnenwanden/WSW_{tag}/E_F', 'Woningscheidend', 350, 8175, z, 8150, 8425, zt)
    box(f'Binnenwanden/WSW_{tag}/F_Ehal', 'Woningscheidend', 8150, 8175, z, 8500, 10973, zt)
    if lvl < 2:
        box(f'Binnenwanden/WSW_{tag}/B_A', 'Woningscheidend', 25477, 1691, z, 25727, 10623, zt)

# ---------------- v12: mansardekap (stille kap) op hoekblok E ----------------
KAP_HELLING = 75
KAP_T = 300 / math.sin(math.radians(KAP_HELLING))       # horizontale dikte schild
KAP_TAN = math.tan(math.radians(KAP_HELLING))
KAP_TOP = 3500       # v17: schild loopt door tot 3500 boven de vloer van de 2e (+9500), plat dak blijft +9000
KAP_VOET = 850       # v14: dakrand (voet van de kap) 850 boven de vloer van de 2e
KAP_PL = [(0, 8300), (0, 2795), (2795, 0), (6935, 0)]     # buitenrand kap (noord, hoek, straat)
# dakkapellen per segment: (s hart vanaf segmentbegin, raambreedte)
KAP_DK = {0: [(1500, 1100), (4200, 1100)], 1: [(2795 * math.sqrt(2) / 2, 1100)], 2: [(1225, 950), (2915, 950)]}

def kap_seg(i, PL=None):
    PL = PL or KAP_PL
    (ax, ay), (bx, by) = PL[i], PL[i + 1]
    L = math.hypot(bx - ax, by - ay); u = ((bx - ax) / L, (by - ay) / L)
    return (ax, ay), u, (-u[1], u[0]), L

def kap_pt(i, s, n, z, PL=None):
    PL = PL or KAP_PL
    A, u, nv, L = kap_seg(i, PL)
    j = None
    if s <= 0.01 and i > 0: j = i - 1
    if s >= L - 0.01 and i < len(PL) - 2: j = i + 1
    if j is not None:
        V = A if s <= 0.01 else (A[0] + u[0] * L, A[1] + u[1] * L)
        n2 = kap_seg(j, PL)[2]; k = n / (1 + nv[0] * n2[0] + nv[1] * n2[1])
        return (V[0] + k * (nv[0] + n2[0]), V[1] + k * (nv[1] + n2[1]), z)
    return (A[0] + u[0] * s + nv[0] * n, A[1] + u[1] * s + nv[1] * n, z)

def kap_vol(path, mat, i, s0, s1, quad, PL=None):
    # quad: 4 punten (n, z) in volgorde rond; uitgezet tussen s0 en s1
    c = [kap_pt(i, s0, n, z, PL) for n, z in quad] + [kap_pt(i, s1, n, z, PL) for n, z in quad]
    solid(path, mat, c, [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]])

def kap_out(z, z0):
    return (z - z0) / KAP_TAN

def mansarde_E(z, tag):
    zt = z + 3000
    ZB = z + KAP_VOET                                   # v14: gevel tot 850 boven de vloer, kap begint op de dakrand
    ZS, ZH, ZR = ZB + 150, z + 2550, z + 2800          # dakkapel: onderkant raam (boven de goot), bovenkant raam, dak
    DF = kap_out(ZS, ZB)                                # voorvlak dakkapel ligt op het schild
    band = lambda za, zb: [(kap_out(za, ZB), za), (kap_out(za, ZB) + KAP_T, za), (kap_out(zb, ZB) + KAP_T, zb), (kap_out(zb, ZB), zb)]
    for i in range(len(KAP_PL) - 1):
        A, u, nv, L = kap_seg(i)
        cuts = sorted((c - w / 2 - 100, c + w / 2 + 100, w) for c, w in KAP_DK.get(i, []))
        cur = 0; k = 0
        for a, b, w in cuts:
            kap_vol(f'Dak/Kap_E/Dakvlak_{i}_{k}', 'Dakpan_Antraciet', i, cur, a, band(ZB, z + KAP_TOP)); k += 1
            kap_vol(f'Dak/Kap_E/Dakvlak_{i}_{k}', 'Dakpan_Antraciet', i, a, b, band(ZB, ZS)); k += 1
            kap_vol(f'Dak/Kap_E/Dakvlak_{i}_{k}', 'Dakpan_Antraciet', i, a, b, band(ZR, z + KAP_TOP)); k += 1
            # dakkapel
            dk = f'Dak/Kap_E/Dakkapel_{i}_{k}'
            wang = [(DF, ZS), (kap_out(ZS, ZB) + KAP_T, ZS), (kap_out(ZR, ZB) + KAP_T, ZR), (DF, ZR)]
            kap_vol(f'{dk}/Wang_L', 'Zink_Middengrijs', i, a, a + 100, wang)
            kap_vol(f'{dk}/Wang_R', 'Zink_Middengrijs', i, b - 100, b, wang)
            kap_vol(f'{dk}/Boeiboord', 'Zink_Middengrijs', i, a + 100, b - 100, [(DF, ZH), (DF + 100, ZH), (DF + 100, ZR), (DF, ZR)])
            kap_vol(f'{dk}/Dak', 'Zink_Middengrijs', i, a - 50, b + 50, [(DF - 80, ZR), (kap_out(ZR, ZB) + KAP_T, ZR), (kap_out(ZR, ZB) + KAP_T, ZR + 120), (DF - 80, ZR + 120)])
            kp = f'Kozijnen/E2_Dakkapel_{i}_{k}'
            kap_vol(f'{kp}/Kozijn', KW, i, a + 100, b - 100, [(DF + 20, ZS), (DF + 90, ZS), (DF + 90, ZH), (DF + 20, ZH)])
            kap_vol(f'{kp}/Glas', 'Glas', i, a + 160, b - 160, [(DF + 10, ZS + 60), (DF + 20, ZS + 60), (DF + 20, ZH - 60), (DF + 10, ZH - 60)])
            cur = b
        kap_vol(f'Dak/Kap_E/Dakvlak_{i}_{k}', 'Dakpan_Antraciet', i, cur, L, band(ZB, z + KAP_TOP))
        # v14: opgaand metselwerk tot de dakrand, rollaag (staand verband) als afdekking, goot erop
        kap_vol(f'Casco/Gevel_E2_Borstwering/2e/Deel_{i}', MAT['E'], i, 0, L, [(0, z), (350, z), (350, ZB), (0, ZB)])
        kap_vol(f'Casco/Gevel_E2_Borstwering_Metselwerk/2e/Rollaag_{i}', MAT['E'] + '_Staand', i, 0, L, [(-10, ZB - 210), (0, ZB - 210), (0, ZB), (-10, ZB)])
        kap_vol(f'Dak/Kap_E/Goot_{i}', 'Zink_Middengrijs', i, 0, L, [(-150, ZB), (150, ZB), (150, ZB + 150), (-150, ZB + 150)])
    # dakterras: achterwand (pui) en zijwang in de kap
    wid[0] += 2   # v12: kozijnnummering gelijk houden (vervallen ramen E2_W)
    facade('E2_Terras', 'Paneel_Antraciet', 6935, 1959, 9875, 2309, z, z + 2700, '-y', [('VG', 8400)], tag)
    wid[0] += 2   # v12: idem (vervallen ramen E2_N)
    facade('E2_Hal', HG, 8500, 10623, 9875, 10973, z, z + 2700, '+y', [('D', 9187)], tag)
    prof('Casco/Gevel_E2_Terras_Wang/2e', 'Paneel_Antraciet', 'x',
         [(350, z), (2309, z), (2309, z + 2700), (kap_out(z + 2700, ZB) + KAP_T, z + 2700), (KAP_T, ZB), (350, ZB)], 6585, 6935)
    # plat dak boven de kap
    inner = [kap_pt(0, 0, kap_out(zt, ZB) + KAP_T, 0)[:2]]
    for i in range(len(KAP_PL) - 1):
        L = kap_seg(i)[3]
        inner.append(kap_pt(i, L, kap_out(zt, ZB) + KAP_T, 0)[:2])
    ext('Dak/Plat_E/Dakvlak_E2', 'Dak_Plat', inner + [(6935, 1959), (10000, 1959), (10000, 10973), (8500, 10973), (8500, 8300)], zt - 300, zt)
    ext('Dak/Plat_F/Dakvlak_F_plat', 'Dak_Plat', rect(1800, 8300, 8500, 11351), zt - 300, zt)
    # v13: dakrand F_N vervalt (dak achter de stille kap, geen opstand in de gevel)
    # v17: dakopstand rondom tot de bovenkant van de kap (+9500), plat dak ligt erachter op +9000
    ZK = z + KAP_TOP
    zi = lambda zz: kap_out(zz, ZB) + KAP_T     # binnenvlak schild
    OP = 'Casco/Gevel_E2_Opstand'
    prof(f'{OP}/Terras_12_Wang', 'Paneel_Antraciet', 'x', [(zi(zt), zt), (2159, zt), (2159, ZK), (zi(ZK), ZK)], 6735, 6935)
    box(f'{OP}/Terras_12', 'Paneel_Antraciet', 6935, 1959, zt, 10000, 2159, ZK)
    prof(f'{OP}/Terras_11_Kop', 'Paneel_Antraciet', 'y', [(zi(zt), zt), (1800, zt), (1800, ZK), (zi(ZK), ZK)], 8300, 8500)
    box(f'{OP}/Terras_11', 'Paneel_Antraciet', 1800, 8300, zt, 2000, 11351, ZK)
    box(f'{OP}/Hof_E', 'Paneel_Antraciet', 8500, 10773, zt, 10000, 10973, ZK)
    box(f'{OP}/Hof_F', 'Paneel_Antraciet', 8300, 10973, zt, 8500, 11351, ZK)

# ---------------- v19: 2e verdieping op A+B onder een mansardekap (zoals E), woning 14 ----------------
AB_LX = 23700        # oostrand dakloggia (loggia tussen kern en AB_LX, straatzijde)
AB_PUI = 3891        # buitenvlak loggiapui (loggia 2,2 m diep)
AB_PL = [(AB_LX, 1691), (30110 - AH, 1691), (30110, 1691 + AH), (30110, 12626), (20502, 12626), (20502, 10973)]
# dakkapellen per segment (s hart vanaf segmentbegin, raambreedte); uitgelijnd op de ramen eronder
AB_DK = {0: [(26300 - AB_LX, 1100)], 1: [(AH * math.sqrt(2) / 2, 1100)],
         2: [(8040 - (1691 + AH), 800), (10700 - (1691 + AH), 1100)],
         3: [(30110 - 28480, 1100), (30110 - 24700, 1100), (30110 - 22176, 1100)]}
def ab_mat(i, s):
    # borstwering volgt het gevelmateriaal eronder: B / A metselwerk, hofzijde achter de galerij grijs hout
    if i == 0: return MAT['B'] if AB_LX + s < 25602 else MAT['A']
    if i in (1, 2): return MAT['A']
    if i == 3: return MAT['A'] if 30110 - s > 27400 else HG
    return HG

def mansarde_AB(z, tag):
    PL = AB_PL
    zt = z + 3000
    ZB = z + KAP_VOET
    ZS, ZH, ZR = ZB + 150, z + 2550, z + 2800
    DF = kap_out(ZS, ZB)
    band = lambda za, zb: [(kap_out(za, ZB), za), (kap_out(za, ZB) + KAP_T, za), (kap_out(zb, ZB) + KAP_T, zb), (kap_out(zb, ZB), zb)]
    ZK = z + KAP_TOP
    for i in range(len(PL) - 1):
        A, u, nv, L = kap_seg(i, PL)
        cuts = sorted((c - w / 2 - 100, c + w / 2 + 100, w) for c, w in AB_DK.get(i, []))
        cur = 0; k = 0
        for a, b, w in cuts:
            kap_vol(f'Dak/Kap_AB/Dakvlak_{i}_{k}', 'Dakpan_Antraciet', i, cur, a, band(ZB, ZK), PL); k += 1
            kap_vol(f'Dak/Kap_AB/Dakvlak_{i}_{k}', 'Dakpan_Antraciet', i, a, b, band(ZB, ZS), PL); k += 1
            kap_vol(f'Dak/Kap_AB/Dakvlak_{i}_{k}', 'Dakpan_Antraciet', i, a, b, band(ZR, ZK), PL); k += 1
            dk = f'Dak/Kap_AB/Dakkapel_{i}_{k}'
            wang = [(DF, ZS), (kap_out(ZS, ZB) + KAP_T, ZS), (kap_out(ZR, ZB) + KAP_T, ZR), (DF, ZR)]
            kap_vol(f'{dk}/Wang_L', 'Zink_Middengrijs', i, a, a + 100, wang, PL)
            kap_vol(f'{dk}/Wang_R', 'Zink_Middengrijs', i, b - 100, b, wang, PL)
            kap_vol(f'{dk}/Boeiboord', 'Zink_Middengrijs', i, a + 100, b - 100, [(DF, ZH), (DF + 100, ZH), (DF + 100, ZR), (DF, ZR)], PL)
            kap_vol(f'{dk}/Dak', 'Zink_Middengrijs', i, a - 50, b + 50, [(DF - 80, ZR), (kap_out(ZR, ZB) + KAP_T, ZR), (kap_out(ZR, ZB) + KAP_T, ZR + 120), (DF - 80, ZR + 120)], PL)
            kp = f'Kozijnen/AB2_Dakkapel_{i}_{k}'
            kap_vol(f'{kp}/Kozijn', KW, i, a + 100, b - 100, [(DF + 20, ZS), (DF + 90, ZS), (DF + 90, ZH), (DF + 20, ZH)], PL)
            kap_vol(f'{kp}/Glas', 'Glas', i, a + 160, b - 160, [(DF + 10, ZS + 60), (DF + 20, ZS + 60), (DF + 20, ZH - 60), (DF + 10, ZH - 60)], PL)
            cur = b
        kap_vol(f'Dak/Kap_AB/Dakvlak_{i}_{k}', 'Dakpan_Antraciet', i, cur, L, band(ZB, ZK), PL)
        # borstwering tot de dakrand in het materiaal van de gevel eronder, rollaag op metselwerk, zinken goot
        knik = []
        if i == 0: knik = [25602 - AB_LX]
        if i == 3: knik = [30110 - 27400]
        grens = [0] + knik + [L]
        for j in range(len(grens) - 1):
            s0, s1 = grens[j], grens[j + 1]
            m = ab_mat(i, (s0 + s1) / 2)
            kap_vol(f'Casco/Gevel_AB2_Borstwering/2e/Deel_{i}_{j}', m, i, s0, s1, [(0, z), (350, z), (350, ZB), (0, ZB)], PL)
            if m.startswith('MW'):
                kap_vol(f'Casco/Gevel_AB2_Borstwering_Metselwerk/2e/Rollaag_{i}_{j}', m + '_Staand', i, s0, s1, [(-10, ZB - 210), (0, ZB - 210), (0, ZB), (-10, ZB)], PL)
        kap_vol(f'Dak/Kap_AB/Goot_{i}', 'Zink_Middengrijs', i, 0, L, [(-150, ZB), (150, ZB), (150, ZB + 150), (-150, ZB + 150)], PL)
    # dakloggia woning 14 aan de straat, tegen de kern
    mB = MAT['B']
    box('Casco/Gevel_AB2_Loggia_Wang/2e/West', mB, 20627, 1691, z, 20977, 2691, ZK)
    box('Casco/Gevel_AB2_Loggia_Borstwering/2e/Deel_0', mB, 20977, 1691, z, AB_LX, 2041, z + 1000)
    box('Casco/Gevel_AB2_Loggia_Borstwering_Metselwerk/2e/Rollaag', mB + '_Staand', 20977, 1681, z + 790, AB_LX, 1691, z + 1000)
    facade('AB2_Loggia', 'Paneel_Antraciet', 20752, AB_PUI, AB_LX, AB_PUI + 350, z, z + 2700, '-y', [('VG', 21500)], tag)
    prof('Casco/Gevel_AB2_Loggia_Wang/2e/Oost', 'Paneel_Antraciet', 'x',
         [(2041, z), (AB_PUI + 350, z), (AB_PUI + 350, z + 2700), (1691 + kap_out(z + 2700, ZB) + KAP_T, z + 2700), (1691 + KAP_T, ZB), (2041, ZB)], AB_LX, AB_LX + 350)
    for nm_, x0_, x1_ in [('W', 20752, 20764), ('O', AB_LX - 12, AB_LX)]:
        box(f'Casco/Gevel_Loggia_Paneel/AB2_{nm_}', 'Paneel_Antraciet', x0_, 2041 if nm_ == 'O' else 2691, z, x1_, AB_PUI, z + 3000)
    # plat dak achter de kap (+9000) en opstand rond de loggia tot +9500
    off = kap_out(zt, ZB) + KAP_T
    inner = [(20627, AB_PUI), (AB_LX, AB_PUI), kap_pt(0, 0, off, 0, PL)[:2]]
    for i in range(len(PL) - 1):
        inner.append(kap_pt(i, kap_seg(i, PL)[3], off, 0, PL)[:2])
    inner.append((20627, 10973))
    ext('Dak/Plat_AB/Dakvlak_AB2', 'Dak_Plat', inner, zt - 300, zt)
    zi = lambda zz: 1691 + kap_out(zz, ZB) + KAP_T
    OP = 'Casco/Gevel_AB2_Opstand'
    box(f'{OP}/Loggia', 'Paneel_Antraciet', 20627, AB_PUI, zt, AB_LX, AB_PUI + 200, ZK)
    prof(f'{OP}/Loggia_Wang', 'Paneel_Antraciet', 'x', [(zi(zt), zt), (AB_PUI + 200, zt), (AB_PUI + 200, ZK), (zi(ZK), ZK)], AB_LX, AB_LX + 200)

def walls_AB(z, zt, tag, nr):
    # woning 14: woonkamer/keuken aan de straat rond de loggia, hal vanuit de kern, 3 slaapkamers aan de hof,
    # badkamer boven de badkamer van A, toilet en techniek/berging tussen woonkamer en hal
    b = f'Woning_{nr:02d}'
    W = 'Binnenwand'
    iwall(f'Binnenwanden/{b}/W1', W, 20752, 6900, 25800, 7000, z, zt, doors=[21400])
    iwall(f'Binnenwanden/{b}/W2', W, 25800, 5500, 25900, 7000, z, zt)
    iwall(f'Binnenwanden/{b}/W3', W, 25900, 5500, 29760, 5600, z, zt, doors=[28400])
    iwall(f'Binnenwanden/{b}/W4', W, 27000, 5600, 27100, 6900, z, zt)
    iwall(f'Binnenwanden/{b}/W5', W, 25900, 6900, 29760, 7000, z, zt, doors=[26450])
    iwall(f'Binnenwanden/{b}/W6', W, 20752, 8200, 27000, 8300, z, zt, doors=[22000, 24700, 26550])
    iwall(f'Binnenwanden/{b}/W7', W, 27000, 7000, 27100, 9100, z, zt, doors=[7600])
    iwall(f'Binnenwanden/{b}/W8', W, 27100, 9000, 29760, 9100, z, zt)
    iwall(f'Binnenwanden/{b}/W9', W, 23300, 8300, 23400, 12276, z, zt)
    iwall(f'Binnenwanden/{b}/W10', W, 26000, 8300, 26100, 12276, z, zt)
    app_rooms(nr, z, [('woonkamer/keuken', [(20752, AB_PUI + 350), (AB_LX + 350, AB_PUI + 350), (AB_LX + 350, 2041), (27170, 2041), (29760, 4631),
                                            (29760, 5500), (25800, 5500), (25800, 6900), (20752, 6900)]),
                      ('loggia', [(20977, 2041), (AB_LX, 2041), (AB_LX, AB_PUI), (20752, AB_PUI), (20752, 2691), (20977, 2691)]),
                      ('toilet', rect(25900, 5600, 27000, 6900)),
                      ('techniek/berging', rect(27100, 5600, 29760, 6900)),
                      ('hal', rect(20752, 7000, 27000, 8200)),
                      ('badkamer', rect(27100, 7000, 29760, 9000)),
                      ('slaapkamer', rect(20752, 8300, 23300, 12276)),
                      ('slaapkamer', rect(23400, 8300, 26000, 12276)),
                      ('slaapkamer', [(26100, 8300), (27000, 8300), (27000, 9100), (29760, 9100), (29760, 12276), (26100, 12276)])])
    sanitair(f'Inrichting/{b}', [('douche', 28760, 8000, 29660, 8900), ('wastafel', 27400, 7000, 28000, 7450),
                                 ('toilet', 26260, 5600, 26640, 6200), ('fontein', 25900, 6050, 26150, 6400)], z)
    kitchen(f'Inrichting/{b}', 21900, 6300, 25700, 6900, z)

# ---------------- per level ----------------
nr_by = {0: {'F': 1, 'E': 2, 'D': 3, 'B': 4, 'A': 5}, 1: {'F': 6, 'E': 7, 'D': 8, 'B': 9, 'A': 10}, 2: {'F': 11, 'E': 12, 'D': 13, 'AB': 14}}
for lvl in (0, 1, 2):
    z = lvl * FH; tag = LV[lvl]
    zt = z + 2700
    slabs(lvl)
    party(z, z + 2700, tag, lvl)
    n = nr_by[lvl]
    # ---- E ----
    if lvl < 2:
        m = MAT['E']
        facade('E_W', m, 2795, 0, 6585, 350, z, zt, '-y', [('F95', 4020), ('F95', 5710)], tag)
        facade('E_LoggiaW', m, 6585, 0, 6935, 2270, z, zt, '+x', [], tag)
        facade('E_LoggiaA', 'Paneel_Antraciet', 6935, 1920, 9435, 2270, z, zt, '-y', [('VG', 8185)], tag)
        facade('E_LoggiaO', m, 9435, 0, 10000, 2270, z, zt, '-x', [], tag)
        facade('E_N', m, 0, 2795, 350, 8300, z, zt, '-x', [('F', 4100), ('R', 6800)], tag)
        facade('E_Hal', HG, 8500, 10623, 9875, 10973, z, zt, '+y', [('D', 9187)], tag)
        # afschuining
        L = 2795 * math.sqrt(2)
        rbox(f'Casco/Gevel_E_Hoek/{tag}/Deel_0', m, (0, 2795), -45, 0, L / 2 - 550, 0, 350, z, zt)
        rbox(f'Casco/Gevel_E_Hoek/{tag}/Deel_1', m, (0, 2795), -45, L / 2 + 550, L, 0, 350, z, zt)
        rbox(f'Casco/Gevel_E_Hoek/{tag}/Deel_2', m, (0, 2795), -45, L / 2 - 550, L / 2 + 550, 0, 350, z + 2500, zt)
        rbox(f'Kozijnen/E_Hoek_{tag}/Kozijn', KW, (0, 2795), -45, L / 2 - 550, L / 2 + 550, FR, FR + FD, z, z + 2500)
        rbox(f'Kozijnen/E_Hoek_{tag}/Glas', 'Glas', (0, 2795), -45, L / 2 - 490, L / 2 + 490, FR - 10, FR, z + 60, z + 2440)
        if lvl == 1:
            rbox(f'Kozijnen/E_Hoek_{tag}/Hekwerk', 'Staal_Antraciet', (0, 2795), -45, L / 2 - 490, L / 2 + 490, 30, 70, z + 950, z + 1000)
            rails(f'Hekwerken/Loggia_E_{tag}', [(6935, 25), (9435, 25)], z)
        walls_E(z, zt, tag, n['E'])
        for nm_, x0_, x1_ in [('W', 6935, 6947), ('O', 9423, 9435)]:
            box(f'Casco/Gevel_Loggia_Paneel/E_{tag}_{nm_}', 'Paneel_Antraciet', x0_, 0, z, x1_, 1920, z + 3000)
    else:
        mansarde_E(z, tag)
        walls_E(z, zt, tag, n['E'], top=True)
        # dakterras in de kap + borstwering op het dak van de 1e verdieping
        rails('Hekwerken/Dakterras_E', [(6985, 175), (9875, 175)], z)
        mE = MAT['E']
        box('Casco/Gevel_E_Dakrand/W', mE, 6935, 0, z, 10000, 350, z + 300)
    # ---- F ----
    m = MAT['F']
    ztF = zt
    facade('F_N', m, 0, 11700, 350, 17262, z, ztF, '-x', [('F', 13300), ('F', 15800)], tag)
    # v7: inpandige loggia in de noordgevel van F voor de slaapkamer (01.1 / 06.1 / 11.1)
    if lvl < 2:
        facade('F_LoggiaZ', m, 0, 8300, 2150, 8650, z, ztF, '+y', [], tag)
    else:
        # v13: loggia app. 11 wordt open dakterras; alleen een neut naast de pui sluit de slaapkamer af
        box('Casco/Gevel_F_Terras/2e/Neut', 'Paneel_Antraciet', 1800, 8425, z, 2150, 8650, ztF)
    facade('F_LoggiaN', m, 0, 11350, 2150, 11700, z, ztF, '-y', [], tag)
    facade('F_LoggiaA', 'Paneel_Antraciet', 1800, 8650, 2150, 11350, z, ztF, '-x', [('VG', 10000)], tag)
    for nm_, y0_, y1_ in ([('Z', 8650, 8662), ('N', 11338, 11350)] if lvl < 2 else [('N', 11338, 11350)]):
        box(f'Casco/Gevel_Loggia_Paneel/F_{tag}_{nm_}', 'Paneel_Antraciet', 0, y0_, z, 1800, y1_, z + (3000 if lvl < 2 else 2700))
    if lvl >= 1:
        rails(f'Hekwerken/Loggia_F_{tag}', [(25, 8650 if lvl < 2 else 8300), (25, 11350)], z)
    facade('F_O', m, 0, 17262, 8500, 17612, z, ztF, '+y', [('G', 2575), ('F', 6500)], tag)
    facade('F_Z_Gal', HG, 8150, 10973, 8500, 12700, z, ztF, '+x', [('D', 12030)], tag)
    facade('F_Z', m, 8150, 12700, 8500, 17262, z, ztF, '+x', [('R', 14000), ('F', 16300)], tag)
    walls_F(z, ztF, tag, n['F'])
    # ---- D ----
    m = MAT['D']
    ztD = z + (3000 if lvl == 2 else 2700)
    facade('D_W', m, 10000, 194, 13105, 544, z, ztD, '-y', [('G16', 11727)], tag)
    facade('D_LoggiaW', m, 13105, 194, 13455, 2270, z, ztD, '+x', [], tag)
    facade('D_LoggiaA', 'Paneel_Antraciet', 13455, 1920, 16336, 2270, z, ztD, '-y', [('VG', 14895)], tag)
    facade('D_LoggiaO', m, 16336, 194, 16785, 2270, z, ztD, '-x', [], tag)
    facade('D_O', HG, 10125, 10623, 16785, 10973, z, ztD, '+y', [('R', 11565), ('D', 13800), ('R', 15600)], tag)
    if lvl >= 1:
        rails(f'Hekwerken/Loggia_D_{tag}', [(13455, 25), (16336, 25)], z)
    if lvl < 2:
        box(f'Casco/Gevel_Hout_Vloerrand/D_O_{tag}', HG, 10125, 10973, z + 2700, 16785, 10983, z + 3000)
        box(f'Casco/Gevel_Hout_Vloerrand/E_Hal_{tag}', HG, 8500, 10973, z + 2700, 9875, 10983, z + 3000)
        box(f'Casco/Gevel_Hout_Vloerrand/F_Z_{tag}', HG, 8500, 10973, z + 2700, 8510, 12700, z + 3000)
    if lvl == 2:
        box('Casco/Gevel_D_LoggiaBand/2e', m, 13455, 194, z + 2700, 16336, 544, z + 3000)
    walls_D(z, ztD, tag, n['D'])
    for nm_, x0_, x1_ in [('W', 13455, 13467), ('O', 16324, 16336)]:
        box(f'Casco/Gevel_Loggia_Paneel/D_{tag}_{nm_}', 'Paneel_Antraciet', x0_, 194, z, x1_, 1920, z + 3000)
    # ---- kern ----
    core_level(z, lvl, 2700)
    # ---- B, A ----
    if lvl < 2:
        m = MAT['B']
        facade('B_W', m, 20752, 1691, 25477, 2041, z, zt, '-y', [('G', 23045)], tag)
        # v24: hofgevel B op de stramienlijn, achter de galerij (BG: boven de open put)
        facade('B_O', HG, 20752, 10623, 25377, 10973, z, zt, '+y', [('R', 22176), ('D', 24877)], tag)
        for nm_, x0_, x1_, za, zb_ in [('L', 21705, 21845, z, z + 3000), ('R', 24245, 24386, z, z + 3000), ('B', 21845, 24245, z + 2500, z + 3000)]:
            box(f'Casco/Gevel_Balkon_Paneel/B_{tag}_{nm_}', 'Paneel_Antraciet', x0_, 1674, za, x1_, 1691, zb_)
        # terras (BG) / balkon (1e) 2680 x 884 voor de straatgevel, volgens schets
        if lvl == 0:
            box('Balkons/Terras_04', 'Vloer_Beton', 21705, 807, -60, 24386, 1691, 0)
        else:
            box('Balkons/Balkonplaat_09', 'Vloer_Beton', 21705, 807, z - 220, 24386, 1691, z - 20)
            rails('Hekwerken/Balkon_09', [(21730, 1691), (21730, 832), (24361, 832), (24361, 1691)], z - 20)
        walls_B(z, zt, tag, n['B'])
        m = MAT['A']
        # v19: hoek A 45 graden afgeschuind (zoals E); straatbalkon/terras van 5 en 10 vervalt
        facade('A_W', m, 25727, 1691, 30110 - AH, 2041, z, zt, '-y', [('F95', 26300)], tag)
        LA = AH * math.sqrt(2); oA = (30110 - AH, 1691)
        rbox(f'Casco/Gevel_A_Hoek/{tag}/Deel_0', m, oA, 45, 0, LA / 2 - 550, 0, 350, z, zt)
        rbox(f'Casco/Gevel_A_Hoek/{tag}/Deel_1', m, oA, 45, LA / 2 + 550, LA, 0, 350, z, zt)
        rbox(f'Casco/Gevel_A_Hoek/{tag}/Deel_2', m, oA, 45, LA / 2 - 550, LA / 2 + 550, 0, 350, z + 2500, zt)
        rbox(f'Kozijnen/A_Hoek_{tag}/Kozijn', KW, oA, 45, LA / 2 - 550, LA / 2 + 550, FR, FR + FD, z, z + 2500)
        rbox(f'Kozijnen/A_Hoek_{tag}/Glas', 'Glas', oA, 45, LA / 2 - 490, LA / 2 + 490, FR - 10, FR, z + 60, z + 2440)
        if lvl == 1:
            rbox(f'Kozijnen/A_Hoek_{tag}/Hekwerk', 'Staal_Antraciet', oA, 45, LA / 2 - 490, LA / 2 + 490, 30, 70, z + 950, z + 1000)
        facade('A_Z', m, 29760, 1691 + AH, 30110, 12626, z, zt, '+x', [('F', 5600), ('K', 8040), ('R', 10700)], tag)
        # v24: hofgevel A geheel metselwerk (galerij loopt er niet meer langs); voordeur in de zijwand aan de galerij
        facade('A_O', m, 25377, 12276, 29760, 12626, z, zt, '+y', [('R', 26327), ('R', 28480)], tag)
        facade('A_Wgal', HG, 25377, 10623, 25727, 12276, z, zt, '-x', [('D', 11650)], tag)
        if lvl == 1:
            # v19: vloer 2e steekt 372 over de galerij (hofgevel A+B in een lijn op 12626)
            box(f'Casco/Gevel_Hout_Vloerrand/B_O_{tag}', HG, 20502, 12626, z + 2700, 25377, 12636, z + 3000)
            box(f'Casco/Gevel_Hout_Vloerrand/B_N_{tag}', HG, 20492, 10974, z + 2700, 20502, 12636, z + 3000)
        box(f'Casco/Gevel_Hout_Vloerrand/Kern_O_{tag}', HG, 17035, 10973, z + 2700, 20502, 10983, z + 3000)
        walls_A(z, zt, tag, n['A'])
    else:
        mansarde_AB(z, tag)
        walls_AB(z, z + 2700, tag, n['AB'])

# v12: wanden op de 2e verdieping van E aansluiten op de onderkant van de mansardekap
for p in P:
    if p['t'] == 'b' and p['p'] in ('Binnenwanden/WSW_2e/E_F', 'Binnenwanden/Woning_12/E1_0'):
        x0, y0, z0, x1, y1, z1 = p['v']
        xin = lambda zz: kap_out(zz, 6000 + KAP_VOET) + KAP_T
        pts = [(x0, z0), (x1, z0), (x1, z1), (xin(z1), z1)]
        if x0 > KAP_T: pts.append((x0, 6000 + KAP_VOET + (x0 - KAP_T) * KAP_TAN))
        q = [(round(a), round(b)) for a, b in pts]
        if area(q) < 0: q = q[::-1]
        p.update({'t': 'p', 'ax': 'y', 'poly': [list(v) for v in q], 'c': [y0, y1]}); del p['v']
# v19: wanden van woning 14 aansluiten op de onderkant van de kap (hofzijde en kopgevel A)
ZB14 = 6000 + KAP_VOET
kin = lambda zz: max(350, kap_out(zz, ZB14) + KAP_T)        # binnenvlak kap/borstwering, gemeten vanaf de gevellijn
for p in P:
    if p['t'] != 'b' or not p['p'].startswith('Binnenwanden/Woning_14/'): continue
    x0, y0, z0, x1, y1, z1 = p['v']
    if y1 >= 12276 - 1 and (x1 - x0) < 200:           # wand loodrecht op de hofgevel (gevellijn y = 12626)
        pts = [(y0, z0), (12276, z0), (12276, ZB14 + 149), (12626 - kin(z1), z1), (y0, z1)]
        q = [(round(a), round(b)) for a, b in pts]
        if area(q) < 0: q = q[::-1]
        p.update({'t': 'p', 'ax': 'x', 'poly': [list(v) for v in q], 'c': [x0, x1]}); del p['v']
    elif x1 >= 29760 - 1 and (y1 - y0) < 200:          # wand loodrecht op de kopgevel (gevellijn x = 30110)
        pts = [(x0, z0), (29760, z0), (29760, ZB14 + 149), (30110 - kin(z1), z1), (x0, z1)]
        q = [(round(a), round(b)) for a, b in pts]
        if area(q) < 0: q = q[::-1]
        p.update({'t': 'p', 'ax': 'y', 'poly': [list(v) for v in q], 'c': [y0, y1]}); del p['v']
# kelder trap + kern
core_level(-3000, None, 2700)
for z, tag in [(-3000, 'Kelder'), (0, 'BG'), (3000, '1e')]:
    stair(z, tag)
core_slab(6000, '2e')
spiltrap('W')

# ---------------- v24: open put onder de galerij + hellingbaan langs blok A ----------------
PUT = (22000, 10973, 25377, 14126)          # put (vloer = kelderpeil -3000)
RAMP_Y = (12826, 14126)                     # hellingbaan 1300 breed, langs de hofgevel van A
RAMP_X0, RAMP_X1 = 25377, 32577             # onderaan / bovenaan (1:4)
RAMP_Z1 = -1200                             # maaiveld bovenaan (AHN, ca.)
PW = 200; PT = -700                         # keerwanden, bovenkant
ext('Buitenruimte/Put/Vloer', 'Beton_Kelder', rect(PUT[0], PUT[1], PUT[2], PUT[3]), zk - 300, zk)
box('Binnenwanden/Put_Keerwand_W', 'Beton_Kelder', PUT[0] - PW, PUT[1], zk - 300, PUT[0], PUT[3] + PW, PT)
box('Binnenwanden/Put_Keerwand_N', 'Beton_Kelder', PUT[0], PUT[3], zk - 300, RAMP_X1, PUT[3] + PW, PT)
box('Binnenwanden/Put_Keerwand_A', 'Beton_Kelder', RAMP_X0, RAMP_Y[0] - PW, zk - 300, RAMP_X1, RAMP_Y[0], PT)
box('Binnenwanden/Put_Keerwand_Fundering_A', 'Beton_Kelder', 25377, 10973, zk - 300, 25727, RAMP_Y[0] - PW, -1500)
rx = lambda x: zk + (x - RAMP_X0) / (RAMP_X1 - RAMP_X0) * (RAMP_Z1 - zk)
pts = []
for x in (RAMP_X0, RAMP_X1):
    for y in RAMP_Y: pts.append((x, y, rx(x)))
pts += [(x, y, z - 250) for x, y, z in pts]
solid('Buitenruimte/Hellingbaan/Baan', 'Vloer_Beton', pts, [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
# bruggetje (rooster) op BG-peil langs de hofgevel van B naar de voordeuren van 04 en 05, en stoep met treden aan de kernzijde
box('Buitenruimte/Put/Loopbrug', 'Staal_Antraciet', PUT[0], 10973, -60, 25377, 12173, 0)
rails('Hekwerken/Put_Loopbrug', [(PUT[0], 12148), (25377, 12148)], 0)
rails('Hekwerken/Put_Rand', [(PUT[0] - 100, 12173), (PUT[0] - 100, PUT[3] + 100), (RAMP_X1, PUT[3] + 100)], PT)
rails('Hekwerken/Hellingbaan_A', [(RAMP_X0, RAMP_Y[0] - 100), (RAMP_X1, RAMP_Y[0] - 100)], PT)
box('Buitenruimte/Stoep_B', 'Vloer_Beton', 20627, 10973, -800, PUT[0] - PW, 12173, 0)
for i in range(4):
    box(f'Buitenruimte/Stoep_B_Treden/Trede_{i + 1}', 'Vloer_Beton', 20627, 12173 + i * 280, -800, PUT[0] - PW, 12173 + (i + 1) * 280, -200 * (i + 1))

# ---------------- daken ----------------
# v19: A/B krijgen een 2e verdieping onder een mansardekap (zie mansarde_AB); plat dak op 6000 vervalt
# kern
ext('Dak/Plat_Kern/Dakvlak_Kern', 'Dak_Plat', rect(16910, 2691, 20627, 10973), 8700, 9000)
for nm, x0, y0, x1, y1 in [('W', 16910, 2691, 20627, 2891), ('O', 16910, 10773, 20627, 10973)]:
    box(f'Casco/Gevel_Kern_Dakrand/{nm}', MAT['C'], x0, y0, 9000, x1, y1, 9200)
# kern boven 2e verdieping (8700..9000 rondom = deel gevel) is meegenomen in dakvlak
# D zadeldak (nok evenwijdig aan Y): eaves 9300 bij X 10000/16910, nok 10950 bij X 13455
prof('Dak/Kap_D/Dakvlak_N', 'Dakpan_Antraciet', 'y', [(10000, 9000), (13455, 10650), (13455, 10950), (10000, 9300)], 194, 10973)
prof('Dak/Kap_D/Dakvlak_Z', 'Dakpan_Antraciet', 'y', [(13455, 10650), (16910, 9000), (16910, 9300), (13455, 10950)], 194, 10973)
prof('Casco/Gevel_D_Top/W', MAT['D'], 'y', [(10000, 9000), (16910, 9000), (13455, 10650)], 194, 544)
prof('Casco/Gevel_D_Top/O', MAT['D'], 'y', [(10000, 9000), (16910, 9000), (13455, 10650)], 10623, 10973)
# F zadeldak (nok evenwijdig aan X): eaves 9000 bij Y 11351/17612, nok 10500 bij Y 14481
prof('Dak/Kap_F/Dakvlak_W', 'Dakpan_Antraciet', 'x', [(11351, 8700), (14481, 10200), (14481, 10500), (11351, 9000)], 0, 8500)
prof('Dak/Kap_F/Dakvlak_O', 'Dakpan_Antraciet', 'x', [(14481, 10200), (17612, 8700), (17612, 9000), (14481, 10500)], 0, 8500)
prof('Casco/Gevel_F_Top/N', MAT['F'], 'x', [(11351, 8700), (17612, 8700), (14481, 10200)], 0, 350)
prof('Casco/Gevel_F_Top/Z', MAT['F'], 'x', [(11351, 8700), (17612, 8700), (14481, 10200)], 8150, 8500)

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
# v24: maaiveld uitsparen voor put en hellingbaan (cellen opknippen langs de rand van het gat)
from shapely.geometry import Polygon as _SP, box as _SB, Point as _SPt
from shapely.ops import triangulate as _tri
_HOLE = _SB(22000 - 200, 10973, 32577, 14126 + 200)
_mvf = []
_dx = MVJ['xs'][1] - MVJ['xs'][0]; _dy = MVJ['ys'][1] - MVJ['ys'][0]
def _mvz(x, y):
    i = min(nx_ - 2, max(0, int((x - MVJ['xs'][0]) // _dx))); j = min(len(MVJ['ys']) - 2, max(0, int((y - MVJ['ys'][0]) // _dy)))
    tx = (x - MVJ['xs'][i]) / _dx; ty = (y - MVJ['ys'][j]) / _dy
    z = MVJ['z']
    return (z[j][i] * (1 - tx) * (1 - ty) + z[j][i + 1] * tx * (1 - ty) + z[j + 1][i] * (1 - tx) * ty + z[j + 1][i + 1] * tx * ty)
for t in mvf:
    tp = _SP([mvp[k][:2] for k in t])
    if not tp.intersects(_HOLE) or tp.intersection(_HOLE).area < 1:
        _mvf.append(t); continue
    rest = tp.difference(_HOLE)
    for g in getattr(rest, 'geoms', [rest]):
        if g.area < 1000: continue
        for tr in _tri(g):
            if not g.contains(tr.representative_point()): continue
            ids = []
            for x, y in list(tr.exterior.coords)[:3]:
                mvp.append((x, y, _mvz(x, y))); ids.append(len(mvp) - 1)
            a2 = (mvp[ids[1]][0] - mvp[ids[0]][0]) * (mvp[ids[2]][1] - mvp[ids[0]][1]) - (mvp[ids[2]][0] - mvp[ids[0]][0]) * (mvp[ids[1]][1] - mvp[ids[0]][1])
            _mvf.append(ids if a2 > 0 else ids[::-1])
mvf = _mvf
solid('Maaiveld/AHN_DTM', 'Maaiveld', mvp, mvf)
# plint: buitenrand van de BG-vloeren, 350 dik, van -1500 tot 0 in het plintmetselwerk van het blok
KERN_BG = [(19135, 2691), (20627, 2691), (20627, 10973), (16910, 10973), (16910, 9273), (19135, 9273), (19135, 7161), (16910, 7161), (16910, 5721), (18035, 5721), (18035, 5961), (19135, 5961)]
FOOTS = [('E', E_FOOT), ('F', F_FOOT), ('D', D_FOOT), ('C', rect(16910, 2691, 20627, 10973)),   # kern als rechthoek: inkepingen zijn binnen
         ('B', B_FOOT), ('A', A_FOOT)]
def _edges(poly):
    if area(poly) < 0: poly = poly[::-1]
    return [(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]
def _vrij(nm, p, q):
    # delen van rand p-q die niet samenvallen met een rand van een andere vloer (as-evenwijdig)
    if p[0] == q[0]: ax_, c_, a0, a1 = 1, p[0], p[1], q[1]
    elif p[1] == q[1]: ax_, c_, a0, a1 = 0, p[1], p[0], q[0]
    else: return [(p, q)]
    lo, hi = min(a0, a1), max(a0, a1); iv = [(lo, hi)]
    for nm2, poly2 in FOOTS:
        if nm2 == nm: continue
        for r, t in _edges(poly2):
            if ax_ == 1 and r[0] == t[0] == c_: o = (min(r[1], t[1]), max(r[1], t[1]))
            elif ax_ == 0 and r[1] == t[1] == c_: o = (min(r[0], t[0]), max(r[0], t[0]))
            else: continue
            nw = []
            for u0, u1 in iv:
                if o[1] <= u0 or o[0] >= u1: nw.append((u0, u1)); continue
                if o[0] > u0: nw.append((u0, o[0]))
                if o[1] < u1: nw.append((o[1], u1))
            iv = nw
    out = []
    for u0, u1 in iv:
        if u1 - u0 < 50: continue
        if a0 > a1: u0, u1 = u1, u0
        out.append(((c_, u0), (c_, u1)) if ax_ == 1 else ((u0, c_), (u1, c_)))
    return out
PL_T, PL_Z = 350, -1500
k_ = 0
for nm, poly in FOOTS:
    mat = MAT[nm] + '_Plint'
    for p, q in _edges(poly):
        for (p2, q2) in _vrij(nm, p, q):
            L = math.hypot(q2[0] - p2[0], q2[1] - p2[1]); ux, uy = (q2[0] - p2[0]) / L, (q2[1] - p2[1]) / L
            nx2, ny2 = -uy, ux   # links = binnen (polygoon tegen de klok in)
            c = [(p2[0], p2[1]), (q2[0], q2[1]), (q2[0] + nx2 * PL_T, q2[1] + ny2 * PL_T), (p2[0] + nx2 * PL_T, p2[1] + ny2 * PL_T)]
            pts = [(x, y, PL_Z) for x, y in c] + [(x, y, 0) for x, y in c]
            solid(f'Casco/Gevel_Plint_Onder/{nm}_{k_}', mat, pts, [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
            k_ += 1

json.dump(P, open(sys.argv[1], 'w'))
from collections import Counter
print(len(P), Counter(p['t'] for p in P), len(json.dumps(P)))
