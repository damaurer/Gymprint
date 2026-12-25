# Rendert eine Übung aus rig.blend. Steuerung über Umgebungsvariablen:
# RIG, EX (JSON-Datei der Übung), OUTDIR, FRAMES (z. B. "all" oder "0,20"), RES, SAMPLES
# Mehrere Übungen mit gleichem Ablauf, die sich nur in den Muskeln unterscheiden (Stapellauf, ADR 0118): EXES mit
# durch ":" getrennten JSON-Dateien statt EX; jede Pose wird einmal gestellt und je Übung nach OUTDIR/<id>/ gerendert.
import bpy, os, sys, hashlib, json, math, shutil
import numpy as np
from mathutils import Matrix, Quaternion, Vector

bpy.ops.wm.open_mainfile(filepath=os.environ['RIG'])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exfile import load  # noqa: E402
VARIANTS = [load(p) for p in os.environ['EXES'].split(':')] if os.environ.get('EXES') else None
EX = VARIANTS[0] if VARIANTS else load(os.environ['EX'])
OUT = os.environ['OUTDIR']; RES = int(os.environ.get('RES', 540)); SAMPLES = int(os.environ.get('SAMPLES', 24))
CHECK = bool(os.environ.get('CHECK'))
sc = bpy.context.scene
arm = bpy.data.objects['rig']; body = bpy.data.objects['body']

# ---------- Materialien ----------
def hexc(h, a=1):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [((x + .055) / 1.055) ** 2.4 if x > .04045 else x / 12.92 for x in c] + [a]
def paint(ex):  # Arbeitende Muskeln leuchten, die erste Gruppe (und "primary") am hellsten
    primary = set(ex['muscles'][:1] + ex.get('primary', []))
    second = set(ex['muscles']) - primary
    for m in body.data.materials:
        nt = m.node_tree; bsdf = nt.nodes.get('Principled BSDF')
        if bsdf is None:
            bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled'); out = nt.nodes.get('Material Output') or nt.nodes.new('ShaderNodeOutputMaterial')
            nt.links.new(bsdf.outputs[0], out.inputs[0])
        name = m.name
        if name == 'bone':
            col, rough, em = '#8F8778', .6, 0
        elif name in primary:
            col, rough, em = '#16C8E0', .35, 1.1
        elif name in second:
            col, rough, em = '#1784A0', .4, .45
        else:
            col, rough, em = '#3E4658', .45, 0
        bsdf.inputs['Base Color'].default_value = hexc(col)
        bsdf.inputs['Roughness'].default_value = rough
        bsdf.inputs['Emission Color'].default_value = hexc(col)
        bsdf.inputs['Emission Strength'].default_value = em
        if 'Coat Weight' in bsdf.inputs: bsdf.inputs['Coat Weight'].default_value = .25
paint(EX)


# ---------- Szene ----------
w = sc.world or bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = hexc('#06070C'); w.node_tree.nodes['Background'].inputs[1].default_value = 1
def light(name, loc, energy, size, color='#FFFFFF'):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = energy; d.size = size; d.color = hexc(color)[:3]
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o); o.location = loc; o.visible_camera = False
    o.rotation_euler = (Vector((0, 0, .9)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
light('key', (2.2, -2.4, 2.6), 380, 2.5)
light('fill', (-2.6, -1.6, 1.4), 140, 3, '#C9D6FF')
light('rim', (-.8, 2.6, 2.2), 450, 1.5, '#6DA6FF')
# Boden
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
fl = bpy.context.active_object; fm = bpy.data.materials.new('floor'); fm.use_nodes = True
fb = fm.node_tree.nodes['Principled BSDF']; fb.inputs['Base Color'].default_value = hexc('#0B0D14'); fb.inputs['Roughness'].default_value = .35
fl.data.materials.append(fm)
def mkmat(name, col, metal=0.0, rough=.4):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = hexc(col); b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    return m
def cyl(r, depth, mat_, loc=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=48, location=loc, rotation=(0, math.pi / 2, 0))
    o = bpy.context.active_object; o.data.materials.append(mat_); bpy.ops.object.shade_smooth(); return o
steel = mkmat('steel', '#B8BEC9', 1.0, .3); plate = mkmat('plate', '#1A1F2B', 0.0, .5)
PROPS = []  # (Befestigung, Objekt): hands, handL, handR, line:<Ziel> oder None (fest im Raum)
def group(name):
    o = bpy.data.objects.new(name, None); sc.collection.objects.link(o); return o
def solid(mat_name, col, metal=0.0, rough=.45):
    return bpy.data.materials.get(mat_name) or mkmat(mat_name, col, metal, rough)
for p in EX.get('props', []):
    t = p['t']; hands = p.get('hand')
    if t == 'barbell':
        root_ = group('barbell'); root_['grip_r'] = .014
        pr = p.get('plates', .225)  # Radius der Scheiben; klein für Handgelenk-Übungen
        for o in [cyl(.014, 1.8 if pr > .15 else 1.3, steel)] + [cyl(pr, .05, plate, (sx * x, 0, 0)) for sx in (-1, 1) for x in ((.62, .68) if pr > .15 else (.5,))]:
            o.parent = root_
        PROPS.append(('hands', root_))
    if t == 'dumbbells':  # beide Hände; "hand": "L"/"R" nur eine
        for side in (hands or 'LR'):
            root_ = group('db' + side); root_['grip_r'] = .015
            for o in [cyl(.015, .34, steel)] + [cyl(.075, .045, plate, (sx * .12, 0, 0)) for sx in (-1, 1)]:
                o.parent = root_
            if p.get('axis') == 'y': root_.rotation_euler = (0, 0, math.pi / 2)  # Neutralgriff
            if p.get('axis') == 'z': root_.rotation_euler = (0, math.pi / 2, 0)  # senkrecht, z. B. Goblet
            if p.get('yaw'):  # zwischen Ober- und Neutralgriff gedreht, Grad (links und rechts gespiegelt)
                root_.rotation_euler = (0, 0, math.radians(p['yaw'] if side == 'L' else -p['yaw']))
            PROPS.append(('hands' if side == 'M' else 'hand' + side, root_))
    if t == 'kettlebell':  # beide Hände am Griff; "hand": "L"/"R" nur eine
        for side in ([hands] if hands else ['']):
            root_ = group('kb' + side)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=.105, segments=48, ring_count=24, location=(0, 0, -.16))
            o = bpy.context.active_object; o.data.materials.append(plate); bpy.ops.object.shade_smooth(); o.parent = root_
            bpy.ops.mesh.primitive_torus_add(major_radius=.07, minor_radius=.013, location=(0, 0, -.04), rotation=(0, math.pi / 2, 0))
            o = bpy.context.active_object; o.data.materials.append(steel); bpy.ops.object.shade_smooth(); o.parent = root_
            if p.get('flip'): root_.rotation_euler = (math.pi, 0, 0)  # Kugel oben (Bottoms-up, Goblet)
            PROPS.append((('hand' + side) if side else 'hands', root_))
    if t in ('pullbar', 'handle'):  # Stange ohne Scheiben (Klimmzug, Kabelstange); handle: kurzer Griff einer Hand
        root_ = group(t); root_['grip_r'] = .016
        cyl(.016, p.get('len', 1.3 if t == 'pullbar' else .16), steel).parent = root_
        if p.get('axis') == 'y': root_.rotation_euler = (0, 0, math.pi / 2)
        if t == 'handle' and hands: root_['mit'] = 1
        PROPS.append(('hand' + hands if hands else 'hands', root_))
    if t == 'plate':  # Hantelscheibe in den Händen, flach zur Brust; "at": an einem Knochen (Ende) mit Versatz "off"
        root_ = group('plate')
        o = cyl(p.get('r', .17), p.get('w', .035), solid('plate' + p['color'], p['color'], .3, .4) if p.get('color') else plate); o.parent = root_
        if not p.get('side'): o.rotation_euler = (math.pi / 2, 0, 0)  # flach zur Brust; seitlich: neben dem Bein
        if p.get('flat'): o.rotation_euler = (0, math.pi / 2, 0)  # waagrecht (auf dem Kopf liegend)
        if p.get('at'):
            root_['off'] = p.get('off', [0, 0, 0]); PROPS.append(('bone:' + p['at'], root_))
        elif p.get('pt'):  # bewegt mit einem Punkt aus der Pose (<pt>x/y/z), kippt um die Querachse um <tilt> (Grad)
            root_['pt'] = p['pt']; root_['off'] = p.get('off', [0, 0, 0]); PROPS.append(('pt', root_))
            if p.get('lie'): o.rotation_euler = (0, 0, 0)  # liegt waagrecht (z. B. auf den Oberschenkeln)
            if p.get('tilt'): root_['tilt'] = p['tilt']; root_['rot0'] = 0
        else:
            PROPS.append(('hand' + hands if hands else 'hands', root_))
    if t == 'ball':  # Gymnastik- oder Medizinball: fest (loc) oder in den Händen
        bpy.ops.mesh.primitive_uv_sphere_add(radius=p.get('r', .12), segments=48, ring_count=24, location=p.get('loc', (0, 0, 0)))
        o = bpy.context.active_object; bpy.ops.object.shade_smooth()
        o.data.materials.append(solid('ball' + str(p.get('r', .12)), p.get('color', '#2B3A55' if p.get('r', .12) > .2 else '#3A2F2B'), 0, .55))
        if p.get('pt'):  # frei bewegt über Pose-Werte (geworfener Ball), siehe point('p:…')
            PROPS.append(('p:' + p['pt'], o))
        elif p.get('at'):  # an einem Knochen (Ende) mit Versatz, z. B. Ball unter den Schienbeinen
            o['off'] = p.get('off', [0, 0, 0]); PROPS.append(('bone:' + p['at'], o))
        elif 'loc' not in p: PROPS.append(('hand' + hands if hands else 'hands', o))
    if t == 'roller':  # Faszienrolle quer am Boden
        loc = p.get('loc', (0, 0, .075))
        o = cyl(p.get('r', .075), p.get('len', .9), solid('roller', '#20304A', 0, .7), loc)
        if p.get('axis') == 'y': o.rotation_euler = (math.pi / 2, 0, 0)
    if t == 'line':  # Seil eines Kabelzugs oder Band: von einem festen Punkt zur Hand bzw. Handmitte
        if p.get('color'):  # Rohr, Polster oder Griff in eigener Farbe (Geräte nach geraete.py)
            mat_ = solid('line' + p['color'] + str(p.get('metal', 0)), p['color'], p.get('metal', 0), p.get('rough', .5))
        else:
            mat_ = solid('band' if p.get('band') else 'cable', '#C8354F' if p.get('band') else '#9AA3B2', 0 if p.get('band') else .8, .4)
        o = cyl(p.get('r', .006), 1.0, mat_)
        o.rotation_euler = (0, 0, 0)
        o['r'] = p.get('r', .006)
        o['ends'] = json.dumps([p['from'], p.get('to', 'hands')])
        if p.get('id'): o['lid'] = p['id']  # Länge für Requisiten, die dem Seil folgen ('follow')  # Ende: Punkt, Knochen/Hand oder {"at": …, "off": […]}
        o['ueber'] = p.get('ueber', 0.0)  # steht so weit über das Ende hinaus (Seil unter der Faust)
        o['frei'] = bool(p.get('frei'))  # keine Hand hält sich daran fest
        PROPS.append(('line', o))
    if t == 'box':  # Bank, Polster, Kasten, Kabelturm; "rot" kippt um die Querachse (Schrägbank), in Grad
        bpy.ops.mesh.primitive_cube_add(location=p['loc'], scale=p['scale'])
        b = bpy.context.active_object
        b.rotation_euler = (math.radians(p.get('rot', 0)), math.radians(p.get('roty', 0)), 0)  # roty: um die Längsachse
        if p.get('alpha') is not None:  # durchscheinende Fläche, z. B. Wasseroberfläche
            wm = mkmat('alpha' + p.get('color', '') + str(p['alpha']), p.get('color', '#2A3142'), 0.0, .6)
            wm.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = p['alpha']
            b.data.materials.append(wm)
        else:
            b.data.materials.append(solid('prop' + p.get('color', ''), p.get('color', '#2A3142')))
        if p.get('follow'):  # hebt sich mit einem Seil: z + ratio × (Länge − l0), z. B. Gewichtsstapel bei 2:1
            b['follow'] = json.dumps(p['follow']); b['base'] = list(p['loc']); PROPS.append(('follow', b))
        if p.get('pt'):  # bewegt mit einem Punkt aus der Pose (Werte <pt>x/y/z), "loc" ist dann der Versatz, z. B. Schlitten
            b['pt'] = p['pt']; b['off'] = list(p['loc']); PROPS.append(('pt', b))
            if p.get('tilt'):  # kippt zusätzlich um die Querachse um den Pose-Wert <tilt> (Grad), Versatz dreht mit
                b['tilt'] = p['tilt']; b['rot0'] = p.get('rot', 0)

cam_d = bpy.data.cameras.new('cam'); cam_d.lens = EX.get('lens', 50)
cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
cp = Vector(EX.get('cam', (2.6, -3.2, 1.15))); tgt = Vector(EX.get('target', (0, 0, .82)))
cam.location = cp; cam.rotation_euler = (tgt - cp).to_track_quat('-Z', 'Y').to_euler()
def floor_glare(name):
    """Ist im Bild die Kante zu sehen, an der die Lichtebene einer Flächenleuchte den Boden schneidet, und wie stark
    spiegelt der Boden sie dort (0–1)? Bis zu dieser Kante erscheint der Boden als harte weiße Fläche."""
    o = bpy.data.objects[name]; pos = o.location; n = Vector((0, 0, .9)) - pos  # Leuchten zielen auf (0, 0, 0,9), s. light
    flat = Vector((n.x, n.y, 0)); foot = Vector((pos.x, pos.y, 0)) + flat * (n.z * pos.z / flat.length_squared)
    along = Vector((-n.y, n.x, 0)).normalized()
    view = (tgt - cp).normalized(); right = view.cross(Vector((0, 0, 1))).normalized(); up = right.cross(view)
    half = cam_d.sensor_width / 2 / cam_d.lens; best = 0
    for i in range(-600, 601):
        q = foot + along * (i * .025); v = q - cp; depth = v.dot(view)
        if depth > .1 and abs(v.dot(right)) < half * depth and abs(v.dot(up)) < half * depth:
            best = max(best, ((cp - q).normalized() + (pos - q).normalized()).normalized().z)
    return best
if floor_glare('fill') > .5:  # Kamera hinter der Figur: das Aufhelllicht lässt den Boden aus, die Figur bleibt beleuchtet
    dark = bpy.data.collections.new('fill_aus'); dark.objects.link(fl)
    dark.collection_objects[0].light_linking.link_state = 'EXCLUDE'
    bpy.data.objects['fill'].light_linking.receiver_collection = dark

sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4
sc.cycles.denoising_prefilter = 'FAST'  # ein Drittel schneller je Bild als 'ACCURATE', am Clip nicht zu sehen
sc.render.use_persistent_data = True  # Geometrie bleibt zwischen Renderings mit nur anderen Materialien
sc.render.resolution_x = RES; sc.render.resolution_y = RES
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
if os.environ.get('BLOOM'):  # Leuchten für Helm und Orbit-Ring
    t = bpy.data.node_groups.new('c', 'CompositorNodeTree'); sc.compositing_node_group = t
    t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = t.nodes.new('CompositorNodeRLayers'); g = t.nodes.new('CompositorNodeGlare'); o_ = t.nodes.new('NodeGroupOutput')
    g.inputs['Type'].default_value = 'Bloom'; g.inputs['Quality'].default_value = 'High'
    g.inputs['Threshold'].default_value = float(os.environ.get('GT', 1.5)); g.inputs['Strength'].default_value = float(os.environ.get('GS', .7)); g.inputs['Size'].default_value = .6
    t.links.new(rl.outputs['Image'], g.inputs['Image']); t.links.new(g.outputs[0], o_.inputs[0])

# ---------- Pose ----------
ALIAS = {'ankles': ['shinL', 'shinR'], 'hands': ['handL', 'handR'], 'toes': ['footL', 'footR'],
         'elbows': ['upperarmL', 'upperarmR'], 'knees': ['thighL', 'thighR']}
UP = {'root', 'spine', 'chest', 'upperchest', 'neck', 'head'}
order = [b.name for b in arm.data.bones]  # Eltern stehen vor Kindern
import haende  # noqa: E402
HAENDE = haende.Haende(arm, body, haende.info_lesen(os.environ['RIG']))
for n_ in ('handL', 'handR', 'forearmL', 'forearmR'): arm.data.bones[n_].inherit_scale = 'NONE'
def lowest():
    """Tiefster Punkt des verformten Körpers (jeder vierte Punkt reicht auf einen Millimeter)."""
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get(); ev = body.evaluated_get(dg); me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3, dtype=np.float32); me.vertices.foreach_get('co', co); ev.to_mesh_clear()
    co = co.reshape(-1, 3)[::4]
    M = np.array(body.matrix_world, dtype=np.float32)
    return float((co @ M[:3, :3].T + M[:3, 3])[:, 2].min())
POINTS = {}
LENGTHS = {}
# "sole" (Meter): Die Bewegungsabläufe rechnen mit dem Sprunggelenk 8,8 cm über der Sohle, am Modell sind es 4,5 cm.
# Der Fuß rückt um diese Strecke senkrecht zur eigenen Sohle nach unten, der Unterschenkel streckt sich bis dorthin.
# Ein Paar [links, rechts] gilt je Fuß (Halbkniestand: nur der stehende Fuß).
SOLE = EX.get('sole', 0.0)
SOLES = dict(zip('LR', SOLE if isinstance(SOLE, (list, tuple)) else (SOLE, SOLE)))
if SOLE:
    for n_ in ('footL', 'footR'): arm.data.bones[n_].inherit_scale = 'NONE'
def lower_soles(posed):
    for s in 'LR':
        if not SOLES[s]: continue
        shin, foot = 'shin' + s, 'foot' + s
        turn = posed[foot].to_3x3() @ arm.data.bones[foot].matrix_local.to_3x3().inverted()
        down = turn @ Vector((0, 0, -SOLES[s]))
        knee = posed[shin].translation.copy(); ankle = posed[foot].translation.copy()
        old, new = ankle - knee, ankle + down - knee
        aim = old.rotation_difference(new).to_matrix().to_4x4()
        posed[shin] = (Matrix.Translation(knee) @ aim @ posed[shin].to_3x3().to_4x4()
                       @ Matrix.Scale(new.length / old.length, 4, (0, 1, 0)))
        posed[foot] = Matrix.Translation(down) @ posed[foot]
    return posed
def turn(n, f):
    """Drehung eines Knochens aus seinem Wert in der Pose."""
    if isinstance(f, (list, tuple)):  # [Beugung vor/zurück, Abspreizen seitlich, Drehung um die Hochachse]
        fx, fy, fz = (list(f) + [0.0, 0.0])[:3]
    else:
        fx, fy, fz = f, 0.0, 0.0
    links = n.endswith('L')
    R = Quaternion((1, 0, 0), math.radians(fx if n in UP else -fx))
    if fy: R = Quaternion((0, 1, 0), math.radians(fy if links else -fy)) @ R
    if fz: R = Quaternion((0, 0, 1), math.radians(fz if links or n in UP else -fz)) @ R
    return R
def pose(phi, anchor, halt=None):  # halt = (Pose, Pose, Anteil) für die Hände; None: nur Lage und Requisiten liefern
    def solve(off):
        posed = {}
        for n in order:
            b = arm.data.bones[n]; rest = b.matrix_local
            f = phi.get(n, 0.0)
            R = (f if isinstance(f, Quaternion) else turn(n, f)).to_matrix().to_4x4()
            if b.parent:
                pr = b.parent.matrix_local
                head = posed[b.parent.name] @ (pr.inverted() @ rest.translation)
            else:
                head = rest.translation + off
            posed[n] = Matrix.Translation(head) @ R @ rest.to_3x3().to_4x4()
        return posed
    def tail(posed, n):
        b = arm.data.bones[n]; return posed[n] @ (b.matrix_local.inverted() @ b.tail_local)
    posed = solve(Vector((0, 0, 0)))
    if anchor:
        bone, target = anchor
        bones = ALIAS.get(bone, bone)
        bones = bones if isinstance(bones, list) else [bones]
        cur = sum((tail(posed, n) for n in bones), Vector()) / len(bones)
        ref = sum((arm.data.bones[n].tail_local for n in bones), Vector()) / len(bones)
        tv = Vector(target) if target else ref
        posed = solve(tv - cur + Vector((phi.get('dx', 0.0), phi.get('dy', 0.0), phi.get('dz', 0.0))))
    if SOLE: posed = lower_soles(posed)
    def apply(posed):
        for n in order + HAENDE.knochen:
            if n not in posed: continue
            pb = arm.pose.bones[n]; b = pb.bone; x = b.matrix_local
            if b.parent:  # Lage im Raum des Elternknochens; Fuß, Hand und Finger erben dessen Streckung nicht
                m = posed[b.parent.name]; off = b.parent.matrix_local.inverted() @ b.matrix_local; x = m @ off
                if b.inherit_scale == 'NONE': x = Matrix.Translation(x.translation) @ (m.to_3x3().normalized() @ off.to_3x3()).to_4x4()
            pb.matrix_basis = x.inverted() @ posed[n]
        bpy.context.view_layer.update()
    apply(posed)
    # Bodenkontakt: Kein Teil des Körpers darf in den Boden sinken. "clamp" (Standard) hebt nur an, wenn etwas unter
    # z = 0 liegt; "floor" setzt den tiefsten Punkt genau auf den Boden (liegend, kniend, sitzend am Boden); "none" nie.
    ground = 'none' if CHECK else EX.get('ground', 'clamp')
    low = lowest() if ground != 'none' else 0.0
    shift = Vector((0, 0, 0))
    if (ground == 'floor' and abs(low) > .002) or low < -.002:
        shift = Vector((0, 0, -low))
        # im Protokoll sichtbar: diese Pose wäre ohne Korrektur in den Boden gesunken (bei "floor": Abstand zum Boden)
        print('boden' if ground != 'floor' else 'boden-floor', EX.get('id', ''), round(low, 3), flush=True)
        posed = {n: Matrix.Translation(shift) @ m for n, m in posed.items()}
        apply(posed)
    def grip(n):
        # "grip" in der Pose: Lage des Griffs entlang der Hand (0,45 Handfläche, bis 0,9 Fingerspitzen, z. B. Fingercurls)
        b = arm.data.bones[n]; h = posed[n].translation; t = tail(posed, n); return h + (t - h) * phi.get('grip', .45)
    def point(kind):
        if kind == 'hands':
            return (grip('handL') + grip('handR')) / 2
        if kind.startswith('p:'):  # frei bewegter Punkt aus der Pose (Werte <name>x, <name>y, <name>z), z. B. geworfener Ball, Seil
            # verschoben wie der Körper bei der Bodenkorrektur (ein gehaltener Ball bleibt in den Händen)
            n = kind[2:]; return Vector((phi.get(n + 'x', 0.0), phi.get(n + 'y', 0.0), phi.get(n + 'z', 0.0))) + shift
        if kind == 'handswap':  # Übergabe: Pose-Wert "swap" 0 = rechte Hand, 1 = linke Hand (Kettlebell-Acht)
            return grip('handR') + (grip('handL') - grip('handR')) * phi.get('swap', 0.0)
        return grip(kind) if kind in ('handL', 'handR') else tail(posed, kind)  # sonst Ende eines Knochens, z. B. shinL
    lines = []  # was die Hände greifen können: (Anfang, Ende, Halbmesser)
    for kind, o in PROPS:
        if kind == 'line':  # Zylinder der Länge 1 entlang z, gestreckt zwischen zwei Enden
            def end(e):  # fester Punkt, Hand bzw. Handmitte, Knochen (Ende, z. B. Band um den Fuß "footR") oder mit Versatz
                if isinstance(e, dict) and 'rest' in e:  # Punkt, der in der Ruhepose bei "rest" liegt und starr mit dem Knochen geht
                    return posed[e['at']] @ (arm.data.bones[e['at']].matrix_local.inverted() @ Vector(e['rest']))
                if isinstance(e, dict): return end(e['at']) + Vector(e.get('off', (0, 0, 0)))
                return point(e) if isinstance(e, str) else Vector(e)
            f, t_ = json.loads(o['ends']); a = end(f); b = end(t_)
            b = b + (b - a).normalized() * o.get('ueber', 0.0); d = b - a
            o.location = (a + b) / 2; o.scale = (1, 1, d.length)
            o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
            lines.append((a, b, 0.0 if o.get('frei') else o['r']))
            if o.get('lid'): LENGTHS[o['lid']] = d.length
        elif kind == 'follow':  # nach den Seilen (Seile stehen in PROPS davor)
            fo = json.loads(o['follow']); base = Vector(o['base'])
            o.location = base + Vector((0, 0, fo.get('ratio', .5) * (LENGTHS.get(fo['line'], fo['l0']) - fo['l0'])))
        elif kind == 'pt':
            off = Vector(o['off'])
            if o.get('tilt'):
                a_ = math.radians(phi.get(o['tilt'], 0.0))
                off = Matrix.Rotation(a_, 3, 'X') @ off
                o.rotation_euler = (math.radians(o['rot0']) + a_, 0, 0)
            o.location = point('p:' + o['pt']) + off
        elif kind.startswith('bone:'):  # am Ende eines Knochens, z. B. Scheibe am Kopf
            o.location = tail(posed, kind[5:]) + Vector(o['off'])
        else:
            o.location = point(kind)
            if o.get('mit'):  # Einhandgriff am Seil: liegt in der Griffachse der Hand
                q_ = posed[kind].to_3x3() @ arm.data.bones[kind].matrix_local.to_3x3().inverted() @ Vector(HAENDE.seite[kind[-1]]['quer'])
                o.rotation_euler = Vector((1, 0, 0)).rotation_difference(q_).to_euler()
            if o.get('grip_r'):  # Griff quer durch die Hand (Hantel, Stange, Einhandgriff)
                d = o.rotation_euler.to_matrix() @ Vector((.05, 0, 0)); hs = [kind] if kind != 'hands' else ['handL', 'handR']
                lines.extend((point(h) - d, point(h) + d, o['grip_r']) for h in hs)
    if halt is None: return posed, lines
    apply(HAENDE.greife(posed, lines, *halt, werte=phi))
    POINTS.update(hands=point('hands'), handL=grip('handL'), handR=grip('handR'), ankles=(tail(posed, 'shinL') + tail(posed, 'shinR')) / 2)

def ease(t): return 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2
def lerpd(a, b, t):
    keys = set(a) | set(b); o = {}
    for k in keys:
        x, y = a.get(k, 0.0), b.get(k, 0.0)
        if EX.get('fluss') == 'kurz' and k in order and x != y:
            o[k] = turn(k, x).slerp(turn(k, y), t)
        elif isinstance(x, (list, tuple)) or isinstance(y, (list, tuple)):
            x = (list(x) if isinstance(x, (list, tuple)) else [x]) + [0.0, 0.0]
            y = (list(y) if isinstance(y, (list, tuple)) else [y]) + [0.0, 0.0]
            o[k] = [x[i] + (y[i] - x[i]) * t for i in range(3)]
        else:
            o[k] = x + (y - x) * t
    return o

# "fluss": Die Zwischenposen liegen schon auf der Zeitkurve der Bewegung; sie läuft ohne Halt hindurch. Jeder Wert folgt
# einer monotonen kubischen Kurve über alle Posen (ruhig nur an Umkehrpunkten und beim Halten), Drehungen nehmen den
# kurzen Weg. "rund" statt true: zyklische Bewegungen (Gehen, Kurbeln) laufen auch über den Schleifenpunkt hinweg.
# "kurz": Halt an jeder Pose wie ohne "fluss", aber jeder Knochen dreht auf dem kurzen Weg statt über die Winkel.
def flow(seq, poses, rund=False):
    """Drehungen und Lagen je Bild: [(von, nach, Anteil, Werte)]; rund: ohne Halt auch über das Ende der Schleife."""
    names, times = [seq[0][0]], [0]
    for a, b, n in (s[:3] for s in seq):
        if n: names.append(b); times.append(times[-1] + n)
    keys = set().union(*(poses[n] for n in names))
    tracks = {}
    for k in keys:
        v = [poses[n].get(k, 0.0) for n in names]
        if k in order:                               # Drehungen als Quaternionen, benachbarte mit gleichem Vorzeichen
            v = [turn(k, x) for x in v]
            for i in range(1, len(v)):
                if v[i].dot(v[i - 1]) < 0: v[i].negate()
            sinn = -1 if v[0].dot(v[-1]) < 0 else 1
            tracks[k] = [slopes(times, c, rund and sinn) for c in zip(*v)]
        else:
            tracks[k] = slopes(times, v, rund and 1)
    out = []
    for i in range(len(names) - 1):
        h = times[i + 1] - times[i]
        for f in range(h):
            t = f / h
            at = lambda c: ((1 + 2 * t) * (1 - t) ** 2 * c[0][i] + t * (1 - t) ** 2 * h * c[1][i]
                            + t * t * (3 - 2 * t) * c[0][i + 1] + t * t * (t - 1) * h * c[1][i + 1])
            out.append((names[i], names[i + 1], ease(t),
                        {k: Quaternion([at(c) for c in tr]).normalized() if isinstance(tr, list) else at(tr)
                         for k, tr in tracks.items()}))
    return out
def slopes(x, y, rund=0):
    """Steigungen nach Fritsch und Carlson (kein Überschwingen); an den Enden 0. rund (1 oder -1, Vorzeichen des
    Quaternions am Ende): Der letzte Wert ist der erste, die Steigung läuft dort weiter."""
    y = list(y); m = [0.0] * len(y)
    def mitte(h0, h1, d0, d1):
        w0, w1 = 2 * h1 + h0, h1 + 2 * h0
        return (w0 + w1) / (w0 / d0 + w1 / d1) if d0 * d1 > 0 else 0.0
    for i in range(1, len(y) - 1):
        h0, h1 = x[i] - x[i - 1], x[i + 1] - x[i]
        m[i] = mitte(h0, h1, (y[i] - y[i - 1]) / h0, (y[i + 1] - y[i]) / h1)
    if rund and len(y) > 2:
        h0, h1 = x[-1] - x[-2], x[1] - x[0]
        m[0] = mitte(h0, h1, rund * (y[-1] - y[-2]) / h0, (y[1] - y[0]) / h1)
        m[-1] = rund * m[0]
    return y, m

# Ablauf: Liste [von, nach, Frames]
# Optional als vierter Wert Zwischenposen ("via"), durch die der Abschnitt ohne Halt läuft: nötig, wenn Hände und Füße
# fest bleiben (Stange, Boden) und eine gerade Überblendung der Winkel sie unterwegs verschieben würde.
timeline = []
for seg in EX['seq']:
    a, b, n = seg[:3]
    keys = [a] + list(seg[3] if len(seg) > 3 else []) + [b]
    for i in range(n):
        u = ease(i / n) * (len(keys) - 1)
        j = min(int(u), len(keys) - 2)
        timeline.append((keys[j], keys[j + 1], u - j))
P = EX['poses']
FLOW = flow(EX['seq'], P, EX['fluss'] == 'rund') if EX.get('fluss') in (True, 'rund') else None
if FLOW: timeline = [x[:3] for x in FLOW]
HAENDE.plane({k: pose(P[k], EX.get('anchor')) for k in sorted({k for a, b, _ in timeline for k in (a, b)})},
             EX.get('fang', haende.FANG), EX.get('auflage'),
             EX.get('griffwechsel', False))  # fang: Reichweite des Griffs, auflage: Griffbrett
os.makedirs(OUT, exist_ok=True)
def szene():
    """Prüfsumme der gestellten Szene (Knochen und Requisiten, auf 0,1 mm): gleiche Szene ergibt das gleiche Bild."""
    h = hashlib.sha256()
    def werte(a): h.update((np.round(np.asarray(a, np.float64), 4) + 0.0).tobytes())
    for o in sc.objects:
        h.update(f'{o.name}{o.hide_render}'.encode()); werte(o.matrix_world)
        if o.type == 'ARMATURE':
            for b in o.pose.bones: werte(b.matrix)
        elif o.type == 'MESH' and o is not body:
            co = np.empty(3 * len(o.data.vertices), np.float32); o.data.vertices.foreach_get('co', co); werte(co)
        elif o.type == 'CURVE':
            for sp in o.data.splines: werte([list(q.co) for q in (*sp.points, *sp.bezier_points)])
    return h.hexdigest()
fr = os.environ.get('FRAMES', 'all')
idx = range(len(timeline)) if fr == 'all' else [int(x) for x in fr.split(',')]
last = None  # gleiche Pose wie das vorige Bild (Halten): kopieren statt rendern
seen = {}  # Szene → Bildnummer: wiederholte Bilder (Schritte, Wiederholungen) ebenso kopieren
for i in idx:
    a, b, t = timeline[i]
    phi = FLOW[i][3] if FLOW else lerpd(P[a], P[b], t)
    key = json.dumps(phi, sort_keys=True, default=lambda q: [round(c, 9) for c in q])
    if key != last:
        pose(phi, EX.get('anchor'), (a, b, t))
    if CHECK:  # Prüfung ohne Rendern: tiefster Punkt je Bild (ohne Bodenkorrektur), siehe bin/boden.sh
        print('low', i, round(lowest(), 4), flush=True)
        if os.environ.get('POINTS'):  # Lage fester Punkte (Hände, Knöchel) je Bild, für Übungen mit Stange und Füßen
            q = {k: [round(x, 3) for x in pos] for k, pos in POINTS.items()}
            print('points', i, json.dumps(q), flush=True)
        continue
    first = prev if key == last else seen.setdefault(szene(), i)
    for v in VARIANTS or [EX]:
        out = f'{OUT}/{v["id"]}' if VARIANTS else OUT
        os.makedirs(out, exist_ok=True)
        target = f'{out}/f{i:03d}.png'
        if first != i:
            shutil.copyfile(f'{out}/f{first:03d}.png', target)
            continue
        if VARIANTS:
            paint(v)
        if os.environ.get('NAH'):  # Prüfung: Nahaufnahme einer Hand (L/R) aus Richtung AZ/EL (Grad)
            az, el = (math.radians(float(os.environ.get(k, 0))) for k in ('AZ', 'EL')); c_ = POINTS['hand' + os.environ['NAH']]
            cam.location = c_ + .55 * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
            cam.rotation_euler = (c_ - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam_d.lens = 60
        sc.render.filepath = target
        bpy.ops.render.render(write_still=True)
    if key != last:
        last, prev = key, i
    print('frame', i, flush=True)
print('total frames', len(timeline))
