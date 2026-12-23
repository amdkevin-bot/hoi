"""python3.11 proef.py <model.json> <uitvoermap> plan|<naam> [x y z]: vlakke plattegrond of snel 360-proefbeeld (gratis)."""
import sys, os, bpy, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scene import laad
sc, mats = laad(sys.argv[1]); uit, wat = sys.argv[2], sys.argv[3]
for m in bpy.data.materials: m.use_nodes = True
c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); sc.collection.objects.link(o); sc.camera = o
sc.render.engine = 'CYCLES'; y = sc.cycles; y.device = 'CPU'; y.use_denoising = True; y.max_bounces = 6
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']
if wat == 'plan':
    for m in bpy.data.materials:
        t = m.node_tree; k = tuple(t.nodes['Principled BSDF'].inputs['Base Color'].default_value); t.nodes.clear()
        e = t.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = k; u = t.nodes.new('ShaderNodeOutputMaterial'); t.links.new(e.outputs[0], u.inputs[0])
        if m.name.startswith('Stucwerk') or 'Baksteen' in m.name or 'Gevel' in m.name: e.inputs[0].default_value = (.02, .02, .02, 1)
    y.samples = 8; y.use_denoising = False; sc.view_settings.view_transform = 'Standard'; bg.inputs[0].default_value = (1, 1, 1, 1)
    c.type = 'ORTHO'; c.ortho_scale = 18
    for n, z in (('plan_bg', 1.2), ('plan_1e', 4.2)):
        o.location = (7.8, 6.2, z); c.clip_start = .001; c.clip_end = 1.5; sc.render.resolution_x, sc.render.resolution_y = 1440, 1200; sc.render.filepath = uit + '/' + n + '.png'; bpy.ops.render.render(write_still=True)
else:
    for m in bpy.data.materials:
        if m.name.startswith('Glas'):
            t = m.node_tree; t.nodes.clear(); g = t.nodes.new('ShaderNodeBsdfTransparent'); u = t.nodes.new('ShaderNodeOutputMaterial'); t.links.new(g.outputs[0], u.inputs[0])
    s = w.node_tree.nodes.new('ShaderNodeTexSky'); s.sky_type = 'NISHITA'; s.sun_elevation = math.radians(38); s.sun_rotation = math.radians(200); w.node_tree.links.new(s.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .22
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = float(sys.argv[7]) if len(sys.argv) > 7 else 0
    c.type = 'PANO'; c.panorama_type = 'EQUIRECTANGULAR'; o.location = [float(v) for v in sys.argv[4:7]]; o.rotation_euler = (math.pi / 2, 0, 0)
    y.samples = 24; sc.render.resolution_x, sc.render.resolution_y = 1000, 500; sc.render.filepath = uit + '/' + wat + '.png'; bpy.ops.render.render(write_still=True)
