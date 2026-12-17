import json, math, sys
P = json.load(open(sys.argv[1]))
for f in sys.argv[2:-1]: P += json.load(open(f))
COLS = {'MW1_Aubergine': (104, 30, 64), 'MW2_Rozerood': (160, 46, 72), 'MW3_Oranjerood': (180, 74, 50), 'MW5_Rood': (196, 50, 40),
        'MW5_Roodbruin': (92, 30, 28), 'Zink_Licht': (184, 186, 188), 'Beton_Kelder': (160, 160, 155), 'Kozijn_Wit': (244, 244, 240), 'Kozijn_Antraciet': (52, 54, 58), 'Omlijsting_Antraciet': (66, 68, 72), 'Hout_Grijs': (150, 146, 138), 'Zink_Middengrijs': (120, 124, 128),
        'Omlijsting_Wit': (238, 238, 234), 'Kader_Grijs': (120, 122, 124), 'Paneel_Antraciet': (70, 72, 76), 'Maaiveld': (196, 200, 186), 'Glas': (120, 150, 170, 150),
        'Voordeur_Hout': (90, 62, 40), 'Dakpan_Antraciet': (58, 60, 63), 'Dakpan_MW2_Rozerood': (138, 48, 62), 'Dakpan_MW5_Rood': (170, 56, 44), 'Dak_Plat': (110, 110, 110), 'Binnenwand': (225, 222, 215),
        'Woningscheidend': (205, 200, 190), 'KZS_Trappenhuis': (215, 210, 200), 'Vloer_Beton': (185, 185, 180), 'Trap_Beton': (170, 170, 165),
        'Sanitair_Wit': (245, 245, 245), 'Keuken_Wit': (235, 235, 235), 'Deur_Wit': (240, 240, 240), 'Staal_Antraciet': (40, 42, 45), 'Staal_RVS': (176, 180, 184), 'Ruimte': (255, 255, 255)}
for k in ['MW1_Aubergine', 'MW2_Rozerood', 'MW3_Oranjerood', 'MW5_Rood', 'MW5_Roodbruin']:
    c = COLS[k]; COLS[k + '_Staand'] = c; COLS[k + '_Plint'] = tuple(int(v * 0.72) for v in c)
def area(p): return sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) / 2
def prism(poly2, z0, z1, map3):
    if area(poly2) < 0: poly2 = poly2[::-1]
    n = len(poly2); F = []
    F.append([map3(x, y, z0) for x, y in poly2[::-1]])
    F.append([map3(x, y, z1) for x, y in poly2])
    for i in range(n):
        (a, b), (c, d) = poly2[i], poly2[(i + 1) % n]
        F.append([map3(a, b, z0), map3(c, d, z0), map3(c, d, z1), map3(a, b, z1)])
    return F
def fmt(v): r = round(v, 1); return str(int(r)) if r == int(r) else str(r)
L = []; R = []; used = set(); sid = 0
for p in P:
    t = p['t']
    if t == 'room':
        R.append('R' + p['nr'] + '|' + p['name'] + '|' + ','.join(f'{fmt(x)},{fmt(y)},{fmt(p["z"])}' for x, y in p['poly'])); continue
    if t == 'b':
        x0, y0, z0, x1, y1, z1 = p['v']; F = prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, lambda x, y, z: (x, y, z))
    elif t == 'e':
        F = prism([tuple(q) for q in p['poly']], p['z'][0], p['z'][1], lambda x, y, z: (x, y, z))
    elif t == 'p':
        c0, c1 = p['c']
        if p['ax'] == 'x': F = prism([tuple(q) for q in p['poly']], c0, c1, lambda a, b, c: (c, a, b))
        else: F = prism([tuple(q) for q in p['poly']], c0, c1, lambda a, b, c: (a, c, b))
    elif t == 'r':
        s0, n0, z0, s1, n1, z1 = p['v']; o = p['o']; a = math.radians(p['a']); ca, sa = math.cos(a), math.sin(a)
        F = prism([(s0, n0), (s1, n0), (s1, n1), (s0, n1)], z0, z1, lambda s, n, z: (o[0] + ca * s - sa * n, o[1] + sa * s + ca * n, z))
    elif t == 'f':
        F = [[tuple(p['pts'][k]) for k in f] for f in p['f']]
    sid += 1; used.add(p['m'])
    L.append(f'S{sid}|root/Appartementengebouw/{p["p"]}|')
    for f in F: L.append(f'F{sid}|{p["m"]}|' + ','.join(','.join(fmt(c) for c in v) for v in f) + '|')
M = ['M' + k + '|' + ','.join(str(v) for v in (COLS[k] + ((255,) if len(COLS[k]) == 3 else ()))) for k in sorted(used)]
open(sys.argv[-1], 'w').write('\n'.join(M + L + R))
print(sid, len(R), sorted(used - set(COLS)))
