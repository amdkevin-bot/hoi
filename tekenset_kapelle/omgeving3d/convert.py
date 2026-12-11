import json, sys, math, numpy as np, pyproj
D = '/tmp/claude-0/s/854340232046/scratchpad/bag3d/'
PRIMS = '/tmp/claude-0/s/854340232046/scratchpad/design17/prims.json'
MV = '/home/user/hoi/tekenset_kapelle/model/maaiveld_ahn.json'
O = np.array([55700.7724, 389523.4976]); AX = np.array([-0.000306792, -0.000951776]); AY = np.array([0.000951776, -0.000306792])
Minv = np.linalg.inv(np.array([AX, AY]).T)   # RD offset (m) -> local mm
YUP = np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]], float)
ecef2rd = pyproj.Transformer.from_crs(4978, 'EPSG:4937', always_xy=True)   # ETRS89 geographic 3D
geo2rd = pyproj.Transformer.from_crs(4258, 28992, always_xy=True)
def load(name, meta):
    R = np.array(json.load(open(D + meta + '/meta.json'))['transform']).reshape(4, 4).T
    T = R @ YUP
    prims = json.load(open(D + name + '.json'))
    out = []
    for pr in prims:
        P = np.array(pr['P']).reshape(-1, 3); P = np.c_[P, np.ones(len(P))] @ T.T
        lon, lat, h = ecef2rd.transform(P[:, 0], P[:, 1], P[:, 2])
        x, y = geo2rd.transform(lon, lat)
        loc = (np.c_[x, y] - O) @ Minv.T
        out.append(dict(L=np.c_[loc, np.array(h) * 1000.0], F=np.array(pr['F']), I=np.array(pr['I']).reshape(-1, 3), col=pr['col']))
    return out
geb = load('geb/t_9_210_276', 'geb')
ter = load('ter/t_10_220_269', 'ter') + load('ter/t_10_220_270', 'ter')
# calibratie hoogte: terrein-ellipsoidehoogte vs AHN maaiveld (mm t.o.v. peil)
mv = json.load(open(MV)); print('mv keys', list(mv)[:8])
xs, ys, Z = np.array(mv['xs'], float), np.array(mv['ys'], float), np.array(mv['z'], float)
def mvz(x, y):
    i = np.clip(np.interp(x, xs, np.arange(len(xs))), 0, len(xs)-1.001); j = np.clip(np.interp(y, ys, np.arange(len(ys))), 0, len(ys)-1.001)
    i0, j0 = i.astype(int), j.astype(int); fi, fj = i - i0, j - j0
    return Z[j0, i0]*(1-fi)*(1-fj) + Z[j0, i0+1]*fi*(1-fj) + Z[j0+1, i0]*(1-fi)*fj + Z[j0+1, i0+1]*fi*fj
C = np.array([15000.0, 9000.0]); RAD = 100000.0
d = []
for t in ter:
    L = t['L']; m = (L[:, 0] > xs[0]) & (L[:, 0] < xs[-1]) & (L[:, 1] > ys[0]) & (L[:, 1] < ys[-1])
    m &= ~((L[:, 0] > -3000) & (L[:, 0] < 33000) & (L[:, 1] > -3000) & (L[:, 1] < 21000))
    d.append(L[m, 2] - mvz(L[m, 0], L[m, 1]))
d = np.concatenate(d); OFF = float(np.median(d))
print('hoogte-offset mm', round(OFF), 'spreiding p10/p90', np.percentile(d - OFF, [10, 50, 90]).round(), 'n', len(d))
# footprint nieuw gebouw: Casco-boxen op de begane grond
P = json.load(open(PRIMS)); boxes = []
for p in P:
    if p.get('t') == 'b' and str(p.get('p', '')).startswith('Casco/') and p['v'][2] < 2500 and p['v'][5] > 0:
        v = p['v']; boxes.append((v[0], v[1], v[3], v[4]))
boxes = np.array(boxes); print('boxes', len(boxes), boxes[:, 0].min(), boxes[:, 1].min(), boxes[:, 2].max(), boxes[:, 3].max())
POLYS = [np.array(p['poly'], float) for p in P if p.get('t') == 'e' and 'Vloeren/Vloer_' in p['p'] and 'Kelder' not in p['p']]
print('vloerpolygonen', len(POLYS), [p['p'] for p in P if p.get('t') == 'e' and 'Vloeren/Vloer_' in p['p']])
def pip(pts, poly):
    x, y = pts[:, 0], pts[:, 1]; r = np.zeros(len(pts), bool)
    for k in range(len(poly)):
        x0, y0 = poly[k]; x1, y1 = poly[(k + 1) % len(poly)]
        c = ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / ((y1 - y0) if y1 != y0 else 1e-9) + x0)
        r ^= c
    return r
def inside(pts, inset=300):
    r = np.zeros(len(pts), bool)
    for poly in POLYS:
        c = poly.mean(axis=0); q = c + (pts[:, :2] - c) * 1.0
        r |= pip(pts[:, :2], poly)
    return r
res = {'offset_mm': OFF, 'panden': [], 'terrein': [], 'weg': []}
# gebouwen per feature
allf = {}
for g in geb:
    L = g['L'].copy(); L[:, 2] -= OFF
    cen = L[g['I']].mean(axis=1)
    keep = np.hypot(cen[:, 0] - C[0], cen[:, 1] - C[1]) < RAD
    fid = g['F'][g['I'][:, 0]]
    for f in np.unique(fid[keep]):
        tri = g['I'][(fid == f)]
        allf.setdefault(int(f), []).append(L[tri])
drop = []
for f, parts in allf.items():
    T = np.concatenate(parts); V = T.reshape(-1, 3)
    if inside(V).mean() > 0.15 or inside(V[:, :2].mean(axis=0, keepdims=True))[0]:
        drop.append(f); res.setdefault('drop', []).append({'f': f, 't': np.round(T).astype(int).tolist()}); continue
    res['panden'].append({'f': f, 't': np.round(T).astype(int).tolist()})
print('panden', len(res['panden']), 'weggelaten', len(drop), 'tri', sum(len(p['t']) for p in res['panden']))
# terrein per materiaal
for t in ter:
    L = t['L'].copy(); L[:, 2] -= OFF
    T = L[t['I']]; cen = T.mean(axis=1)
    inr = lambda Q: (Q[:, 0] > -12000) & (Q[:, 0] < 42000) & (Q[:, 1] > -10000) & (Q[:, 1] < 28000)
    L2 = T.reshape(-1, 3); allin = inr(L2).reshape(-1, 3).sum(axis=1) == 3
    T = T - np.array([0, 0, 30.0])
    keep = (np.hypot(cen[:, 0] - C[0], cen[:, 1] - C[1]) < RAD) & ~allin
    res['terrein'].append({'col': t['col'], 't': np.round(T[keep]).astype(int).tolist()})
for r in res['terrein']: print('terrein', [round(c, 3) for c in r['col']], len(r['t']))
json.dump(res, open(D + 'omgeving.json', 'w'))
