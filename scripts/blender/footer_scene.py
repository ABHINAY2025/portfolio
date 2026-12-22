"""Footer landscape: velvet-grass dunes, a winding road and a semi truck.

blender -b -P scripts/blender/footer_scene.py -- plate <out.png> [scale%] [samples] [tufts]
blender -b -P scripts/blender/footer_scene.py -- truck <out_dir> [scale%] [samples] [first] [last] [step]

`plate` renders the landscape on a transparent sky. `truck` renders only the
truck and its shadow, correctly hidden by the hills, one PNG per frame.
Pack the results for the site with scripts/pack_footer.py.
"""
import bpy, sys, math, os
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
MODE, OUT = argv[0], os.path.abspath(argv[1])
num = lambda i, d: int(argv[i]) if len(argv) > i else d
SCALE, SAMPLES = num(2, 100), num(3, 128)

W, H = 2400, 1000
# FOOTER_STRIP=2/6 renders only that vertical strip of the plate (plus a small
# overlap) and loads only the grass it needs, for machines short on memory
STRIP = None
if os.environ.get('FOOTER_STRIP'):
    _i, _n = map(int, os.environ['FOOTER_STRIP'].split('/'))
    STRIP = max(_i / _n - .01, 0), min((_i + 1) / _n + .01, 1)
FRAMES = 370
rng = np.random.default_rng(7)

# ---------------------------------------------------------------- scene reset
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------------------------------------------------------------- camera
CAM = np.array([0.0, 0.0, 8.5])
PITCH = math.radians(-15)
HFOV = math.radians(50)
TX = math.tan(HFOV / 2)
TY = TX * H / W
cam_data = bpy.data.cameras.new('cam')
cam_data.sensor_width = 36
cam_data.angle = HFOV
cam = bpy.data.objects.new('cam', cam_data)
cam.location = CAM
cam.rotation_euler = (math.pi / 2 + PITCH, 0, 0)
sc.collection.objects.link(cam)
sc.camera = cam


def ray(u, v):
    """image coords (0..1, origin top-left) -> world direction"""
    x, y = (2 * u - 1) * TX, (1 - 2 * v) * TY
    c, s = math.cos(PITCH), math.sin(PITCH)
    return np.array([x, c - y * s, s + y * c])


def on_ground(u, v, z=0.0):
    d = ray(u, v)
    return (CAM + d * ((z - CAM[2]) / d[2]))[:2]


# ---------------------------------------------------------------- road path
pts = [on_ground(*p) for p in [
    (.60, 1.75), (.555, 1.25), (.50, 1.02), (.43, .86), (.395, .745), (.43, .655),
    (.515, .59), (.60, .54), (.655, .485), (.65, .435), (.60, .40), (.54, .378)]]
last = pts[-1]
pts += [last + np.array(o) for o in [(-4, 1.3), (-8.5, 2.0), (-13, 2.2)]]
pts = np.array(pts)


def catmull(P, n=60):
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1:i + 3]
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2
                         + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
    return np.vstack(out + [P[-2][None]])


path = catmull(pts)
for _ in range(60):  # relax curvature so the bends read as engineered road
    path[1:-1] = path[1:-1] * .5 + (path[:-2] + path[2:]) * .25
seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
S = np.concatenate([[0], np.cumsum(seg)])
LEN = S[-1]
s_new = np.linspace(0, LEN, 900)
path = np.stack([np.interp(s_new, S, path[:, k]) for k in (0, 1)], 1)
S = s_new
at = lambda s: np.array([np.interp(s, S, path[:, 0]), np.interp(s, S, path[:, 1])])
ROAD = 1.3  # half width


def road_dist(x, y):
    out = np.empty(x.size)
    p = path[::3]
    q = np.stack([x.ravel(), y.ravel()], 1)
    for i in range(0, len(q), 40000):
        c = q[i:i + 40000]
        out[i:i + 40000] = np.sqrt(((c[:, None] - p[None])**2).sum(2).min(1))
    return out.reshape(x.shape)


# ---------------------------------------------------------------- terrain
HILLS = []


def drop(y):
    """the ground curves away past the last ridge, leaving a clean skyline"""
    return .02 * np.maximum(y - 44, 0)**2


def hill(u, v, dist, rx, ry, rot=0):
    """a hill whose top lands at image position (u, v) when `dist` away"""
    d = ray(u, v)
    p = CAM + d * (dist / d[1])
    HILLS.append((p[0], p[1], p[2] + drop(dist), rx, ry, math.radians(rot)))


hill(.20, .13, 35, 12.5, 6.0, -8)     # left, mid
hill(-.02, .33, 25, 10.5, 4.6, -14)   # left, front
hill(.02, .80, 15.5, 6.5, 2.6, -8)    # left, very front
hill(1.06, .40, 26, 13.5, 6.5, 14)    # right, front
hill(.80, .19, 42, 10.0, 5.0, 6)      # right, mid
hill(1.03, .035, 57, 15, 6, 0)        # far right
hill(-.03, .035, 57, 15, 6, 0)        # far left
hill(.43, .235, 48, 9, 3.5, -4)       # far centre-left
hill(.62, .30, 50, 9, 3.5, 0)         # far centre


def height(x, y, d=None):
    k = 2.2
    acc = np.ones_like(x)
    for cx, cy, h, rx, ry, a in HILLS:
        ca, sa = math.cos(a), math.sin(a)
        dx, dy = x - cx, y - cy
        px, py = (dx * ca + dy * sa) / rx, (-dx * sa + dy * ca) / ry
        acc += np.exp(k * h * np.exp(-(px**2 + py**2))) - 1
    z = np.log(acc) / k
    z += .07 * np.sin(x * .55 + 1.3) * np.sin(y * .5) + .03 * np.sin(x * 1.3 + y * .9)
    if d is None:
        d = road_dist(x, y)
    t = np.clip((d - ROAD - .1) / 6.0, 0, 1)
    t = t * t * (3 - 2 * t)
    return z * t - .03 - drop(y)


X0, X1, Y0, Y1 = -48, 48, 5, 76
NX, NY = (760, 620) if MODE == 'plate' else (480, 400)
gx, gy = np.meshgrid(np.linspace(X0, X1, NX), np.linspace(Y0, Y1, NY))
gd = road_dist(gx, gy)
gz = height(gx, gy, gd)


def grid_sample(G, x, y):
    fx = np.clip((x - X0) / (X1 - X0) * (NX - 1), 0, NX - 1.001)
    fy = np.clip((y - Y0) / (Y1 - Y0) * (NY - 1), 0, NY - 1.001)
    i, j = fx.astype(int), fy.astype(int)
    a, b = fx - i, fy - j
    return ((G[j, i] * (1 - a) + G[j, i + 1] * a) * (1 - b)
            + (G[j + 1, i] * (1 - a) + G[j + 1, i + 1] * a) * b)


def mesh_from(name, verts, faces, smooth=True):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set('co', np.asarray(verts, np.float32).ravel())
    if len(faces):
        faces = np.asarray(faces, np.int32)
        n, k = faces.shape
        me.loops.add(n * k)
        me.loops.foreach_set('vertex_index', faces.ravel())
        me.polygons.add(n)
        me.polygons.foreach_set('loop_start', np.arange(0, n * k, k, dtype=np.int32))
        me.polygons.foreach_set('use_smooth', np.full(n, smooth))
    me.update(calc_edges=True)
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


def grid_faces(nx, ny):
    i = np.arange(nx * ny).reshape(ny, nx)
    return np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)


terrain = mesh_from('terrain', np.stack([gx, gy, gz], -1).reshape(-1, 3), grid_faces(NX, NY))


# ---------------------------------------------------------------- colour
def srgb(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055)**2.4)


DEEP, ORANGE, AMBER, PEACH, PALE = map(srgb, ['#f0701a', '#ff9433', '#ffb563', '#ffd6b8', '#ffe9da'])


def ground_colour(x, y, z):
    """saturated orange up close and low, dusty peach far away and on crests"""
    far = np.clip((y - 21) / 17, 0, 1)
    crest = np.clip((z + drop(y)) / 4.2, 0, 1)
    n = .5 + .5 * np.sin(x * .33 + 1.7 * np.sin(y * .21)) * np.sin(y * .37 + x * .12)
    c = DEEP + (ORANGE - DEEP) * np.clip(.35 + .5 * n + crest * .6, 0, 1)[:, None]
    c = c + (AMBER - c) * (np.clip(crest * .75 + .25 * n - .1, 0, 1) * .75)[:, None]
    p = np.clip(far * .75 + far * crest * .75, 0, 1)[:, None]
    c = c + (PEACH - c) * p
    c = c + (PALE - c) * (np.clip((y - 36) / 18, 0, 1) * .75)[:, None]
    return c


def add_attr(me, name, kind, data):
    a = me.attributes.new(name, kind, 'POINT')
    key = {'FLOAT': 'value', 'FLOAT_VECTOR': 'vector', 'FLOAT_COLOR': 'color'}[kind]
    a.data.foreach_set(key, np.asarray(data, np.float32).ravel())


def rgba(c):
    return np.concatenate([c, np.ones((len(c), 1))], 1)


add_attr(terrain.data, 'col', 'FLOAT_COLOR', rgba(ground_colour(gx.ravel(), gy.ravel(), gz.ravel())))


def material(name, color=None, rough=.6, attr=None, instancer=False, sheen=0, transl=0, metal=0, emit=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Sheen Weight'].default_value = sheen
    b.inputs['Specular IOR Level'].default_value = .25
    if attr:
        a = nt.nodes.new('ShaderNodeAttribute')
        a.attribute_name = attr
        a.attribute_type = 'INSTANCER' if instancer else 'GEOMETRY'
        nt.links.new(a.outputs['Color'], b.inputs['Base Color'])
        if transl:
            t = nt.nodes.new('ShaderNodeBsdfTranslucent')
            mix = nt.nodes.new('ShaderNodeMixShader')
            mix.inputs[0].default_value = transl
            nt.links.new(a.outputs['Color'], t.inputs['Color'])
            nt.links.new(b.outputs[0], mix.inputs[1])
            nt.links.new(t.outputs[0], mix.inputs[2])
            nt.links.new(mix.outputs[0], nt.nodes['Material Output'].inputs[0])
    else:
        c = srgb(color)
        b.inputs['Base Color'].default_value = (*c, 1)
        if emit:
            b.inputs['Emission Color'].default_value = (*c, 1)
            b.inputs['Emission Strength'].default_value = emit
    return m


terrain.data.materials.append(material('soil', attr='col', rough=1))

# ---------------------------------------------------------------- road mesh
tan = np.gradient(path, axis=0)
tan /= np.linalg.norm(tan, axis=1)[:, None]
nor = np.stack([-tan[:, 1], tan[:, 0]], 1)
ACROSS = np.array([-1.06, -1, -.5, 0, .5, 1, 1.06])
rv = np.concatenate([path[:, None] + nor[:, None] * (ACROSS * ROAD)[None, :, None],
                     np.broadcast_to(np.array([-.05, .035, .05, .055, .05, .035, -.05])[None, :, None],
                                     (len(path), 7, 1))], -1)
road = mesh_from('road', rv.reshape(-1, 3), grid_faces(7, len(path))[:, ::-1])
add_attr(road.data, 'across', 'FLOAT', np.tile(ACROSS, len(path)))
m = material('road', '#f7c6a6', rough=.75)
nt = m.node_tree
b = nt.nodes['Principled BSDF']
a = nt.nodes.new('ShaderNodeAttribute')
a.attribute_name = 'across'
ab = nt.nodes.new('ShaderNodeMath')
ab.operation = 'ABSOLUTE'
nt.links.new(a.outputs['Fac'], ab.inputs[0])
ramp = nt.nodes.new('ShaderNodeValToRGB')
el = ramp.color_ramp.elements
LINE, ASPH = (*srgb('#d9622a'), 1), (*srgb('#eba67e'), 1)
el[0].position, el[0].color = 0, LINE
el[1].position, el[1].color = 1, (*srgb('#eaa680'), 1)
for p, c in [(.022, LINE), (.03, ASPH), (.855, ASPH), (.863, LINE), (.905, LINE), (.913, (*srgb('#eaa680'), 1))]:
    e = el.new(p)
    e.color = c
nt.links.new(ab.outputs[0], ramp.inputs[0])
noise = nt.nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 3
noise.inputs['Detail'].default_value = 8
geo = nt.nodes.new('ShaderNodeNewGeometry')
nt.links.new(geo.outputs['Position'], noise.inputs['Vector'])
hsv = nt.nodes.new('ShaderNodeHueSaturation')
mr = nt.nodes.new('ShaderNodeMapRange')
mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = .88, 1.08
nt.links.new(noise.outputs[0], mr.inputs[0])
nt.links.new(mr.outputs[0], hsv.inputs['Value'])
nt.links.new(ramp.outputs[0], hsv.inputs['Color'])
nt.links.new(hsv.outputs[0], b.inputs['Base Color'])
road.data.materials.append(m)


# ---------------------------------------------------------------- scatter
def visible(x, y, z, tol):
    """heightfield ray-march toward the camera: skip whatever a hill hides"""
    ok = np.ones(x.size, bool)
    for t in np.linspace(.02, .75, 44):
        px, py = x * (1 - t), y * (1 - t)
        pz = z + (CAM[2] - z) * t
        ok &= (py < Y0) | (grid_sample(gz, px, py) < pz + tol)
    return ok


def scatter(n, near=11, far=72, margin=.06):
    r = near * (far / near)**rng.random(n)
    a = (rng.random(n) * 2 - 1) * (TX + margin)
    x, y = a * r, r
    k = grid_sample(gd, x, y) > ROAD * 1.05
    x, y = x[k], y[k]
    z = grid_sample(gz, x, y)
    k = visible(x, y, z, .3)
    return x[k], y[k], z[k]


def normals(x, y):
    e = .15
    n = np.stack([grid_sample(gz, x - e, y) - grid_sample(gz, x + e, y),
                  grid_sample(gz, x, y - e) - grid_sample(gz, x, y + e), np.full(x.size, 2 * e)], 1)
    return n / np.linalg.norm(n, axis=1)[:, None]


def instance(name, x, y, z, nrm, scale, col, src):
    yaw = rng.random(x.size) * math.tau
    if STRIP:
        c, s = math.cos(PITCH), math.sin(PITCH)
        u = x / (y * c + (z - CAM[2]) * s) / TX / 2 + .5
        k = (u > STRIP[0] - .04) & (u < STRIP[1] + .04)
        x, y, z, nrm, scale, col, yaw = (q[k] for q in (x, y, z, nrm, scale, col, yaw))
    ob = mesh_from(name, np.stack([x, y, z], 1), [])
    add_attr(ob.data, 'n', 'FLOAT_VECTOR', nrm)
    add_attr(ob.data, 'sc', 'FLOAT', scale)
    add_attr(ob.data, 'yaw', 'FLOAT', yaw)
    add_attr(ob.data, 'icol', 'FLOAT_COLOR', rgba(col))
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links

    def attr(nm, t):
        q = N.new('GeometryNodeInputNamedAttribute')
        q.data_type = t
        q.inputs['Name'].default_value = nm
        return next(o for o in q.outputs if o.enabled and o.name == 'Attribute')
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    iop = N.new('GeometryNodeInstanceOnPoints')
    oi = N.new('GeometryNodeObjectInfo')
    oi.inputs['Object'].default_value = src
    oi.inputs['As Instance'].default_value = True
    al = N.new('FunctionNodeAlignRotationToVector')
    al.axis = 'Z'
    L.new(attr('n', 'FLOAT_VECTOR'), al.inputs['Vector'])
    aa = N.new('FunctionNodeAxisAngleToRotation')
    aa.inputs['Axis'].default_value = (0, 0, 1)
    L.new(attr('yaw', 'FLOAT'), aa.inputs['Angle'])
    rr = N.new('FunctionNodeRotateRotation')
    rr.rotation_space = 'LOCAL'
    L.new(al.outputs[0], rr.inputs[0])
    L.new(aa.outputs[0], rr.inputs[1])
    L.new(gi.outputs[0], iop.inputs['Points'])
    L.new(oi.outputs['Geometry'], iop.inputs['Instance'])
    L.new(rr.outputs[0], iop.inputs['Rotation'])
    L.new(attr('sc', 'FLOAT'), iop.inputs['Scale'])
    L.new(iop.outputs[0], go.inputs[0])
    ob.modifiers.new('gn', 'NODES').node_group = ng
    return ob


def make_tuft(blades=18, radius=.12, h=.115, w=.005):
    V, F = [], []
    for _ in range(blades):
        r, a = radius * math.sqrt(rng.random()), rng.random() * math.tau
        base = np.array([r * math.cos(a), r * math.sin(a), -.01])
        la = rng.random() * math.tau
        lean = np.array([math.cos(la), math.sin(la), 0]) * h * rng.uniform(.15, .7)
        hh = h * rng.uniform(.6, 1.15)
        sa = rng.random() * math.tau
        side = np.array([math.cos(sa), math.sin(sa), 0]) * w
        i = len(V)
        mid = base + lean * .35 + [0, 0, hh * .6]
        V += [base - side, base + side, mid + side * .8, mid - side * .8,
              base + lean + side * .15 + [0, 0, hh], base + lean - side * .15 + [0, 0, hh]]
        F += [(i, i + 1, i + 2, i + 3), (i + 3, i + 2, i + 4, i + 5)]
    return mesh_from('tuft', V, F)


# ---------------------------------------------------------------- light
sun_d = bpy.data.lights.new('sun', 'SUN')
sun_d.energy, sun_d.angle, sun_d.color = 3.0, math.radians(9), (1, .93, .84)
sun = bpy.data.objects.new('sun', sun_d)
sun.rotation_euler = Vector((.62, .28, -.72)).to_track_quat('-Z', 'Y').to_euler()
sc.collection.objects.link(sun)
sc.world = bpy.data.worlds.new('w')
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes['Background']
bg.inputs[0].default_value = (1, .90, .84, 1)
bg.inputs[1].default_value = 1.0


# ---------------------------------------------------------------- truck
TS = .7  # truck scale


def build_truck():
    body = material('body', '#ef9468', rough=.32)
    cream = material('box', '#f6b993', rough=.5)
    dark = material('dark', '#7a3a22', rough=.5)
    tyre = material('tyre', '#4a2519', rough=.85)
    glass = material('glass', '#5a2c20', rough=.08)
    chrome = material('chrome', '#ffe3d2', rough=.2, metal=.85)
    lamp = material('lamp', '#fff3dc', rough=.3, emit=1.5)
    red = material('red', '#e0401a', rough=.3, emit=.6)
    for g in (body, glass, chrome):
        g.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = .6

    def empty(n):
        e = bpy.data.objects.new(n, None)
        sc.collection.objects.link(e)
        return e
    tractor, trailer = empty('tractor'), empty('trailer')

    def finish(ob, mat, par, bevel, seg=3):
        ob.data.materials.append(mat)
        ob.parent = par
        for p in ob.data.polygons:
            p.use_smooth = True
        if bevel:
            md = ob.modifiers.new('b', 'BEVEL')
            md.width, md.segments, md.limit_method = bevel, seg, 'ANGLE'
            ob.modifiers.new('wn', 'WEIGHTED_NORMAL')
        return ob

    def box(par, mat, x0, x1, y0, y1, z0, z1, bevel=.02, top=None):
        """x forward, y left. `top`: (x0, x1, yscale) for a tapered roof"""
        tx0, tx1, ys = top or (x0, x1, 1)
        V = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
             (tx0, y0 * ys, z1), (tx1, y0 * ys, z1), (tx1, y1 * ys, z1), (tx0, y1 * ys, z1)]
        F = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        return finish(mesh_from('p', V, F), mat, par, bevel)

    def cyl(par, mat, loc, r, depth, axis='Y', bevel=.01, n=32):
        a = np.arange(n) / n * math.tau
        c, s, h = np.cos(a) * r, np.sin(a) * r, depth / 2
        o = np.zeros(n)
        if axis == 'Y':
            A, B = np.stack([c, o - h, s], 1), np.stack([c, o + h, s], 1)
        elif axis == 'X':
            A, B = np.stack([o - h, c, s], 1), np.stack([o + h, c, s], 1)
        else:
            A, B = np.stack([c, s, o - h], 1), np.stack([c, s, o + h], 1)
        me = bpy.data.meshes.new('c')
        me.from_pydata(np.vstack([A, B]).tolist(), [],
                       [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
                       + [tuple(range(n))[::-1], tuple(range(n, 2 * n))])
        me.update()
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new('c', me)
        sc.collection.objects.link(ob)
        ob.location = loc
        return finish(ob, mat, par, bevel, 2)

    tractor.scale = trailer.scale = (TS,) * 3
    R = .185
    wheels = []

    def wheel(par, x, side, dual):
        w = .19 if dual else .12
        y = side * (.5 - w / 2)
        piv = empty('wheel')
        piv.parent = par
        piv.location = (x, y, R)
        cyl(piv, tyre, (0, 0, 0), R, w, bevel=.03)
        cyl(piv, chrome, (0, side * (w / 2 - .012), 0), R * .58, .04, bevel=.012)
        cyl(piv, dark, (0, side * (w / 2 + .004), 0), R * .36, .03, bevel=.008)
        cyl(piv, chrome, (0, side * (w / 2 + .012), 0), R * .17, .05, bevel=.008)
        for k in range(8):
            t = k / 8 * math.tau
            cyl(piv, chrome, (math.cos(t) * R * .46, side * (w / 2 + .012), math.sin(t) * R * .46), .011, .02, bevel=0, n=8)
        wheels.append(piv)

    # tractor: x = 0 at the front axle, long-nose conventional
    T = tractor
    box(T, dark, -2.0, .3, -.17, .17, .2, .3)                                     # chassis
    box(T, body, -.42, .36, -.33, .33, .3, .74, .06, top=(-.42, .30, .86))        # hood
    box(T, body, -1.02, -.36, -.45, .45, .3, 1.02, .04)                           # cab
    box(T, body, -1.0, -.42, -.44, .44, .98, 1.26, .05, top=(-.98, -.66, .92))    # roof / windscreen rake
    box(T, body, -1.45, -.98, -.46, .46, .3, 1.36, .06)                           # sleeper
    box(T, body, -1.42, -.74, -.4, .4, 1.2, 1.52, .07, top=(-1.40, -1.08, .9))    # air deflector
    box(T, glass, -.385, -.35, -.38, .38, .76, 1.02, .015, top=(-.52, -.47, .95))
    box(T, body, -.45, -.345, -.012, .012, .76, 1.03, .004, top=(-.52, -.465, 1))
    for s in (-1, 1):
        y = lambda a, b: tuple(sorted((s * a, s * b)))
        box(T, glass, -.84, -.48, *y(.448, .458), .74, 1.0, .006, top=(-.84, -.56, 1))
        box(T, dark, -.90, -.895, *y(.45, .454), .34, 1.05, 0)
        box(T, chrome, -.86, -.77, *y(.45, .475), .66, .685, .006)
        box(T, glass, -1.32, -1.12, *y(.458, .466), .96, 1.12, .01)
        box(T, body, -.34, .28, *y(.34, .5), .36, .44, .035, top=(-.24, .2, 1))    # fender
        box(T, body, .16, .37, *y(.33, .49), .24, .42, .035)
        box(T, lamp, .34, .385, *y(.35, .46), .33, .41, .015)                      # headlight
        box(T, lamp, .385, .43, *y(.36, .42), .155, .19, .01)
        cyl(T, chrome, (-.86, s * .36, .24), .115, .62, 'X', .02)                  # fuel tank
        box(T, dark, -.62, -.48, *y(.36, .47), .16, .2, .01)                       # steps
        cyl(T, chrome, (-1.50, s * .38, 1.0), .035, 1.2, 'Z', .006)                # exhaust stack
        cyl(T, chrome, (-1.50, s * .38, .92), .05, .5, 'Z', .01)
        box(T, body, -.44, -.39, *y(.55, .62), .78, 1.0, .015)                     # mirror
        box(T, chrome, -.43, -.405, *y(.44, .56), .97, .985, .003)
        box(T, chrome, -.43, -.405, *y(.44, .56), .80, .815, .003)
        box(T, dark, -2.02, -1.5, *y(.3, .5), .39, .41, .008)                      # mudguard
        wheel(T, 0, s, False)
        wheel(T, -1.55, s, True)
        wheel(T, -1.95, s, True)
    box(T, chrome, .33, .385, -.23, .23, .32, .68, .02)                            # grille surround
    box(T, dark, .37, .392, -.2, .2, .345, .655, .008)
    for i in range(9):
        yy = -.18 + i * .045
        box(T, chrome, .388, .4, yy - .006, yy + .006, .35, .65, .002)
    box(T, chrome, .36, .45, -.49, .49, .11, .235, .025)                           # bumper
    box(T, dark, .445, .455, -.16, .16, .14, .2, .004)
    for yy in (-.28, -.14, 0, .14, .28):
        box(T, lamp, -.80, -.74, yy - .025, yy + .025, 1.265, 1.30, .008)          # roof markers
    box(T, body, -.47, -.36, -.42, .42, 1.03, 1.06, .012)                          # sun visor

    # trailer: x = 0 at the kingpin
    K = trailer
    box(K, cream, -3.75, .42, -.5, .5, .5, 1.68, .018)
    box(K, chrome, -3.76, .43, -.508, .508, .485, .53, .006)
    box(K, chrome, -3.76, .43, -.508, .508, 1.655, 1.69, .008)
    for s in (-1, 1):
        y = lambda a, b: tuple(sorted((s * a, s * b)))
        for i in range(21):
            xx = -3.65 + i * .198
            box(K, cream, xx - .011, xx + .011, *y(.498, .511), .53, 1.655, .003)
        for xx in (-3.6, -2.6, -1.6, -.6, .3):
            box(K, red, xx - .03, xx + .03, *y(.505, .515), .497, .517, .003)
        box(K, dark, -.98, -.92, *y(.22, .3), .12, .5, .008)                       # landing gear
        box(K, dark, -1.0, -.9, *y(.18, .34), .09, .12, .005)
        box(K, cream, -2.72, -1.1, *y(.46, .475), .24, .5, .01)                    # side skirt
        wheel(K, -2.98, s, True)
        wheel(K, -3.39, s, True)
        box(K, dark, -3.68, -3.66, *y(.3, .5), .1, .46, .004)
        box(K, red, -3.77, -3.745, *y(.34, .46), .4, .45, .006)
    box(K, dark, -3.6, .2, -.2, .2, .4, .5, .01)
    box(K, chrome, -3.77, -3.75, -.008, .008, .53, 1.66, .002)
    return tractor, trailer, wheels, R


def heading(p, q):
    d = p - q
    return math.atan2(d[1], d[0])


def animate(tractor, trailer, wheels, R):
    """travel from behind the left hill toward, then past, the camera"""
    tractor.rotation_mode = trailer.rotation_mode = 'XYZ'
    z = .056
    lane = .6  # drives on the left of the centre line, as in India

    def lane_at(s):
        over = min(s, 0)  # past the end of the road, carry straight on
        s = np.clip(s, 0, LEN)
        t = np.array([np.interp(s, S, tan[:, k]) for k in (0, 1)])
        return at(s) + t * over + np.array([-t[1], t[0]]) * lane * LANE_SIGN
    # travelling toward s = 0; heading is -tan, whose left side is (tan.y, -tan.x)
    LANE_SIGN = -1
    s0, s1 = LEN - 6.0, 2.0
    for f in range(FRAMES):
        q = f / 359  # the last few frames carry the trailer out of shot
        s = s0 + (s1 - s0) * q
        front, rear = lane_at(s), lane_at(s + 1.75 * TS)
        a = heading(front, rear)
        bump = .004 * math.sin(f * .9) + .003 * math.sin(f * 1.7)
        tractor.location = (*front, z + bump)
        tractor.rotation_euler = (0, bump * .4, a)
        king = rear
        ax = lane_at(s + (1.75 + 3.2) * TS)
        trailer.location = (*king, z)
        trailer.rotation_euler = (bump * .8, 0, heading(king, ax))
        for o in (tractor, trailer):
            o.keyframe_insert('location', frame=f)
            o.keyframe_insert('rotation_euler', frame=f)
        for w in wheels:
            w.rotation_euler = (0, (s0 - s) / (R * TS), 0)
            w.keyframe_insert('rotation_euler', frame=f)
    acts = [o.animation_data.action for o in (tractor, trailer, *wheels)]
    for act in acts:  # keep angles continuous across +-pi
        for fc in act.fcurves:
            if fc.data_path == 'rotation_euler' and fc.array_index == 2:
                v = np.unwrap([k.co[1] for k in fc.keyframe_points])
                for k, val in zip(fc.keyframe_points, v):
                    k.co[1] = val
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'


def truck_border(*roots):
    """render region (0..1, origin bottom-left) holding the truck and its shadow"""
    bpy.context.view_layer.update()
    P = np.array([o.matrix_world @ Vector(c) for g in roots for o in g.children_recursive
                  if o.type == 'MESH' for c in o.bound_box])
    P[:, 2] = np.maximum(P[:, 2], 0)
    sh = P + np.outer(P[:, 2] / .72, (.62, .28, -.72))
    P = np.vstack([P, sh]) - CAM
    c, s = math.cos(PITCH), math.sin(PITCH)
    depth, up = P[:, 1] * c + P[:, 2] * s, -P[:, 1] * s + P[:, 2] * c
    k = depth > .5
    if not k.any():
        return None
    u, v = P[k, 0] / depth[k] / TX / 2 + .5, up[k] / depth[k] / TY / 2 + .5
    x0, x1, y0, y1 = max(u.min() - .03, 0), min(u.max() + .03, 1), max(v.min() - .05, 0), min(v.max() + .05, 1)
    return (x0, x1, y0, y1) if x1 - x0 > .005 and y1 - y0 > .005 else None


# ---------------------------------------------------------------- render setup
sc.render.engine = 'CYCLES'
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.resolution_percentage = SCALE
sc.render.film_transparent = True
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
sc.view_settings.view_transform = 'Standard'
sc.view_settings.look = 'None'
cy = sc.cycles
cy.device = 'CPU'
if os.environ.get('FOOTER_GPU'):
    pr = bpy.context.preferences.addons['cycles'].preferences
    pr.compute_device_type = os.environ['FOOTER_GPU']  # OPTIX or CUDA
    pr.get_devices()
    for dv in pr.devices:
        dv.use = dv.type == os.environ['FOOTER_GPU']
    cy.device = 'GPU'
cy.samples = SAMPLES
cy.use_adaptive_sampling = True
cy.adaptive_threshold = .02
cy.use_denoising = True
cy.denoiser = 'OPENIMAGEDENOISE'
cy.max_bounces, cy.diffuse_bounces, cy.transmission_bounces = 6, 4, 4
cy.sample_clamp_indirect = 4

if MODE == 'plate':
    grass = make_tuft()
    grass.data.materials.append(material('grass', attr='icol', instancer=True, rough=.75, transl=.45))
    grass.location = (0, -60, -50)
    x, y, z = scatter(num(4, 1500000))
    r = np.hypot(x, y)
    col = ground_colour(x, y, z)
    col *= (1 + rng.normal(0, .11, x.size))[:, None]
    hot = rng.random(x.size) < .10
    col[hot] = col[hot] * .4 + PALE * .6
    nrm = normals(x, y) + np.array([.18, 0, .35]) + rng.normal(0, .12, (x.size, 3))
    edge = np.clip((grid_sample(gd, x, y) - ROAD) / .8, .45, 1)  # shorter by the kerb
    instance('grass_pts', x, y, z, nrm, (r / 22)**.55 * rng.uniform(.7, 1.25, x.size) * edge, np.clip(col, 0, 1), grass)
    print('tufts', x.size)

    # wild flowers: loose drifts on the nearer slopes
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.024, location=(0, -60, -50))
    bud = bpy.context.object
    bud.scale = (1, 1, .7)
    bud.data.materials.append(material('bud', attr='icol', instancer=True, rough=.6, transl=.3))
    x, y, z = scatter(12000, 12, 34)
    drift = np.sin(x * .7 + 2 * np.sin(y * .45)) * np.sin(y * .8 + x * .25) + rng.normal(0, .45, x.size)
    k = (drift > .5) & (grid_sample(gd, x, y) > ROAD + .5)
    x, y, z = x[k], y[k], z[k]
    pal = np.array([srgb(c) for c in ('#ffe9dc', '#ffd0bd', '#ffc3c9', '#ffb27a')])
    instance('buds', x, y, z + .10 * (np.hypot(x, y) / 22)**.55 + rng.uniform(0, .06, x.size), normals(x, y),
             rng.uniform(.55, 1.25, x.size), pal[rng.integers(0, 4, x.size)], bud)

    # two round shrubs peeking over the far ridge
    for u, v, dist, rad in [(.352, .20, 56, 1.55), (.592, .262, 66, 1.45)]:
        d = ray(u, v)
        c = CAM + d * (dist / d[1])
        n = 26000
        p = rng.normal(size=(n, 3))
        p /= np.linalg.norm(p, axis=1)[:, None]
        p = p[p[:, 1] < .3]
        q = c + p * rad
        shade = np.clip(.55 + .45 * p[:, 2], 0, 1)[:, None]
        instance('shrub', *q.T, p, rng.uniform(1.0, 1.7, len(p)), srgb('#f98338') * (1 - shade) + srgb('#ffb487') * shade, grass)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rad, location=c, segments=48, ring_count=24)
        bpy.context.object.data.materials.append(material('core', '#fb9a5c', rough=1))

    if STRIP:
        sc.render.use_border = True
        sc.render.border_min_x, sc.render.border_max_x = STRIP
        sc.render.border_min_y, sc.render.border_max_y = 0, 1
    sc.render.filepath = OUT
    bpy.ops.render.render(write_still=True)
else:
    parts = build_truck()
    animate(*parts)
    # hills hide the truck and catch its shadow, but stay invisible themselves;
    # lift them by the grass height away from the road so ridges line up
    lift = np.clip((gd - ROAD - .4) / 1.5, 0, 1) * .16
    terrain.data.vertices.foreach_set('co', np.stack([gx, gy, gz + lift], -1).astype(np.float32).ravel())
    terrain.data.update()
    terrain.is_shadow_catcher = road.is_shadow_catcher = True
    os.makedirs(OUT, exist_ok=True)
    sc.render.use_persistent_data = True
    for f in range(num(4, 0), num(5, FRAMES - 1) + 1, num(6, 1)):
        path_f = os.path.join(OUT, f'{f:04d}.png')
        if os.path.exists(path_f):
            continue
        sc.frame_set(f)
        box_f = truck_border(parts[0], parts[1])
        if not box_f:
            continue  # off screen
        sc.render.use_border = True
        sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = box_f
        sc.render.filepath = path_f
        bpy.ops.render.render(write_still=True)
