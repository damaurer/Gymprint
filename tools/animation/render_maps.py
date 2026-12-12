# Rendert Körperkarte vorne/hinten: schattiertes Bild + ID-Karte (R-Kanal = Muskelgruppen-Index)
import bpy, os, json, math
from mathutils import Vector, Matrix
OUT = os.environ['OUTDIR']; os.makedirs(OUT, exist_ok=True)
os.environ.setdefault('EX', OUT + '/_ex.json')
json.dump({'id': 'map', 'muscles': [], 'poses': {'A': {}}, 'seq': [['A', 'A', 1]]}, open(os.environ['EX'], 'w'))
src = open(os.path.join(os.path.dirname(__file__), 'render.py')).read().split('# Ablauf')[0]
exec(src)
for o in list(sc.objects):
    if o.type == 'MESH' and o.name.startswith('Plane'): bpy.data.objects.remove(o)
pose({'upperarmL': [0, 12], 'upperarmR': [0, 12], 'forearmL': [0, 14], 'forearmR': [0, 14], 'handL': [0, 14], 'handR': [0, 14]}, None)

GROUPS = ['chest', 'upper_chest', 'front_delts', 'side_delts', 'rear_delts', 'biceps', 'triceps', 'forearms', 'lats', 'traps',
          'upper_back', 'lower_back', 'core', 'obliques', 'abductors', 'glutes', 'hip_flexors', 'adductors', 'quads', 'hamstrings',
          'calves', 'shins', 'neck']
json.dump(GROUPS, open(OUT + '/groups.json', 'w'))
W_, H_ = 640, 1000
sc.render.resolution_x = W_; sc.render.resolution_y = H_
cam_d.type = 'ORTHO'; cam_d.ortho_scale = float(os.environ.get('OSC', 1.86)); CZ = float(os.environ.get('CZ', .87))
w.node_tree.nodes['Background'].inputs[0].default_value = hexc('#06070C')

LIGHTS = [o for o in sc.objects if o.type == 'LIGHT']
BASE = {o.name: o.matrix_world.copy() for o in LIGHTS}
def shoot(view, idpass):
    y = -4 if view == 'front' else 4
    Rz = Matrix.Rotation(math.pi if view == 'back' else 0, 4, 'Z')
    for o in LIGHTS: o.matrix_world = Rz @ BASE[o.name]
    cam.location = (0, y, CZ); cam.rotation_euler = (Vector((0, 0, CZ)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = f'{OUT}/{view}{"_id" if idpass else ""}.png'
    bpy.ops.render.render(write_still=True)

# 1) schattiert (alle neutral)
for m in body.data.materials:
    b = m.node_tree.nodes['Principled BSDF']
    if m.name != 'bone':
        b.inputs['Base Color'].default_value = hexc('#4A5369'); b.inputs['Emission Strength'].default_value = 0
for L in [o for o in sc.objects if o.type == 'LIGHT']: L.data.energy *= .9
sc.cycles.samples = 48
for v in ('front', 'back'): shoot(v, False)

# 2) ID-Karte: flache Emission, kein Licht, kein Filter (Helm und Ring ausblenden)
for o in sc.objects:
    if o.name in ('helmet', 'orbit'): o.hide_render = True
for m in body.data.materials:
    nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    em = nt.nodes.new('ShaderNodeEmission'); out = nt.nodes.new('ShaderNodeOutputMaterial')
    i = GROUPS.index(m.name) + 1 if m.name in GROUPS else 0
    v = (i * 10) / 255; lin = ((v + .055) / 1.055) ** 2.4 if v > .04045 else v / 12.92
    em.inputs[0].default_value = (lin, 0, 0, 1); em.inputs[1].default_value = 1
    nt.links.new(em.outputs[0], out.inputs[0])
w.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)
sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
sc.cycles.samples = 1; sc.cycles.use_denoising = False; sc.render.filter_size = 0.01
for v in ('front', 'back'): shoot(v, True)
print('maps done')
