"""Buitenscene Flemingstraat: ontwerp uit SketchUp + echte straat (BGT/3DBAG) + groen, auto's en mensen.
python3.11 buiten.py <model.json> <ogmap> <uit.png|jpg> <breedte> <samples> x y z [id|top]"""
import sys, os, json, math, random
import numpy as np, bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from shapely.geometry import shape, Polygon, Point, box as rh
from shapely.ops import unary_union
from shapely.affinity import affine_transform
from scene import laad
MJ, OG, UIT, B, SP = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]); POS = [float(v) for v in sys.argv[6:9]]; MODE = sys.argv[9] if len(sys.argv) > 9 else ''
random.seed(4); sc, mats = laad(MJ, zonder=('Bomen_generiek', 'Situatie')); col = sc.collection
d = json.load(open(MJ)); M = np.array(d['tr']['Appartementengebouw'], float).reshape(4, 4).T; M[:3, 3] *= .0254; I = np.linalg.inv(M)
naar = lambda g: affine_transform(g, [I[0, 0], I[0, 1], I[1, 0], I[1, 1], I[0, 3] - I[0, 0] * 80900 - I[0, 1] * 382500, I[1, 3] - I[1, 0] * 80900 - I[1, 1] * 382500])
for o in list(bpy.data.objects):
    if o.get('pad') == 'root': bpy.data.objects.remove(o)

# ---------- materialen ----------
def mat(n, c, ruw=.7, soort=None, maat=(.21, .06), voeg=(.55, .53, .5), var=.72, metaal=0, m=None):
    m = m or bpy.data.materials.new(n); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; L = t.links.new
    b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Roughness'].default_value = ruw; b.inputs['Metallic'].default_value = metaal
    if not soort: return m
    g = t.nodes.new('ShaderNodeNewGeometry'); pos = g.outputs['Position']
    if soort == 'muur':  # u langs de muur, v omhoog
        s1, s2 = t.nodes.new('ShaderNodeSeparateXYZ'), t.nodes.new('ShaderNodeSeparateXYZ'); L(pos, s1.inputs[0]); L(g.outputs['True Normal'], s2.inputs[0])
        ab = t.nodes.new('ShaderNodeMath'); ab.operation = 'ABSOLUTE'; L(s2.outputs[0], ab.inputs[0]); gt = t.nodes.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = .7; L(ab.outputs[0], gt.inputs[0])
        mx = t.nodes.new('ShaderNodeMix'); L(gt.outputs[0], mx.inputs[0]); L(s1.outputs[0], mx.inputs[2]); L(s1.outputs[1], mx.inputs[3]); cb = t.nodes.new('ShaderNodeCombineXYZ'); L(mx.outputs[0], cb.inputs[0]); L(s1.outputs[2], cb.inputs[1]); pos = cb.outputs[0]
    if soort in ('muur', 'steen'):
        br = t.nodes.new('ShaderNodeTexBrick'); L(pos, br.inputs['Vector']); br.inputs['Scale'].default_value = 1; br.inputs['Brick Width'].default_value, br.inputs['Row Height'].default_value = maat; br.inputs['Mortar Size'].default_value = .005
        br.inputs['Color1'].default_value = (*c, 1); br.inputs['Color2'].default_value = (*[v * var for v in c], 1); br.inputs['Mortar'].default_value = (*voeg, 1); L(br.outputs[0], b.inputs['Base Color']); h, sterk = br.outputs[1], -.25
    else:
        n1 = t.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = maat[0]; n1.inputs['Detail'].default_value = 8; L(pos, n1.inputs['Vector']); r = t.nodes.new('ShaderNodeMapRange'); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .3, .7, .55, 1.35
        L(n1.outputs[0], r.inputs[0]); v = t.nodes.new('ShaderNodeVectorMath'); v.operation = 'SCALE'; v.inputs[0].default_value = c; L(r.outputs[0], v.inputs['Scale']); L(v.outputs[0], b.inputs['Base Color']); h, sterk = n1.outputs[0], .5
    bp = t.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = abs(sterk); bp.invert = sterk < 0; bp.inputs['Distance'].default_value = .02; L(h, bp.inputs['Height']); L(bp.outputs[0], b.inputs['Normal']); return m
hex_ = lambda h: tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
herk = lambda n: mats.get(n) or bpy.data.materials.new(n)
for n in ('Baksteen_Roodbruin1', 'Gevelbekleding'): mat(n, hex_('cdbf93'), .9, 'muur', voeg=hex_('d6d0c0'), var=.75, m=herk(n))
mat('', hex_('b9ae86'), .9, 'muur', maat=(.06, .21), voeg=hex_('cfc8b6'), m=herk('Baksteen_Voeg_Beige'))
for n in ('Baksteen_Rollaag', 'Plint_Baksteen'): mat('', hex_('7a4436'), .9, 'muur', maat=(.06, .21), m=herk(n))
for n in ('Dakpan_Antraciet2', 'Dak_Antraciet'): mat('', hex_('3b3d42'), .55, 'steen', maat=(.24, .3), voeg=hex_('1c1d20'), var=.85, m=herk(n))
for n in ('Glas2', 'Glas3', 'Glas'): mat('', (.03, .04, .045), .04, m=herk(n))
glasbalkon = bpy.data.materials.new('Glas_balkon'); glasbalkon.use_nodes = True  # echt doorzichtig, met een beetje spiegeling
_t = glasbalkon.node_tree; _t.nodes.clear(); _o, _m, _d, _g = (_t.nodes.new(n) for n in ('ShaderNodeOutputMaterial', 'ShaderNodeMixShader', 'ShaderNodeBsdfTransparent', 'ShaderNodeBsdfGlossy'))
_m.inputs[0].default_value = .07; _g.inputs['Roughness'].default_value = .02; _t.links.new(_d.outputs[0], _m.inputs[1]); _t.links.new(_g.outputs[0], _m.inputs[2]); _t.links.new(_m.outputs[0], _o.inputs[0])
for o in bpy.data.objects:
    if 'Balkon_Glas' in o.get('pad', ''): o.data.materials.clear(); o.data.materials.append(glasbalkon)
rijbaan = mat('rijbaan', hex_('8b8782'), .9, 'steen', (.21, .105), hex_('5f5c57'), .85); klinker = mat('klinker', hex_('8e5c47'), .9, 'steen', (.21, .07), hex_('5c4a40')); tegel = mat('tegel', hex_('a8a49c'), .9, 'steen', (.3, .3), hex_('77736b'), .92)
parkeer = mat('parkeer', hex_('6b6863'), .9, 'steen', (.21, .105), hex_('4a4844'), .85); erf = mat('erf', hex_('97928a'), .95, 'steen', (.4, .4), hex_('6d695f'), .85); gras = mat('gras', hex_('5c7a34'), 1, 'ruis', (9, 0)); groen = mat('beplanting', hex_('44602c'), 1, 'ruis', (5, 0))
blad = [mat('blad%d' % i, hex_(h), .55) for i, h in enumerate(('4f7030', '5f8038', '3f5f2b'))]; haag = mat('haag', hex_('3c5a28'), 1, 'ruis', (14, 0)); stam = mat('stam', hex_('5d5044'), .95)
bmuur = [mat('buur%d' % i, hex_(h), .9, 'muur') for i, h in enumerate(('8a4b38', '9b6047', '7b4a3c', 'a5836a'))]; bdak = {'oranje': mat('dak_oranje', hex_('a8553a'), .8, 'steen', (.24, .3), hex_('5e3020')), 'grijs': mat('dak_grijs', hex_('55524f'), .8, 'steen', (.24, .3), hex_('2d2b2a')), 'plat': mat('dak_plat', hex_('6d6a66'), .95)}
kozwit = mat('kozijn_buur', hex_('eceae4'), .5); ruit = mat('ruit_buur', (.03, .035, .04), .05); deur = [mat('deur%d' % i, hex_(h), .5) for i, h in enumerate(('2f4a3a', '3a3f4a', '6b3a2a', 'd8d4c8'))]; garage = mat('garagedeur', hex_('b9bab4'), .6)
zwart = mat('rubber', (.02, .02, .02), .8); staal = mat('staal', (.45, .46, .47), .35, metaal=.9)

# ---------- bouwstenen ----------
def mesh(naam, V, F, m, glad=False):
    me = bpy.data.meshes.new(naam); me.from_pydata([tuple(v) for v in V], [], F); me.update(); me.materials.append(m)
    if glad: me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    return me
def zet(me, loc=(0, 0, 0), rot=0, s=1):
    o = bpy.data.objects.new(me.name, me); o.location = loc; o.rotation_euler = (0, 0, rot); o.scale = (s, s, s); col.objects.link(o); return o
def vlak(g, z, m, naam='vlak'):
    V, F = [], []
    for p in ([g] if g.geom_type == 'Polygon' else getattr(g, 'geoms', [])):
        if p.geom_type != 'Polygon' or p.area < .02: continue
        r = [[Vector((x, y, z)) for x, y in list(q.coords)[:-1]] for q in [p.exterior] + list(p.interiors)]; b0 = len(V); plat = [v for q in r for v in q]; V += plat
        for t in tessellate_polygon(r):
            a, b, c = (plat[i] for i in t); F.append([b0 + i for i in (t if (b - a).cross(c - a).z > 0 else t[::-1])])
        k = b0
        for q in r:  # opstaande rand
            n = len(q); j = len(V); V += [v - Vector((0, 0, .2)) for v in q]; F += [[k + i, k + (i + 1) % n, j + (i + 1) % n, j + i] for i in range(n)]; k += n
    if F: return zet(mesh(naam, V, F, m))
def blok(x0, x1, y0, y1, z0, z1, m): return zet(mesh('blok', [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m))

# ---------- maaiveld uit de BGT, kavel zelf ingericht ----------
bgt = {k: [(f['t'], naar(shape(f['g']))) for f in v] for k, v in json.load(open(OG + '/bgt.json')).items()}
# Inrichting volgens de situatietekening van ARCHIKON (26.141): punten omgerekend naar meters in het gebouwstelsel
kavel = Polygon([(-2.1, -3.05), (17.25, -3.05), (17.3, 64.6), (-2.9, 64.6), (-2.2, 40)]); straatvak = rh(2.2, -6.6, 18.4, -3.05).union(rh(17.2, -3.1, 18.4, 0)); nieuw = kavel.union(straatvak)
zet(mesh('ver', [(-400, -400, -.6), (400, -400, -.6), (400, 400, -.6), (-400, 400, -.6)], [(0, 1, 2, 3)], groen))
for t, g in bgt['wegdeel']:
    f, p = t.get('functie') or t.get('bgt_functie') or '', t.get('plus_fysiek_voorkomen') or ''
    m, z = (klinker if 'klinkers' in p else rijbaan, -.1) if 'rijbaan' in f else (parkeer, -.09) if 'parkeer' in f else (klinker if 'klinkers' in p else tegel, -.03); vlak(g.difference(nieuw), z, m, 'weg')
for t, g in bgt['onbegroeidterreindeel']: vlak(g.difference(nieuw), -.035, erf, 'erf')
for t, g in bgt['begroeidterreindeel']: vlak(g.difference(nieuw), -.02, groen, 'groen')
from shapely.geometry import LineString
half = mat('halfverharding', hex_('cdb48a'), 1, 'ruis', (60, 0)); rood = mat('parkeerklinker', hex_('96594a'), .9, 'steen', (.21, .105), hex_('6b4a40')); hout = mat('hout', hex_('8a6b4a'), .8); water = mat('water', (.05, .07, .07), .05); aarde = mat('aarde', hex_('4a3b2c'), 1, 'ruis', (12, 0))
lijn = [(16.4, 14.8), (16, 17.5), (13.4, 23.3), (11.9, 29), (11.8, 35), (12.1, 40), (12.8, 46), (13.3, 54)]
def glad(p):  # Catmull-Rom door de punten
    p = [np.array(v, float) for v in p]; p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]; u = []
    for a, b, c, e in zip(p, p[1:], p[2:], p[3:]): u += [tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (3 * b - a - 3 * c + e) * t ** 3)) for t in np.linspace(0, 1, 12, endpoint=False)]
    return LineString(u)
as_ = glad(lijn); slinger = as_.buffer(1.05, cap_style=2); DEUR = (24.4, 26.3, 35.2, 37.1, 46.0, 47.9)
hof = Polygon([(17.25, 53.2), (-2.6, 55), (-2.8, 59.6), (17.3, 59.2)]); vakken = [rh(-2.75 + i * 2.5, 59.7, -2.75 + i * 2.5 + 2.42, 64.5) for i in range(8)]; zithoek = Point(10.1, 30.6).buffer(1.55)
wadi = Point(0, 0).buffer(1, 24); wadi = affine_transform(wadi, [1.45, .1, -.35, 7.6, 15.35, 33.4]); wadi = wadi.difference(slinger.buffer(.35))
paden = unary_union([rh(15.62, -3.05, 17.3, 15.2), rh(-2.1, 15.7, 15.2, 17.0), rh(-2.1, -3.05, -1, 55), rh(-1, -1.25, 15.7, 0), rh(6.5, -3.05, 9.1, -1.2)] + [rh(8.5, y - .6, 13, y + .6) for y in DEUR]).difference(hof).difference(slinger.buffer(.01))
paden = paden.difference(Polygon([(g_, y_) for g_, y_ in list(as_.coords)] + [(17.3, 54), (17.3, 15.5)]).buffer(0).intersection(rh(8, 17.2, 17.3, 54)))
hv = unary_union([slinger, hof, zithoek]).difference(unary_union([rh(15.62, -3.05, 17.3, 15.2), rh(-2.1, 15.7, 15.2, 17.0)])); vlak(hv, -.03, half, 'halfverharding'); vlak(paden.difference(zithoek), -.028, tegel, 'pad')
for v in vakken: vlak(v, -.03, rood, 'vak')
borders = [Point(x, y).buffer(1, 12) for x, y in ()]
def border(x, y, a, b, rot=0): return affine_transform(Point(0, 0).buffer(1, 16), [a * math.cos(rot), -b * math.sin(rot), a * math.sin(rot), b * math.cos(rot), x, y])
borders = [border(14.9, 21.6, .7, 1.5, .3), border(10.9, 21.6, .8, 1.5, .5), border(9.9, 33.2, .6, .9), border(13.7, 27.2, .5, 1.6, .3), border(13.6, 38.8, .45, 1.6), border(10.2, 40, .7, 1.4), border(14.3, 43.4, .55, 1.5, -.1), border(11, 50.6, .7, 1.4), border(15.4, 47.3, .7, 1.4), border(10.1, 28.2, .7, .5)]
perk = unary_union(borders + [rh(-.95, -2.6, 6.4, -1.3), rh(9.2, -2.6, 15.5, -1.3)] + [rh(8.6, a, 9.35, b) for a, b in ((19.9, 23.6), (27.1, 28.6), (32.6, 34.4), (37.9, 45.2), (48.7, 52.2))]).difference(unary_union([paden, hv, wadi]))
vlak(perk, -.02, aarde, 'perk'); vlak(kavel.difference(unary_union([paden, hv, perk, wadi] + vakken)), -.025, gras, 'gazon')
# wadi: verdiept, met een laagje water
V, FF = [], []; ringen = [(1, -.025), (.86, -.16), (.68, -.34), (.5, -.4)]; cxy = wadi.centroid; rn_ = list(wadi.exterior.coords)[:-1]; nr = len(rn_)
for sch, z in ringen: V += [(cxy.x + (x - cxy.x) * sch, cxy.y + (y - cxy.y) * sch, z) for x, y in rn_]
for k in range(3): FF += [[k * nr + i, k * nr + (i + 1) % nr, (k + 1) * nr + (i + 1) % nr, (k + 1) * nr + i] for i in range(nr)]
FF.append([3 * nr + i for i in range(nr)]); zet(mesh('wadi', V, FF, gras)); vlak(Polygon([(cxy.x + (x - cxy.x) * .72, cxy.y + (y - cxy.y) * .72) for x, y in rn_]), -.3, water, 'water')
# straatzijde: stoep en twee langsparkeerplaatsen
lang = [rh(3.6, -6.55, 9.0, -4.6), rh(9.1, -6.55, 14.5, -4.6)]; vlak(straatvak.difference(unary_union(lang)), -.03, tegel, 'stoep')
for v in lang: vlak(v, -.06, rood, 'langsvak')
def haagje(x0, x1, y0, y1, h=.75): blok(x0, x1, y0, y1, -.03, h, haag)
for x0, x1 in ((-.95, 6.4), (9.2, 15.5)): haagje(x0, x1, -3.0, -2.6, .7)
haagje(7.6, 8.0, 11.4, 15.2, 1.1); haagje(-.9, 14.9, 15.25, 15.6, .9); haagje(14.6, 14.95, 11.4, 15.25, .9); haagje(16.85, 17.2, 17, 53, 1.15); haagje(-2.15, -2.05, 0, 55, 1.7); haagje(17.05, 17.3, 59.7, 64.5, 1.1)
for x, y, rot in ((14.2, 29.9, .35), (14.35, 45.2, -.15)):  # banken met zicht op de wadi
    for a, b, c0, c1 in ((-.22, .22, .42, .48), (-.26, -.2, .55, .85)): o = blok(a, b, -.8, .8, c0, c1, hout); o.location = (x, y, 0); o.rotation_euler = (0, 0, rot)
    for q in (-.65, .65): o = blok(-.2, .2, q - .04, q + .04, -.03, .42, staal); o.location = (x, y, 0); o.rotation_euler = (0, 0, rot)
blok(9.75, 10.45, 29.7, 31.5, .7, .76, hout); blok(10.05, 10.15, 29.9, 31.3, -.03, .7, hout); blok(9.2, 9.48, 29.7, 31.5, .4, .45, hout); blok(10.72, 11, 29.7, 31.5, .4, .45, hout)
for q in (30, 31.2): blok(9.25, 10.95, q - .04, q + .04, .3, .4, hout); blok(9.3, 9.4, q - .04, q + .04, -.03, .4, hout); blok(10.8, 10.9, q - .04, q + .04, -.03, .4, hout)

# ---------- buurpanden: metselwerk, daken, ramen ----------
from PIL import Image
foto = np.asarray(Image.open(OG + '/luchtfoto.jpg').convert('RGB')).astype(float)
def fotokleur(x, y):
    rx, ry = (M @ [x, y, 0, 1])[:2]; u, v = int((rx + 80900 - 80880) / 150 * 2500), int((382625 - ry - 382500) / 150 * 2500)
    return foto[max(0, v - 3):v + 4, max(0, u - 3):u + 4].reshape(-1, 3).mean(0) if 0 <= u < 2500 and 0 <= v < 2500 else np.array([110, 105, 100.])
omg = [(np.c_[np.array(o), np.ones(len(o))] @ I.T)[:, :3] for s, p, m, o, h in d['vlakken'] if s == 'C']
for o in list(bpy.data.objects):
    if o.get('pad') == 'omgeving': bpy.data.objects.remove(o)
ouder = {}
def zoek(a):
    while ouder.setdefault(a, a) != a: ouder[a] = ouder[ouder[a]]; a = ouder[a]
    return a
sl = [[tuple(np.round(v, 1)) for v in p] for p in omg]
for r in sl:
    for a in r[1:]: ouder[zoek(a)] = zoek(r[0])
pand = {}
for p, r in zip(omg, sl): pand.setdefault(zoek(r[0]), []).append(p)
R = {}
def voeg(m, pts, wijs=None):
    V, F = R.setdefault(m.name, (m, [], []))[1:]; b0 = len(V); q = [Vector(v) for v in pts]; V += q
    for t in tessellate_polygon([q]):
        a, b, c = (q[i] for i in t); F.append([b0 + i for i in (t if wijs is None or (b - a).cross(c - a).dot(wijs) > 0 else t[::-1])])
for k, vl in pand.items():
    alle = np.vstack(vl); top, x, y = alle[:, 2].max(), alle[:, 0].mean(), alle[:, 1].mean(); rnd = random.Random(int(abs(x * 7 + y * 13))); mm = bmuur[rnd.randrange(4)]
    if np.hypot(x - 8, y - 15) > 110: continue
    wanden, kl, opp = {}, np.zeros(3), 0; schuin = []
    for p in vl:
        q = [Vector(v) for v in p]; n = Vector((0, 0, 0))
        for a, b in zip(q, q[1:] + q[:1]): n += (a - q[0]).cross(b - q[0])
        if n.length < 1e-6: continue
        A_ = n.length; n.normalize(); c = p.mean(0)
        if abs(n.z) > .97: voeg(bdak['plat'], p)
        elif abs(n.z) > .2: schuin.append(p); kl += fotokleur(c[0], c[1]) * A_; opp += A_
        else:  # driehoeken in hetzelfde vlak samenvoegen tot hele gevels
            if n.x < -1e-3 or (abs(n.x) <= 1e-3 and n.y < 0): n = -n
            sl_ = (round(math.atan2(n.y, n.x) * 25), round(n.dot(q[0]) * 5)); wanden.setdefault(sl_, [n, []])[1].append(q); voeg(mm, p)
    for p in schuin: voeg(bdak['oranje' if kl[0] > 1.12 * kl[2] else 'grijs'], p)
    for n, qs in wanden.values():
        n = Vector((n.x, n.y, 0)).normalized(); u = Vector((-n.y, n.x, 0)); q = [v for r in qs for v in r]; c = np.mean([tuple(v) for v in q], 0)
        if np.hypot(c[0] - 8, c[1] - 15) > 70: continue
        pl = unary_union([Polygon([(v.dot(u), v.z) for v in r]).buffer(.01) for r in qs]); hoog = pl.bounds[3]; u0, u1 = pl.bounds[0], pl.bounds[2]; basis = q[0] - u * q[0].dot(u); basis.z = 0
        aantal = int((u1 - u0 + .15) // 3) if 22.5 < c[0] < 26 and c[1] > 18 else int((u1 - u0 - .6) // (2.75 if hoog > 3.3 else 2.9))
        for i in range(aantal):
            m0 = u0 + (u1 - u0) * (i + .5) / aantal
            if hoog <= 3.3 or 22.5 < c[0] < 26 and c[1] > 18: vak = [(1.15, 0, 2.05, 'g')] if 22.5 < c[0] < 26 and c[1] > 18 and abs(n.x) > .8 else []
            else: vak = [(.48, 0, 2.15, 'd')] if i % 3 == 1 else [(.85, .75, 2.3, 'r')]; vak += [(.7, 3.55, 4.95, 'r')]
            for hb, z0, z1, s in vak:
                if not pl.contains(rh(m0 - hb - .15, max(z0, .02), m0 + hb + .15, z1 + .15)): continue
                hk = lambda e, a, z_0, z_1, l=m0, r_=hb: [basis + u * (l + sgn * (r_ + a)) + n * e + Vector((0, 0, zz)) for sgn, zz in ((-1, z_0), (1, z_0), (1, z_1), (-1, z_1))]
                for tek in (1, -1):  # aan beide zijden: de normaal van 3DBAG is niet overal betrouwbaar
                    voeg(garage if s == 'g' else kozwit, hk(.03 * tek, .07, z0, z1 + .07), n * tek)
                    if s != 'g': voeg(ruit if s == 'r' else deur[rnd.randrange(4)], hk(.045 * tek, -.01, z0 + (.07 if s == 'r' else 0), z1), n * tek)
for m, V, F in R.values(): zet(mesh(m.name, V, F, m))

# ---------- bomen, struiken ----------
def boom(h, r, n, m, zaad):
    rn = random.Random(zaad); V, F, V2, F2 = [], [], [], []
    def tak(a, b, ra, rb):
        ax = (b - a).normalized(); u = ax.orthogonal().normalized(); w = ax.cross(u); k = len(V2)
        for p, q in ((a, ra), (b, rb)): V2.extend(p + (u * math.cos(i * math.pi / 4) + w * math.sin(i * math.pi / 4)) * q for i in range(8))
        F2.extend([k + i, k + (i + 1) % 8, k + 8 + (i + 1) % 8, k + 8 + i] for i in range(8))
    top = Vector((0, 0, h * .62)); tak(Vector((0, 0, -.1)), top, .05 * r + .04, .03 * r); klont = []
    for i in range(16):
        a, e = rn.uniform(0, 6.28), rn.uniform(-.25, 1.4); c = Vector((math.cos(a) * math.cos(e) * r * .68, math.sin(a) * math.cos(e) * r * .68, h - r * 1.15 + math.sin(e) * r * .75)); klont.append((c, r * rn.uniform(.34, .52))); tak(Vector((0, 0, h * rn.uniform(.33, .6))), c, .018 * r, .006 * r)
    for i in range(n):
        c, q = klont[rn.randrange(16)]; v = Vector((rn.gauss(0, 1), rn.gauss(0, 1), rn.gauss(0, .85))).normalized() * q * rn.uniform(.55, 1.05) + c; s = rn.uniform(.045, .085) * (1 + r * .12)
        a = Vector((rn.gauss(0, 1), rn.gauss(0, 1), rn.gauss(0, .5))).normalized(); b = a.orthogonal().normalized(); k = len(V); V += [v - a * s, v + b * s * .6, v + a * s, v - b * s * .6]; F.append((k, k + 1, k + 2, k + 3))
    return mesh('kroon', V, F, m), mesh('stam', V2, F2, stam, True)
soort = [boom(8.5, 2.7, 26000, blad[0], 1), boom(6, 1.8, 15000, blad[1], 2), boom(13, 4.6, 42000, blad[2], 3)]
plek = [(1, 12.3, 19.2, 1), (1, 9.9, 42.4, .8), (1, 16.2, 43.9, 1), (0, 16, 50.6, .85), (1, 15.9, 23.6, .85), (1, 1.4, 13.4, .75), (0, -5.5, 63, .9), (2, 3, 71, 1), (2, 12, 72, .9), (2, -13, 70, .95), (0, 32.5, 31, .8), (1, 33, 14, .9), (0, 20.5, 66, .9)] + [(0, *g.coords[0][:2], .95) for t, g in bgt.get('vegetatieobject_punt', [])]
for s, x, y, k in plek:
    r = random.uniform(0, 6)
    for me in soort[s]: zet(me, (x, y, -.03), r, k)
struik = boom(1.2, .75, 5000, blad[2], 5)[0]
for t, g in bgt['begroeidterreindeel']:
    a, b, c, e = g.bounds; n = 0
    while n < min(60, g.area * .5):
        n += 1; p = Point(random.uniform(a, c), random.uniform(b, e))
        if g.buffer(-.4).contains(p) and not kavel.contains(p): zet(struik, (p.x, p.y, -.25), random.uniform(0, 6), random.uniform(.7, 1.1))
def pol(kleur, zaad, h=.45):  # bloeiende vaste plant
    rn = random.Random(zaad); V, F = [], []; V2, F2 = [], []
    for i in range(150):
        a, r = rn.uniform(0, 6.28), rn.uniform(0, .1); b = Vector((math.cos(a) * r, math.sin(a) * r, 0)); t = b + Vector((math.cos(a) * rn.uniform(.05, .28), math.sin(a) * rn.uniform(.05, .28), h * rn.uniform(.5, 1))); w = Vector((-math.sin(a), math.cos(a), 0)) * .012; k = len(V); V += [b - w, b + w, t]; F.append((k, k + 1, k + 2))
        if i % 2 == 0:
            for j in range(3): e = t + Vector((rn.gauss(0, .02), rn.gauss(0, .02), rn.uniform(-.06, .03))); q = Vector((rn.gauss(0, 1), rn.gauss(0, 1), rn.gauss(0, 1))).normalized(); g = q.orthogonal().normalized(); k = len(V2); z = rn.uniform(.012, .026); V2 += [e - q * z, e + g * z, e + q * z, e - g * z]; F2.append((k, k + 1, k + 2, k + 3))
    return mesh('pol', V, F, blad[1]), mesh('bloem', V2, F2, mat('bloem', hex_(kleur), .7))
pollen = [pol(k, i, h) for i, (k, h) in enumerate((('8a6fb5', .6), ('d58aa6', .45), ('e9e4d8', .5), ('7b7fc4', .4), ('e2b85a', .5), ('b0476a', .55)))]
def strooi(g, n, soorten, z=-.03):
    a, b, c, e = g.bounds; t = 0
    while n > 0 and t < 20000:
        t += 1; p = Point(random.uniform(a, c), random.uniform(b, e))
        if g.contains(p):
            n -= 1; r, k = random.uniform(0, 6), random.uniform(.7, 1.25)
            for me in random.choice(soorten): zet(me, (p.x, p.y, z), r, k)
for b_ in borders: strooi(b_.intersection(perk), int(b_.area * 11), random.sample(pollen, 3))
strooi(perk.difference(unary_union(borders)), 330, pollen); riet = [pol('9aa56a', 9, .8), pol('8a6fb5', 8, .7)]; strooi(wadi.difference(affine_transform(wadi, [.78, 0, 0, .78, cxy.x * .22, cxy.y * .22])), 110, riet, -.1)
for x, y in ((0, -2), (2.4, -1.9), (4.6, -2), (10.6, -2), (12.7, -1.9), (14.6, -2), (9, 21.5), (9, 40.6), (9, 43.6), (9, 51)): zet(struik, (x, y, -.35), y, random.uniform(.5, .75))

# ---------- auto's, mensen, lantaarns ----------
def auto(x, y, rot, kleur, bus=False):
    lak = mat('lak', hex_(kleur), .22, metaal=.3); H = 1.95 if bus else 1.46; Lh = 2.35 if bus else 2.12; hoek = lambda px, z, w: [(px, -w, z), (px, w, z)]
    def romp(prof, w0, w1, m):  # zijprofiel met taps toelopende breedte
        V = []; zs = [z for _, z in prof]; zl, zh = min(zs), max(zs)
        for px, z in prof: w = w0 + (w1 - w0) * (z - zl) / (zh - zl); V += hoek(px, z, w)
        n = len(prof); F = [[2 * i, 2 * ((i + 1) % n), 2 * ((i + 1) % n) + 1, 2 * i + 1] for i in range(n)]; me = mesh('auto', V, F, m, True); me2 = [[2 * i for i in range(n)][::-1], [2 * i + 1 for i in range(n)]]
        me = mesh('auto', V, F + me2, m, True); o = zet(me, (x, y, -.09), rot); b = o.modifiers.new('b', 'BEVEL'); b.width = .07; b.segments = 4; b.limit_method = 'ANGLE'
    romp([(-Lh, .3), (Lh, .3), (Lh, .62), (Lh - .1, .78), (1.05, .93), (-Lh + .05, .95), (-Lh, .7)], .88, .84, lak)
    dak = [(1.15, .9), (.45 if not bus else .95, H), (-1.55, H), (-Lh + .1, .92)]; romp(dak, .8, .62 if not bus else .72, ruit); romp([(.42 if not bus else .9, H - .06), (.38, H + .02), (-1.45, H + .02), (-1.6, H - .06)], .66 if not bus else .75, .6 if not bus else .7, lak)
    ca, sa = math.cos(rot), math.sin(rot)
    for px in (-1.32, 1.36):
        for py in (-.8, .8):
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=.32, depth=.2, location=(x + px * ca - py * sa, y + px * sa + py * ca, .23), rotation=(math.pi / 2, 0, rot)); bpy.context.object.data.materials.append(zwart)
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=.2, depth=.22, location=(x + px * ca - py * sa, y + px * sa + py * ca, .23), rotation=(math.pi / 2, 0, rot)); bpy.context.object.data.materials.append(staal)
q = math.pi / 2
for a in ((6.2, -5.6, 0, 'c9ccce'), (22.9, -4.0, q, '7e1f1c'), (25.5, -4.0, -q, '4a4e52'), (31, -4.0, q, 'dadcdc'), (-21, 3, q, '2b2d30'), (-14.2, -18.5, 1.5, 'd9dadb'), (30, -8.2, 0, '34495e'), (-1.5, 62.1, q, '2f4a5e'), (3.5, 62.1, -q, 'd6d7d5'), (6, 62.1, q, '3a3d40'), (13.5, 62.1, q, '8c2f28')): auto(*a)
auto(-16.8, 3, q, 'e6e6e3', True)
def mens(x, y, rot, h, jas, broek, haar, stap=.22, z=-.03):
    k = h / 1.75; huid = mat('huid', hex_('d9a78a'), .6); ca, sa = math.cos(rot), math.sin(rot)
    def bol(px, py, pz, a, b, c, m, kant=0):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1, location=(x + (px * ca - py * sa) * k, y + (px * sa + py * ca) * k, z + pz * k), rotation=(0, kant, rot)); o = bpy.context.object; o.scale = (a * k, b * k, c * k); o.data.materials.append(m); bpy.ops.object.shade_smooth()
    j, b, hm = mat('jas', hex_(jas), .9), mat('broek', hex_(broek), .9), mat('haar', hex_(haar), .8)
    for s in (-1, 1): bol(s * stap * .5, s * .09, .47, .085, .085, .46, b, -s * stap); bol(s * stap * 1.05 + .05, s * .09, .05, .14, .05, .05, zwart); bol(-s * .1, s * .25, 1.12, .055, .055, .33, j, s * .3); bol(-s * .19, s * .26, .82, .045, .035, .06, huid)
    bol(0, 0, 1.15, .13, .21, .33, j); bol(0, 0, .92, .13, .17, .16, b); bol(0, 0, 1.63, .095, .08, .125, huid); bol(-.02, 0, 1.67, .1, .09, .11, hm); bol(0, 0, 1.47, .05, .05, .09, huid)
for p in ((1.6, -3.8, 0, 1.78, '2f4858', '2b2f3a', '3a2a1e'), (1.5, -4.35, 0, 1.68, 'b5533c', '39465a', '7a5634'), (22, -12.4, math.pi, 1.8, '4b5d3a', '6b6250', '9a9a98'), (8.6, 16.2, .4, 1.7, 'd8cdb8', '2d3a55', '2a1d14'), (9.7, 16.5, 3.5, 1.82, '3d4f6b', '55504a', '4a3626'), (12.2, 40.4, q, 1.8, '6a7d8c', '3a3a3c', '5a4230'), (11.65, 40.7, q, 1.66, 'a64b4b', '2c3446', 'b08a50'), (13.2, 25.2, 2.2, 1.2, 'e0b040', '40587a', '8a6238'), (14.3, 25.6, 2.6, 1.74, '56705a', '2f3340', '6a4a30'), (16.4, 8.5, -q, 1.76, '505860', '2a2c30', '2a1d14'), (3.2, 57.6, 2.8, 1.77, '7a6a58', '2b2f3a', '3a2a1e')): mens(*p)
for t, g in bgt.get('paal', []):
    x, y = g.coords[0][:2]; bpy.ops.mesh.primitive_cylinder_add(radius=.05, depth=5, location=(x, y, 2.45)); bpy.context.object.data.materials.append(staal); blok(x - .1, x + .1, y - .1, y + .5, 4.9, 5.0, staal)

# ---------- licht: 21 juni, 19.00 uur, echte zonnestand ----------
az, alt = math.radians(277), math.radians(25); zon = I[:3, :3] @ np.array([math.sin(az) * math.cos(alt), math.cos(az) * math.cos(alt), math.sin(alt)])
if MODE == 'top': POS[2] = 90
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; s = w.node_tree.nodes.new('ShaderNodeTexSky'); s.sky_type = 'NISHITA'; s.sun_disc = False; s.sun_elevation = alt; s.sun_rotation = math.atan2(zon[0], zon[1]); w.node_tree.links.new(s.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .3
l = bpy.data.lights.new('zon', 'SUN'); l.energy = 4.2; l.angle = math.radians(.6); l.color = (1, .86, .7); o = bpy.data.objects.new('zon', l); o.rotation_euler = Vector(zon).to_track_quat('Z', 'Y').to_euler(); col.objects.link(o)
c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); col.objects.link(o); sc.camera = o; o.location = POS; sc.render.engine = 'CYCLES'; y = sc.cycles; y.device = 'CPU'; y.samples = SP; y.use_adaptive_sampling = True; y.adaptive_threshold = .06; y.use_denoising = True; y.max_bounces = 6; y.diffuse_bounces = 3
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .1; sc.render.resolution_x, sc.render.resolution_y = B, B // 2
if MODE == 'top': c.type = 'ORTHO'; c.ortho_scale = 90; sc.render.resolution_y = B; c.clip_end = 300
else: c.type = 'PANO'; c.panorama_type = 'EQUIRECTANGULAR'; c.clip_start = .02; o.rotation_euler = (math.pi / 2, 0, 0)
if MODE == 'id':
    ids = {}
    for i, m in enumerate(bpy.data.materials):
        m.use_nodes = True; t = m.node_tree; t.nodes.clear(); e = t.nodes.new('ShaderNodeEmission'); g = m.name.split('.')[0]; ids.setdefault(g, len(ids) + 1); e.inputs[0].default_value = (*[ids[g] * 3 / 255] * 3, 1); u = t.nodes.new('ShaderNodeOutputMaterial'); t.links.new(e.outputs[0], u.inputs[0])
    json.dump(ids, open(UIT + '.json', 'w')); bg.inputs[1].default_value = 0; y.samples = 1; y.use_denoising = False; y.use_adaptive_sampling = False; y.filter_width = .01; sc.view_settings.view_transform = 'Raw'; sc.view_settings.look = 'None'; sc.view_settings.exposure = 0; sc.render.dither_intensity = 0
sc.render.image_settings.file_format = 'JPEG' if UIT.endswith('jpg') else 'PNG'; sc.render.image_settings.quality = 93; sc.render.filepath = UIT; bpy.ops.render.render(write_still=True)
