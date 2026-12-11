# Metselwerkdetails Gasthuis-stijl: plint, staande laag per verdieping, staande borstweringen.
# Draait design.py (zonder json.dump) en schrijft alleen de NIEUWE primitieven.
import json, math, sys
src = open(__file__.replace('metsel.py', 'design.py')).read().split('json.dump(P')[0]
G = {'__name__': 'design'}
exec(src, G)
P, box, rbox, FACS = G['P'], G['box'], G['rbox'], G['FACS']
n0 = len(P)
SK = 10          # huiddikte voor het gevelvlak
LAAG = (2500, 2710)   # staande laag t.o.v. vloer (doorlopend met de rollagen boven de kozijnen)
PLINT = 500

def subtract(segs, cuts):
    out = []
    for a, b in segs:
        parts = [(a, b)]
        for c0, c1 in cuts:
            nxt = []
            for p0, p1 in parts:
                if c1 <= p0 or c0 >= p1: nxt.append((p0, p1)); continue
                if c0 > p0: nxt.append((p0, c0))
                if c1 < p1: nxt.append((c1, p1))
            parts = nxt
        out += [(p0, p1) for p0, p1 in parts if p1 - p0 > 20]
    return out

def skin(f, path, mat, b0, b1, zz0, zz1):
    o = f['t0'] if f['out'][0] == '-' else f['t1']
    n0_, n1_ = (o - SK, o) if f['out'][0] == '-' else (o, o + SK)
    if f['along'] == 'x': box(path, mat, b0, n0_, zz0, b1, n1_, zz1)
    else: box(path, mat, n0_, b0, zz0, n1_, b1, zz1)

def key(f): return (f['name'], f['lvl'])
LVN = {'BG': 0, '1e': 1, '2e': 2}
byname = {}
for f in FACS:
    if not f['mat'].startswith('MW') or f['lvl'] not in LVN: continue
    byname[(f['name'], LVN[f['lvl']])] = f

cnt = {'staand': 0, 'laag': 0, 'plint': 0}
for (name, L), f in sorted(byname.items()):
    m, z0, base = f['mat'], f['z0'], f"Casco/Gevel_{name}_Metselwerk/{f['lvl']}"
    # staande borstweringen naar het raam erboven (zelfde as, zelfde breedte)
    panels = []
    up = byname.get((name, L + 1))
    if up:
        for o0, o1, s, h, typ in f['opens']:
            if typ in ('D', 'K', 'P'): continue
            for u0, u1, us, uh, ut in up['opens']:
                if ut in ('D', 'K', 'P') or abs((u0 + u1) - (o0 + o1)) > 2 or abs((u1 - u0) - (o1 - o0)) > 2: continue
                za, zb = z0 + h, up['z0'] + us
                if zb - za > 300:
                    panels.append((o0, o1))
                    cnt['staand'] += 1
                    skin(f, f'{base}/Staand_{cnt["staand"]}', m + '_Staand', o0, o1, za, zb)
    # staande laag + metselwerk over de vloerrand (alleen gevels die tot onder de volgende vloer lopen)
    if abs((f['z1'] - z0) - 2700) < 2:
        hoog = [(o0, o1) for o0, o1, s, h, t in f['opens'] if h > LAAG[0]]
        for i, (a, b) in enumerate(subtract([(f['a0'], f['a1'])], panels + hoog)):
            cnt['laag'] += 1
            # v10: geen staande laag meer; gewoon metselwerk over de vloerrand
            skin(f, f'{base}/Vloerrand_{i}', m, a, b, z0 + LAAG[0], z0 + 3000)
    # plint op de begane grond
    if L == 0:
        laag = [(o0, o1) for o0, o1, s, h, t in f['opens'] if s < PLINT]
        for i, (a, b) in enumerate(subtract([(f['a0'], f['a1'])], laag)):
            cnt['plint'] += 1
            skin(f, f'{base}/Plint_{i}', m + '_Plint', a, b, 0, PLINT)

# hoek E (geroteerd): plint naast de pui, staande laag, borstwering tussen BG- en 1e-pui
L = 2795 * math.sqrt(2)
mE = G['MAT']['E']
for z, tag in [(0, 'BG'), (3000, '1e')]:
    b = f'Casco/Gevel_E_Hoek_Metselwerk/{tag}'
    for i, (s0, s1) in enumerate([(0, L / 2 - 550), (L / 2 + 550, L)]):
        rbox(f'{b}/Vloerrand_{i}', mE, (0, 2795), -45, s0, s1, -SK, 0, z + LAAG[0], z + 3000)
        if z == 0: rbox(f'{b}/Plint_{i}', mE + '_Plint', (0, 2795), -45, s0, s1, -SK, 0, 0, PLINT)
    if z == 0:
        rbox(f'{b}/Staand_Hoek', mE + '_Staand', (0, 2795), -45, L / 2 - 550, L / 2 + 550, -SK, 0, 2500, 3000)
    else:
        # boven de 1e-pui: dakterras E2 -> staande laag + dakrand loopt door (dakrand bestaat al op 6000..6300)
        rbox(f'{b}/Vloerrand_M', mE, (0, 2795), -45, L / 2 - 550, L / 2 + 550, -SK, 0, z + LAAG[0], z + 3000)

# v19: hoek A (geroteerd, 45 graden) - zelfde opbouw als hoek E
AHm = G['AH']; LAm = AHm * math.sqrt(2); oAm = (30110 - AHm, 1691)
mA = G['MAT']['A']
for z, tag in [(0, 'BG'), (3000, '1e')]:
    b = f'Casco/Gevel_A_Hoek_Metselwerk/{tag}'
    for i, (s0, s1) in enumerate([(0, LAm / 2 - 550), (LAm / 2 + 550, LAm)]):
        rbox(f'{b}/Vloerrand_{i}', mA, oAm, 45, s0, s1, -SK, 0, z + LAAG[0], z + 3000)
        if z == 0: rbox(f'{b}/Plint_{i}', mA + '_Plint', oAm, 45, s0, s1, -SK, 0, 0, PLINT)
    rbox(f'{b}/Vloerrand_M', mA, oAm, 45, LAm / 2 - 550, LAm / 2 + 550, -SK, 0, z + 2500, z + 3000)

NEW = P[n0:]
json.dump(NEW, open(sys.argv[1], 'w'))
mats = sorted(set(p['m'] for p in NEW))
print(len(NEW), cnt, mats)

# ---- vullingen: kopse kanten van woningscheidende/trappenhuiswanden en vloerranden in het gevelvlak ----
# 5 mm dik (achter de details van 10 mm), met plint en staande laag doorgezet. (x0,y0,x1,y1, z1, mat)
FILL = [
    ('Voor_DE', 10000, 189, 10125, 194, 6000, 'MW1_Aubergine'),
    ('Voor_DK', 16785, 189, 17035, 194, 9000, 'MW1_Aubergine'),
    ('Voor_KB', 20502, 1686, 20752, 1691, 6000, 'MW3_Oranjerood'),
    ('Voor_BA', 25477, 1686, 25727, 1691, 6000, 'MW5_Rood'),
    ('Oost_D', 17035, 194, 17040, 2691, 9000, 'MW1_Aubergine'),
]
n1 = len(P)
for nm, x0, y0, x1, y1, z1, m in FILL:
    b = f'Casco/Gevel_Vulling_Metselwerk/{nm}'
    box(f'{b}/Vulling', m, x0, y0, 0, x1, y1, z1)
    # details 5 mm voor de vulling
    dx = 5 if x1 - x0 < 10 else 0
    dy = 5 if (y1 - y0 < 10 and dx == 0) else 0
    sx = 1 if nm.startswith('Oost') else 0
    sy = -1 if nm.startswith('Voor') else 1
    def det(k, mm_, za, zb):
        if dx: box(f'{b}/{k}', mm_, x1, y0, za, x1 + 5, y1, zb)
        elif sy < 0: box(f'{b}/{k}', mm_, x0, y0 - 5, za, x1, y0, zb)
        else: box(f'{b}/{k}', mm_, x0, y1, za, x1, y1 + 5, zb)
    det('Plint', m + '_Plint', 0, PLINT)

# v8: achter de galerij hout boven de BG
HG = G['HG']
for nm, x0, x1, za, zb, m in [('Achter_ED', 9875, 10125, 0, 9000, HG), ('Achter_DK', 16785, 16910, 0, 9000, HG),
                              ('Achter_DK2', 16910, 17035, 0, 6000, HG), ('Achter_DK2_2e', 16910, 17035, 6000, 9000, 'MW5_Roodbruin')]:
    box(f'Casco/Gevel_Vulling_Metselwerk/{nm}/Vulling_Boven', m, x0, 10973, za, x1, 10978, zb)
FILLP = P[n1:]
json.dump(FILLP, open(sys.argv[1].replace('.json', '_vulling.json'), 'w'))
print('vulling', len(FILLP))
