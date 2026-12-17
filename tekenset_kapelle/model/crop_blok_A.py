import ezdxf
from shapely.geometry import box, LineString, Polygon, Point
X0, Y0, X1, Y1 = 25150, 0, 32800, 15900
W = box(X0, Y0, X1, Y1)
src = [('KPL_AP_00.01_VO_00_begane_grond.dxf', 'BEGANE GROND  (woning 04)'),
       ('KPL_AP_00.01_VO_01_eerste_verdieping.dxf', '1e VERDIEPING  (woning 09)'),
       ('KPL_AP_00.01_VO_02_tweede_verdieping.dxf', '2e VERDIEPING  (woning 14)')]
out = ezdxf.new('R2000'); out.units = ezdxf.units.MM
om = out.modelspace()
stats = []
for n, (fn, title) in enumerate(src):
    d = ezdxf.readfile(fn)
    for L in d.layers:
        if L.dxf.name not in out.layers:
            out.layers.add(L.dxf.name, color=L.dxf.color)
    dx = n * 10000 - X0; dy = -Y0
    k = 0
    def pl(coords, layer, closed=False):
        global k
        pts = [(x + dx, y + dy) for x, y in coords]
        if len(pts) >= 2:
            om.add_lwpolyline(pts, close=closed, dxfattribs={'layer': layer}); k += 1
    def geom_out(g, layer):
        global k
        if g.is_empty: return
        if g.geom_type in ('Polygon',):
            pl(list(g.exterior.coords)[:-1], layer, True)
            for r in g.interiors: pl(list(r.coords)[:-1], layer, True)
        elif g.geom_type == 'LineString': pl(list(g.coords), layer)
        elif hasattr(g, 'geoms'):
            for gg in g.geoms: geom_out(gg, layer)
    for e in d.modelspace():
        t = e.dxftype(); lay = e.dxf.layer
        if lay in ('MAATVOERING', 'DOORSNEDELIJN'): continue
        if t == 'LINE':
            g = LineString([(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)])
            if g.length == 0: continue
            geom_out(g.intersection(W), lay)
        elif t in ('POLYLINE', 'LWPOLYLINE'):
            pts = [(p[0], p[1]) for p in (e.points() if t == 'POLYLINE' else e.get_points('xy'))]
            closed = e.is_closed
            if len(pts) < 2: continue
            if closed and len(pts) >= 3:
                g = Polygon(pts)
                if not g.is_valid: g = g.buffer(0)
            else:
                g = LineString(pts)
            geom_out(g.intersection(W), lay)
        elif t == 'TEXT':
            p = e.dxf.insert
            if W.contains(Point(p.x, p.y)):
                c = e.copy(); c.dxf.insert = (p.x + dx, p.y + dy); om.add_entity(c); k += 1
        elif t == 'CIRCLE':
            p = e.dxf.center
            if W.contains(Point(p.x, p.y)):
                om.add_circle((p.x + dx, p.y + dy), e.dxf.radius, dxfattribs={'layer': lay}); k += 1
    om.add_text(title, height=350, dxfattribs={'layer': 'RUIMTES', 'insert': (n * 10000, -1200)})
    stats.append((fn, k))
om.add_text('Kapelle Kerkplein 65-67 - VO v28 - blok A - plattegronden 1:1 (mm)', height=300, dxfattribs={'layer': 'RUIMTES', 'insert': (0, -2200)})
out.saveas('/home/user/hoi/tekenset_kapelle/output/KPL_AP_00.01_VO_blok_A_plattegronden.dxf')
print(stats)
