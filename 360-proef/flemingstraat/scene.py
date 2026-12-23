"""Bouwt de Blender-scene van Flemingstraat uit model.json. Coördinaten: het appartementengebouw staat recht
(x langs de voorgevel, y van voor (0) naar achter (11,17), z omhoog); de omgeving is meegedraaid."""
import bpy, json, math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

def laad(pad_json, zonder=()):
    d = json.load(open(pad_json)); M = np.array(d['tr']['Appartementengebouw'], float).reshape(4, 4).T; M[:3, 3] *= .0254; I = np.linalg.inv(M)
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; mats = {}
    for n, (c, tex) in d['mat'].items():
        m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
        lin = [((v / 255) / 12.92 if v / 255 < .04045 else ((v / 255 + .055) / 1.055) ** 2.4) for v in c[:3]]
        b.inputs['Base Color'].default_value = (*lin, 1); b.inputs['Roughness'].default_value = .6; m.diffuse_color = (*lin, 1); mats[n] = m
    groepen = {}
    for s, p, m, o, h in d['vlakken']:
        n = d['pad'][str(p)]
        if any(z in n for z in zonder): continue
        groepen.setdefault((s, n if s == 'D' else 'omgeving'), []).append((m, o, h))
    for (s, n), vl in groepen.items():
        V, F, MI, ml = [], [], [], []
        for m, o, h in vl:
            if m not in ml: ml.append(m)
            ringen = [[Vector((np.append(q, 1) @ I.T)[:3]) for q in r] for r in [o] + h]; b0 = len(V)
            plat = [q for r in ringen for q in r]; V += plat
            nrm = Vector((0, 0, 0))
            for a, b in zip(ringen[0], ringen[0][1:] + ringen[0][:1]): nrm += a.cross(b)
            for t in tessellate_polygon(ringen):
                a, b, c = (plat[i] for i in t); t = t if (b - a).cross(c - a).dot(nrm) >= 0 else t[::-1]
                F.append([b0 + i for i in t]); MI.append(ml.index(m))
        me = bpy.data.meshes.new(n); me.from_pydata([tuple(v) for v in V], [], F); me.update()
        for m in ml: me.materials.append(mats.get(m) or mats.setdefault(m, bpy.data.materials.new(m)))
        me.polygons.foreach_set('material_index', MI); ob = bpy.data.objects.new(n[-60:], me); ob['pad'] = n; sc.collection.objects.link(ob)
    return sc, mats
