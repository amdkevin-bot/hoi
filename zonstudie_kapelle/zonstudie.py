"""Bezonningsstudie Kerkplein 65-67 Kapelle: schaduw nieuw plan vs bestaand op de omgeving.
Invoer: model_export.txt (VO-model, lokale mm t.o.v. peil), 3D BAG-panden (omgeving.json, lokale mm),
BGT/BRK uit de situatie-werkmap, AHN-maaiveld. Uitvoer: 3 A3-bladen SVG (21 mrt, 21 jun, 21 dec) + stats.json.
"""
import json, math, datetime, os, sys
import numpy as np, pyproj
from shapely.geometry import Polygon, shape, box, Point, MultiPolygon, LineString
from shapely.ops import unary_union
from shapely.prepared import prep

SP = '/tmp/claude-0/s/854340232046/scratchpad/'
EXPORT = '/home/user/hoi/tekenset_kapelle/data/model_export.txt'
OMG = SP + 'bag3d/omgeving.json'
MV = '/home/user/hoi/tekenset_kapelle/model/maaiveld_ahn.json'
W = SP + 'sitwork/w/'
LOGO = json.load(open(SP + 'sitdev/assets/logo_a.json')) if os.path.exists(SP + 'sitdev/assets/logo_a.json') else \
    json.load(open(SP + 'sitskill/situatie-vo/assets/logo_a.json'))
OUT = sys.argv[1] if len(sys.argv) > 1 else SP + 'zon/out/'
os.makedirs(OUT, exist_ok=True)

O = np.array([55700.7724, 389523.4976]); AX = np.array([-0.000306792, -0.000951776]); AY = np.array([0.000951776, -0.000306792])
def l2rd(xy):  # lokale mm -> RD m
    xy = np.asarray(xy, float); return O + xy[..., 0:1] * AX + xy[..., 1:2] * AY
Minv = np.linalg.inv(np.array([AX, AY]).T)
def rd2l(xy): return (np.asarray(xy, float) - O) @ Minv.T

# ---------- maaiveld (mm t.o.v. peil, lokale grid)
mv = json.load(open(MV)); XS, YS, ZG = np.array(mv['xs'], float), np.array(mv['ys'], float), np.array(mv['z'], float)
def mvz(x, y):
    i = np.clip(np.interp(x, XS, np.arange(len(XS))), 0, len(XS) - 1.001); j = np.clip(np.interp(y, YS, np.arange(len(YS))), 0, len(YS) - 1.001)
    i0, j0 = i.astype(int), j.astype(int); fi, fj = i - i0, j - j0
    return ZG[j0, i0] * (1 - fi) * (1 - fj) + ZG[j0, i0 + 1] * fi * (1 - fj) + ZG[j0 + 1, i0] * (1 - fi) * fj + ZG[j0 + 1, i0 + 1] * fi * fj
ZFAR = float(np.median(ZG))   # buiten het AHN-raster: mediane maaiveldhoogte

# ---------- nieuw gebouw: vlakken uit de modelexport
CASTER = ('Casco/', 'Dak/', 'Buitentrap/', 'Trappenhuis/', 'Balkons/')
new_faces = []; cur = None
for ln in open(EXPORT, encoding='utf-8'):
    if ln.startswith('S'):
        p = ln.split('|')[1]; rel = p.split('Appartementengebouw/', 1)[-1]
        cur = rel.startswith(CASTER)
    elif ln.startswith('F') and cur:
        v = np.array([float(x) for x in ln.split('|')[2].split(',')]).reshape(-1, 3)
        if v[:, 2].max() > 50: new_faces.append(v)
print('nieuw: vlakken', len(new_faces))

# ---------- omgeving: 3D BAG-driehoeken
omg = json.load(open(OMG))
kav_rd = Polygon(json.load(open(W + 'kavel.json')))
kav_l = Polygon(rd2l(np.array(kav_rd.exterior.coords)))
nb, exist = [], []
for p in omg['panden'] + omg.get('drop', []):
    T = np.array(p['t'], float)
    c = T.reshape(-1, 3)[:, :2].mean(axis=0)
    (exist if kav_l.buffer(-500).contains(Point(c)) else nb).append(T)
print('buurpanden', len(nb), 'bestaand op kavel', len(exist))

# ---------- zonnestand (NOAA), lokale tijd -> UTC
tr = pyproj.Transformer.from_crs(28992, 4326, always_xy=True); trb = pyproj.Transformer.from_crs(4326, 28992, always_xy=True)
C_RD = np.array(kav_rd.centroid.coords[0]); LON, LAT = tr.transform(*C_RD)
x1, y1 = trb.transform(LON, LAT + 0.001); CONV = math.degrees(math.atan2(x1 - C_RD[0], y1 - C_RD[1]))  # ware noord in grid
def sunpos(dt_utc):
    doy = dt_utc.timetuple().tm_yday; h = dt_utc.hour + dt_utc.minute / 60
    g = 2 * math.pi / 365 * (doy - 1 + (h - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    de = 0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g)
    tst = h * 60 + eqt + 4 * LON; ha = math.radians(tst / 4 - 180); la = math.radians(LAT)
    cz = math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(ha)
    alt = 90 - math.degrees(math.acos(max(-1, min(1, cz))))
    az = (math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(de) * math.cos(la))) + 180) % 360
    if alt > -0.8: alt += 1.02 / math.tan(math.radians(alt + 10.3 / (alt + 5.11))) / 60   # refractie
    return az, alt
def sunrise_set(d, tz):
    pts = []
    for m in range(0, 24 * 60, 2):
        t = datetime.datetime(d.year, d.month, d.day) + datetime.timedelta(minutes=m)
        pts.append((t, sunpos(t - datetime.timedelta(hours=tz))[1]))
    up = [t for (t, a), (t2, a2) in zip(pts, pts[1:]) if a < 0 <= a2]; dn = [t for (t, a), (t2, a2) in zip(pts, pts[1:]) if a >= 0 > a2]
    return up[0], dn[0]

# ---------- schaduw
def project(faces, az, alt):
    """faces: lijst Nx3 (lokale mm). Schaduw op het maaiveld, als RD-polygonen."""
    gaz = math.radians(az + CONV); ta = math.tan(math.radians(max(alt, 0.5)))
    # richting van de schaduw (weg van de zon) in lokale mm: RD-eenheidsvector -> lokaal
    d_rd = -np.array([math.sin(gaz), math.cos(gaz)])
    d_l = (d_rd @ Minv.T); d_l = d_l / np.linalg.norm(d_l)   # Minv schaalt naar mm, alleen richting telt
    out = []
    for f in faces:
        zg = mvz(f[:, 0], f[:, 1])
        for _ in range(2):
            L = np.clip((f[:, 2] - zg) / ta, 0, 400000)
            q = f[:, :2] + L[:, None] * d_l
            zg = np.where((q[:, 0] > XS[0]) & (q[:, 0] < XS[-1]) & (q[:, 1] > YS[0]) & (q[:, 1] < YS[-1]), mvz(q[:, 0], q[:, 1]), ZFAR)
        P = Polygon(l2rd(q))
        if not P.is_valid: P = P.buffer(0)
        if P.area > 1e-4: out.append(P)
        # vlak zelf (dak/vloer) hoort ook bij de schaduwmassa
        F = Polygon(l2rd(f[:, :2]))
        if F.is_valid and F.area > 1e-4: out.append(F)
    return unary_union(out)

def footprint(faces):
    ps = []
    for f in faces:
        P = Polygon(l2rd(f[:, :2]))
        if P.is_valid and P.area > 0.01: ps.append(P)
    return unary_union(ps).buffer(0.05, join_style=2).buffer(-0.05, join_style=2)
tri = lambda Ts: [t for T in Ts for t in T]
NB_T, EX_T = tri(nb), tri(exist)
FP_NEW, FP_EX = footprint(new_faces), footprint(EX_T)
FP_NB = footprint(NB_T)
print('footprint nieuw', round(FP_NEW.area), 'bestaand op kavel', round(FP_EX.area), 'm2')

# ---------- ondergrond
def feats(n):
    fn = W + f'bgt_{n}.json'
    if not os.path.exists(fn): return []
    out = []
    for ft in json.load(open(fn))['features']:
        if ft['properties'].get('eind_registratie'): continue
        try: out.append((shape(ft['geometry']).buffer(0), ft['properties']))
        except Exception: pass
    return out
BG = {k: feats(k) for k in ('wegdeel', 'ondersteunendwegdeel', 'begroeidterreindeel', 'onbegroeidterreindeel', 'waterdeel', 'pand', 'overigbouwwerk')}
PERC = [shape(f['geometry']).buffer(0) for f in json.load(open(W + 'perc.json'))['features']]
BUURGROND = unary_union([p for p in PERC if p.intersection(kav_rd).area < 0.5 * p.area]).difference(kav_rd)
# openbare ruimte (wegen) niet als 'buurtuin' meetellen
WEG = unary_union([g for g, _ in BG['wegdeel'] + BG['ondersteunendwegdeel']])
TUINEN = BUURGROND.difference(WEG).difference(FP_NB)

# ---------- momenten
YEAR = 2026
DAYS = [('21 maart', datetime.date(YEAR, 3, 21), 1, 'equinox, wintertijd'),
        ('21 juni', datetime.date(YEAR, 6, 21), 2, 'langste dag, zomertijd'),
        ('21 december', datetime.date(YEAR, 12, 21), 1, 'kortste dag, wintertijd')]
HOURS = [9, 12, 15, 18]

# ---------- tekenen
SCALE = 500; K = 1000 / SCALE   # mm papier per m
PW, PH = 420, 297
PANW, PANH, GAP = 152, 132, 4
MX0, MY0 = 14, 15
BLUE = '#1F5FA8'
CEN = np.array(kav_rd.centroid.coords[0]) + np.array([2.0, 3.0])
def f_(v): return ('%.2f' % v).rstrip('0').rstrip('.')
def esc(s): return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
def T_(x, y, s, size, **o):
    a = ' '.join(f'{k.replace("_", "-")}="{v}"' for k, v in o.items())
    return f'<text x="{f_(x)}" y="{f_(y)}" font-size="{size}" {a}>{esc(s)}</text>'
def polys(g):
    if g is None or g.is_empty: return []
    if isinstance(g, Polygon): return [g]
    return [x for x in getattr(g, 'geoms', []) if isinstance(x, Polygon)] + [y for x in getattr(g, 'geoms', []) if isinstance(x, MultiPolygon) for y in x.geoms]
def pathd(g, P):
    d = []
    for p in polys(g):
        for ring in [p.exterior] + list(p.interiors):
            d.append('M' + ' L'.join('%s %s' % tuple(f_(c) for c in P(*q)) for q in ring.coords) + 'Z')
    return ' '.join(d)

def panel(px, py, day, date, tz, hour, stats):
    cx, cy = px + PANW / 2, py + PANH / 2
    P = lambda x, y: (cx + (x - CEN[0]) * K, cy - (y - CEN[1]) * K)
    hw, hh = PANW / 2 / K, PANH / 2 / K
    VIEW = box(CEN[0] - hw, CEN[1] - hh, CEN[0] + hw, CEN[1] + hh)
    cid = f'c{day[:2]}{hour}'
    s = [f'<clipPath id="{cid}"><rect x="{px}" y="{py}" width="{PANW}" height="{PANH}"/></clipPath>', f'<g clip-path="url(#{cid})">',
         f'<rect x="{px}" y="{py}" width="{PANW}" height="{PANH}" fill="#f6f3ee"/>']
    V2 = VIEW.buffer(5)
    for k, fill, st in (('begroeidterreindeel', '#e3ebd3', 'none'), ('onbegroeidterreindeel', '#efe9df', 'none'), ('ondersteunendwegdeel', '#ebe4d8', 'none'),
                        ('wegdeel', '#e2d8ca', 'none'), ('waterdeel', '#cfe0ec', 'none')):
        g = unary_union([q for q, _ in BG[k] if q.intersects(V2)]).intersection(V2)
        if not g.is_empty: s.append(f'<path d="{pathd(g, P)}" fill="{fill}" stroke="{st}"/>')
    for p in PERC:
        if p.intersects(V2): s.append(f'<path d="{pathd(p, P)}" fill="none" stroke="#b9b2a6" stroke-width="0.12" stroke-dasharray="1 0.6"/>')
    dt_loc = datetime.datetime(date.year, date.month, date.day, hour)
    az, alt = sunpos(dt_loc - datetime.timedelta(hours=tz))
    info = dict(dag=day, uur=hour, az=round(az, 1), alt=round(alt, 1))
    if alt <= 0.5:
        s.append(f'<rect x="{px}" y="{py}" width="{PANW}" height="{PANH}" fill="#5d6068" fill-opacity="0.35"/>')
        nbg = FP_NB.intersection(V2)
        s.append(f'<path d="{pathd(nbg, P)}" fill="#fbfaf7" stroke="#7d786f" stroke-width="0.18"/>')
        s.append(f'<path d="{pathd(FP_NEW, P)}" fill="#5b5f66" stroke="#222" stroke-width="0.3"/>')
        s.append(f'<path d="{pathd(kav_rd, P)}" fill="none" stroke="#c0392b" stroke-width="0.4" stroke-dasharray="2.4 0.8 0.5 0.8"/>')
        s.append('</g>')
        s.append(T_(cx, cy, 'zon onder', 5, text_anchor='middle', fill='#fff', font_weight='bold'))
        info.update(onder=True); stats.append(info)
    else:
        S_nb = project(NB_T, az, alt).intersection(V2)
        S_ex = project(EX_T, az, alt).intersection(V2)
        S_nw = project(new_faces, az, alt).intersection(V2)
        SB, SN = unary_union([S_nb, S_ex]), unary_union([S_nb, S_nw])
        both = SB.intersection(SN)
        extra = SN.difference(SB).difference(FP_NEW)
        gone = SB.difference(SN).difference(FP_EX.difference(FP_NEW))
        s.append(f'<path d="{pathd(both, P)}" fill="#4d525c" fill-opacity="0.38" stroke="none"/>')
        s.append(f'<path d="{pathd(gone, P)}" fill="#7fb069" fill-opacity="0.55" stroke="#4f7d3a" stroke-width="0.12"/>')
        s.append(f'<path d="{pathd(extra, P)}" fill="#e4572e" fill-opacity="0.62" stroke="#a83212" stroke-width="0.15"/>')
        # panden er bovenop (schaduw op het maaiveld)
        nbg = FP_NB.intersection(V2)
        s.append(f'<path d="{pathd(nbg, P)}" fill="#fbfaf7" stroke="#7d786f" stroke-width="0.18"/>')
        s.append(f'<path d="{pathd(FP_EX, P)}" fill="none" stroke="#333" stroke-width="0.25" stroke-dasharray="1.2 0.8"/>')
        s.append(f'<path d="{pathd(FP_NEW, P)}" fill="#5b5f66" stroke="#222" stroke-width="0.3"/>')
        s.append(f'<path d="{pathd(kav_rd, P)}" fill="none" stroke="#c0392b" stroke-width="0.4" stroke-dasharray="2.4 0.8 0.5 0.8"/>')
        s.append('</g>')
        # zonrichting-pijl in de hoek
        gaz = math.radians(az + CONV)
        ax, ay = px + PANW - 12, py + PANH - 12
        ux, uy = math.sin(gaz), -math.cos(gaz)
        s.append(f'<circle cx="{ax}" cy="{ay}" r="8" fill="#fff" fill-opacity="0.9" stroke="#999" stroke-width="0.15"/>')
        s.append(f'<circle cx="{f_(ax + ux * 5.5)}" cy="{f_(ay + uy * 5.5)}" r="1.8" fill="#f2b632" stroke="#b07d0e" stroke-width="0.2"/>')
        s.append(f'<path d="M{f_(ax + ux * 3.4)} {f_(ay + uy * 3.4)} L{f_(ax - ux * 5)} {f_(ay - uy * 5)}" stroke="#333" stroke-width="0.35" marker-end="url(#pijl)"/>')
        ex_t = extra.intersection(TUINEN).area; gone_t = gone.intersection(TUINEN).area
        info.update(extra=round(extra.area, 1), extra_buren=round(ex_t, 1), minder=round(gone.area, 1), minder_buren=round(gone_t, 1))
        stats.append(info)
    s.append(f'<rect x="{px}" y="{py}" width="{PANW}" height="{PANH}" fill="none" stroke="#000" stroke-width="0.25"/>')
    # kaartje linksboven
    s.append(f'<rect x="{px + 3}" y="{py + 3}" width="58" height="14.5" fill="#fff" fill-opacity="0.93" stroke="#999" stroke-width="0.15"/>')
    s.append(T_(px + 6, py + 9, f'{day} — {hour:02d}:00 uur', 3.6, font_weight='bold', fill=BLUE))
    sub = 'zon onder de horizon' if alt <= 0.5 else f'zon: azimut {az:.0f}°, hoogte {alt:.0f}°'
    s.append(T_(px + 6, py + 14.2, sub, 2.2, fill='#444'))
    if alt > 0.5:
        s.append(f'<rect x="{px + PANW - 56}" y="{py + 3}" width="53" height="9" fill="#fff" fill-opacity="0.93" stroke="#999" stroke-width="0.15"/>')
        s.append(T_(px + PANW - 5, py + 6.8, f'extra schaduw op buurtuinen: {info["extra_buren"]:.0f} m²'.replace('.', ','), 2.2,
                    text_anchor='end', fill='#a83212', font_weight='bold'))
        s.append(T_(px + PANW - 5, py + 10.3, f'minder schaduw op buurtuinen: {info["minder_buren"]:.0f} m²', 2.2, text_anchor='end', fill='#3f6b2c'))
    return '\n'.join(s)

def sheet(nr, day, date, tz, sub):
    stats = []
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{PW}mm" height="{PH}mm" viewBox="0 0 {PW} {PH}" font-family="Liberation Sans, Arial, Helvetica, sans-serif">',
         '<defs><marker id="pijl" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="4" markerHeight="4" orient="auto"><path d="M0 0 L10 5 L0 10z" fill="#333"/></marker></defs>',
         f'<rect width="{PW}" height="{PH}" fill="#fff"/>', f'<rect x="10" y="10" width="{PW - 20}" height="{PH - 20}" fill="none" stroke="#000" stroke-width="0.4"/>']
    for i, h in enumerate(HOURS):
        px = MX0 + (i % 2) * (PANW + GAP); py = MY0 + (i // 2) * (PANH + GAP)
        s.append(panel(px, py, day, date, tz, h, stats))
    X0 = MX0 + 2 * PANW + GAP + 6; Wd = PW - 10 - 4 - X0
    y = 22
    s.append(T_(X0, y, 'BEZONNINGSSTUDIE', 5, font_weight='bold', fill=BLUE)); y += 6.5
    s.append(T_(X0, y, f'{day} — {sub}', 3, fill='#222', font_weight='bold')); y += 4.5
    up, dn = sunrise_set(date, tz)
    noon = max(((datetime.datetime(date.year, date.month, date.day) + datetime.timedelta(minutes=m)) for m in range(600, 900)),
               key=lambda t: sunpos(t - datetime.timedelta(hours=tz))[1])
    hmax = sunpos(noon - datetime.timedelta(hours=tz))[1]
    for ln in (f'zon op {up:%H:%M}, onder {dn:%H:%M} (lokale tijd)', f'hoogste stand {hmax:.0f}° om {noon:%H:%M}',
               f'Kerkplein 65-67 Kapelle, {LAT:.3f}° NB / {LON:.3f}° OL'):
        s.append(T_(X0, y, ln, 2.2, fill='#444')); y += 3.4
    y += 4
    s.append(T_(X0, y, 'Legenda', 3.4, font_weight='bold', fill=BLUE)); y += 3
    items = [('#5b5f66', '#222', 1, 'nieuwbouw (VO-model v24)', None),
             ('none', '#333', 1, 'bestaande bebouwing op de kavel (vervalt)', '1.2 0.8'),
             ('#fbfaf7', '#7d786f', 1, 'omliggende bebouwing (3D BAG)', None),
             ('#4d525c', 'none', 0.38, 'schaduw in beide situaties', None),
             ('#e4572e', '#a83212', 0.62, 'extra schaduw door de nieuwbouw', None),
             ('#7fb069', '#4f7d3a', 0.55, 'schaduw die verdwijnt (sloop)', None),
             ('none', '#c0392b', 1, 'kavel Kerkplein 65-67', '2.4 0.8 0.5 0.8'),
             ('none', '#b9b2a6', 1, 'kadastrale grens', '1 0.6')]
    for fill, st, op, lab, da in items:
        dash = f' stroke-dasharray="{da}"' if da else ''
        s.append(f'<rect x="{X0}" y="{y}" width="9" height="4.5" fill="{fill}" fill-opacity="{op}" stroke="{st}" stroke-width="0.25"{dash}/>')
        s.append(T_(X0 + 12, y + 3.3, lab, 2.3)); y += 6.2
    y += 6
    s.append(T_(X0, y, 'Schaduw op buurtuinen (m²)', 3.4, font_weight='bold', fill=BLUE)); y += 5
    s.append(T_(X0, y, 'tijd', 2.1, fill='#555')); s.append(T_(X0 + 36, y, 'extra', 2.1, fill='#a83212', text_anchor='end'))
    s.append(T_(X0 + 54, y, 'minder', 2.1, fill='#3f6b2c', text_anchor='end')); s.append(T_(X0 + Wd, y, 'netto', 2.1, fill='#555', text_anchor='end'))
    y += 1.5; s.append(f'<line x1="{X0}" y1="{y}" x2="{X0 + Wd}" y2="{y}" stroke="#999" stroke-width="0.15"/>'); y += 3.8
    for st in stats:
        s.append(T_(X0, y, f'{st["uur"]:02d}:00', 2.3))
        if st.get('onder'): s.append(T_(X0 + Wd, y, 'zon onder', 2.3, text_anchor='end', fill='#777'))
        else:
            n = st['extra_buren'] - st['minder_buren']
            s.append(T_(X0 + 36, y, f'{st["extra_buren"]:.0f}', 2.3, text_anchor='end'))
            s.append(T_(X0 + 54, y, f'{st["minder_buren"]:.0f}', 2.3, text_anchor='end'))
            s.append(T_(X0 + Wd, y, f'{n:+.0f}', 2.3, text_anchor='end', font_weight='bold'))
        y += 4
    y += 1
    for ln in ('Buurtuinen = percelen rond de kavel, excl. openbare weg en',
               'gebouwen. Schaduw op het maaiveld (AHN); bomen en schuttingen',
               'niet meegenomen; galerijhekwerken als open beschouwd.',
               'Indicatief, geen formele bezonningstoets (TNO-norm).'):
        s.append(T_(X0, y, ln, 1.85, fill='#555')); y += 2.8
    # noordpijl + schaalstok
    y += 3
    ncx, ncy, r = X0 + 8, y + 7, 6
    s.append(f'<circle cx="{ncx}" cy="{ncy}" r="{r}" fill="none" stroke="#222" stroke-width="0.25"/>')
    s.append(f'<path d="M{ncx} {ncy - r} L{ncx + 2.4} {ncy + r * 0.55} L{ncx} {ncy + r * 0.2}Z" fill="#222"/>')
    s.append(f'<path d="M{ncx} {ncy - r} L{ncx - 2.4} {ncy + r * 0.55} L{ncx} {ncy + r * 0.2}Z" fill="#fff" stroke="#222" stroke-width="0.18"/>')
    s.append(T_(ncx, ncy - r - 1.2, 'N', 2.6, font_weight='bold', text_anchor='middle'))
    bx = X0 + 22
    for i in range(5):
        s.append(f'<rect x="{f_(bx + i * 5 * K)}" y="{ncy - 1}" width="{f_(5 * K)}" height="1.8" fill="{"#222" if i % 2 == 0 else "#fff"}" stroke="#222" stroke-width="0.15"/>')
    for i in range(0, 6):
        s.append(T_(bx + i * 5 * K, ncy + 4, str(i * 5) + (' m' if i == 5 else ''), 1.8, text_anchor='middle'))
    s.append(T_(bx, ncy - 3, f'schaal 1:{SCALE} (A3)', 2.1, fill='#333'))
    # titelblok
    ty = 222; tb = []
    tb.append(f'<line x1="{X0}" y1="{ty}" x2="{X0 + Wd}" y2="{ty}" stroke="{BLUE}" stroke-width="0.8"/>')
    yy = ty
    def row(label, val, h, size=2.6):
        nonlocal yy
        tb.append(T_(X0 + 0.5, yy + 3, label, 1.6, fill='#555'))
        for i, ln in enumerate(val.split('\n')): tb.append(T_(X0 + 22, yy + 3.6 + i * (size + 1), ln, size))
        yy += h; tb.append(f'<line x1="{X0}" y1="{yy}" x2="{X0 + Wd}" y2="{yy}" stroke="#888" stroke-width="0.12"/>')
    row('PROJECT', 'Nieuwbouw 14 appartementen\nKerkplein 65-67, Kapelle', 9)
    row('ONDERDEEL', f'Bezonningsstudie {day}', 5.5)
    row('FASE', 'voorlopig ontwerp', 5.5)
    row('DATUM / BLAD', f'{datetime.date.today():%d-%m-%Y}   ·   ZS-0{nr}', 5.5)
    tb.append(f'<text x="{X0 + Wd - 12}" y="{ty - 6}" font-size="4.5" fill="#9a9a9a" text-anchor="middle" transform="rotate(10 {X0 + Wd - 12} {ty - 6})">CONCEPT</text>')
    yy += 2; bh = 16
    tb.append(f'<rect x="{X0}" y="{yy}" width="{Wd}" height="{bh}" fill="{BLUE}"/>')
    sc = 11.0 / 168.0; lx, ly = X0 + 3, yy + (bh - 11.0) / 2
    dlogo = 'M' + ' L'.join(f'{f_(x)} {f_(y)}' for x, y in LOGO) + 'Z'
    tb.append(f'<g transform="translate({f_(lx - 23 * sc)} {f_(ly - 14 * sc)}) scale({sc:.5f})"><path d="{dlogo}" fill="#fff"/>'
              f'<text x="219" y="135" font-size="53" letter-spacing="12.5" fill="#fff">ARCHI</text>'
              f'<text x="219" y="182" font-size="53" letter-spacing="12.5" fill="#fff">KON</text></g>')
    tb.append(T_(X0 + Wd - 2.5, yy + bh / 2 + 1.5, 'ARCHIKON.NL', 3.6, fill='#fff', text_anchor='end'))
    s += tb
    s.append('</svg>')
    return '\n'.join(s), stats

ALL = {}
for i, (day, date, tz, sub) in enumerate(DAYS, 1):
    svg, st = sheet(i, day, date, tz, sub)
    fn = OUT + f'KPL_AP_00.01_VO_ZS-0{i}_bezonning_{day.split()[1]}.svg'
    open(fn, 'w').write(svg); ALL[day] = st
    print(fn, st)
json.dump(ALL, open(OUT + 'stats.json', 'w'), indent=1)
