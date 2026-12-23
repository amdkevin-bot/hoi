import bpy,math,sys,time
W=int(sys.argv[1]);SP=int(sys.argv[2]);OUT=sys.argv[3]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def mat(n,c,r=.6,kind=None,scale=1):
    m=bpy.data.materials.new(n);m.use_nodes=True;t=m.node_tree;b=t.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*c,1);b.inputs['Roughness'].default_value=r
    L=t.links.new
    if kind:
        g=t.nodes.new('ShaderNodeNewGeometry');mp=t.nodes.new('ShaderNodeMapping');L(g.outputs['Position'],mp.inputs[0])
        if kind=='wood':
            br=t.nodes.new('ShaderNodeTexBrick');L(mp.outputs[0],br.inputs['Vector'])
            br.inputs['Scale'].default_value=1;br.inputs['Brick Width'].default_value=2.0;br.inputs['Row Height'].default_value=.18
            br.inputs['Mortar Size'].default_value=.0015;br.offset=.37
            br.inputs['Color1'].default_value=(*c,1);br.inputs['Color2'].default_value=(*[x*.68 for x in c],1);br.inputs['Mortar'].default_value=(.05,.03,.02,1)
            m2=t.nodes.new('ShaderNodeMapping');m2.inputs['Scale'].default_value=(1.2,22,1);L(g.outputs['Position'],m2.inputs[0])
            n1=t.nodes.new('ShaderNodeTexNoise');n1.inputs['Scale'].default_value=2.5;n1.inputs['Detail'].default_value=8;L(m2.outputs[0],n1.inputs['Vector'])
            r1=t.nodes.new('ShaderNodeMapRange');r1.inputs[1].default_value=.3;r1.inputs[2].default_value=.7;r1.inputs[3].default_value=.65;r1.inputs[4].default_value=1.15;L(n1.outputs[0],r1.inputs[0])
            mx=t.nodes.new('ShaderNodeVectorMath');mx.operation='SCALE';L(br.outputs[0],mx.inputs[0]);L(r1.outputs[0],mx.inputs['Scale']);L(mx.outputs[0],b.inputs['Base Color'])
            h=n1.outputs[0];s=.06
        else:
            n1=t.nodes.new('ShaderNodeTexNoise');n1.inputs['Scale'].default_value=scale;n1.inputs['Detail'].default_value=6;L(mp.outputs[0],n1.inputs['Vector']);h=n1.outputs[0];s=.25 if kind=='fabric' else .04
        bp=t.nodes.new('ShaderNodeBump');bp.inputs['Strength'].default_value=s;bp.inputs['Distance'].default_value=.01;L(h,bp.inputs['Height']);L(bp.outputs[0],b.inputs['Normal'])
    return m
wall=mat('stuc',(.80,.78,.74),.9,'stuc',60);ceil=mat('plafond',(.86,.86,.85),.9);wood=mat('eiken',(.46,.29,.16),.38,'wood')
sofa=mat('stof',(.16,.20,.17),.95,'fabric',220);rug=mat('kleed',(.62,.57,.49),1,'fabric',150);blk=mat('zwart',(.015,.015,.017),.35);oak=mat('meubel',(.40,.24,.12),.4,'wood')
kit=mat('keuken',(.09,.11,.10),.45);top=mat('blad',(.75,.74,.72),.2);grass=mat('gras',(.09,.17,.04),1,'fabric',20);clay=mat('baksteen',(.35,.15,.09),.9)
lin=mat('linnen',(.72,.66,.56),.95,'fabric',220);leaf=mat('blad groen',(.04,.13,.03),.45)
def box(x0,x1,y0,y1,z0,z1,m,bev=0,seg=4):
    bpy.ops.mesh.primitive_cube_add(size=1,location=((x0+x1)/2,(y0+y1)/2,(z0+z1)/2));o=bpy.context.object
    o.scale=(x1-x0,y1-y0,z1-z0);bpy.ops.object.transform_apply(scale=True,location=False);o.data.materials.append(m)
    if bev:
        d=o.modifiers.new('b','BEVEL');d.width=bev;d.segments=seg
        bpy.ops.object.shade_smooth()
    return o
def cyl(x,y,z0,z1,r,m,r2=None):
    bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=r,radius2=r if r2 is None else r2,depth=z1-z0,location=(x,y,(z0+z1)/2));o=bpy.context.object;o.data.materials.append(m)
    d=o.modifiers.new('b','BEVEL');d.width=.004;return o
X,Y,H=7,5,2.7;t=.3
box(-t,X+t,-t,Y+t,-.2,0,wood);box(-t,X+t,-t,Y+t,H,H+.3,ceil)
box(-t,0,-t,Y+t,0,H,wall);box(X,X+t,-t,Y+t,0,H,wall);box(0,X,Y,Y+t,0,H,wall)
# raamwand zuid: twee puien
box(0,.6,-t,0,0,2.4,wall);box(3.6,4.4,-t,0,0,2.4,wall);box(6.4,X,-t,0,0,2.4,wall);box(0,X,-t,0,2.4,H,wall);box(4.4,6.4,-t,0,0,.9,wall)
for a,b,z,n in((.6,3.6,0,3),(4.4,6.4,.9,2)):
    f=.06;box(a,b,-.2,-.12,z,z+f,blk);box(a,b,-.2,-.12,2.4-f,2.4,blk)
    for i in range(n+1):
        c=a+(b-a-f)*i/n;box(c,c+f,-.2,-.12,z,2.4,blk)
box(4.35,6.45,-.12,.06,.88,.91,top,.004)
for a in((0,X,Y-.012,Y,0,.08),(0,.012,0,Y,0,.08)):box(*a,ceil)
# zithoek
box(1.0,3.7,2.0,4.0,0.001,.015,rug,.005)
box(1.1,3.5,3.6,4.55,.12,.40,sofa,.05);box(1.1,3.5,4.3,4.58,.2,.80,sofa,.08);box(1.0,1.25,3.6,4.58,.12,.6,sofa,.06);box(3.35,3.6,3.6,4.58,.12,.6,sofa,.06)
for a in(1.27,2.31):box(a,a+1.02,3.55,4.3,.38,.52,sofa,.06,6)
for x in(1.2,3.4):
    for y in(3.7,4.45):cyl(x,y,0,.13,.02,blk)
for x,r in((1.55,.25),(3.05,-.2)):
    o=box(x-.24,x+.24,4.1,4.24,.52,.96,lin,.06,6);o.rotation_euler=(-.25,0,r)
cyl(2.3,2.75,.30,.34,.45,oak);cyl(2.3,2.75,.0,.30,.05,blk);cyl(2.3,2.75,.0,.02,.28,blk);cyl(2.15,2.85,.34,.52,.05,lin,.035);box(2.3,2.55,2.6,2.8,.34,.365,clay,.002)
# eettafel
box(4.7,6.4,1.3,2.2,.71,.75,oak,.008)
for x in(4.85,6.2):
    for y in(1.42,2.03):box(x,x+.05,y,y+.05,0,.71,blk)
for x in(4.95,5.7):
    for y,s in((.95,-1),(2.1,1)):
        box(x,x+.45,y,y+.45,.43,.47,oak,.015);yb=y if s<0 else y+.42;box(x,x+.45,yb,yb+.03,.55,.82,oak,.012)
        for dx in(.02,.40):
            for dy in(.02,.40):box(x+dx,x+dx+.025,y+dy,y+dy+.025,0,.82 if (dy<.1)==(s<0) else .43,blk)
cyl(5.55,1.75,.75,.81,.16,lin,.2)
# keuken
box(4.3,6.98,Y-.6,Y-.01,.08,.88,kit);box(4.28,6.98,Y-.63,Y-.01,.88,.91,top,.003);box(4.3,6.98,Y-.36,Y-.01,1.5,2.3,kit)
for i in range(1,5):
    c=4.3+.536*i;box(c-.002,c+.002,Y-.602,Y-.59,.1,.87,blk);box(c-.002,c+.002,Y-.362,Y-.35,1.5,2.3,blk)
box(5.0,5.6,Y-.56,Y-.1,.91,.917,blk);box(6.2,6.6,Y-.5,Y-.15,.905,.912,blk);cyl(6.4,Y-.1,.91,1.25,.012,blk);box(6.39,6.41,Y-.3,Y-.09,1.24,1.26,blk)
# kast + kunst links, plant
box(.0,.4,1.2,3.0,.25,.7,oak,.004);box(.0,.03,1.55,2.65,1.05,1.85,blk);box(.03,.034,1.6,2.6,1.1,1.8,lin);box(.034,.036,1.8,2.2,1.25,1.65,clay)
import random;random.seed(3)
cyl(.5,.55,0,.38,.17,lin,.21)
for i in range(46):
    a=i*2.4;h=.5+i*.024;d=.12+.2*random.random()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=10,location=(.5+d*math.cos(a),.55+d*math.sin(a),h));o=bpy.context.object;o.scale=(.15,.055,.006);o.rotation_euler=(random.uniform(-.4,.4),random.uniform(-.2,.6),a);o.data.materials.append(leaf);bpy.ops.object.shade_smooth()
cyl(.5,.55,.3,1.5,.012,oak)
# hanglampen
em=bpy.data.materials.new('licht');em.use_nodes=True;em.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(1,.72,.42,1);em.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=12
for x in(5.15,5.95):
    cyl(x,1.75,1.75,H,.003,blk);o=cyl(x,1.75,1.55,1.75,.16,blk,.04)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.045,location=(x,1.75,1.56));bpy.context.object.data.materials.append(em)
# buiten
box(-60,60,-90,-3.3,-.25,-.12,grass);box(-3,10,-3.3,-t,-.2,-.05,top);box(-20,25,-14.3,-14,-.2,1.8,clay)
for i in range(16):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5,radius=random.uniform(1.4,2.6),location=(-16+i*2.7,-17-random.random()*4,2.6+random.random()));o=bpy.context.object;o.data.materials.append(leaf)
    tx=bpy.data.textures.new('n%d'%i,'CLOUDS');tx.noise_scale=.35;d=o.modifiers.new('d','DISPLACE');d.texture=tx;d.strength=1.1
# lucht
w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;n=w.node_tree;s=n.nodes.new('ShaderNodeTexSky');s.sky_type='NISHITA';s.sun_elevation=math.radians(33);s.sun_rotation=math.radians(150);s.sun_size=math.radians(1.2)
n.links.new(s.outputs[0],n.nodes['Background'].inputs[0]);n.nodes['Background'].inputs[1].default_value=.22
for a,b,z0,z1 in((.6,3.6,0,2.4),(4.4,6.4,.9,2.4)):
    l=bpy.data.lights.new('p','AREA');l.shape='RECTANGLE';l.size=b-a;l.size_y=z1-z0;l.cycles.is_portal=True;o=bpy.data.objects.new('p',l);o.location=((a+b)/2,-.05,(z0+z1)/2);o.rotation_euler=(math.radians(90),0,0);sc.collection.objects.link(o)
c=bpy.data.cameras.new('c');c.type='PANO';c.panorama_type='EQUIRECTANGULAR';c.clip_start=.01
o=bpy.data.objects.new('c',c);o.location=(float(sys.argv[5]),float(sys.argv[6]),1.6) if len(sys.argv)>6 else (3.95,2.75,1.6);o.rotation_euler=(math.radians(90),0,math.radians(150));sc.collection.objects.link(o);sc.camera=o
sc.render.engine='CYCLES';y=sc.cycles;y.device='CPU';y.samples=SP;y.use_adaptive_sampling=True;y.adaptive_threshold=.05;y.use_denoising=True;y.denoiser='OPENIMAGEDENOISE';y.max_bounces=10;y.diffuse_bounces=6;y.sample_clamp_indirect=8
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=float(sys.argv[4])
sc.render.resolution_x=W;sc.render.resolution_y=W//2;sc.render.image_settings.file_format='JPEG' if OUT.endswith('jpg') else 'PNG';sc.render.image_settings.quality=93;sc.render.filepath=OUT
if len(sys.argv)>7 and sys.argv[7]=='id':  # vlakkenkaart: elk materiaal een eigen grijswaarde, lucht zwart
    for i,m in enumerate(bpy.data.materials):
        t=m.node_tree;t.nodes.clear();e=t.nodes.new('ShaderNodeEmission');e.inputs[0].default_value=((i+1)/16,)*3+(1,);u=t.nodes.new('ShaderNodeOutputMaterial');t.links.new(e.outputs[0],u.inputs[0]);print('ID',i+1,m.name)
    n.nodes['Background'].inputs[1].default_value=0
    y.samples=1;y.use_adaptive_sampling=False;y.use_denoising=False;y.filter_width=.01;sc.view_settings.view_transform='Raw';sc.view_settings.look='None';sc.view_settings.exposure=0;sc.render.dither_intensity=0
t0=time.time();bpy.ops.render.render(write_still=True);print('TIJD',time.time()-t0)
