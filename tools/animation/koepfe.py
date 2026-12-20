# Köpfe der Figur: Masken statt des Schädels (der Schädel des Modells ist ausgeblendet).
# build(name, arm, c0) baut den Kopf um den Mittelpunkt c0 und hängt alle Teile an den Kopfknochen.
# Lage: vorn ist -Y, oben +Z; Maße in Metern um c0 (der frühere Helm war 0,33 breit und 0,29 hoch).
import math
import bmesh
import bpy
from mathutils import Vector

DEFAULT = 'visier_schwarz'  # Kopf der gerenderten Clips (Maurer, 20.12.2026); Wechsel heißt: alle Clips neu rendern
NAMES = ['marshmallow', 'luchador', 'fuchs', 'fechten', 'visier', 'gasmaske', 'taucher', 'disco',
         'visier_schwarz', 'visier_gold', 'visier_augen', 'visier_logo', 'visier_scanner', 'visier_katze', 'visier_kuppel',
         'schwarz_cyan', 'schwarz_streifen', 'schwarz_verlauf', 'schwarz_welle',
         'scanner_cyan', 'scanner_gold', 'scanner_doppel', 'scanner_kamm']


def hexc(h, k=1.0):
    h = h.lstrip('#'); return tuple(k * (int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)) + (1,)


CYAN, VIOLET, MAGENTA = '22E6FF', '7C4DFF', 'FF3DA8'


# ---------- Schattierung als Ausdruck: E(a) * 2 + b … baut Math-Knoten ----------
class E:
    def __init__(self, nt, s): self.nt, self.s = nt, s

    def _op(self, op, *xs):
        n = self.nt.nodes.new('ShaderNodeMath'); n.operation = op
        for i, x in enumerate((self,) + xs):
            if isinstance(x, E): self.nt.links.new(x.s, n.inputs[i])
            else: n.inputs[i].default_value = x
        return E(self.nt, n.outputs[0])

    def __add__(s, o): return s._op('ADD', o)
    __radd__ = __add__
    def __sub__(s, o): return s._op('SUBTRACT', o)
    def __rsub__(s, o): return E.c(s.nt, o)._op('SUBTRACT', s)
    def __mul__(s, o): return s._op('MULTIPLY', o)
    __rmul__ = __mul__
    def __truediv__(s, o): return s._op('DIVIDE', o)
    def __lt__(s, o): return s._op('LESS_THAN', o)
    def __gt__(s, o): return s._op('GREATER_THAN', o)
    def abs(s): return s._op('ABSOLUTE')
    def sqrt(s): return s._op('SQRT')
    def sin(s): return s._op('SINE')
    def fract(s): return s._op('FRACT')
    def max(s, o): return s._op('MAXIMUM', o)
    def min(s, o): return s._op('MINIMUM', o)
    def smooth(s, a, b):  # 0 unter a, 1 über b
        return ((s - a) / (b - a)).max(0).min(1)

    @staticmethod
    def c(nt, v):
        n = nt.nodes.new('ShaderNodeValue'); n.outputs[0].default_value = v; return E(nt, n.outputs[0])


def coords(nt):
    tc = nt.nodes.new('ShaderNodeTexCoord'); sp = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sp.inputs[0]); return [E(nt, sp.outputs[i]) for i in range(3)]


def mix(nt, fac, a, b):  # Farbe a (fac 0) bis b (fac 1)
    n = nt.nodes.new('ShaderNodeMix'); n.data_type = 'RGBA'
    for sock, v in ((n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, tuple): sock.default_value = v
        else: nt.links.new(v, sock)
    nt.links.new(fac.s, n.inputs[0]); return n.outputs[2]


def mat(name, color, rough=.4, metal=0., em=None, ems=0., coat=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = hexc(color); b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal; b.inputs['Coat Weight'].default_value = coat
    if em: b.inputs['Emission Color'].default_value = hexc(em); b.inputs['Emission Strength'].default_value = ems
    return m


def glow(name, color, strength=10.):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF']); e = nt.nodes.new('ShaderNodeEmission')
    e.inputs[0].default_value = hexc(color); e.inputs[1].default_value = strength
    nt.links.new(e.outputs[0], nt.nodes['Material Output'].inputs[0]); return m


def bsdf(m): return m.node_tree.nodes['Principled BSDF']


# ---------- Formen ----------
PARTS = []


def add(o, m=None, smooth=True):
    if m: o.data.materials.append(m)
    if smooth: o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
    PARTS.append(o); return o


def egg(name, c, size, m, seg=64, sub=1):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1, location=c)
    o = bpy.context.object; o.name = name; o.scale = size
    if sub: o.modifiers.new('s', 'SUBSURF').levels = sub
    return add(o, m)


def cyl(name, c, r, d, m, rot=(0, 0, 0), v=48, bevel=0.):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=c, rotation=rot)
    o = bpy.context.object; o.name = name
    if bevel:
        bv = o.modifiers.new('b', 'BEVEL'); bv.width = bevel; bv.segments = 4; bv.limit_method = 'ANGLE'
    return add(o, m)


def torus(name, c, R, r, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=96, minor_segments=16, location=c, rotation=rot)
    o = bpy.context.object; o.name = name; return add(o, m)


def keep(o, test):
    """Behält nur die Flächen, deren Mittelpunkt (lokal, unskaliert) test erfüllt."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not test(f.calc_center_median())], context='FACES')
    bm.to_mesh(o.data); bm.free(); return o


FRONT = (math.pi / 2, 0, 0)  # Zylinderachse nach vorn (-Y)


# ---------- Masken ----------
def marshmallow(c, logo):
    """Bisheriger Helm: Marshmallow mit leuchtendem Logo und Orbit-Ring."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=.166, depth=.295, location=c); H = bpy.context.object
    bv = H.modifiers.new('b', 'BEVEL'); bv.width = .069; bv.segments = 10; bv.limit_method = 'ANGLE'
    H.modifiers.new('s', 'SUBSURF').levels = 1
    m = mat('helm', '0E1119', .18, coat=1); nt = m.node_tree; x, y, z = coords(nt); L = .106
    img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(logo); img.image.pack(); img.extension = 'CLIP'
    cmb = nt.nodes.new('ShaderNodeCombineXYZ'); nt.links.new((x / (2 * L) + .5).s, cmb.inputs[0]); nt.links.new((z / (2 * L) + .5).s, cmb.inputs[1])
    nt.links.new(cmb.outputs[0], img.inputs[0])
    mask = E(nt, img.outputs['Alpha']) * (y < -.046)
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = .35
    rim = E(nt, lw.outputs['Facing'])._op('POWER', 4)
    bsdf(m).inputs['Emission Color'].default_value = (.03, .72, 1, 1)
    nt.links.new((mask * 3 + rim * 2 * (1 - mask)).s, bsdf(m).inputs['Emission Strength'])
    add(H, m)
    torus('orbit', c, .249, .0055, glow('ring', CYAN, 12), rot=(math.radians(72), math.radians(-14), 0))


def luchador(c, logo):
    """Lucha-Libre-Maske: violett, Flammen um die Augen, Mittelstreifen, Schnürung hinten."""
    m = mat('lucha', '2A1470', .38, coat=.3); nt = m.node_tree; x, y, z = coords(nt)
    front = (y < -.02)
    ax = x.abs()
    # Augen: Ellipsen bei x ±0,52 (Objektmaß, Kugel mit Radius 1), Mund unten
    de = (((ax - .40) / .30) * ((ax - .40) / .30) + ((z - .10) / .17) * ((z - .10) / .17)).sqrt()
    dm = ((x / .30) * (x / .30) + ((z + .52) / .13) * ((z + .52) / .13)).sqrt()
    hole = ((de < 1) + (dm < 1)).min(1) * front
    rim = (((de < 1.32) * (de > 1)) + ((dm < 1.45) * (dm > 1))).min(1) * front
    # Flammenzacken um die Augen, nach oben und außen länger
    th = (z - .10)._op('ARCTAN2', ax - .40)
    up = ((z - .10) / .3 + (ax - .4) / .4).max(0).min(1)
    tongue = (th * 9).sin().max(0) * up * 2.6
    flame = (de < 1.32 + tongue + up * 1.1) * (de > 1.32) * front
    stripe = ((ax < .07) * (z > .38) + (ax < .07) * (y > .25) * (z > -.4)).min(1)
    col = mix(nt, stripe, hexc('2A1470'), hexc('F4F1FF'))
    col = mix(nt, flame, col, hexc(MAGENTA))
    col = mix(nt, rim, col, hexc(CYAN))
    col = mix(nt, hole, col, hexc('020203'))
    nt.links.new(col, bsdf(m).inputs['Base Color'])
    nt.links.new((hole * .55 + .38).s, bsdf(m).inputs['Roughness'])
    bsdf(m).inputs['Emission Color'].default_value = hexc(CYAN)
    nt.links.new((rim * 3.5 + flame * .9 + stripe * .4).s, bsdf(m).inputs['Emission Strength'])
    egg('lucha', c, (.138, .152, .172), m)
    # Schnürung am Hinterkopf
    lace = mat('lace', 'F4F1FF', .6)
    for i in range(5):
        zz = c.z - .02 - i * .028
        for s in (-1, 1):
            cyl('lace', (c.x, c.y + .155, zz), .003, .05, lace, rot=(0, math.radians(90 + s * 35), 0), v=8)


def fuchs(c, logo):
    """Origami-Fuchs: gefaltete Flächen, Schnauze nach vorn, leuchtende Augen."""
    org = mat('fox', 'F2712B', .55); wht = mat('foxw', 'F3EEE6', .6); dk = mat('foxd', '14161F', .5)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1, location=c); h = bpy.context.object; h.scale = (.145, .15, .15)
    add(h, org, smooth=False)
    # Schnauze: vierseitige Pyramide nach vorn
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=.085, radius2=.006, depth=.16, location=(c.x, c.y - .175, c.z - .045), rotation=(math.pi / 2, 0, math.pi / 4))
    s = bpy.context.object; s.scale = (1, .75, 1); add(s, wht, smooth=False)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=.017, location=(c.x, c.y - .255, c.z - .04)); add(bpy.context.object, dk, smooth=False)
    # Wangen: weiße Keile seitlich
    for sx in (-1, 1):
        bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=.06, radius2=0, depth=.13, location=(c.x + sx * .09, c.y - .1, c.z - .07), rotation=(math.radians(100), 0, math.radians(sx * 28)))
        add(bpy.context.object, wht, smooth=False)
        # Ohren: dreiseitige Pyramiden, innen dunkel
        bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=.06, radius2=0, depth=.15, location=(c.x + sx * .085, c.y + .01, c.z + .175), rotation=(math.radians(4), math.radians(sx * -14), math.radians(180)))
        add(bpy.context.object, org, smooth=False)
        bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=.032, radius2=0, depth=.09, location=(c.x + sx * .085, c.y - .02, c.z + .165), rotation=(math.radians(4), math.radians(sx * -14), math.radians(180)))
        add(bpy.context.object, dk, smooth=False)
        # Augen: schmale, schräge Schlitze
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=1, location=(c.x + sx * .058, c.y - .132, c.z + .03))
        e = bpy.context.object; e.scale = (.03, .012, .011); e.rotation_euler = (0, math.radians(sx * -20), math.radians(sx * 25))
        add(e, glow('foxeye', CYAN, 14))
    # Faltkanten leicht leuchtend
    for o in list(PARTS):
        if o.data.materials and o.data.materials[0] in (org, wht):
            w = o.copy(); w.data = o.data.copy(); w.data.materials.clear(); w.data.materials.append(glow('fold', 'FFB37A', 1.2))
            bpy.context.collection.objects.link(w); w.modifiers.new('w', 'WIREFRAME').thickness = .0025 / max(o.scale); PARTS.append(w)


def fechten(c, logo):
    """Fechtmaske: feines dunkles Drahtgitter vorn, weiße Polsterhaube hinten, Latz unter dem Kinn, Augen hinter dem Gitter."""
    h = egg('hood', c, (.145, .155, .165), mat('hood', 'ECEFF5', .7))
    keep(h, lambda p: p.y > -.35)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=120, ring_count=60, radius=1, location=c); g = bpy.context.object; g.name = 'gitter'
    keep(g, lambda p: p.y < -.3); g.scale = (.152, .168, .172)
    g.modifiers.new('w', 'WIREFRAME').thickness = .007; add(g, mat('mesh', '1E222C', .3, .9, CYAN, .25))
    # Rahmen: Wulst am Rand des Gitters (Kreis der Kugel bei y = -0,3)
    t = torus('rahmen', c, .954, .045, mat('rahmen', 'ECEFF5', .6), rot=FRONT)
    t.location.y = c.y - .3 * .168; t.scale = (.152, .172, .168)
    # Latz: kleine gebogene Lasche unter dem Kinn
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=1, location=(c.x, c.y - .02, c.z - .19)); b = bpy.context.object
    keep(b, lambda p: p.y < -.75 and abs(p.z) < .49); b.scale = (.12, .15, .06); b.rotation_euler = (math.radians(-20), 0, 0)
    b.modifiers.new('s', 'SOLIDIFY').thickness = .05; add(b, mat('latz', 'ECEFF5', .75))
    egg('kopfdunkel', c, (.135, .15, .158), mat('innen', '05060A', .9), seg=24, sub=0)
    for sx in (-1, 1):
        egg('auge', (c.x + sx * .045, c.y - .145, c.z + .025), (.022, .008, .011), glow('auge', CYAN, 18), seg=16, sub=0)


def _anzeige(nt, x, z, art, logo):
    """Leuchtpunkte im Visier (Objektmaß der Einheitskugel): Stärke 0 oder 1 je Punkt."""
    n = 26
    cx, cz = (x * n + .5), (z * n + .5)
    gx, gz = cx.fract() - .5, cz.fract() - .5
    dot = (gx * gx + gz * gz) < .09
    qx, qz = (cx - cx.fract()) / n, (cz - cz.fract()) / n  # Mitte des Punkts
    if art == 'equalizer':  # Balken wie ein Equalizer
        col = qx * n
        h = (col * 1.7).sin().abs() * .22 + (col * .63).sin().abs() * .12 + .04
        return dot * (qz.abs() < h)
    if art == 'augen':  # zwei Pixelaugen mit Lidstrich
        ax = qx.abs()
        e = ((ax - .3) / .14) * ((ax - .3) / .14) + ((qz - .04) / .2) * ((qz - .04) / .2)
        return dot * (e < 1)
    if art == 'scanner':  # Lauflicht: ein Streifen, zur Seite hin auslaufend
        fall = (1 - ((qx + .25).abs() / .55)).max(0)
        return dot * (qz.abs() < .05) * fall
    if art == 'scanner2':  # zwei Lauflichter gegeneinander versetzt
        fa = (1 - ((qx + .3).abs() / .5)).max(0); fb = (1 - ((qx - .3).abs() / .5)).max(0)
        return dot * ((qz - .085).abs() < .03) * fa + dot * ((qz + .085).abs() < .03) * fb
    if art == 'welle':  # Wellenform statt Balken
        return dot * ((qz - (qx * 9).sin() * .16 * (1 - qx.abs())).abs() < .05)
    if art == 'logo':  # Gymprint-Logo als Punktraster
        img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(logo); img.image.pack(); img.extension = 'CLIP'
        cmb = nt.nodes.new('ShaderNodeCombineXYZ')
        nt.links.new((qx / .74 + .5).s, cmb.inputs[0]); nt.links.new((qz / .74 + .5).s, cmb.inputs[1]); nt.links.new(cmb.outputs[0], img.inputs[0])
        return dot * (E(nt, img.outputs['Alpha']) > .5)
    if art == 'gesicht':  # Augen und lächelnder Mund (Kuppel)
        ax = qx.abs()
        eye = (((ax - .26) / .08) * ((ax - .26) / .08) + ((qz - .2) / .12) * ((qz - .2) / .12)) < 1
        r = (qx * qx + (qz - .12) * (qz - .12)).sqrt()
        mouth = (r > .32) * (r < .4) * (qz < -.05) * (ax < .3)
        return dot * (eye + mouth).min(1)
    return dot * 0


VISIERE = {  # Schale, Glas, Anzeige, Farbe der Punkte, Ohren, Form
    'visier': dict(shell='F2F4F8', glass='04050A', art='equalizer', dots=CYAN, ear=VIOLET),
    'visier_schwarz': dict(shell='15171F', glass='04050A', art='equalizer', dots=MAGENTA, ear=CYAN, metal=.2),
    'visier_gold': dict(shell='F2F4F8', glass='E0A93A', art=None, ear=CYAN, gold=True),
    'visier_augen': dict(shell='F2F4F8', glass='04050A', art='augen', dots=CYAN, ear=CYAN),
    'visier_logo': dict(shell='1B1F2A', glass='04050A', art='logo', dots=CYAN, ear=CYAN, metal=.6),
    'visier_scanner': dict(shell='C9CED8', glass='050205', art='scanner', dots=MAGENTA, ear=MAGENTA, metal=.9, slit=True),
    'visier_katze': dict(shell='F2F4F8', glass='04050A', art='augen', dots=MAGENTA, ear=None, cat=True),
    'visier_kuppel': dict(shell='7C4DFF', glass='04050A', art='gesicht', dots=CYAN, ear=CYAN, dome=True),
    # Varianten von „schwarz“
    'schwarz_cyan': dict(shell='15171F', glass='04050A', art='equalizer', dots=CYAN, ear=MAGENTA, metal=.2),
    'schwarz_streifen': dict(shell='0B0C10', glass='04050A', art='equalizer', dots=VIOLET, ear=CYAN, metal=1., stripe=CYAN),
    'schwarz_verlauf': dict(shell='15171F', glass='04050A', art='equalizer', dots=CYAN, dots2=MAGENTA, ear=VIOLET, metal=.2),
    'schwarz_welle': dict(shell='15171F', glass='04050A', art='welle', dots=MAGENTA, ear=MAGENTA, metal=.2, crest=MAGENTA),
    # Varianten von „Scanner“
    'scanner_cyan': dict(shell='101218', glass='050205', art='scanner', dots=CYAN, ear=CYAN, metal=1., slit=1),
    'scanner_gold': dict(shell='D9A441', glass='050205', art='scanner', dots=MAGENTA, ear=MAGENTA, metal=1., slit=1),
    'scanner_doppel': dict(shell='C9CED8', glass='050205', art='scanner2', dots=VIOLET, ear=VIOLET, metal=.9, slit=2),
    'scanner_kamm': dict(shell='F2F4F8', glass='050205', art='scanner', dots=CYAN, ear=CYAN, slit=1, crest=CYAN),
}


def _visier(c, logo, shell, glass, art, ear, dots=CYAN, dots2=None, metal=0., gold=False, slit=0, cat=False, dome=False,
            stripe=None, crest=None):
    egg('schale', c, (.15, .16, .172), mat('schale', shell, .22, metal, coat=1))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1, location=c); v = bpy.context.object; v.name = 'visier'
    if dome: keep(v, lambda p: p.y < -.2 and -.62 < p.z < .55)
    elif slit == 2: keep(v, lambda p: p.y < -.3 and .04 < abs(p.z) < .13)
    elif slit: keep(v, lambda p: p.y < -.3 and -.14 < p.z < .14)
    else: keep(v, lambda p: p.y < -.25 and -.42 < p.z < .42)
    v.scale = (.155, .166, .175)
    v.modifiers.new('s', 'SOLIDIFY').thickness = .02
    m = mat('glas', glass, .12 if gold else .32, 1. if gold else 0., coat=1 if gold else 0); nt = m.node_tree; x, y, z = coords(nt)
    if art:
        bsdf(m).inputs['Emission Color'].default_value = hexc(dots)
        if dots2:  # Farbverlauf der Punkte von links nach rechts
            nt.links.new(mix(nt, (x * .8 + .5).max(0).min(1), hexc(dots), hexc(dots2)), bsdf(m).inputs['Emission Color'])
        nt.links.new((_anzeige(nt, x, z, art, logo) * 9).s, bsdf(m).inputs['Emission Strength'])
    add(v, m)
    if ear:
        for sx in (-1, 1):
            cyl('ohr', (c.x + sx * .15, c.y, c.z), .05, .03, mat('ohr', '1B1F2A', .3, .8), rot=(0, math.pi / 2, 0))
            torus('ohrring', (c.x + sx * .166, c.y, c.z), .04, .004, glow('ohrring', ear, 12), rot=(0, math.pi / 2, 0))
    if cat:  # Katzenohren mit leuchtender Innenseite
        for sx in (-1, 1):
            bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=.05, radius2=.004, depth=.09, location=(c.x + sx * .085, c.y + .01, c.z + .165), rotation=(0, math.radians(sx * 22), 0))
            add(bpy.context.object, mat('katzohr', shell, .22, coat=1))
            bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=.03, radius2=.002, depth=.06, location=(c.x + sx * .083, c.y - .03, c.z + .162), rotation=(math.radians(-8), math.radians(sx * 22), 0))
            o = bpy.context.object; o.scale = (1, .35, 1); add(o, glow('katzinnen', dots, 4))
    if slit:  # Grat über dem Schlitz
        torus('grat', (c.x, c.y, c.z + .03 + (.01 if slit == 2 else 0)), .158, .008, mat('grat', '2A2F3A', .3, .9), rot=(0, 0, 0))
    if stripe:  # Leuchtstreifen über den Scheitel von vorn nach hinten
        t = torus('streifen', c, 1, .035, glow('streifen', stripe, 8), rot=(0, math.pi / 2, 0)); t.scale = (.1735, .1735, .1735)
        keep(t, lambda p: p.x < -.2)  # nur über dem Visier und dem Hinterkopf
    if crest:  # Kamm über den Scheitel, Kante leuchtet
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1, depth=1, location=c, rotation=(0, math.pi / 2, 0)); k = bpy.context.object
        keep(k, lambda p: True); k.scale = (.235, .2, .012)
        sub = k.modifiers.new('b', 'BEVEL'); sub.width = .003; sub.segments = 2
        add(k, mat('kamm', '15171F', .3, .8, crest, 1.5))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=c); cut = bpy.context.object
        cut.scale = (.149, .159, .171); cut.display_type = 'WIRE'; cut.hide_render = True
        bo = k.modifiers.new('cut', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.object = cut
        lo = k.modifiers.new('lo', 'BOOLEAN'); lo.operation = 'INTERSECT'
        bpy.ops.mesh.primitive_cube_add(size=1, location=(c.x, c.y + .03, c.z + .15)); box = bpy.context.object
        box.scale = (.1, .36, .2); box.hide_render = True; box.display_type = 'WIRE'; lo.object = box
        PARTS.extend([cut, box])


def visier(c, logo):
    """Helm mit Visier: weiße Schale, schwarzes Glas mit Equalizer aus Leuchtpunkten, Ohrringe in Violett."""
    _visier(c, logo, **VISIERE['visier'])


def visier_schwarz(c, logo): _visier(c, logo, **VISIERE['visier_schwarz'])  # mattschwarz, Equalizer in Magenta
def visier_gold(c, logo): _visier(c, logo, **VISIERE['visier_gold'])  # verspiegeltes Goldvisier, keine Anzeige
def visier_augen(c, logo): _visier(c, logo, **VISIERE['visier_augen'])  # zwei Pixelaugen
def visier_logo(c, logo): _visier(c, logo, **VISIERE['visier_logo'])  # Gymprint-Logo als Punktraster
def visier_scanner(c, logo): _visier(c, logo, **VISIERE['visier_scanner'])  # schmaler Schlitz mit Lauflicht
def visier_katze(c, logo): _visier(c, logo, **VISIERE['visier_katze'])  # Katzenohren, Pixelaugen in Magenta
def visier_kuppel(c, logo): _visier(c, logo, **VISIERE['visier_kuppel'])  # große Kuppel mit Pixelgesicht


for _n in VISIERE:  # jede Variante als Kopf ansprechbar (HEAD=<name>)
    globals().setdefault(_n, (lambda n: lambda c, logo: _visier(c, logo, **VISIERE[n]))(_n))


def gasmaske(c, logo):
    """Cyber-Atemschutz: gummierte Haube, runde Brillengläser in Magenta, Filter mit Leuchtringen."""
    rub = mat('gummi', '1A1D26', .55); met = mat('metall', '3B4252', .3, .9)
    egg('haube', c, (.148, .158, .168), rub)
    for sx in (-1, 1):
        p = Vector((c.x + sx * .055, c.y - .13, c.z + .03))
        cyl('brille', p, .045, .05, met, rot=FRONT, bevel=.004)
        cyl('glas', p + Vector((0, -.026, 0)), .036, .004, glow('glas', MAGENTA, 6), rot=FRONT)
        # Filter seitlich an den Wangen, schräg nach vorn und außen
        a_ = math.radians(sx * 55); d = Vector((math.sin(a_), -math.cos(a_), 0)); q = Vector((c.x + sx * .1, c.y - .12, c.z - .08))
        cyl('filter', q, .036, .06, rub, rot=(math.pi / 2, 0, a_), bevel=.005)
        torus('filterring', q + d * .031, .03, .003, glow('filterring', CYAN, 10), rot=(math.pi / 2, 0, a_))
    cyl('mund', (c.x, c.y - .17, c.z - .08), .048, .08, met, rot=FRONT, bevel=.008)
    cyl('mundgitter', (c.x, c.y - .211, c.z - .08), .034, .004, glow('gitter', CYAN, 4), rot=FRONT)
    torus('band', (c.x, c.y + .005, c.z + .03), .152, .007, rub, rot=(math.radians(-12), 0, 0))


def taucher(c, logo):
    """Taucherhelm aus Kupfer: Bullaugen aus Messing, Glas mit leuchtendem Inneren, Kragen mit Schrauben."""
    cu = mat('kupfer', 'C27A45', .28, 1.); br = mat('messing', 'D8B45A', .22, 1.)
    egg('helm', c + Vector((0, 0, .01)), (.165, .165, .17), cu)
    glas = mat('tglas', '061018', .04, em=CYAN, ems=1.2, coat=1)
    for d, r in ((Vector((0, -1, 0)), .075), (Vector((-1, 0, 0)), .045), (Vector((1, 0, 0)), .045), (Vector((0, -.5, .85)).normalized(), .035)):
        p = c + Vector((0, 0, .01)) + Vector((d.x * .163, d.y * .163, d.z * .17))
        rot = d.to_track_quat('Z', 'Y').to_euler()
        torus('bullauge', p, r, .012, br, rot=rot)
        o = cyl('glas', p, r, .006, glas, rot=rot)
        if d.y < -.9:  # Gitter vor dem Frontglas
            for k in (-1, 0, 1):
                cyl('stab', p + Vector((k * r * .5, -.012, 0)), .004, r * 1.9, br, v=12)
    # Kragen mit Schrauben
    cyl('kragen', (c.x, c.y, c.z - .16), .15, .035, br, bevel=.008)
    for i in range(10):
        a = 2 * math.pi * i / 10
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=.011, location=(c.x + .152 * math.cos(a), c.y + .152 * math.sin(a), c.z - .16))
        add(bpy.context.object, cu)
    cyl('ventil', (c.x + .06, c.y + .1, c.z + .14), .02, .06, br, rot=(math.radians(-35), math.radians(20), 0), bevel=.004)


def disco(c, logo):
    """Spiegelkugel: kleine Spiegelplättchen, dazwischen Fugen, die cyan leuchten."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=c); o = bpy.context.object; o.scale = (.16, .16, .16)
    m = mat('spiegel', 'C8F4FF', .05, 1.); add(o, m, smooth=False)
    o.data.materials.append(mat('fuge', '0B0D14', .6))
    import random
    rnd = random.Random(7)
    bm = bmesh.new(); bm.from_mesh(o.data)
    res = bmesh.ops.inset_individual(bm, faces=list(bm.faces), thickness=.01, depth=-.003)
    for f in res['faces']: f.material_index = 1  # Fugen zwischen den Plättchen
    from mathutils import Matrix
    for f in bm.faces:  # Plättchen leicht verkippt: funkelt bei Bewegung
        if f.material_index == 0:
            ctr = f.calc_center_median(); ax = f.normal.orthogonal().normalized()
            R = Matrix.Rotation(math.radians(rnd.uniform(-6, 6)), 3, ax)
            bmesh.ops.rotate(bm, verts=list(f.verts), cent=ctr, matrix=R)
    bm.to_mesh(o.data); bm.free()


def build(name, arm, c0, logo):
    PARTS.clear()
    c0 = Vector(c0)
    globals()[name](c0, logo)
    bpy.context.view_layer.update()  # sonst sind Maßstäbe, die zuletzt gesetzt wurden, noch nicht in matrix_world
    for o in PARTS:
        o['head'] = name
        mw = o.matrix_world.copy(); o.parent = arm; o.parent_type = 'BONE'; o.parent_bone = 'head'; o.matrix_world = mw
    return PARTS
