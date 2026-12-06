"""Generate Meridian 01 in Blender 4.3. Run blender -b -t 4 --python this file."""
from pathlib import Path
from math import sin, cos, pi, tau, sqrt
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "dist/assets"
ASSETS.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.context.scene.unit_settings.system = 'METRIC'
bpy.context.scene.unit_settings.scale_length = .01

def finish_map(name, style, radial=False):
    """Sample micromachined height fields into tangent-space normal textures."""
    n = 1024
    t = np.arange(n) / n
    x, y = np.meshgrid(t, t)
    rng = np.random.default_rng(41)
    if radial:
        u = np.arctan2(y-.5, x-.5) / tau
        r = np.hypot(x-.5,y-.5)
        height = .28*np.sin(tau*(279*u+.55*r)) + .21*np.sin(tau*(473*u+1.4*r))
        height *= np.minimum(r*7,1)
    else:
        height = .20*np.sin(tau*(191*x+2*y)) + .18*np.sin(tau*(310*x-y))
        height += .11*np.sin(tau*(443*x+3*y))
        if style == 'bridge':
            height += .40*np.sin(tau*(19*x+2*y))
    height += rng.normal(0,.026,(n,n))
    gx = np.roll(height,-1,1)-np.roll(height,1,1)
    gy = np.roll(height,-1,0)-np.roll(height,1,0)
    normal = np.stack((-gx*.27,-gy*.27,np.ones_like(x)),axis=-1)
    normal /= np.linalg.norm(normal,axis=-1,keepdims=True)
    pixels = np.concatenate((normal*.5+.5,np.ones((n,n,1))),axis=2).astype('float32')
    image = bpy.data.images.new(name,n,n,alpha=False)
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw = str(ROOT / 'production' / (name+'.png'))
    image.file_format = 'PNG'
    image.save()
    image.pack()
    return image

brush = finish_map('linear-brush','brush')
sunray = finish_map('anthracite-sunray','dial',True)
stripe = finish_map('bridge-grain','bridge')

def mat(name, color, metal, rough, texture=None, strength=.25, transmission=0, coat=0, anisotropy=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color,1)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    shader = nodes.get('Principled BSDF')
    for key, value in {
        'Base Color':(*color,1), 'Metallic':metal, 'Roughness':rough,
        'Transmission Weight':transmission, 'Coat Weight':coat,
        'IOR':1.76 if transmission else 1.48, 'Anisotropic':anisotropy,
    }.items():
        if key in shader.inputs:
            shader.inputs[key].default_value = value
    if texture:
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = texture
        normal = nodes.new('ShaderNodeNormalMap')
        normal.inputs['Strength'].default_value = strength
        m.node_tree.links.new(tex.outputs['Color'],normal.inputs['Color'])
        m.node_tree.links.new(normal.outputs['Normal'],shader.inputs['Normal'])
    return m

polish = mat('316L · mirror polish',(.53,.57,.62),.99,.17, coat=.14)
steel = mat('316L · longitudinal satin',(.35,.38,.42),.97,.38,brush,.24,anisotropy=.31)
edge = mat('316L · diamond chamfer',(.56,.60,.65),1,.24)
nickel = mat('Rhodium · striped bridges',(.53,.50,.45),.91,.34,stripe,.31)
tungsten = mat('Tungsten · turned mass',(.54,.44,.28),.92,.31,brush,.24)
brass = mat('Machined brass',(.60,.38,.14),.88,.27,brush,.2)
gold = mat('Polished brass',(.72,.49,.21),.93,.19)
dial = mat('Anthracite · radial grain',(.033,.037,.044),.63,.37,sunray,.36,anisotropy=.27)
ink = mat('Warm silver dial transfer',(.73,.73,.65),.23,.46)
deep = mat('Black elastomer',(.017,.020,.023),.12,.54)
ringDark = mat('Graphite chapter ring',(.035,.042,.050),.75,.34)
lume = mat('Ivory photoluminescent ceramic',(.71,.76,.65),.15,.42)
blue = mat('Tempered blue steel',(.075,.118,.185),.86,.24)
ruby = mat('Synthetic ruby',(.58,.025,.085),.25,.18,transmission=.24,coat=.45)
glass = mat('AR sapphire',(.93,.975,.995),0,.085,transmission=.98,coat=.08)

def mark(o, group, title, layer, side=0, anim='', low=False):
    o['part'] = group
    o['pivot'] = (o.location.x, o.location.z, -o.location.y)
    o['label'] = title
    o['layer'] = float(layer)
    o['side'] = float(side)
    if anim:
        o['motion'] = anim
    if low:
        o['detail'] = True
    return o

def mesh(name, verts, faces, materials, position=(0,0,0), ids=None, smooth=False, uv='planar'):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.materials.clear()
    for material in materials:
        data.materials.append(material)
    data.update()
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    bm.to_mesh(data)
    bm.free()
    if smooth:
        data.set_sharp_from_angle(angle=.64)
    coords = data.uv_layers.new(name='Surface')
    bounds = max(max(abs(v[0]),abs(v[1])) for v in verts) or 1
    for p in data.polygons:
        p.material_index = ids[p.index] if ids else 0
        p.use_smooth = smooth
        for loop in p.loop_indices:
            x,y,z = verts[data.loops[loop].vertex_index]
            if uv == 'turned' and abs(p.normal.z) < .7:
                u = math.atan2(y,x)/tau+.5
                if u < .05 and any(verts[data.loops[i].vertex_index][1] > 0 and verts[data.loops[i].vertex_index][0] < 0 for i in p.loop_indices):
                    u += 1
                coords.data[loop].uv = (u,z*.8+.5)
            else:
                coords.data[loop].uv = (.5+x/(bounds*2),.5+y/(bounds*2))
    o = bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(o)
    o.location = position
    return o

def lathe(name, profile, materials, pos=(0,0,0), n=112):
    verts = [(r*cos(tau*j/n),r*sin(tau*j/n),z) for r,z,*_ in profile for j in range(n)]
    faces, ids = [], []
    for i, (_,_,*m) in enumerate(profile):
        k = (i+1)%len(profile)
        for j in range(n):
            l = (j+1)%n
            faces.append((i*n+j,i*n+l,k*n+l,k*n+j))
            ids.append(m[0] if m else 0)
    return mesh(name,verts,faces,materials,pos,ids,True,'turned')

def disk(name,r,h,m,pos=(0,0,0),n=64,b=.025):
    return lathe(name,[(.0001,-h/2),(r-b,-h/2),(r,-h/2+b),(r,h/2-b),(r-b,h/2),(.0001,h/2)],m,pos,n)

def band(name,ri,ro,h,m,pos=(0,0,0),n=96,b=.02):
    return lathe(name,[(ri,-h/2+b),(ri+b,-h/2),(ro-b,-h/2),(ro,-h/2+b),(ro,h/2-b),(ro-b,h/2),(ri+b,h/2),(ri,h/2-b)],m,pos,n)

def body(name, outline, h, materials, pos=(0,0,0), bevel=.025, bevel_material=None, axis=None):
    points = [Vector(p) for p in outline]
    winding = sum(p.x*q.y-q.x*p.y for p,q in zip(points,points[1:]+points[:1]))
    if winding < 0:
        points.reverse()
    inset = []
    for i,p in enumerate(points):
        a = (p-points[i-1]).normalized()
        b = (points[(i+1)%len(points)]-p).normalized()
        u,v = Vector((-a.y,a.x)),Vector((-b.y,b.x))
        q = p+bevel*(u+v)/max(.53,1+u.dot(v))
        inset.append(q)
    sizes = [inset,points,points,inset]
    levels = [-h/2,-h/2+bevel,h/2-bevel,h/2]
    verts = [(p.x,p.y,z) for ring,z in zip(sizes,levels) for p in ring]
    if axis == 'X':
        verts = [(z,x,y) for x,y,z in verts]
    n = len(points)
    faces = [tuple(range(n-1,-1,-1)),tuple(range(3*n,4*n))]
    ids = [0,0]
    for i in range(3):
        for j in range(n):
            k = (j+1)%n
            faces.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
            ids.append((bevel_material or 0) if i!=1 else 0)
    return mesh(name,verts,faces,materials,pos,ids)

def block(name,w,l,h,materials,pos, bevel=.025, corner=.066):
    x,y = w/2,l/2
    c = min(corner,x*.6,y*.6)
    return body(name,[(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)],h,materials,pos,bevel,1 if len(materials)>1 else 0)

def ribbon(name, xy, width, h, material, pos, chamfer=.02):
    left,right = [],[]
    for i,(x,y) in enumerate(xy):
        axis = Vector(xy[min(i+1,len(xy)-1)])-Vector(xy[max(i-1,0)])
        axis.normalize()
        left.append((x-axis.y*width/2,y+axis.x*width/2))
        right.append((x+axis.y*width/2,y-axis.x*width/2))
    return body(name,left+right[::-1],h,material,pos,chamfer,1 if len(material)>1 else 0)

font_path = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
font = bpy.data.fonts.load(str(font_path)) if font_path.exists() else None
def lettering(name,value,size,pos,material,spin=0,back=False,spacing=1.1):
    curve = bpy.data.curves.new(name,'FONT')
    curve.body, curve.align_x, curve.align_y = value,'CENTER','CENTER'
    curve.size,curve.space_character = size,spacing
    curve.resolution_u = 3
    if font:
        curve.font = font
    o = bpy.data.objects.new(name,curve)
    bpy.context.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = (0,pi if back else 0,spin)
    curve.materials.append(material)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target='MESH')
    o.select_set(False)
    return o

def combine(objects, origin=None):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    main = objects[0]
    bpy.context.view_layer.objects.active = main
    bpy.ops.object.join()
    if origin is not None:
        bpy.context.scene.cursor.location = origin
        bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    main.select_set(False)
    return main

# Faceted, stepped case with a polished edge between two satin surfaces.
case = lathe('Case middle',[(1.754,-.50,0),(1.942,-.50,1),(2.003,-.44,1),(2.044,-.33,0),
    (2.05,.08,0),(2.035,.25,1),(1.99,.315,2),(1.822,.315,0),(1.754,.24,0)],[steel,polish,edge],n=160)
mark(case,'case','Carrura de acero',0)
bezel = lathe('Bezel',[(1.687,.304,1),(1.992,.304,0),(2.028,.356,1),(2.014,.435,1),
    (1.915,.553,2),(1.827,.581,1),(1.746,.567,0),(1.704,.519,1)],[steel,polish,edge],n=160)
mark(bezel,'bezel','Bisel pulido',3.6)
mark(lathe('Sapphire front',[(.0001,.565),(1.739,.547),(1.782,.547),(1.785,.574),(1.756,.610),
     (1.65,.628),(.0001,.662)],[glass],n=144),'crystal','Cristal de zafiro',4.8)
mark(band('Crystal gasket',1.734,1.77,.035,[deep],(0,0,.532),n=128,b=.006),'seal','Junta del cristal',4.13)
mark(band('Rehaut',1.545,1.738,.10,[ringDark],(0,0,.308),n=144),'rehaut','Realce de la esfera',2.24)
mark(disk('Sunray dial',1.722,.115,[dial],(0,0,.261),n=144,b=.035),'dial','Esfera antracita',1.48)
mark(band('Dial polished track',1.666,1.674,.011,[polish],(0,0,.378),b=.003,n=144),'rehaut','Filete del realce',2.24)

# Independent applied diamond-cut hour markers with luminous inlays.
track=[]
for i in range(60):
    u=-i*tau/60
    if i%5:
        r=1.607
        t=block('Minute transfer',.013,.071,.007,[ink],(-r*sin(u),r*cos(u),.374),.001,.005)
    else:
        r=1.594
        t=block('Five minute transfer',.024,.083,.01,[ink],(-r*sin(u),r*cos(u),.376),.002,.006)
    t.rotation_euler.z=u
    track.append(t)
mark(combine(track),'rehaut','Minutería periférica',2.24)
for i in range(12):
    a=-i*tau/12
    for j in ([-1,1] if i==0 else [0]):
        pos=(-1.367*sin(a)+j*.062*cos(a),1.367*cos(a)+j*.062*sin(a),.366)
        width=.088 if i==0 else .109 if i%3==0 else .084
        index=body('Applied marker',[(-width*.38,-.144),(width*.38,-.144),(width*.5,.121),
            (width*.31,.148),(-width*.31,.148),(-width*.5,.121)],.096,[polish,edge],pos,.022,1)
        insert=block('Lume insert',width*.48,.176,.015,[lume],(pos[0],pos[1],.417),.004,.012)
        for o in (index,insert):
            o.rotation_euler.z=a
        mark(combine([index,insert]),'index',f'Índice de las {i or 12}',1.95)
dial_text = [
    lettering('Meridian signature','M E R I D I A N',.207,(0,.85,.323),ink),
    lettering('Edition on dial','A U T O M A T I C',.099,(0,-.58,.323),ink),
    lettering('Calibre on dial','M01  /  28 800',.094,(0,-.75,.323),ink),
    body('Diamond emblem',[(0,.089),(.055,0),(0,-.066),(-.055,0)],.017,[polish],(0,1.05,.327),.005),
]
mark(combine(dial_text),'dial','Firma y rotulación',1.48)

for motion, title, size, w, z, layer in [
    ('hours','Aguja de horas',.89,.209,.425,2.52),
    ('minutes','Aguja de minutos',1.312,.146,.489,2.83),
    ('seconds','Segundero',1.513,.037,.542,3.10)
]:
    contour=[(-w*.38,-.25),(w*.38,-.25),(w*.5,.18),(w*.40,size-.115),(0,size),(-w*.40,size-.115),(-w*.5,.18)]
    material = [gold,edge] if motion=='seconds' else [polish,edge]
    o=body(title,contour,.037,material,(0,0,z),.012 if motion!='seconds' else .004,1)
    hub=disk(title+' collet',.087 if motion!='seconds' else .057,.049,[polish],(0,0,z),32,.009)
    detail=[o,hub]
    if motion!='seconds':
        detail.append(body('Luminous hand insert',[(-w*.21,.19),(w*.21,.19),(w*.17,size-.14),(0,size-.095),(-w*.17,size-.14)],.015,[lume],(0,0,z+.022),.005))
    else:
        detail.append(disk('Counterweight',.052,.026,[gold],(0,-.265,z),32,.006))
    mark(combine(detail,(0,0,z)),'hand',title,layer,anim=motion)

# Case back gasket, exhibition sapphire and lettering.
back = lathe('Exhibition back',[(1.473,-.704,1),(1.795,-.704,0),(1.926,-.65,1),
    (1.98,-.567,0),(1.969,-.489,1),(1.734,-.459,1),(1.473,-.532,1)],[steel,polish],n=144)
mark(back,'back','Fondo de exposición',-4.76)
mark(disk('Sapphire back',1.501,.097,[glass],(0,0,-.633),112,.021),'crystal','Zafiro posterior',-4.23)
mark(band('Rear black gasket',1.744,1.81,.058,[deep],(0,0,-.483),n=112,b=.011),'seal','Junta del fondo',-3.86)
engrave=[]
for value,r,start in [('MERIDIAN  /  M01',1.659,pi/2),('STAINLESS STEEL  ·  41 MM',1.66,-pi/2)]:
    for idx,ch in enumerate(value):
        if ch==' ':
            continue
        a=start+(idx-(len(value)-1)/2)*.064
        engrave.append(lettering('Back engraving',ch,.096,(r*cos(a),r*sin(a),-.705),deep,spin=a-pi/2,back=True))
mark(combine(engrave),'back','Grabado perimetral',-4.76,low=True)

# Lugs and crown. Knurl is cut into the radial outline.
for s in (-1,1):
    for side in (-1,1):
        outline=[(side*x,s*y) for x,y in [(1.37,1.25),(1.47,1.65),(1.28,2.16),(1.16,2.36),
            (.962,2.37),(.946,2.19),(1.053,1.87),(1.035,1.66)]]
        lug=body('Sculpted lug',outline,.635,[steel,edge],(0,0,-.207),.051,1)
        mark(lug,'case','Asa integrada',0)
crown=[]
for radius,width,x,m in [(.246,.108,2.047,polish),(.298,.282,2.217,steel),(.276,.05,2.366,polish)]:
    o=disk('Crown collar',radius,width,[m],(x,0,-.11),80,.018)
    o.rotation_euler.y=pi/2
    crown.append(o)
knurls=[]
for i in range(120):
    a=tau*i/120
    r=.322 if i%4 in (1,2) else .288
    knurls.append((r*cos(a),r*sin(a)))
crown.append(body('Fluted grip',knurls,.245,[steel,polish],(2.225,0,-.11),.014,1,'X'))
crown.append(body('Crown repoussé',[(0,.126),(.075,0),(0,-.126),(-.075,0)],.020,[edge],(2.398,0,-.11),.007,axis='X'))
mark(combine(crown,(2.21,0,-.11)),'crown','Corona estriada',.02,1.6)

# Bracelet. Separate outer flanks, centre links, cross-pins, clasp and blades.
for sign in (-1,1):
    params = np.linspace(.562,2.88,501)
    distance = np.insert(np.cumsum(np.hypot(np.diff(4.09*np.sin(params)),np.diff(2.08*np.cos(params)))),0,0)
    count = 22
    pitch = distance[-1]/(count-1)
    for k,t in enumerate(np.interp(np.linspace(0,distance[-1],count),distance,params)):
        y=sign*4.09*sin(t)
        z=-2.13+2.08*cos(t)
        angle=-sign*math.atan2(2.08*sin(t),4.09*cos(t))
        width=2.03-.50*(1-math.exp(-k/5))
        depth=.263 if k==0 else .228
        parts=[]
        for hand in (-1,1):
            w=width*.294
            o=block('Satin side link',w,pitch*.987,depth,[steel,edge],(hand*(width-w)*.5,y,z),.025,.036)
            o.rotation_euler.x=angle
            parts.append(o)
        outer=combine(parts)
        mark(outer,'link',f'Eslabón exterior {k+1} · {12 if sign>0 else 6} h',-.08-k*.018,sign*(.23+k*.109))
        o=block('Inset centre link',width*.409,pitch*.986,depth+.023,[steel,polish],(0,y+.022*sign*cos(t),z+.014-.021*sin(t)),.027,.035)
        o.rotation_euler.x=angle
        mark(o,'link',f'Eslabón central {k+1} · {12 if sign>0 else 6} h',.25+k*.018,sign*(.23+k*.109))
        pin=disk('Bracelet pin',.048,width*.993,[edge],(0,y,z),20,.009)
        pin.rotation_euler.y=pi/2
        mark(pin,'pin',f'Pasador {k+1} · {12 if sign>0 else 6} h',.42+k*.039,sign*(.23+k*.109),low=True)
for sig in (-1,1):
    for j in range(2):
        clasp=block('Folding blade',1.19-j*.18,1.64,.15,[steel,polish],(0,sig*(.69+j*.31),-4.02-j*.08),.04,.14)
        clasp.rotation_euler.x=sig*.19
        mark(clasp,'clasp','Hoja del cierre desplegable',-.38-j*.45,sig*(.55+j*.75))
cover=block('Clasp cover',1.55,2.04,.282,[steel,polish],(0,0,-4.26),.045,.11)
mark(cover,'clasp','Cubierta del cierre',-1.6)
mark(lettering('Clasp signature','M E R I D I A N',.123,(0,0,-4.403),deep,back=True),'clasp','Firma del cierre',-1.6,low=True)

# Calibre M01. Coordinates are in centimetres, with the train visible from the back.
plate=lathe('Mainplate',[(.136,.186),(1.655,.186),(1.69,.145),(1.69,-.023),(1.625,-.071),(.136,-.071)],[nickel],n=128)
mark(plate,'plate','Platina principal',.83)
seat=band('Movement retaining ring',1.679,1.751,.215,[steel],(0,0,-.022),n=112)
mark(seat,'plate','Anillo portamovimiento',.58)
decor=[]
for iy in range(-5,6):
    for ix in range(-5,6):
        x,y=ix*.249+(.12 if iy%2 else 0),iy*.251
        if .24<math.hypot(x,y)<1.50:
            decor.append(band('Perlage impression',.116,.123,.007,[polish],(x,y,-.074),n=24,b=.002))
mark(combine(decor),'plate','Perlado de la platina',.83,low=True)

def wheel(name,xy,z,teeth,r,materials,layer,motion,spokes=5,h=.058,escape=False):
    outline=[]
    shape=[(0,.88),(.16,.88),(.30,.96),(.42,1),(.62,1),(.74,.97),(.86,.88)]
    if escape:
        shape=[(0,.80),(.24,.81),(.45,.86),(.64,1.0),(.72,.99),(.86,.78)]
    for i in range(teeth):
        for f,d in shape:
            theta=(i+f)*tau/teeth
            outline.append((r*d*cos(theta),r*d*sin(theta)))
    pos=(*xy,z)
    n=len(outline)
    ri=r*.71
    inner=[(ri*cos((i//len(shape)+shape[i%len(shape)][0])*tau/teeth),
            ri*sin((i//len(shape)+shape[i%len(shape)][0])*tau/teeth)) for i in range(n)]
    inset=[(x*.977,y*.977) for x,y in outline]
    loops=[inner,inset,outline,outline,inset,inner]
    levels=[-h/2,-h/2,-h/2+.011,h/2-.011,h/2,h/2]
    verts=[(x,y,Z) for ring,Z in zip(loops,levels) for x,y in ring]
    faces,ids=[],[]
    for k in range(6):
        u=(k+1)%6
        for i in range(n):
            j=(i+1)%n
            faces.append((k*n+i,k*n+j,u*n+j,u*n+i))
            ids.append(1 if k in (1,3) else 0)
    rim=mesh(name,verts,faces,materials,pos,ids)
    details=[rim,disk(name+' hub',r*.285,h+.024,materials,pos,32,.012)]
    for i in range(spokes):
        theta=i*tau/spokes
        spoke=body('Radiused wheel spoke',[(-r*.125,-.025),(r*.125,-.025),(r*.074,r*.55),(r*.125,r*.737),
                  (-r*.12,r*.737),(-r*.069,r*.54)],h*.8,materials,pos,.009,1)
        spoke.rotation_euler.z=theta
        details.append(spoke)
    mark(combine(details,pos),'escape' if escape else 'gear',name,layer,anim=motion)

wheel('Corona dentada del barrilete',(-.77,.62),-.186,74,.70,[brass,gold],-.54,'barrel',6,.08)
drum=band('Barrel drum',.486,.559,.154,[brass,gold],(-.77,.62,-.251),n=104,b=.018)
mark(drum,'barrel','Tambor del barrilete',-.76,anim='barrel')
mark(disk('Barrel lid',.557,.052,[nickel],(-.77,.62,-.365),96,.016),'barrel','Tapa del barrilete',-1.66,anim='barrel')
spring_path=[]
for j in range(340):
    a=9.9*tau*j/339
    r=.091+.375*j/339
    spring_path.append((r*cos(a),r*sin(a)))
mark(ribbon('Mainspring',spring_path,.022,.068,[blue],(-.77,.62,-.252),.004),'spring','Muelle real',-1.18)

train=[
    ('Rueda de centro',(.02,.07),-.124,68,.493,-.64,'center'),
    ('Tercera rueda',(.579,.465),-.209,51,.398,-.95,'third'),
    ('Cuarta rueda',(.989,-.005),-.155,52,.382,-.68,'fourth'),
    ('Rueda de escape',(.682,-.539),-.255,20,.284,-1.34,'escape'),
    ('Rueda inversora',(.335,1.042),-.397,38,.282,-2.14,'reverser'),
    ('Rueda de remontuar',(-.229,1.218),-.397,38,.295,-2.14,'winding'),
    ('Rueda de minutería',(.427,.047),.111,38,.273,.59,'motionMinute'),
    ('Rueda de horas',(0,0),.067,44,.273,.38,'motionHour'),
]
for name,xy,z,teeth,r,layer,motion in train:
    esc=motion=='escape'
    wheel(name,xy,z,teeth,r,[polish,edge] if esc else [brass,gold],layer,motion,4 if esc else 5,escape=esc)
    if motion in ('center','third','fourth','escape'):
        mark(disk('Wheel arbor',.045,.332,[blue],(*xy,z-.005),28,.007),'arbor','Eje de '+name.lower(),layer-.18,anim=motion)
        wheel('Piñón de '+name.lower(),xy,z+.055,12,.098,[polish,edge],layer+.22,motion,3,.038)

mark(disk('Motion works central arbor',.052,.284,[polish],(0,0,.275),28,.009),'arbor','Cañón de minutería',1.22)
stem=disk('Crown stem',.053,.662,[polish],(1.742,0,-.106),32,.008)
stem.rotation_euler.y=pi/2
mark(stem,'winding','Tija del remontuar',.19,1.25)
clutch=band('Keyless clutch',.049,.14,.133,[brass],(1.445,0,-.106),36,.012)
clutch.rotation_euler.y=pi/2
mark(clutch,'winding','Piñón corredizo',-.2,.73)
mark(ribbon('Setting lever',[(0,0),(.13,.092),(.23,.08),(.30,.19)],.092,.06,[blue,edge],(1.13,-.23,-.10),.011),'winding','Báscula del remontuar',-.41,.39)

balance=(-.374,-.779)
balance_parts=[band('Balance rim',.434,.531,.119,[gold,brass],(*balance,-.261),n=112,b=.021)]
balance_parts.append(disk('Balance collet',.093,.138,[blue],(*balance,-.261),32,.012))
for i in range(4):
    a=i*tau/4+.21
    o=body('Balance spoke',[(-.045,.055),(.045,.055),(.077,.39),(.102,.454),(-.098,.454),(-.062,.39)],.062,[gold],(*balance,-.261),.014)
    o.rotation_euler.z=a
    balance_parts.append(o)
    for k in (-1,1):
        b=a+k*.16
        o=disk('Timing mass',.039,.044,[polish],(balance[0]-.481*sin(b),balance[1]+.481*cos(b),-.334),20,.008)
        balance_parts.append(o)
mark(combine(balance_parts,(*balance,-.261)),'balance','Volante de inercia variable',-1.42,anim='balance')
hair=[]
for i in range(287):
    a=i/286*6.4*tau
    r=.043+.342*i/286
    hair.append((r*cos(a),r*sin(a)))
mark(ribbon('Hairspring',hair,.011,.033,[blue],(*balance,-.345),.003),'hair','Espiral del volante',-1.82,anim='hair')
forkpos=(.21,-.714,-.247)
fork=body('Swiss lever',[(-.27,-.04),(-.25,-.109),(-.06,-.035),(.14,-.139),(.20,-.111),
    (.136,-.025),(.132,.035),(.218,.088),(.181,.133),(-.052,.057),(-.219,.083),(-.27,.048)],
    .052,[polish,edge],forkpos,.008,1)
pallets=[fork,disk('Lever pivot',.026,.111,[blue],forkpos,24,.005)]
for y in [-.101,.106]:
    pallets.append(block('Ruby pallet',.081,.04,.055,[ruby],(.386,forkpos[1]+y,forkpos[2]),.006,.014))
mark(combine(pallets,forkpos),'fork','Áncora y paletas de rubí',-1.40,anim='fork')

# Sculpted bridges with polished anglage, recessed screw slots and jewel bearings.
bridges=[
    ('Puente de barrilete',[(-1.32,.37),(-1.225,.94),(-1.00,1.19),(-.73,1.26),(-.49,1.29),(-.14,1.21)],.36,-.44,-2.17),
    ('Puente del rodaje',[(1.359,.38),(1.20,.605),(.93,.695),(.63,.486),(.43,.322),(.15,.16),(.025,.069)],.30,-.382,-2.04),
    ('Puente de escape',[(1.31,-.82),(1.10,-.69),(.882,-.501),(.69,-.542)],.222,-.416,-2.11),
    ('Puente del volante',[(-.966,-1.208),(-.81,-1.11),(-.65,-.994),(-.533,-.85),(-.374,-.779)],.233,-.451,-2.23),
]
for name,path,w,z,layer in bridges:
    o=ribbon(name,path,w,.101,[nickel,edge],(0,0,z),.027)
    mark(o,'bridge',name,layer)
    for xy,r in [(path[0],.109),(path[-1],.099)]:
        o=band('Bridge boss',r*.55,r,.047,[nickel,polish],(*xy,z-.065),40,.011)
        mark(o,'bridge',name,layer)

def screw(name,xy,z,layer):
    parts=[disk('Screw core',.034,.190,[steel],(*xy,z+.044),48,.005)]
    # Continuous right-handed thread with a flat crest and relieved flanks.
    samples=385
    thread_section=[(.032,-.011),(.043,-.004),(.043,.003),(.032,.009)]
    verts=[]
    for i in range(samples):
        t=i/(samples-1)
        theta=t*5*tau
        for radius,offset in thread_section:
            r=.033+(radius-.033)*min(1,10*t,10*(1-t))
            verts.append((r*cos(theta),r*sin(theta),-.004+.124*t+offset))
    faces=[(3,2,1,0),tuple(range((samples-1)*4,samples*4))]
    for i in range(samples-1):
        for j in range(4):
            k=(j+1)%4
            faces.append((4*i+j,4*i+k,4*(i+1)+k,4*(i+1)+j))
    parts.append(mesh('Helical thread',verts,faces,[edge],(*xy,z),smooth=True))
    head=lathe('Turned screw head',[(.0001,-.078,0),(.071,-.078,0),(.082,-.074,1),
        (.090,-.064,1),(.090,-.038,0),(.079,-.027,0),(.0001,-.027,0)],[blue,edge],(*xy,z),n=112)
    blade=block('Milled slot tool',.226,.036,.060,[blue],(*xy,z-.086),.003,.009)
    slot=head.modifiers.new('Milled screwdriver slot','BOOLEAN')
    slot.operation='DIFFERENCE'
    slot.object=blade
    slot.solver='EXACT'
    bpy.context.view_layer.objects.active=head
    bpy.ops.object.modifier_apply(modifier=slot.name)
    bpy.data.objects.remove(blade,do_unlink=True)
    head.data.set_sharp_from_angle(angle=.54)
    parts.append(head)
    mark(combine(parts,(*xy,z)),'screw',name,layer)

for i,(x,y,z,layer) in enumerate([
    (-1.32,.37,-.523,-2.64),(-.49,1.29,-.518,-2.67),(1.359,.38,-.455,-2.56),
    (1.31,-.82,-.496,-2.58),(-.966,-1.208,-.531,-2.69),(-1.37,-.49,-.16,-.37),
    (-1.40,-.15,-.16,-.39),(1.41,.84,-.16,-.38),(.07,-1.51,-.16,-.41),
    (-1.69,1.01,-.435,-3.18),(1.67,-1.036,-.435,-3.18)
]):
    screw(f'Tornillo ranurado {i+1}',(x,y),z,layer)

for i,(x,y,z,layer) in enumerate([
    (-.374,-.779,-.519,-2.75),(.025,.069,-.449,-2.54),(.63,.486,-.449,-2.56),
    (.69,-.542,-.489,-2.63),(.989,-.005,-.199,-1.12),(-.14,1.21,-.506,-2.58),
    (.259,-.743,-.302,-1.53),(-1.262,-.73,-.091,-.32)
]):
    o=band('Gold jewel chaton',.062,.109,.04,[gold],(x,y,z),n=44,b=.009)
    j=lathe('Pierced ruby',[(.016,-.024),(.042,-.030),(.068,-.017),(.067,.016),(.046,.025),(.016,.022)],
            [ruby],(x,y,z-.012),n=44)
    mark(o,'jewel',f'Chatón {i+1}',layer+.115)
    mark(j,'jewel',f'Rubí perforado {i+1}',layer)

# Tungsten peripheral mass and skeletonised rotor with ball races.
def sector(name,inside,outside,start,end,h,z,materials):
    outer=[(outside*cos(start+(end-start)*i/70),outside*sin(start+(end-start)*i/70)) for i in range(71)]
    inner=[(inside*cos(start+(end-start)*i/70),inside*sin(start+(end-start)*i/70)) for i in reversed(range(71))]
    return body(name,outer+inner,h,materials,(0,0,z),.028,1)

rotor=[sector('Skeleton rotor arch',1.245,1.56,3.48,6.45,.086,-.513,[nickel,edge])]
for path,w in [
    ([(0,0),(-.414,-.208),(-.846,-.461),(-1.222,-.527)],.20),
    ([(0,0),(.449,-.31),(.879,-.56),(1.221,-.46)],.20),
    ([(0,0),(.085,-.45),(.189,-.884),(.24,-1.24)],.163)
]:
    rotor.append(ribbon('Rotor arm',path,w,.095,[nickel,edge],(0,0,-.511),.024))
rotor.append(band('Rotor hub',.177,.322,.111,[nickel,polish],(0,0,-.518),n=72))
mark(combine(rotor,(0,0,-.513)),'rotor','Rotor esqueletado',-3.02,anim='rotor')
mass=sector('Peripheral tungsten',1.355,1.639,3.49,6.43,.123,-.544,[tungsten,polish])
mass_parts=[mass]
for i,char in enumerate('M E R I D I A N'):
    if char!=' ':
        a=4.72+(i-7)*.055
        mass_parts.append(lettering('Rotor engraving',char,.105,(1.494*cos(a),1.494*sin(a),-.6065),deep,spin=a-pi/2,back=True))
mark(combine(mass_parts,(0,0,-.544)),'mass','Masa periférica de tungsteno',-3.53,anim='rotor')
for i,(ri,ro,z,layer) in enumerate([(.143,.174,-.48,-2.97),(.221,.254,-.525,-3.24)]):
    mark(band('Ball race',ri,ro,.061,[polish],(0,0,z),n=72,b=.009),'bearing','Pista del rodamiento',layer)
balls=[]
for i in range(12):
    a=i*tau/12
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=.026,location=(.197*cos(a),.197*sin(a),-.518))
    ball=bpy.context.object
    ball.name='Bearing ball'
    ball.select_set(False)
    ball.data.materials.append(edge)
    for face in ball.data.polygons:
        face.use_smooth=True
    balls.append(ball)
for i,ball in enumerate(balls):
    mark(ball,'bearing',f'Bola del rodamiento {i+1}',-3.12,low=True)

# Softboxes in a linear-light equirectangular HDR studio, represented as RGBE.
def studio():
    width,height=512,256
    u,v=np.meshgrid((np.arange(width)+.5)/width,(np.arange(height)+.5)/height)
    phi,theta=u*tau,v*pi
    xyz=np.stack((-np.sin(theta)*np.cos(phi),np.cos(theta),np.sin(theta)*np.sin(phi)),axis=-1)
    rgb=np.broadcast_to(np.array([.094,.101,.113]),(height,width,3)).copy()
    boxes=[
        ((-1,1,1),.69,.38,4.0,(1.0,.95,.87)),
        ((1,.8,.41),.35,.96,2.90,(.85,.92,1.0)),
        ((.1,.95,-1),.98,.27,4.75,(1.0,.97,.94)),
        ((-1,-.28,-.45),.40,.75,2.65,(.88,.94,1.0)),
        ((.36,-1,-.6),.61,.39,3.8,(1.0,.92,.79)),
        ((.9,-1,.3),.4,.74,2.1,(.94,.97,1)),
    ]
    for coords,wx,wy,power,color in boxes:
        d=np.array(coords,dtype=float)
        d/=np.linalg.norm(d)
        right=np.cross(d,[0,1,0])
        right/=np.linalg.norm(right)
        up=np.cross(right,d)
        forward=xyz@d
        xx=(xyz@right)/max(wx,.01)
        yy=(xyz@up)/max(wy,.01)
        mask=np.exp(-2*(xx**6+yy**6))*np.maximum(forward,0)**.31
        rgb+=mask[:,:,None]*power*np.array(color)
    max_rgb=np.max(rgb,axis=-1)
    frac,exp=np.frexp(max_rgb)
    scale=frac*256/max_rgb
    rgbe=np.concatenate([np.clip(rgb*scale[:,:,None],0,255).astype('uint8'),(exp[:,:,None]+128).astype('uint8')],axis=-1)
    with (ASSETS/'studio.hdr').open('wb') as f:
        f.write(f'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {height} +X {width}\n'.encode())
        for row in rgbe:
            f.write(bytes([2,2,width>>8,width&255]))
            for channel in row.T:
                for start in range(0,width,128):
                    payload=channel[start:start+128].tobytes()
                    f.write(bytes([len(payload)])+payload)
studio()

bpy.context.scene.world.color = (.18,.18,.18)
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'production/meridian.blend'),compress=True)
for o in bpy.context.scene.objects:
    o.select_set(o.type=='MESH')
bpy.ops.export_scene.gltf(
    filepath=str(ASSETS/'meridian.raw.glb'), export_format='GLB', use_selection=True,
    export_extras=True, export_materials='EXPORT', export_normals=True, export_texcoords=True,
)
