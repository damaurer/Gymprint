# Baut aus Z-Anatomy (CC BY-SA 4.0) eine riggbare Muskelfigur: Import, Filter, Muskelgruppen-Materialien,
# Armatur aus Skelettpunkten, eigene Distanz-Gewichtung. Ergebnis: rig.blend
import bpy, os, re, numpy as np
from mathutils import Vector, Matrix

BASE = os.environ['ZA']
OUT = os.environ['OUT']
bpy.ops.wm.read_factory_settings(use_empty=True)

def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    mws = {o.name: o.matrix_world.copy() for o in new}
    for o in new:
        o.parent = None; o.matrix_world = mws[o.name]
    return new

mus = imp(BASE + '/MuscularSystem100.fbx')
ske = imp(BASE + '/SkeletalSystem100.fbx')

LABEL = re.compile(r'\.(j|i)$|\.(o|e|e1|e2|o1|o2)(l|r)$|Cross Section')
DROP_M = re.compile(r'bursa|fascia|septum|retinacul|sheath|aponeuros|arytenoid|thyro|crico|digastric|stylo|hyoid|tensor veli|levator veli|uvula|palato|glosso|tongue|auricular|nasal|nasalis|procerus|orbicularis|zygomatic|levator labii|depressor|mentalis|risorius|bucinator|platysma|corrugator|temporoparietal|stapedius|tympani|intercostal|subcostal|transversus thoracis|diaphragm|pelvic|coccyge|sphincter|perine|ischiocavern|bulbospong|levator ani|oculi|rectus (superior|inferior|medialis|lateralis) |obliquus (superior|inferior)|ciliary|pharyn|tendinous|tendon of|ligament|interosse|lumbrical|multifidus|rotatores|intertransvers|interspinal|semispinalis|levatores costarum|transversus abdominis|internal oblique|quadratus lumborum|psoas minor|obturator|gemellus|piriformis|quadratus femoris|popliteus|plantaris|tibialis posterior|flexor (hallucis|digitorum) longus|pectoralis minor|subclavius|serratus posterior|longus (colli|capitis)|scalene|rectus capitis|obliquus capitis|splenius cervicis|coracobrachialis|supinator|pronator quadratus|flexor digitorum profundus|flexor pollicis longus|subscapularis|supraspinatus|brachialis muscle$', re.I)
DROP_S = re.compile(r'muscle|tendon|ligament|cartilage|disc|membrane|meniscus|capsule|bursa|label|suture|fontanel|ossicle|malleus|incus|stapes|hyoid|teeth|tooth|incisor|canine|molar|premolar|nasal concha|vomer|ethmoid|lacrimal|costal cartilage', re.I)

keep = []
for o in mus:
    if o.type != 'MESH' or LABEL.search(o.name) or DROP_M.search(o.name) or len(o.data.vertices) < 60:
        bpy.data.objects.remove(o); continue
    keep.append(('m', o))
for o in ske:
    if o.type != 'MESH' or LABEL.search(o.name) or DROP_S.search(o.name) or len(o.data.vertices) < 60:
        bpy.data.objects.remove(o); continue
    keep.append(('s', o))
for o in list(bpy.data.objects):
    if o.type != 'MESH': bpy.data.objects.remove(o)
print('kept', len(keep), sum(len(o.data.vertices) for _, o in keep))

# ---------- Muskelgruppen (Gymprint muscleGroups) ----------
GROUPS = [
 ('upper_chest', r'clavicular head of pectoralis'),
 ('chest', r'pectoralis major'),
 ('front_delts', r'clavicular part of deltoid'),
 ('side_delts', r'acromial part of deltoid'),
 ('rear_delts', r'spinal part of deltoid'),
 ('biceps', r'biceps brachii|brachialis'),
 ('triceps', r'triceps|anconeus'),
 ('forearms', r'brachioradialis|carpi|palmaris|pronator teres|flexor digitorum superficialis|extensor digitorum(?! (longus|brevis))|extensor (indicis|pollicis|digiti)|abductor pollicis longus'),
 ('lats', r'latissimus'),
 ('traps', r'trapezius'),
 ('upper_back', r'rhomboid|teres|infraspinatus|levator scapulae'),
 ('lower_back', r'iliocostalis|longissimus|spinalis|erector'),
 ('core', r'rectus abdominis|pyramidalis'),
 ('obliques', r'external oblique|serratus anterior'),
 ('abductors', r'gluteus (medius|minimus)|tensor fasciae'),
 ('glutes', r'gluteus'),
 ('hip_flexors', r'iliacus|psoas|sartorius'),
 ('adductors', r'adductor(?! pollicis)|gracilis|pectineus'),
 ('quads', r'rectus femoris|vastus'),
 ('hamstrings', r'biceps femoris|semitendinosus|semimembranosus'),
 ('calves', r'gastrocnemius|soleus'),
 ('shins', r'tibialis anterior|fibularis|extensor (hallucis|digitorum) longus'),
 ('neck', r'sternocleidomastoid|splenius'),
]
mats = {}
def mat(name):
    if name in mats: return mats[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    mats[name] = m; return m
for kind, o in keep:
    g = 'bone' if kind == 's' else 'muscle_other'
    if kind == 'm':
        for gn, rx in GROUPS:
            if re.search(rx, o.name, re.I): g = gn; break
    o.data.materials.clear(); o.data.materials.append(mat(g))
    cx = sum((o.matrix_world @ v.co).x for v in o.data.vertices) / len(o.data.vertices)
    o['side'] = 'l' if cx > .03 else 'r' if cx < -.03 else 'c'
    o['cx'] = cx; o['cz'] = sum((o.matrix_world @ v.co).z for v in o.data.vertices) / len(o.data.vertices)
    o['group'] = g
    o['region'] = 'head' if (kind == 's' and re.search(r'cranium|frontal|parietal|occipital|temporal|sphenoid|zygomatic|maxilla|mandible|palatine|nasal', o.name, re.I)) else ''
    o['kind'] = kind

# ---------- Gelenke aus Skelett ----------
def verts(name):
    o = bpy.data.objects[name]
    M = np.array(o.matrix_world)
    v = np.array([vv.co for vv in o.data.vertices])
    return v @ M[:3, :3].T + M[:3, 3]
def top(name, q=.97): v = verts(name); return v[v[:, 2] >= np.quantile(v[:, 2], q)].mean(0)
def bot(name, q=.03): v = verts(name); return v[v[:, 2] <= np.quantile(v[:, 2], q)].mean(0)
def cen(name): return verts(name).mean(0)

J = {}
for s, sx in (('L', 'l'), ('R', 'r')):
    fem = verts('Femur.' + sx)
    head = fem[fem[:, 2] > np.quantile(fem[:, 2], .9)]
    # Hüftkopf: medialer Teil des oberen Femurs
    medial = head[np.argsort(np.abs(head[:, 0]))[:max(10, len(head) // 3)]]
    J['hip' + s] = medial.mean(0)
    J['knee' + s] = (bot('Femur.' + sx) + top('Tibia.' + sx)) / 2
    J['ankle' + s] = cen('Talus.' + sx)
    J['toe' + s] = cen('Proximal phalanx of first finger of foot.' + sx) * .5 + cen('Distal phalanx of third finger of foot.' + sx) * .5
    J['shoulder' + s] = top('Humerus.' + sx, .95)
    J['elbow' + s] = (bot('Humerus.' + sx) + top('Radius.' + sx)) / 2
    J['wrist' + s] = bot('Radius.' + sx, .05)
    J['hand' + s] = cen('Distal phalanx of third finger of hand.' + sx)
    cl = verts('Clavicle.' + sx); J['clav' + s] = cl[np.argmin(np.abs(cl[:, 0]))]
J['pelvis'] = (J['hipL'] + J['hipR']) / 2
J['L3'] = cen('Vertebra L3'); J['T12'] = cen('Vertebra T12'); J['T6'] = cen('Vertebra T6')
J['C7'] = cen('Vertebra C7'); J['C1'] = cen('Atlas (C1)')
J['crown'] = top('Parietal bone.l', .99) * [0, 1, 1]
for k, v in J.items(): print(k, np.round(v, 3))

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
def limb(o):
    g = o['group']
    if abs(o['cx']) > .2: return 'arm'
    if g in LEG or (o['kind'] == 's' and LEGB.search(o.name)): return 'leg'
    if g in ARM or (o['kind'] == 's' and ARMB.search(o.name)): return 'arm'
    if g in TORSO and g != 'muscle_other': return 'torso'
    cz = o['cz']
    if abs(o['cx']) > .19: return 'arm'
    return 'leg' if cz < .86 else 'arm' if abs(o['cx']) > .16 else 'torso'
def cand(o):
    if o['region'] == 'head': return ['head']
    s = o['side']
    if s == 'c': return CENTRAL
    S = 'L' if s == 'l' else 'R'
    l = limb(o); o['limb'] = l
    if l == 'leg': return CENTRAL[:2] + [b + S for b in ('thigh', 'shin', 'foot')]
    if l == 'arm': return CENTRAL[2:5] + [b + S for b in ('clav', 'upperarm', 'forearm', 'hand')]
    return CENTRAL[:5] + [b + S for b in ('clav', 'upperarm')]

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
    l = limb(o) if o['side'] in 'lr' else ('leg' if (o['cz'] < .86 and o['region'] != 'head') else 'c')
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
bpy.ops.wm.save_as_mainfile(filepath=OUT)
