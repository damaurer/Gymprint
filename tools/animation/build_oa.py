# Baut aus Open Anatomy 3D (CC BY 4.0, github MervinR07/open-anatomy-3d) eine riggbare Muskelfigur
# mit Marshmallow-Helm und Orbit-Ring (Gymprint-Logo). Ergebnis: rig_oa.blend
import bpy, os, re, math, numpy as np
from mathutils import Vector, Matrix
SRC = os.environ['OA']; OUT = os.environ['OUT']; LOGO = os.environ['LOGO']
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
for o in list(bpy.data.objects):
    mw = o.matrix_world.copy(); par = o.parent.name if o.parent else ''
    o['cat'] = par; o.parent = None; o.matrix_world = mw
KEEP_M = re.compile(r'^(?!diaphragm|pelvic_floor|intercostals)')
DROP_S = re.compile(r'^(skull|mandible|teeth)')
keep = []
for o in list(bpy.data.objects):
    if o.type != 'MESH': bpy.data.objects.remove(o); continue
    if o['cat'] == 'muscles' and KEEP_M.match(o.name): keep.append(('m', o))
    elif o['cat'] == 'skeleton' and not DROP_S.match(o.name): keep.append(('s', o))
    else:
        if o.name.startswith(('skull', 'mandible')): o.hide_render = True; o.hide_viewport = True; continue
        bpy.data.objects.remove(o)
print('kept', len(keep), sum(len(o.data.vertices) for _, o in keep))
def verts(name):
    o = bpy.data.objects[name]; M = np.array(o.matrix_world)
    v = np.array([vv.co for vv in o.data.vertices]); return v @ M[:3, :3].T + M[:3, 3]
def top(name, q=.97): v = verts(name); return v[v[:, 2] >= np.quantile(v[:, 2], q)].mean(0)
def bot(name, q=.03): v = verts(name); return v[v[:, 2] <= np.quantile(v[:, 2], q)].mean(0)
def cen(name): return verts(name).mean(0)
J = {}
for s, sx in (('L', 'l'), ('R', 'r')):
    fem = verts('femur_' + sx); hd = fem[fem[:, 2] > np.quantile(fem[:, 2], .9)]
    J['hip' + s] = hd[np.argsort(np.abs(hd[:, 0]))[:max(10, len(hd) // 3)]].mean(0)
    J['knee' + s] = (bot('femur_' + sx) + top('lower_leg_' + sx)) / 2
    J['ankle' + s] = bot('lower_leg_' + sx, .05) + np.array([0, 0, -.01])
    fv = verts('foot_' + sx); t_ = fv[fv[:, 1] <= np.quantile(fv[:, 1], .06)].mean(0); t_[2] = .025; J['toe' + s] = t_
    J['shoulder' + s] = top('humerus_' + sx, .95)
    J['elbow' + s] = (bot('humerus_' + sx) + top('forearm_' + sx)) / 2
    J['wrist' + s] = bot('forearm_' + sx, .05)
    J['hand' + s] = bot('hand_' + sx, .1)
    cl = verts('clavicle_' + sx); J['clav' + s] = cl[np.argmin(np.abs(cl[:, 0]))]
J['pelvis'] = (J['hipL'] + J['hipR']) / 2
J['L3'] = cen('spine_lumbar'); J['T12'] = (top('spine_lumbar') + bot('spine_thoracic')) / 2
J['T6'] = cen('spine_thoracic'); J['C7'] = bot('spine_cervical'); J['C1'] = top('spine_cervical')
skv = np.concatenate([verts('skull'), verts('mandible')])
J['crown'] = np.array([0, J['C1'][1], skv[:, 2].max()])
HC = (skv.min(0) + skv.max(0)) / 2; HC[0] = 0
for k, v in J.items(): print(k, np.round(v, 3))

# ---------- Muskelgruppen, je Fläche ----------
GL = ['upper_chest','chest','front_delts','side_delts','rear_delts','biceps','triceps','forearms','lats','traps','upper_back','lower_back','core','obliques','abductors','glutes','hip_flexors','adductors','quads','hamstrings','calves','shins','neck','muscle_other','bone']
mats = {}
def mat(name):
    if name not in mats:
        m = bpy.data.materials.new(name); m.use_nodes = True; mats[name] = m
    return mats[name]
SIMPLE = [('trapezius', 'traps'), ('rotator_cuff', 'upper_back'), ('neck_muscles', 'neck'), ('forearm_muscles', 'forearms'),
          ('hand_muscles', 'muscle_other'), ('foot_muscles', 'muscle_other'), ('iliopsoas', 'hip_flexors'), ('adductors', 'adductors'),
          ('quadriceps', 'quads'), ('hamstrings', 'hamstrings'), ('calf', 'calves'), ('shin_muscles', 'shins')]
def poly_groups(o, side):
    n = o.name; M = o.matrix_world
    C = [M @ p.center for p in o.data.polygons]
    S = 'L' if side == 'l' else 'R'
    for k, g in SIMPLE:
        if n.startswith(k): return [g] * len(C)
    out = []
    for c in C:
        x, y, z = abs(c.x), c.y, c.z
        if n.startswith('chest'): g = 'upper_chest' if z > 1.355 else 'chest'
        elif n.startswith('deltoid'):
            jy = J['shoulder' + S][1]; g = 'front_delts' if y < jy - .012 else 'rear_delts' if y > jy + .02 else 'side_delts'
        elif n.startswith('upper_arm'):
            a, b = J['shoulder' + S], J['elbow' + S]; t = np.clip((z - a[2]) / (b[2] - a[2]), 0, 1); ay = a[1] + (b[1] - a[1]) * t
            g = 'biceps' if y < ay else 'triceps'
        elif n.startswith('back_muscles'):
            g = ('lower_back' if z < 1.25 else 'upper_back') if x < .05 else ('lats' if z < 1.36 else 'upper_back')
        elif n.startswith('abdominal'): g = 'core' if x < .07 and y < 0 else 'obliques'
        elif n.startswith('shoulder_muscles'): g = 'upper_back' if y > .015 else ('obliques' if z < 1.3 else 'muscle_other')
        elif n.startswith('gluteal'): g = 'abductors' if (z > .95 and x > .09) else 'glutes'
        else: g = 'muscle_other'
        out.append(g)
    return out
LEGN = re.compile(r'^(adductors|calf|foot|femur|lower_leg|patella|quadriceps|hamstrings|shin_muscles|gluteal|iliopsoas)')
ARMN = re.compile(r'^(deltoid|upper_arm|forearm|hand|humerus|clavicle|scapula|rotator_cuff)')
for kind, o in keep:
    if o.data.users > 1: o.data = o.data.copy()
    o.data.materials.clear()
    cx = float(verts(o.name)[:, 0].mean()); cz = float(verts(o.name)[:, 2].mean())
    side = 'l' if o.name.endswith('_l') else 'r' if o.name.endswith('_r') else 'c'
    o['side'] = side; o['cx'] = cx; o['cz'] = cz; o['kind'] = kind; o['region'] = ''
    o['limb'] = 'leg' if LEGN.match(o.name) else 'arm' if ARMN.match(o.name) else 'torso'
    if o.name == 'pelvis': o['limb'] = 'leg'; o['side'] = 'c'
    if kind == 's':
        o.data.materials.append(mat('bone')); continue
    gs = poly_groups(o, side); uniq = sorted(set(gs), key=GL.index)
    for g in uniq: o.data.materials.append(mat(g))
    idx = {g: i for i, g in enumerate(uniq)}
    o.data.polygons.foreach_set('material_index', np.array([idx[g] for g in gs], dtype=np.int32))
# ---------- Armatur ----------
BONES = [  # name, head, tail, parent
 ('root', 'pelvis', 'L3', None), ('spine', 'L3', 'T12', 'root'), ('chest', 'T12', 'T6', 'spine'),
 ('upperchest', 'T6', 'C7', 'chest'), ('neck', 'C7', 'C1', 'upperchest'), ('head', 'C1', 'crown', 'neck'),
]
for s in 'LR':
    BONES += [('clav' + s, 'clav' + s, 'shoulder' + s, 'upperchest'), ('upperarm' + s, 'shoulder' + s, 'elbow' + s, 'clav' + s),
              ('forearm' + s, 'elbow' + s, 'wrist' + s, 'upperarm' + s), ('hand' + s, 'wrist' + s, 'hand' + s, 'forearm' + s),
              ('thigh' + s, 'hip' + s, 'knee' + s, 'root'), ('shin' + s, 'knee' + s, 'ankle' + s, 'thigh' + s), ('foot' + s, 'ankle' + s, 'toe' + s, 'shin' + s)]
arm_d = bpy.data.armatures.new('rig'); arm = bpy.data.objects.new('rig', arm_d)
bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
for n, h, t, p in BONES:
    b = arm_d.edit_bones.new(n); b.head = Vector(J[h]); b.tail = Vector(J[t])
    if p: b.parent = arm_d.edit_bones[p]
    b.roll = 0
bpy.ops.object.mode_set(mode='OBJECT')

SEG = {n: (J[h], J[t]) for n, h, t, p in BONES}
TORSO = {'chest','upper_chest','lats','traps','upper_back','lower_back','obliques','core','muscle_other'}
CENTRAL = ['root', 'spine', 'chest', 'upperchest', 'neck', 'head']
LEG = {'abductors','glutes','hip_flexors','adductors','quads','hamstrings','calves','shins'}
ARM = {'biceps','triceps','forearms','front_delts','side_delts','rear_delts'}
LEGB = re.compile(r'femur|tibia|fibula|patella|talus|calcaneus|navicular|cuboid|cuneiform|metatarsal|of foot|hip bone|toe', re.I)
ARMB = re.compile(r'humerus|radius|ulna|scaph|lunate|triquetr|pisiform|trapezi|capitate|hamate|metacarpal|of hand|scapula|clavicle', re.I)
def segdist(P, a, b):
    ab = b - a; t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)

# ---------- Zusammenfügen & Gewichte ----------
objs = list({o.name: o for _, o in keep}.values())
BN = [b[0] for b in BONES]; BI = {n: i for i, n in enumerate(BN)}
info = []
for k, o in enumerate(objs):
    if o.data.users > 1: o.data = o.data.copy()
    for g in list(o.vertex_groups): o.vertex_groups.remove(g)
    l = o['limb'] if o['side'] in 'lr' else ('leg' if o['limb'] == 'leg' else 'c')
    info.append(dict(side=o['side'], limb=l, region=o['region'], name=o.name))
    a = o.data.attributes.new('oid', 'INT', 'POINT')
    a.data.foreach_set('value', np.full(len(o.data.vertices), k, dtype=np.int32))

import json; json.dump(info, open(OUT.replace('.blend','_info.json'),'w'))
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.join()
body = bpy.context.view_layer.objects.active; body.name = 'body'
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
N = len(body.data.vertices)
CO = np.empty(N * 3); body.data.vertices.foreach_get('co', CO); CO = CO.reshape(-1, 3)
OID = np.empty(N, dtype=np.int32); body.data.attributes['oid'].data.foreach_get('value', OID)

def cands(region, side, l):
    if region == 'head': return ['head']
    if side == 'c': return CENTRAL
    S = 'L' if side == 'l' else 'R'
    if l == 'leg': return CENTRAL[:2] + [b + S for b in ('thigh', 'shin', 'foot')]
    if l == 'arm': return CENTRAL[2:5] + [b + S for b in ('clav', 'upperarm', 'forearm', 'hand')]
    return CENTRAL[:5] + [b + S for b in ('clav', 'upperarm')]

def weights(P, names, side, l):
    D = np.stack([segdist(P, *SEG[n]) for n in names], 1) + 1e-4
    W = D ** -6
    if l == 'torso':
        for j, n in enumerate(names):
            if n.startswith('upperarm'): W[:, j] *= np.clip((np.abs(P[:, 0]) - .14) / .05, 0, 1)
    W /= W.sum(1, keepdims=True)
    if l == 'leg' and side in 'lr':
        S = 'L' if side == 'l' else 'R'
        hip, knee = J['hip' + S], J['knee' + S]
        d = (knee - hip) / np.linalg.norm(knee - hip)
        f = np.clip(((P - hip) @ d + .05) / .15, 0, 1); f = f * f * (3 - 2 * f)
        leg = np.array([n[:-1] in ('thigh', 'shin', 'foot') for n in names])
        lw = W[:, leg].sum(1); tw = W[:, ~leg].sum(1)
        L_ = W[:, leg] / np.maximum(lw, 1e-9)[:, None]; T_ = W[:, ~leg] / np.maximum(tw, 1e-9)[:, None]
        L_[lw < 1e-9, 0] = 0; L_[lw < 1e-9, list(np.array(names)[leg]).index('thigh' + S)] = 1
        T_[tw < 1e-9, list(np.array(names)[~leg]).index('root')] = 1
        W2 = W.copy(); W2[:, leg] = L_ * f[:, None]; W2[:, ~leg] = T_ * (1 - f)[:, None]
        zone = P[:, 2] < hip[2] + .14
        W[zone] = W2[zone]
    return W

WALL = np.zeros((N, len(BN)), dtype=np.float32)
order = np.argsort(OID, kind='stable'); bounds = np.searchsorted(OID[order], np.arange(len(objs) + 1))
for k, inf in enumerate(info):
    vi = order[bounds[k]:bounds[k + 1]]
    if len(vi) == 0: continue
    P = CO[vi]
    if inf['side'] == 'c' and inf['limb'] == 'leg':
        parts = [(vi[P[:, 0] >= 0], 'l'), (vi[P[:, 0] < 0], 'r')]
    else:
        parts = [(vi, inf['side'])]
    for v2, sd in parts:
        if len(v2) == 0: continue
        names = cands(inf['region'], sd, inf['limb'] if sd in 'lr' else 'c')
        W = weights(CO[v2], names, sd, inf['limb'])
        for j, n in enumerate(names): WALL[v2, BI[n]] = W[:, j]

# nur die drei stärksten Knochen, auf 0,05 runden
idx = np.argsort(-WALL, 1)[:, 3:]
np.put_along_axis(WALL, idx, 0, 1)
WALL /= np.maximum(WALL.sum(1, keepdims=True), 1e-9)
WALL = np.round(WALL * 20) / 20
WALL /= np.maximum(WALL.sum(1, keepdims=True), 1e-9)
for j, n in enumerate(BN):
    vg = body.vertex_groups.new(name=n); col = WALL[:, j]
    for q in np.unique(col):
        if q <= 0: continue
        vg.add(np.nonzero(col == q)[0].tolist(), float(q), 'REPLACE')
np.save(OUT.replace('.blend', '_weights.npy'), WALL)

mod = body.modifiers.new('arm', 'ARMATURE'); mod.object = arm
body.parent = arm
bpy.ops.object.shade_smooth()
print('groups', [g.name for g in body.vertex_groups]); print('body verts', N)

# ---------- Marshmallow-Helm mit Orbit-Ring, am Kopfknochen ----------
def hexc(h): h = h.lstrip('#'); return tuple((int(h[i:i+2], 16) / 255) ** 2.2 for i in (0, 2, 4)) + (1,)
def sat(c): return (c[0] * .2, c[1] * .9, c[2], 1)
K = .2323 / .2140 ; K = 1 / K   # Maße aus der Vorschau (normiert) zurück auf Modellgröße
c0 = Vector(HC) + Vector((0, 0, (.03 + .01) * K))
bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=.18 * K, depth=.32 * K, location=c0); H = bpy.context.object; H.name = 'helmet'
bv = H.modifiers.new('b', 'BEVEL'); bv.width = .075 * K; bv.segments = 10; bv.limit_method = 'ANGLE'; H.modifiers.new('s', 'SUBSURF').levels = 1
bpy.ops.object.shade_smooth(); L = .115 * K
m = bpy.data.materials.new('helm'); nt = m.node_tree if m.node_tree else None
m.use_nodes = True; nt = m.node_tree; N = nt.nodes; bs = N['Principled BSDF']
bs.inputs['Base Color'].default_value = hexc('0E1119'); bs.inputs['Roughness'].default_value = .18; bs.inputs['Coat Weight'].default_value = 1
def mth(op, a, bb):
    n = N.new('ShaderNodeMath'); n.operation = op
    for i, x in enumerate((a, bb)):
        if isinstance(x, (int, float)): n.inputs[i].default_value = x
        else: nt.links.new(x, n.inputs[i])
    return n.outputs[0]
tc = N.new('ShaderNodeTexCoord'); sp = N.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sp.inputs[0])
u = mth('ADD', mth('DIVIDE', sp.outputs[0], 2 * L), .5); v = mth('ADD', mth('DIVIDE', sp.outputs[2], 2 * L), .5)
cmb = N.new('ShaderNodeCombineXYZ'); nt.links.new(u, cmb.inputs[0]); nt.links.new(v, cmb.inputs[1])
img = N.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(LOGO); img.image.pack(); img.extension = 'CLIP'; nt.links.new(cmb.outputs[0], img.inputs[0])
mask = mth('MULTIPLY', img.outputs['Alpha'], mth('LESS_THAN', sp.outputs[1], -.05 * K))
lw = N.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = .35
rim = mth('POWER', lw.outputs['Facing'], 4)
bs.inputs['Emission Color'].default_value = sat(hexc('22E6FF'))
nt.links.new(mth('ADD', mth('MULTIPLY', mask, 3.0), mth('MULTIPLY', mth('MULTIPLY', rim, 2.0), mth('SUBTRACT', 1, mask))), bs.inputs['Emission Strength'])
H.data.materials.append(m)
em = bpy.data.materials.new('ring'); em.use_nodes = True; n_ = em.node_tree.nodes; n_.remove(n_['Principled BSDF'])
e = n_.new('ShaderNodeEmission'); e.inputs[0].default_value = sat(hexc('22E6FF')); e.inputs[1].default_value = 12
em.node_tree.links.new(e.outputs[0], n_['Material Output'].inputs[0])
bpy.ops.mesh.primitive_torus_add(major_radius=.27 * K, minor_radius=.006 * K, major_segments=160, location=c0, rotation=(math.radians(72), math.radians(-14), 0))
R = bpy.context.object; R.name = 'orbit'; R.data.materials.append(em)
for o in (H, R):
    mw = o.matrix_world.copy(); o.parent = arm; o.parent_type = 'BONE'; o.parent_bone = 'head'; o.matrix_world = mw

bpy.ops.wm.save_as_mainfile(filepath=OUT)
