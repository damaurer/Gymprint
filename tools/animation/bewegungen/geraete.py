"""Geräte nach den Gerätebeschreibungen (docs/bewegungsablaeufe/geraete/*.md, Issues #1883–#1918) als Requisiten für
render.py: Quader ('box'), Zylinder zwischen zwei Punkten ('line') und die gehaltenen Geräte aus render.py. Maße in m,
Weltkoordinaten der Bewegungen (x nach links der Figur, vorn = −y, z nach oben).

Jedes Gerät wird erst gebaut, wenn eine Übung es braucht, und dann nach seiner Beschreibung.
"""

import math

NEUTRAL = '#4A5063'   # Kleingeräte in neutralen Farben (kleingeraete.md)
NEUTRAL_D = '#353B4B'


def quader(x0, x1, y0, y1, z0, z1, color=NEUTRAL):
    """Quader zwischen zwei Ecken."""
    return {'t': 'box', 'loc': [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2],
            'scale': [abs(x1 - x0) / 2, abs(y1 - y0) / 2, abs(z1 - z0) / 2], 'color': color, 'rot': 0}


# ---------- Stuhl (kleingeraete.md): Sitzhöhe 45 cm, Lehne 90 cm hoch ----------
STUHL_SITZ, STUHL_LEHNE, STUHL_B = 0.45, 0.90, 0.42


def stuhl(lehne, seite='links'):
    """Stuhl neben der Figur; lehne = (x, y) der Mitte der Lehnenoberkante. seite 'links': die Lehne steht auf der
    der Figur zugewandten Seite und läuft von vorn nach hinten, der Sitz liegt weiter links (+x)."""
    x, y = lehne
    d = 1 if seite == 'links' else -1
    b, t = STUHL_B, 0.025          # Sitz 42 × 42 cm, Beine und Pfosten 2,5 cm
    xs = [x, x + d * b]            # Lehnenseite, Vorderkante (von der Figur weg)
    ys = [y - b / 2, y + b / 2]
    out = []
    for xi in xs:                  # vier Beine bis unter den Sitz
        for yi in ys:
            out.append(quader(xi - t / 2, xi + t / 2, yi - t / 2, yi + t / 2, 0.0, STUHL_SITZ - 0.03, NEUTRAL_D))
    out.append(quader(min(xs) - t / 2, max(xs) + t / 2, ys[0] - t / 2, ys[1] + t / 2, STUHL_SITZ - 0.03, STUHL_SITZ))  # Sitz
    for yi in ys:                  # Pfosten der Lehne
        out.append(quader(x - t / 2, x + t / 2, yi - t / 2, yi + t / 2, STUHL_SITZ, STUHL_LEHNE - 0.06, NEUTRAL_D))
    out.append(quader(x - 0.015, x + 0.015, ys[0] - t / 2, ys[1] + t / 2, STUHL_LEHNE - 0.08, STUHL_LEHNE))  # Lehne oben
    out.append(quader(x - 0.012, x + 0.012, ys[0], ys[1], STUHL_SITZ + 0.14, STUHL_SITZ + 0.19, NEUTRAL_D))  # Querstrebe
    return out


# ---------- Adduktoren- und Abduktoren-Maschine (adduktoren-abduktoren.md, #1883) ----------
SCHWARZ = '#1A1D24'      # Gestell schwarz (pulverbeschichtet)
POLSTER = '#121419'      # Polster schwarz
METALL = '#8C93A0'


def rohr(a, b, r=0.025, color=SCHWARZ, metal=0.0):
    """Rohr oder Stange zwischen zwei Enden (Punkt oder {'at': Knochen, 'rest': …})."""
    return {'t': 'line', 'from': a, 'to': b, 'r': r, 'color': color, 'metal': metal}


def kipp_quader(mitte, halb, rot, color=SCHWARZ):
    """Quader um die Querachse gekippt (rot in Grad, negativ = Oberkante nach hinten)."""
    return {'t': 'box', 'loc': list(mitte), 'scale': list(halb), 'color': color, 'rot': rot}


def adduktoren_maschine(hip, beinarme, fussrasten, polster):
    """Sitz 40 × 38 cm in 48 cm Höhe, Rückenlehne 65 × 40 cm 15° zurück, Griffe links und rechts in 50 cm Höhe,
    Gewichtsstapel hinter der Lehne. hip = Mitte der Hüftgelenke (x, y, z) der sitzenden Figur (Gesäß hinten im Sitz).
    beinarme, fussrasten, polster: Requisiten, die mit den Beinen schwenken (aus der Bewegung, weil sie an den
    Knochen hängen)."""
    import math
    x0, y0 = hip[0], hip[1]
    sitz = 0.48
    hinten = y0 + 0.14                     # Hinterkante des Sitzes (vorn = −y)
    out = [quader(x0 - 0.20, x0 + 0.20, hinten - 0.38, hinten, sitz - 0.08, sitz, POLSTER)]          # Sitzpolster
    out.append(quader(x0 - 0.12, x0 + 0.12, hinten - 0.32, hinten - 0.04, 0.10, sitz - 0.08, SCHWARZ))  # Sitzsockel
    out.append(quader(x0 - 0.35, x0 + 0.35, hinten - 0.75, hinten + 0.70, 0.0, 0.06, SCHWARZ))      # Grundrahmen
    a = math.radians(15)                    # Rückenlehne: Unterkante an der Sitzhinterkante, 15° zurück
    mitte = [x0, hinten + 0.04 + 0.325 * math.sin(a), sitz + 0.325 * math.cos(a)]
    out.append(kipp_quader(mitte, [0.20, 0.04, 0.325], -15, POLSTER))
    out.append(kipp_quader([x0, mitte[1] + 0.06, mitte[2] - 0.05], [0.06, 0.03, 0.3], -15, SCHWARZ))  # Träger
    for sx in (-1, 1):                      # Haltegriffe waagerecht in 50 cm Höhe neben dem Sitz
        gx = x0 + sx * 0.26
        out.append(rohr([gx, hinten - 0.30, 0.50], [gx, hinten + 0.02, 0.50], 0.016, '#2A2E37'))
        out.append(rohr([gx, hinten - 0.28, 0.50], [x0 + sx * 0.12, hinten - 0.28, 0.30], 0.018))
        out.append(rohr([gx, hinten + 0.02, 0.50], [x0 + sx * 0.12, hinten + 0.02, 0.30], 0.018))
    out.append(rohr([x0 - 0.21, hinten - 0.20, 0.30], [x0 - 0.30, hinten - 0.26, 0.42], 0.012, '#2A2E37'))  # Hebel rechts
    sy = hinten + 0.62                      # Gewichtsstapel: 15 × 5 kg in einer Säule hinter der Lehne
    out.append(quader(x0 - 0.22, x0 - 0.18, sy - 0.08, sy + 0.08, 0.06, 1.65))
    out.append(quader(x0 + 0.18, x0 + 0.22, sy - 0.08, sy + 0.08, 0.06, 1.65))
    out.append(quader(x0 - 0.22, x0 + 0.22, sy - 0.08, sy + 0.08, 1.60, 1.66))
    for i in range(15):
        z = 0.08 + i * 0.026
        out.append(quader(x0 - 0.16, x0 + 0.16, sy - 0.06, sy + 0.06, z, z + 0.024, '#22262F'))
    out.append(quader(x0 - 0.16, x0 + 0.16, hinten + 0.12, sy - 0.08, 0.06, 0.40, SCHWARZ))          # Verkleidung
    return out + beinarme + fussrasten + polster


# ---------- Matte (kleingeraete.md): 180 × 60 cm, 1 cm dick, grau ----------
def matte(mitte, laengs='x'):
    """Matte flach am Boden, Mitte (x, y); laengs: Richtung der langen Seite."""
    x, y = mitte
    hx, hy = (0.90, 0.30) if laengs == 'x' else (0.30, 0.90)
    return quader(x - hx, x + hx, y - hy, y + hy, -0.01, 0.0, '#3C4250')


# ---------- Kabelzug (kabelzug.md, #1896) ----------
TURM = '#16181E'
GRIFF_AUS = 0.14   # Haltegriff ragt 14 cm vor die Schiene


def kabelturm(rolle, seite, ziel, last=4, griff=None, seil_id='seil'):
    """Kabelturm mit Gewichtsstapel und Seil. rolle = (x, y, z) Austritt des Seils an der Rolle; seite: wo der Turm
    von der Figur aus steht, 'links' (+x, Vorderseite mit der Schiene zur Figur) oder 'rechts';
    ziel: Ende des Seils (Griff oder Manschette, z. B. {'at': 'shinR', 'rest': …}); last: Platten am Seil (je 5 kg);
    griff: Haltegriff am Turm, Höhe in m oder (Höhe, Versatz nach vorn als −y), ragt GRIFF_AUS zur Figur. Der Stapel hebt sich halb so weit, wie das Seil
    länger wird (2:1); l0 ist die Seillänge der Ausgangslage, die bauen über ziel_a mitgibt."""
    x, y, z = rolle
    d = 1 if seite == 'links' else -1       # Richtung von der Schiene in den Turm hinein
    front = x + d * 0.025                   # Schiene
    tx0, tx1 = sorted([front, front + d * 0.60])
    out = []
    for yy in (y - 0.25, y + 0.25):         # vier Ecksäulen 5 × 5 cm, 220 cm
        for xx in (tx0, tx1):
            out.append(quader(xx - 0.025, xx + 0.025, yy - 0.025, yy + 0.025, 0.0, 2.20, TURM))
    out.append(quader(tx0 - 0.025, tx1 + 0.025, y - 0.275, y + 0.275, 2.17, 2.22, TURM))   # Deckel
    out.append(quader(tx0 - 0.025, tx1 + 0.025, y - 0.275, y + 0.275, 0.0, 0.04, TURM))    # Fußplatte
    out.append(quader(front - 0.02, front + 0.02, y - 0.03, y + 0.03, 0.10, 2.10, '#2B2F38'))  # Führungsschiene
    for i in range(41):                      # Lochraster alle 5 cm
        zz = 0.10 + i * 0.05
        out.append(quader(front - d * 0.021 - 0.002, front - d * 0.021 + 0.002, y - 0.006, y + 0.006, zz - 0.006, zz + 0.006, '#05060A'))
    # Rollenschlitten an der Schiene: Gehäuse und Rolle Ø 10 cm, Austritt mittig vor der Schiene
    out.append(quader(min(x, front) - 0.01, max(x, front) + 0.01, y - 0.05, y + 0.05, z - 0.06, z + 0.07, '#2B2F38'))
    out.append({'t': 'line', 'from': [x - 0.0, y - 0.015, z], 'to': [x, y + 0.015, z], 'r': 0.05, 'color': '#3A3F4A', 'metal': 0.6})
    # Gewichtsstapel 20 × 5 kg (30 × 20 × 2,5 cm) zwischen zwei Führungsstangen, Mitte im Turm
    sx = (tx0 + tx1) / 2
    for sy_ in (-0.12, 0.12):
        out.append(rohr([sx, y + sy_, 0.04], [sx, y + sy_, 2.17], 0.0125, METALL, 0.8))
    seil = {'t': 'line', 'from': [x, y, z], 'to': ziel, 'r': 0.0025 * 2, 'color': '#0E0F12', 'id': seil_id}
    platten = []
    for i in range(20):
        z0 = 0.06 + i * 0.026
        pl = quader(sx - 0.10, sx + 0.10, y - 0.15, y + 0.15, z0, z0 + 0.025, '#24272F')
        if i >= 20 - last:                   # oberste Platten hängen am Bolzen und heben sich mit dem Seil
            pl = dict(pl, follow={'line': seil_id, 'ratio': 0.5, 'l0': None})
        platten.append(pl)
    # Abdeckung mit Sichtfenster zur Figur hin: Seitenwände hinten und an den Seiten, vorn ein Rahmen
    back = tx1 if d > 0 else tx0
    out.append(quader(back - 0.01, back + 0.01, y - 0.25, y + 0.25, 0.04, 2.17, '#1D2027'))
    if griff:
        gz, gy = griff if isinstance(griff, (tuple, list)) else (griff, -0.25)
        out.append(rohr([front, y + gy, gz], [front - d * GRIFF_AUS, y + gy, gz], 0.016, '#2A2E37'))
        out.append(rohr([front, y + gy, gz], [front, y + gy * 0.6, gz - 0.12], 0.016, '#2A2E37'))
    return out, seil, platten


def mit_seil(turm, l0):
    """Requisiten des Kabelturms in der richtigen Reihenfolge (Seil vor den Platten) mit der Seillänge der
    Ausgangslage."""
    out, seil, platten = turm
    return out + [seil] + [dict(p, follow=dict(p['follow'], l0=l0)) if 'follow' in p else p for p in platten]


BANK_LICHT = 0.30   # lichte Höhe unter dem Polster (Mittelrohr)


def flachbank(mitte_x, mitte_y, oben=0.44, laengs='y'):
    """Flachbank (flachbank.md): Polster 122 × 29 × 6 cm, lang in y; Mittelrohr 8 × 5 cm darunter
    (lichte Höhe 30 cm), T-Füße 60 bzw. 55 cm breit an den Enden, alles schwarz."""
    x, y = mitte_x, mitte_y
    out = [quader(x - 0.145, x + 0.145, y - 0.61, y + 0.61, oben - 0.06, oben, POLSTER)]
    out.append(quader(x - 0.025, x + 0.025, y - 0.50, y + 0.50, BANK_LICHT, oben - 0.06, SCHWARZ))
    for yy, w in ((y - 0.50, 0.30), (y + 0.50, 0.275)):
        out.append(quader(x - 0.025, x + 0.025, yy - 0.04, yy + 0.04, 0.05, BANK_LICHT + 0.08, SCHWARZ))
        out.append(quader(x - w, x + w, yy - 0.04, yy + 0.04, 0.0, 0.05, SCHWARZ))
    if laengs == 'x':                     # um die Hochachse durch die Mitte gedreht: lang in x
        out = [dict(b, loc=[x + (b['loc'][1] - y), y + (b['loc'][0] - x), b['loc'][2]],
                    scale=[b['scale'][1], b['scale'][0], b['scale'][2]]) for b in out]
    return out


def stuhl_vorn(lehne):
    """Stuhl vor der Figur, Lehne ihr zugewandt (quer, von links nach rechts), Sitz weiter vorn (−y); lehne = (x, y)
    der Mitte der Lehnenoberkante."""
    x, y = lehne
    b, t = STUHL_B, 0.025
    ys = [y, y - b]
    xs = [x - b / 2, x + b / 2]
    out = []
    for xi in xs:
        for yi in ys:
            out.append(quader(xi - t / 2, xi + t / 2, yi - t / 2, yi + t / 2, 0.0, STUHL_SITZ - 0.03, NEUTRAL_D))
    out.append(quader(xs[0] - t / 2, xs[1] + t / 2, min(ys) - t / 2, max(ys) + t / 2, STUHL_SITZ - 0.03, STUHL_SITZ))
    for xi in xs:
        out.append(quader(xi - t / 2, xi + t / 2, y - t / 2, y + t / 2, STUHL_SITZ, STUHL_LEHNE - 0.06, NEUTRAL_D))
    out.append(quader(xs[0] - t / 2, xs[1] + t / 2, y - 0.015, y + 0.015, STUHL_LEHNE - 0.08, STUHL_LEHNE))
    out.append(quader(xs[0], xs[1], y - 0.012, y + 0.012, STUHL_SITZ + 0.14, STUHL_SITZ + 0.19, NEUTRAL_D))
    return out


# ---------- Latzugstation (latzug.md, #1903) ----------
LATZUG_SITZ_T = 0.35      # Sitz 40 cm breit, 35 cm tief


def latzug(vorn_y, sitz=0.48, rolle_u=None, pt=None, l0=None, aufsatz=None, last=6, seil_id='latseil', saeule=0.45,
           ohne_sitz=False):
    """Latzugstation, Blick der sitzenden Person nach vorn (−y). vorn_y = Sitzvorderkante, sitz = Sitzhöhe
    (verstellbar 40–55 cm); rolle_u = Unterkante der Knierollen (sonst 3 cm über dem Oberschenkel einer sitzenden
    Figur, sitz + 0,18). Knierollen Ø 12 × 20 cm quer, 13 cm hinter der Sitzvorderkante; Säule mit Stapel
    hinter dem Sitz, Ausleger bis zur Umlenkrolle 230 cm hoch über der Sitzvorderkante, Stange 120 cm in Ruhe 185 cm.
    pt: Pose-Punkt, an dem der Aufsatz hängt (Seil von der Rolle dorthin, 1:1 mit dem Stapel, l0 = Seillänge der
    Ausgangslage, oberste last Platten folgen); aufsatz: Requisiten des Aufsatzes (sonst Latzugstange in Ruhe);
    saeule: Abstand der Säulenmitte hinter der Sitzhinterkante (weiter weg, wenn sich die Figur weit zurücklehnt);
    ohne_sitz: nur Säule, Ausleger, Seil und Stapel (Sitz, Stütze und Knierollen fehlen, z. B. mit einer Bank davor)."""
    y0, y1 = vorn_y, vorn_y + LATZUG_SITZ_T
    ru = sitz + 0.18 if rolle_u is None else rolle_u
    ry, rz = y0 + 0.13, ru + 0.06
    sy = y1 + saeule                                 # Säule (Mitte) hinter dem Sitz
    out = [quader(-0.20, 0.20, y0, y1, sitz - 0.07, sitz, POLSTER),                   # Sitz
           quader(-0.03, 0.03, y0 + 0.12, y0 + 0.20, 0.04, sitz - 0.07, SCHWARZ),     # Sitzstütze
           quader(-0.04, 0.04, y0 + 0.12, sy, 0.0, 0.06, SCHWARZ),                    # Längsträger am Boden
           quader(-0.35, 0.35, y0 + 0.10, y0 + 0.22, 0.0, 0.05, SCHWARZ),             # Fuß quer vorn
           quader(-0.35, 0.35, sy - 0.20, sy + 0.25, 0.0, 0.05, SCHWARZ)]             # Grundplatte Säule
    if ohne_sitz:
        out = out[4:]                                                                  # Grundplatte der Säule bleibt
    else:
        for x in (-0.11, 0.11):                                                        # Knierollen
            out.append({'t': 'line', 'from': [x - 0.10, ry, rz], 'to': [x + 0.10, ry, rz], 'r': 0.06,
                        'color': POLSTER})
        out.append(rohr([-0.01, ry, rz], [0.01, ry, rz], 0.02))
        out.append(rohr([0.0, ry, rz], [0.0, ry + 0.05, sitz - 0.07], 0.03))         # Rollenstütze (verstellbar)
    # Säule mit Gewichtsstapel (20 × 5 kg) und Abdeckung, Ausleger nach vorn zur Umlenkrolle
    out.append(quader(-0.20, 0.20, sy - 0.10, sy + 0.15, 0.05, 2.20, '#16181E'))
    for x in (-0.06, 0.06):
        out.append(rohr([x, sy - 0.13, 0.05], [x, sy - 0.13, 2.10], 0.0125, METALL, 0.8))
    platten = [quader(-0.12, 0.12, sy - 0.19, sy - 0.07, z, z + 0.025, '#24272F') for z in (0.08 + i * 0.026 for i in range(20))]
    if pt is None:
        out += platten
    out.append(quader(-0.04, 0.04, y0, sy, 2.26, 2.34, SCHWARZ))                       # Ausleger
    out.append({'t': 'line', 'from': [-0.015, y0, 2.30], 'to': [0.015, y0, 2.30], 'r': 0.05, 'color': '#3A3F4A', 'metal': 0.6})
    if pt is None:
        out.append({'t': 'line', 'from': [0.0, y0, 2.25], 'to': [0.0, y0, 1.85], 'r': 0.005, 'color': '#0E0F12'})  # Seil
        out.append(rohr([-0.45, y0, 1.85], [0.45, y0, 1.85], 0.014, METALL, 0.8))           # Stange, Enden 30° gekröpft
        for d in (-1, 1):
            out.append(rohr([d * 0.45, y0, 1.85], [d * 0.58, y0, 1.85 - 0.075], 0.014, METALL, 0.8))
    else:
        seil = {'t': 'line', 'from': [0.0, y0, 2.25], 'to': 'p:' + pt, 'r': 0.005, 'color': '#0E0F12', 'id': seil_id}
        out.append(seil)
        out += aufsatz if aufsatz is not None else latstange(pt)
        out += platten[:20 - last] + [dict(p, follow={'line': seil_id, 'ratio': 1.0, 'l0': l0}) for p in platten[20 - last:]]
    return out


# ---------- Ruderzug sitzend (ruderzug.md, #1907) ----------
def ruderzug(vorn_y, ziel, rolle=(0.0, -0.80, 0.40), sitz=0.45, platte=(-0.84, 0.225), last=6, seil_id='seil'):
    """Ruderzugstation, Blick der sitzenden Person nach vorn (−y). vorn_y = vorderes Bankende; Polster 100 × 30 cm,
    sitz hoch, nach hinten; zwei Fußplatten je 16 × 25 cm (zusammen 40 cm breit, Spalt für das Seil), Mitte platte
    (y, z), oben 25° nach vorn geneigt; Umlenkrolle zwischen den Füßen bei rolle; Längsträger zum Turm 40 cm vor den
    Platten mit Gewichtsstapel 20 × 5 kg (1:1). ziel = Ende des Seils (Griff). Rückgabe wie kabelturm."""
    import math
    out = [quader(-0.15, 0.15, vorn_y, vorn_y + 1.00, sitz - 0.07, sitz, POLSTER),
           quader(-0.03, 0.03, vorn_y + 0.15, vorn_y + 0.85, 0.06, sitz - 0.07, SCHWARZ)]
    for yy in (vorn_y + 0.15, vorn_y + 0.85):
        out.append(quader(-0.25, 0.25, yy - 0.04, yy + 0.04, 0.0, 0.06, SCHWARZ))
    ty = platte[0] - 0.40                                     # Turm (Mitte) vor den Fußplatten
    out.append(quader(-0.04, 0.04, ty, vorn_y + 0.85, 0.0, 0.07, SCHWARZ))            # Längsträger
    a = math.radians(25.0)
    for sx in (-1, 1):                                        # Fußplatten, oben nach vorn geneigt
        out.append(kipp_quader([sx * 0.12, platte[0] - 0.02 * math.cos(a), platte[1]], [0.08, 0.02, 0.125],
                               math.degrees(a), SCHWARZ))
        out.append(rohr([sx * 0.12, platte[0] - 0.06, 0.07], [sx * 0.12, platte[0] - 0.06, platte[1] - 0.05], 0.02))
    rx, ry, rz = rolle
    out.append(quader(rx - 0.03, rx + 0.03, ry - 0.06, ry + 0.04, 0.07, rz - 0.05, '#2B2F38'))   # Rollenstütze
    out.append({'t': 'line', 'from': [rx - 0.015, ry, rz], 'to': [rx + 0.015, ry, rz], 'r': 0.05, 'color': '#3A3F4A',
                'metal': 0.6})
    out.append(quader(-0.32, 0.32, ty - 0.20, ty + 0.20, 0.0, 0.04, TURM))           # Turm mit Stapel
    for xx in (-0.30, 0.30):
        out.append(quader(xx - 0.025, xx + 0.025, ty - 0.18, ty + 0.18, 0.04, 1.60, TURM))
    out.append(quader(-0.32, 0.32, ty - 0.20, ty + 0.20, 1.60, 1.65, TURM))
    out.append(quader(-0.30, 0.30, ty - 0.20, ty - 0.18, 0.04, 1.60, '#1D2027'))
    for xx in (-0.12, 0.12):
        out.append(rohr([xx, ty, 0.04], [xx, ty, 1.60], 0.0125, METALL, 0.8))
    out.append(rohr([rx, ry, rz], [0.0, ty, 0.05], 0.004, '#0E0F12'))                 # Seil im Träger zum Turm
    seil = {'t': 'line', 'from': [rx, ry + 0.05, rz], 'to': ziel, 'r': 0.005, 'color': '#0E0F12', 'id': seil_id}
    platten = []
    for i in range(20):
        z0 = 0.06 + i * 0.026
        pl = quader(-0.15, 0.15, ty - 0.10, ty + 0.10, z0, z0 + 0.025, '#24272F')
        if i >= 20 - last:
            pl = dict(pl, follow={'line': seil_id, 'ratio': 1.0, 'l0': None})
        platten.append(pl)
    return out, seil, platten


# ---------- Beinpresse 45° (beinpresse.md, #1885) ----------
def beinpresse(hip, sled_u, sled_pt='SLED', rail_u=-0.32, rail_lo=0.55, rail_hi=2.35):
    """Beinpresse 45° um die Hüftgelenke hip = (y, z) einer Figur mit Blick nach vorn (−y). Schienen 45° parallel
    zur Linie Hüfte–Fuß, 45 cm unter ihr; Sitz 45 × 40 cm, 40 cm hoch, 10° nach hinten abfallend; Lehne 80 × 45 cm
    unter 45°. Der Schlitten (Fußplatte 75 × 60 cm senkrecht zur Schiene, Hörner mit je zwei 20-kg-Scheiben) hängt am
    Pose-Punkt sled_pt = Mitte der Fußplatte; seine Teile sind relativ dazu angegeben. sled_u: Lage der Plattenmitte
    quer zur Schiene (nach hinten oben) gegenüber der Linie durch die Hüfte; die Schienen liegen bei rail_u."""
    import math
    hy, hz = hip
    c = math.sqrt(0.5)
    r = (0.0, -c, c)                      # Schiene: vorn oben
    u = (0.0, c, c)                       # in der Plattenebene nach oben (hinten oben)

    def at(sv, uv, x=0.0):                # Punkt im Schienenrahmen ab der Hüfte
        return [x, hy + r[1] * sv + u[1] * uv, hz + r[2] * sv + u[2] * uv]
    out = [kipp_quader([0.0, hy + 0.02, hz - 0.12], [0.20, 0.225, 0.04], 10, POLSTER),       # Sitz (fällt nach hinten)
           kipp_quader([0.0, hy + 0.10 + 0.40 * c, hz - 0.02 + 0.40 * c], [0.225, 0.04, 0.40], -45, POLSTER),
           quader(-0.04, 0.04, hy - 0.05, hy + 0.10, 0.04, hz - 0.16, SCHWARZ)]                # Sitzstütze
    lehne_fuss = [0.0, hy + 0.10 + 0.70 * c, hz - 0.02 + 0.70 * c - 0.10]
    out.append(rohr(lehne_fuss, [0.0, lehne_fuss[1], 0.04], 0.03))
    for x in (-0.30, 0.30):                                                                      # Haltegriffe seitlich
        out.append(rohr([x * 0.85, hy - 0.08, hz - 0.08], [x, hy - 0.08, hz - 0.08], 0.016, '#2A2E37'))
        out.append(rohr([x, hy - 0.16, hz - 0.08], [x, hy + 0.02, hz - 0.08], 0.016, '#2A2E37'))
    for x in (-0.30, 0.30):                                                                      # Gleitschienen 180 cm
        a, b = at(rail_lo, rail_u, x), at(rail_hi, rail_u, x)
        out.append(rohr(a, b, 0.03, METALL, 0.7))
        out.append(rohr(a, [x, a[1], 0.03], 0.035))
        out.append(rohr([x, b[1], b[2] - 0.02], [x, b[1], 0.03], 0.04))
    out.append(rohr([-0.30, hy + 0.10, 0.03], [0.30, hy + 0.10, 0.03], 0.035))                  # Grundrahmen
    out.append(rohr([0.0, hy + 0.10, 0.03], [0.0, at(rail_hi, rail_u)[1], 0.03], 0.035))
    out.append(rohr([-0.30, at(rail_hi, rail_u)[1], 0.03], [0.30, at(rail_hi, rail_u)[1], 0.03], 0.035))
    # Schlitten am Punkt sled_pt: Fußplatte, Rahmen bis auf die Schienen, Hörner mit Scheiben
    out.append({'t': 'box', 'loc': [0.0, 0.0, 0.0], 'scale': [0.375, 0.025, 0.30], 'rot': -45, 'color': '#3A3F4A',
                'pt': sled_pt})
    p = 'p:' + sled_pt

    def rel(sv, uv, x=0.0):
        return {'at': p, 'off': [x, r[1] * sv + u[1] * uv, r[2] * sv + u[2] * uv]}
    du = rail_u - sled_u + 0.04                                              # Gleitschuh auf der Schiene
    for x in (-0.30, 0.30):
        out.append(rohr(rel(0.03, -0.28, x), rel(0.06, du, x), 0.03))           # Rahmen zur Schiene
        out.append(rohr(rel(0.03, 0.28, x), rel(0.06, du + 0.30, x), 0.03))
        out.append(rohr(rel(0.06, du, x), rel(0.06, du + 0.30, x), 0.035, METALL, 0.6))
    for sx in (-1, 1):
        out.append(rohr(rel(0.22, du + 0.15, sx * 0.30), rel(0.22, du + 0.15, sx * 0.70), 0.025, METALL, 0.8))   # Horn
        for k in (0, 1):
            xx = sx * (0.47 + 0.055 * k)
            out.append({'t': 'line', 'from': rel(0.22, du + 0.15, xx - 0.022), 'to': rel(0.22, du + 0.15, xx + 0.022),
                        'r': 0.225, 'color': '#24272F'})
    return out


def multipresse(bar_y, bar_pt='BAR', scheiben=1):
    """Multipresse (#1904): Rahmen aus zwei Säulenpaaren 210 cm hoch, Innenbreite 140 cm, Tiefe 120 cm; senkrechte
    Führungsstangen (Chrom, Ø 30 mm) bei x = ±62 cm in der Ebene der Stange (vorn/hinten bei y = bar_y). Die
    Hantelstange (200 cm, Hülsen je 25 cm, scheiben × 20 kg je Seite) mit Lagerbuchsen und Haken hängt am Pose-Punkt
    bar_pt (Stangenmitte)."""
    out = []
    for x in (-0.72, 0.72):
        for y in (bar_y - 0.60, bar_y + 0.60):
            out.append(quader(x - 0.04, x + 0.04, y - 0.04, y + 0.04, 0.0, 2.10, SCHWARZ))
        out.append(quader(x - 0.04, x + 0.04, bar_y - 0.64, bar_y + 0.64, 2.06, 2.14, SCHWARZ))   # oben
        out.append(quader(x - 0.05, x + 0.05, bar_y - 0.64, bar_y + 0.64, 0.0, 0.05, SCHWARZ))   # unten
        out.append(quader(x - 0.03, x + 0.03, bar_y - 0.03, bar_y + 0.03, 0.05, 0.12, SCHWARZ))  # Lager unten
        out.append(quader(x - 0.03, x + 0.03, bar_y - 0.03, bar_y + 0.03, 1.99, 2.06, SCHWARZ))  # Lager oben
        g = x * 0.62 / 0.72
        out.append(rohr([g, bar_y, 0.12], [g, bar_y, 1.99], 0.015, METALL, 0.9))                 # Führung
    for y in (bar_y - 0.60, bar_y + 0.60):
        out.append(quader(-0.72, 0.72, y - 0.03, y + 0.03, 2.07, 2.13, SCHWARZ))

    def rel(x, y=0.0, z=0.0):
        return {'at': 'p:' + bar_pt, 'off': [x, y, z]}
    out.append(rohr(rel(-0.75), rel(0.75), 0.014, METALL, 0.9))                       # Griffteil
    for s in (-1, 1):
        out.append({'t': 'box', 'loc': [s * 0.62, 0.0, 0.0], 'scale': [0.03, 0.035, 0.06], 'color': SCHWARZ,
                    'pt': bar_pt})                                                          # Lagerbuchse
        out.append(rohr(rel(s * 0.62, 0.03, 0.03), rel(s * 0.62, 0.08, 0.04), 0.008, SCHWARZ))   # Haken nach hinten
        out.append(rohr(rel(s * 0.75), rel(s * 1.00), 0.025, METALL, 0.9))                  # Hülse
        out.append(rohr(rel(s * 0.75), rel(s * 0.77), 0.035, METALL, 0.9))                  # Bund
        for k in range(scheiben):
            xx = s * (0.80 + 0.055 * k)
            out.append({'t': 'line', 'from': rel(xx - s * 0.022), 'to': rel(xx + s * 0.022), 'r': 0.225,
                        'color': '#24272F'})
    return out


def doppelkabelzug(rolle_z, rolle_y, ziele, l0, last=4, mitte_x=0.0):
    """Doppelkabelzug (#1896, kabelzug.md): zwei Türme gegenüber, Innenkanten 300 cm auseinander (Schienen bei
    x = ±1,50 um mitte_x), Rollen auf rolle_z (oder (links, rechts)), Rollenlinie bei rolle_y; oben eine Querstrebe 230 cm hoch mit
    Klimmzugstange. ziele = (Ende links, Ende rechts), l0 = Seillängen der Ausgangslage (links, rechts)."""
    out = []
    zs = rolle_z if isinstance(rolle_z, (tuple, list)) else (rolle_z, rolle_z)
    for i, (seite, sx) in enumerate((('links', 1), ('rechts', -1))):
        rolle = (mitte_x + sx * 1.475, rolle_y, zs[i])
        out += mit_seil(kabelturm(rolle, seite, ziele[i], last=last, seil_id='seil' + 'LR'[i]), l0[i])
    out.append(quader(mitte_x - 1.50, mitte_x + 1.50, rolle_y - 0.04, rolle_y + 0.04, 2.20, 2.30, TURM))     # Querstrebe
    out.append(rohr([mitte_x - 1.20, rolle_y - 0.20, 2.25], [mitte_x + 1.20, rolle_y - 0.20, 2.25], 0.016, '#2A2E37'))
    for sx in (-1, 1):
        out.append(rohr([mitte_x + sx * 1.20, rolle_y - 0.20, 2.25], [mitte_x + sx * 1.20, rolle_y, 2.25], 0.02, TURM))
    return out


def sz_stange(pt, achse='y', scheiben=True, scheibe=(0.225, 0.05, '#2E6B45')):
    """SZ-Stange (#1916, sz-stange.md) am Pose-Punkt pt (Mitte der Griffstrecke), Achse 'x' oder 'y'. Griffstrecke 70 cm
    mit W-Kröpfung (6 cm tief in der Ebene der Stange, waagerecht), Innenbünde Ø 75 mm, Hülsen Ø 50 mm bis 60 cm;
    je Seite eine Scheibe (Radius, Dicke, Farbe), sonst 10-kg-Bumper Ø 45 cm (grün)."""
    def rel(a, q=0.0, z=0.0):
        off = [q, a, z] if achse == 'y' else [a, q, z]
        return {'at': 'p:' + pt, 'off': off}
    w = [(-0.35, 0.0), (-0.28, 0.0), (-0.15, 0.06), (-0.08, 0.0), (0.08, 0.0), (0.15, 0.06), (0.28, 0.0), (0.35, 0.0)]
    out = [rohr(rel(a0, q0), rel(a1, q1), 0.014, METALL, 0.9) for (a0, q0), (a1, q1) in zip(w, w[1:])]
    for sg in (-1, 1):
        out.append(rohr(rel(sg * 0.35), rel(sg * 0.375), 0.0375, METALL, 0.9))       # Innenbund
        out.append(rohr(rel(sg * 0.375), rel(sg * 0.60), 0.025, METALL, 0.9))       # Hülse
        if scheiben:
            r, d, c = scheibe
            out.append({'t': 'line', 'from': rel(sg * 0.38), 'to': rel(sg * (0.38 + d)), 'r': r, 'color': c})
    return out


def hantelbank(lehne, sitz=0.0, dreh=(0.0, 0.44), mitte_x=0.0, rollen=None):
    """Verstellbare Hantelbank (#1911, schraegbank.md): Rückenpolster 85 × 29 × 6 cm mit Drehpunkt am unteren Ende
    (Oberfläche bei dreh = (hinten, hoch)), steigt unter lehne Grad nach hinten (+y) an (negativ: Kopf tiefer);
    Sitzpolster 35 × 33 × 6 cm vor dem Drehpunkt, sitz Grad nach hinten ansteigend, 2 cm Spalt; Gestell aus
    Rechteckrohr, Leiterraster hinter der Lehne. rollen = (vorn, hoch): Fußhalter (zwei Polsterrollen Ø 12 cm quer)
    am Bügel."""
    import math
    y0, z0 = dreh
    x = mitte_x
    a, b = math.radians(lehne), math.radians(sitz)
    out = []
    d, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    c = (y0 + 0.01 * d[0] + 0.425 * d[0] - 0.03 * n[0], z0 + 0.425 * d[1] - 0.03 * n[1])
    out.append(kipp_quader([x, c[0], c[1]], [0.145, 0.425, 0.03], lehne, POLSTER))
    ds, ns = (math.cos(b), math.sin(b)), (-math.sin(b), math.cos(b))
    cs = (y0 - 0.01 - 0.175 * ds[0] - 0.03 * ns[0], z0 - 0.175 * ds[1] - 0.03 * ns[1])
    out.append(kipp_quader([x, cs[0], cs[1]], [0.165, 0.175, 0.03], sitz, POLSTER))
    # Gestell: Längsrohr am Boden, Stütze unter dem Drehpunkt, Stütze unter dem oberen Lehnenende, Füße
    end = (y0 + 0.85 * d[0] - 0.08 * n[0], z0 + 0.85 * d[1] - 0.08 * n[1])
    yl0, yl1 = min(y0 - 0.45, end[0]) - 0.05, max(y0 + 0.75, end[0]) + 0.05
    out.append(quader(x - 0.03, x + 0.03, yl0, yl1, 0.03, 0.10, SCHWARZ))
    out.append(quader(x - 0.03, x + 0.03, y0 - 0.03, y0 + 0.03, 0.10, z0 - 0.08, SCHWARZ))
    for yy, w in ((yl0 + 0.04, 0.28), (yl1 - 0.04, 0.25)):
        out.append(quader(x - w, x + w, yy - 0.04, yy + 0.04, 0.0, 0.06, SCHWARZ))
    lz = max(end[1] - 0.04, 0.12)
    out.append(rohr([x, end[0], 0.10], [x, end[0] - 0.02 * n[0], lz], 0.025))                 # Leiterraster-Stütze
    out.append(rohr([x, y0 + 0.30 * d[0], z0 + 0.30 * d[1] - 0.08], [x, end[0], lz], 0.02))
    if rollen:
        ry, rz = rollen
        out.append(rohr([x, y0 - 0.20, 0.10], [x, ry, rz], 0.025))                             # Bügel
        out.append(rohr([x - 0.03, ry, rz], [x + 0.03, ry, rz], 0.02))
        for sx in (-1, 1):
            out.append(rohr([x + sx * 0.03, ry, rz], [x + sx * 0.18, ry, rz], 0.06, POLSTER))
    return out


# ---------- Strongman-Geräte (#1915, strongman.md) ----------
BETON = '#7D7A73'


def atlas_stein(pt, r=0.20):
    """Atlas-Stein: Betonkugel Ø 40 cm (80 kg) am Pose-Punkt pt (Kugelmitte)."""
    return {'t': 'ball', 'r': r, 'pt': pt, 'color': BETON}


def abwurf_plattform(kante_y, hoehe=1.20, mitte_x=0.0):
    """Abwurf-Plattform 60 × 60 cm, hoehe hoch; Vorderkante kante_y m vor dem Ursprung (vorn = −y)."""
    return quader(mitte_x - 0.30, mitte_x + 0.30, -(kante_y + 0.60), -kante_y, 0.0, hoehe, '#5E5A52')


# ---------- Schlitten (#1910, schlitten.md) ----------
def schlitten(nah_y, mitte_x=0.0, scheiben=2, hinten=False):
    """hinten: Schlitten hinter dem Ursprung (nah_y m nach hinten), sonst davor. Prowler: zwei Kufen 100 cm (40 cm auseinander, vorn hochgebogen) ab nah_y m vor dem Ursprung (vorn = −y),
    zwei senkrechte Stangen Ø 38 mm, 110 cm hoch, 55 cm auseinander am fernen Ende, tiefe Griffe auf 50 cm,
    Scheibenhorn mittig mit scheiben × 20 kg, Zugöse am nahen Ende (Punkt schlitten_oese)."""
    y0, y1 = -nah_y, -(nah_y + 1.0)
    out = []
    for sx in (-1, 1):
        x = mitte_x + sx * 0.20
        out.append(rohr([x, y0 + 0.06, 0.10], [x, y0, 0.02], 0.02, SCHWARZ))           # hochgebogen
        out.append(rohr([x, y0, 0.02], [x, y1, 0.02], 0.02, SCHWARZ))                    # Kufe
        out.append(rohr([x, y1, 0.02], [x, y1 - 0.06, 0.10], 0.02, SCHWARZ))
        px = mitte_x + sx * 0.275
        out.append(rohr([px, y1 + 0.08, 0.04], [px, y1 + 0.08, 1.10], 0.019, SCHWARZ))   # hohe Stange
        out.append(rohr([px, y1 + 0.08, 0.50], [px, y1 + 0.24, 0.50], 0.017, SCHWARZ))   # tiefer Griff
    out.append(quader(mitte_x - 0.28, mitte_x + 0.28, y1 + 0.02, y0 - 0.02, 0.03, 0.08, SCHWARZ))   # Plattform
    ym = (y0 + y1) / 2
    out.append(rohr([mitte_x, ym, 0.08], [mitte_x, ym, 0.43], 0.025, METALL, 0.9))                  # Scheibenhorn
    for k in range(scheiben):
        z = 0.10 + 0.05 * k
        out.append({'t': 'line', 'from': [mitte_x, ym, z], 'to': [mitte_x, ym, z + 0.04], 'r': 0.225,
                    'color': '#24272F'})
    out.append(rohr([mitte_x, y0 + 0.01, 0.10], [mitte_x, y0 + 0.05, 0.10], 0.02, SCHWARZ))        # Zugöse
    return [_spiegel_y(o) for o in out] if hinten else out


def _spiegel_y(o):
    o = dict(o)
    for k in ('loc', 'from', 'to'):
        if isinstance(o.get(k), list):
            o[k] = [o[k][0], -o[k][1], o[k][2]]
    return o


def schlitten_oese(nah_y, mitte_x=0.0, hinten=False):
    return [mitte_x, (nah_y - 0.05) if hinten else (-nah_y + 0.05), 0.10]


# ---------- Bauchroller (baelle-rollen.md) ----------
def bauchroller(pt):
    """Rad Ø 18 cm, 6 cm breit, Achse quer (x) am Pose-Punkt pt (Radmitte); Griffe je 13 cm beidseits, Ø 3 cm."""
    def at(x):
        return {'at': 'p:' + pt, 'off': [x, 0.0, 0.0]}
    return [{'t': 'line', 'from': at(-0.03), 'to': at(0.03), 'r': 0.09, 'color': '#2A2E37'},
            {'t': 'line', 'from': at(-0.012), 'to': at(0.012), 'r': 0.093, 'color': '#C0392B'},
            {'t': 'line', 'from': at(-0.16), 'to': at(-0.03), 'r': 0.015, 'color': '#1A1C22'},
            {'t': 'line', 'from': at(0.03), 'to': at(0.16), 'r': 0.015, 'color': '#1A1C22'}]


def bosu(x, y, hoehe=0.25, d=0.63):
    """Bosu-Ball (baelle-rollen.md, #1884): Kuppe Ø 63 cm, 25 cm hoch (mit Platte), blau-grau gummiert, auf einer
    schwarzen Kunststoffplatte 3 cm; Plattenseite unten."""
    r0, h = d / 2, hoehe - 0.03
    R = (r0 * r0 + h * h) / (2 * h)
    return [{'t': 'line', 'from': [x, y, 0.0], 'to': [x, y, 0.03], 'r': r0, 'color': '#1A1C22'},
            {'t': 'ball', 'loc': [x, y, hoehe - R], 'r': R, 'color': '#4A5A72'}]


def boxsack(anker, pt='BAG'):
    """Boxsack (kleingeraete.md, #1899): Zylinder Ø 35 cm, 120 cm lang, Leder schwarz, mit oberem Ring; hängt an einer
    Kette vom Deckenhaken anker (fest) zum oberen Ende (Pose-Punkt <pt>a), unteres Ende <pt>b; Deckenplatte am Haken."""
    x, y, z = anker
    return [quader(x - 0.10, x + 0.10, y - 0.10, y + 0.10, z, z + 0.03, SCHWARZ),
            {'t': 'line', 'from': [x, y, z], 'to': 'p:%sc' % pt, 'r': 0.008, 'color': '#8C93A0', 'metal': 0.9},
            rohr('p:%sc' % pt, 'p:%sa' % pt, 0.03, '#3A3F4A', 0.6),
            rohr('p:%sa' % pt, 'p:%sb' % pt, 0.175, '#1C1A1A')]


# ---------- Langhantel (langhantel.md) ----------
def langhantel(pt, achse='x', scheibe=(0.115, 0.02, '#24272F'), innen=0.69):
    """Olympiastange am Pose-Punkt pt (Stangenmitte): Griffstange Ø 28 mm, 131 cm zwischen den Innenbünden
    (Ø 75 mm, 3 cm), Hülsen Ø 50 mm, 41,5 cm; je Seite eine Scheibe (Radius, Dicke, Farbe) innen an der Hülse."""
    def rel(a):
        return {'at': 'p:' + pt, 'off': [a, 0.0, 0.0] if achse == 'x' else [0.0, a, 0.0]}
    out = [rohr(rel(-0.655), rel(0.655), 0.014, METALL, 0.9)]
    for sg in (-1, 1):
        out.append(rohr(rel(sg * 0.655), rel(sg * 0.685), 0.0375, METALL, 0.9))
        out.append(rohr(rel(sg * 0.685), rel(sg * 1.10), 0.025, METALL, 0.9))
        if scheibe:
            r, d, c = scheibe
            out.append({'t': 'line', 'from': rel(sg * innen), 'to': rel(sg * (innen + d)), 'r': r, 'color': c})
    return out


def landmine(pivot, pt='LM', scheibe=(0.115, 0.02, '#24272F')):
    """Landmine (kleingeraete.md): Bodenplatte 30 × 30 cm, Drehgelenk 5 cm über dem Boden, Aufnahmehülse Ø 7 cm, 30 cm
    lang, in der die Langhantel steckt. Die Stange folgt den Pose-Punkten <pt>0 (Drehpunkt) bis <pt>8 (Ende): Hülse,
    Innenbund, Griffstange, äußerer Bund, Hülse mit einer Scheibe (Radius, Dicke, Farbe)."""
    def q(k):
        return 'p:%s%d' % (pt, k)
    x, y, z = pivot
    return [
        quader(x - 0.15, x + 0.15, y - 0.15, y + 0.15, 0.0, 0.015, SCHWARZ),
        quader(x - 0.04, x + 0.04, y - 0.04, y + 0.04, 0.015, z - 0.02, '#2B2F38'),
        {'t': 'line', 'from': [x - 0.045, y, z], 'to': [x + 0.045, y, z], 'r': 0.03, 'color': '#3A3F4A', 'metal': 0.6},
        rohr(q(0), q(1), 0.035, SCHWARZ, 0.3),
        rohr(q(0), q(2), 0.025, METALL, 0.9),
        rohr(q(2), q(3), 0.0375, METALL, 0.9),
        rohr(q(3), q(4), 0.014, METALL, 0.9),
        rohr(q(4), q(5), 0.0375, METALL, 0.9),
        rohr(q(5), q(8), 0.025, METALL, 0.9),
        {'t': 'line', 'from': q(6), 'to': q(7), 'r': scheibe[0], 'color': scheibe[2]}]


def stuetzgriffe(x, y, z=0.06, breit=0.12):
    """Niedrige Stützgriffe (Liegestützgriffe) bei x = ±x, Mitte y (intern): Griffrohr Ø 3 cm quer bei Höhe z,
    zwei Füße 4 × 14 cm."""
    out = []
    for sx in (-1, 1):
        cx = sx * x
        out.append(rohr([cx - breit / 2, y, z], [cx + breit / 2, y, z], 0.015, SCHWARZ))
        for e in (-1, 1):
            fx = cx + e * breit / 2
            out.append(quader(fx - 0.01, fx + 0.01, y - 0.07, y + 0.07, 0.0, 0.015, SCHWARZ))
            out.append(rohr([fx, y - 0.05, 0.01], [fx, y, z], 0.012, SCHWARZ))
            out.append(rohr([fx, y + 0.05, 0.01], [fx, y, z], 0.012, SCHWARZ))
    return out


def parallettes(x, y, oben=0.30, lang=0.50):
    """Niedrige Parallettes bei x = ±x, Mitte y (intern), längs y: Holm Ø 3,5 cm mit Oberkante oben, je zwei
    schräge Beine auf Fußrohren (40 cm quer), schwarz gummiert."""
    out = []
    zc = oben - 0.0175
    for sx in (-1, 1):
        cx = sx * x
        out.append(rohr([cx, y - lang / 2, zc], [cx, y + lang / 2, zc], 0.0175, SCHWARZ))
        for e in (-1, 1):
            fy = y + e * (lang / 2 - 0.04)
            out.append(rohr([cx - 0.20, fy, 0.015], [cx + 0.20, fy, 0.015], 0.015, SCHWARZ))
            out.append(rohr([cx - 0.12, fy, 0.015], [cx, fy, zc], 0.015, SCHWARZ))
            out.append(rohr([cx + 0.12, fy, 0.015], [cx, fy, zc], 0.015, SCHWARZ))
    return out


def schlingentrainer(anker, seiten='LR', stange=1.2):
    """Schlingentrainer (#1909): Ankerschlaufe an einer Stange (quer, Länge stange, 0 = ohne) bei anker (intern),
    je Hand ein Gurt (3,8 cm, schwarz) gerade gespannt vom Anker zum Griff und ein Griffrohr 13 cm, Ø 32 mm, gummiert,
    in der Faust (Achse der Hand)."""
    from lib import _skeleton
    ax_, ay, az = anker
    out = []
    if stange:
        out.append(rohr([ax_ - stange / 2, ay, az + 0.03], [ax_ + stange / 2, ay, az + 0.03], 0.016, METALL, 0.8))
        out.append(rohr([ax_, ay, az + 0.03], [ax_, ay, az - 0.05], 0.012, SCHWARZ))
    for side in seiten:
        sk = _skeleton()['hand' + side]
        h = [sk['m'][i][3] for i in range(3)]
        g = [h[i] + 0.45 * (sk['tail'][i] - h[i]) for i in range(3)]
        a = [sk['m'][i][0] for i in range(3)]
        end = lambda d: {'at': 'hand' + side, 'rest': [round(g[i] + d * a[i], 4) for i in range(3)]}
        out.append(rohr([ax_, ay, az - 0.05], end(0.0), 0.012, SCHWARZ))
        out.append(rohr(end(-0.065), end(0.065), 0.016, '#1C1F26'))
    return out


def turnringe(anker, seiten='LR', r_innen=0.09, quer=0.014, n=64):
    """Turnringe (schlingentrainer.md, #1909): je Hand ein Holzring Ø innen 18 cm, Querschnitt 2,8 cm, in der Faust
    (die Hand greift von innen um den unteren Teil, das Handgelenk liegt im Ring; Ebene aus Griffachse und Längsachse
    der Hand) und ein Gurt 3,8 cm gerade gespannt vom Anker anker[seite] zum oberen Rand des Rings."""
    import math
    from lib import _skeleton
    out = []
    r = r_innen + quer
    for side in seiten:
        sk = _skeleton()['hand' + side]
        h = [sk['m'][i][3] for i in range(3)]
        lv = [sk['tail'][i] - h[i] for i in range(3)]
        ln = math.sqrt(sum(c * c for c in lv))
        lu = [c / ln for c in lv]
        g = [h[i] + 0.45 * lv[i] for i in range(3)]
        a = [sk['m'][i][0] for i in range(3)]
        c = [g[i] - r * lu[i] for i in range(3)]
        at = lambda q: {'at': 'hand' + side, 'rest': [round(v, 4) for v in q]}
        pts = [[c[i] + r * (math.sin(2 * math.pi * k / n) * a[i] + math.cos(2 * math.pi * k / n) * lu[i])
                for i in range(3)] for k in range(n + 1)]
        for k in range(n):
            out.append(rohr(at(pts[k]), at(pts[k + 1]), quer, HOLZ))
        top = [c[i] - r * lu[i] for i in range(3)]
        out.append(dict(rohr(list(anker[side]), at(top), 0.012, SCHWARZ), frei=True))
    return out


# ---------- Kasten (Plyo-Box, kasten.md, #1897): Holzbox 3-in-1 76 × 61 × 51 cm ----------
HOLZ = '#C8A577'
HOLZ_KANTE = '#9C7B50'


def kasten(cx, y0, hoehe=0.51, breit=0.76, tief=0.61):
    """Holzbox (Sperrholz hell) mit der Vorderkante bei y0 (intern, nach vorn = −y), Mitte cx; je Kipplage 51, 61 oder
    76 cm hoch. Kanten gefast (dunklere Leisten), Grifflöcher 15 × 4 cm in beiden Seitenwänden."""
    x0, x1, y1 = cx - breit / 2, cx + breit / 2, y0 - tief
    out = [quader(x0, x1, y1, y0, 0.0, hoehe, HOLZ)]
    e = 0.006
    for (a, b) in (([x0, y0, hoehe], [x1, y0, hoehe]), ([x0, y1, hoehe], [x1, y1, hoehe]),
                   ([x0, y0, hoehe], [x0, y1, hoehe]), ([x1, y0, hoehe], [x1, y1, hoehe]),
                   ([x0, y0, 0.0], [x0, y0, hoehe]), ([x1, y0, 0.0], [x1, y0, hoehe]),
                   ([x0, y1, 0.0], [x0, y1, hoehe]), ([x1, y1, 0.0], [x1, y1, hoehe])):
        out.append(rohr(a, b, e, HOLZ_KANTE))
    ym = (y0 + y1) / 2
    for x in (x0, x1):
        out.append(quader(x - 0.003, x + 0.003, ym - 0.075, ym + 0.075, hoehe - 0.12, hoehe - 0.08, '#2A2118'))
    return out


def schaumbox(cx, y0, hoehe=0.30, breit=0.60, tief=0.75):
    """Schaumstoffbox, ein Segment (#1897): 60 × 75 cm, hoehe hoch; Seiten schwarz mit roter Mittelnaht, Oberseite
    rot; y0 ist die hintere Kante (intern, nach vorn = −y)."""
    x0, x1, y1 = cx - breit / 2, cx + breit / 2, y0 - tief
    out = [quader(x0, x1, y1, y0, 0.0, hoehe - 0.012, '#1E2026'),
           quader(x0 + 0.004, x1 - 0.004, y1 + 0.004, y0 - 0.004, hoehe - 0.012, hoehe, '#B3262E')]
    zm = hoehe / 2
    out.append(quader(x0 - 0.002, x1 + 0.002, y1 - 0.002, y0 + 0.002, zm - 0.006, zm + 0.006, '#8E1F26'))
    return out


def stepper(cx, y0, hoehe=0.15, breit=0.60, tief=0.40):
    """Stepper-Plattform: Trittfläche mit schwarzer Gummiauflage (3 cm), darunter zwei graue Füße über die ganze
    Breite; y0 ist die hintere Kante (intern, nach vorn = −y), die Fläche reicht tief nach vorn."""
    y1 = y0 - tief
    out = [quader(cx - breit / 2, cx + breit / 2, y1, y0, hoehe - 0.03, hoehe, '#1E2026')]
    for yy in (y0 - 0.06, y1 + 0.06):
        out.append(quader(cx - breit / 2 + 0.02, cx + breit / 2 - 0.02, yy - 0.05, yy + 0.05, 0.0, hoehe - 0.03, '#5A5F6B'))
    return out


# ---------- Power Rack (rack.md, #1906) ----------
def rack(cx, y0, haken=1.37, ablage=0.85):
    """Power Rack, schwarz: vier Pfosten 7,5 × 7,5 cm, 230 cm hoch, innen 120 cm breit und 110 cm tief; y0 ist die
    vordere Pfostenreihe (mit den J-Haken, intern, zur Figur hin), das Rack reicht nach +y. J-Haken haken hoch (10 cm
    nach innen), Sicherheitsablagen ablage hoch über die ganze Tiefe, Klimmzugstange vorn oben in 225 cm."""
    t, w, d = 0.075, 0.60, 1.10
    xs = [cx - w - t / 2, cx + w + t / 2]
    ys = [y0, y0 + d + t]
    out = []
    for x in xs:
        for y in ys:
            out.append(quader(x - t / 2, x + t / 2, y - t / 2, y + t / 2, 0.0, 2.30, SCHWARZ))
            out.append(quader(x - 0.05, x + 0.05, y - 0.05, y + 0.05, 0.0, 0.012, SCHWARZ))      # Fußplatte
        out.append(rohr([x, ys[0], 2.28], [x, ys[1], 2.28], 0.03))                                # oben längs
        out.append(rohr([x - (t / 2 + 0.02 if x > cx else -(t / 2 + 0.02)), ys[0] - 0.02, ablage],
                        [x - (t / 2 + 0.02 if x > cx else -(t / 2 + 0.02)), ys[1] + 0.02, ablage], 0.02))  # Ablage
        sx = -1 if x > cx else 1                                                                  # nach innen
        hx0, hx1 = x + sx * t / 2, x + sx * (t / 2 + 0.10)
        out.append(quader(min(hx0, hx1), max(hx0, hx1), y0 - 0.035, y0 + 0.035, haken - 0.03, haken, SCHWARZ))
        out.append(quader(min(hx0, hx1) if sx > 0 else hx1, (hx1 if sx > 0 else hx1 + 0.015), y0 - 0.035, y0 + 0.035,
                          haken, haken + 0.05, SCHWARZ))                                          # Haken vorn hoch
    out.append(rohr([xs[0], ys[0], 2.25], [xs[1], ys[0], 2.25], 0.016, METALL, 0.6))              # Klimmzugstange
    out.append(rohr([xs[0], ys[1], 2.28], [xs[1], ys[1], 2.28], 0.03))                            # oben hinten quer
    return out


def rack_band_oben(pt='BB', x=0.6375, y=-0.06, oben=2.28, farbe='#16181D', breit=0.03):
    """Loop-Band (band.md, stark, schwarz) je Seite um den oberen Längsholm des Racks (oben hoch, über dem Pfosten
    x) und senkrecht hinunter um die Hülse der Langhantel am Pose-Punkt pt; Schlaufe aus zwei Strängen."""
    out = []
    for sx in (-1, 1):
        for dy in (-breit / 2, breit / 2):
            out.append(rohr([sx * x, y + dy, oben + 0.035], {'at': 'p:' + pt, 'off': [sx * x, dy, -0.022]}, 0.007,
                            farbe))
        out.append(rohr([sx * x - 0.04, y, oben + 0.035], [sx * x + 0.04, y, oben + 0.035], 0.008, farbe))
    return out


# ---------- Kleingeräte (kleingeraete.md, #1899) ----------
def huetchen(x, y, hoehe=0.23, r=0.075, color='#F07A1A'):
    """Hütchen: Kegel 23 cm hoch, Ø unten 15 cm, orange, auf einem flachen Fuß; aus gestapelten Scheiben."""
    out = [quader(x - r - 0.02, x + r + 0.02, y - r - 0.02, y + r + 0.02, 0.0, 0.008, color)]
    n = 8
    for k in range(n):
        z0, z1 = 0.008 + (hoehe - 0.008) * k / n, 0.008 + (hoehe - 0.008) * (k + 1) / n
        rr = r * (1.0 - (k + 0.5) / n) + 0.006
        out.append(rohr([x, y, z0], [x, y, z1], rr, color))
    return out


# ---------- Laufband (cardiogeraete.md, #1890) ----------
def laufband(y_front, hoehe=0.20, laenge=1.50, breit=0.50, steigung=0.0):
    """Laufband: Lauffläche laenge × breit, Oberkante hoehe, Gummiband schwarz mit Seitenleisten 10 cm (grau);
    y_front = Vorderkante der Lauffläche (intern, vorn = −y), Fläche reicht nach +y. Motorhaube vorn, zwei Säulen zur
    Konsole (140 cm), Handläufe seitlich 100 cm hoch. steigung (Grad): das hintere Ende bleibt auf hoehe, das vordere
    hebt sich (Motorhaube, Säulen, Konsole und Handläufe gehen mit)."""
    if steigung:
        return _laufband_schraeg(y_front, hoehe, laenge, breit, steigung)
    y1 = y_front + laenge
    w = breit / 2
    out = [quader(-w - 0.12, w + 0.12, y_front - 0.02, y1 + 0.03, 0.03, hoehe - 0.03, '#2B2E36'),      # Rahmen
           quader(-w, w, y_front, y1, hoehe - 0.03, hoehe, '#111317'),                              # Band
           quader(-w - 0.10, -w, y_front, y1, hoehe - 0.03, hoehe + 0.01, '#6B707B'),              # Leisten
           quader(w, w + 0.10, y_front, y1, hoehe - 0.03, hoehe + 0.01, '#6B707B'),
           quader(-w - 0.12, w + 0.12, y_front - 0.30, y_front, 0.0, hoehe + 0.12, '#2B2E36')]     # Motorhaube
    for sx in (-1, 1):
        x = sx * (w + 0.06)
        out.append(rohr([x, y_front - 0.15, hoehe + 0.10], [x, y_front - 0.10, 1.30], 0.03, '#3A3E48'))   # Säule
        out.append(rohr([x, y_front - 0.10, 1.00], [x, y_front + 0.45, 1.00], 0.018, '#9AA0AB', 0.6))     # Handlauf
        out.append(rohr([x, y_front + 0.45, 1.00], [x, y_front + 0.45, 0.94], 0.018, '#9AA0AB', 0.6))
    out.append(kipp_quader([0.0, y_front - 0.10, 1.36], [w + 0.10, 0.12, 0.05], 35, '#1E2128'))           # Konsole
    out.append(quader(-0.20, 0.20, y_front - 0.03, y_front + 0.0, 1.30, 1.42, '#0F7FA8'))
    return out


def _laufband_schraeg(y_front, hoehe, laenge, breit, steigung):
    t, c = math.tan(math.radians(steigung)), math.cos(math.radians(steigung))
    y1 = y_front + laenge
    w = breit / 2
    rise = laenge * t
    ym = y_front + laenge / 2

    def plate(x0, x1, z0, z1, color):
        zc = (z0 + z1) / 2 + (y1 - ym) * t
        return kipp_quader([(x0 + x1) / 2, ym, zc], [(x1 - x0) / 2, laenge / 2 / c, (z1 - z0) / 2], -steigung, color)
    out = [plate(-w - 0.12, w + 0.12, 0.03, hoehe - 0.03, '#2B2E36'),                              # Rahmen
           plate(-w, w, hoehe - 0.03, hoehe, '#111317'),                                           # Band
           plate(-w - 0.10, -w, hoehe - 0.03, hoehe + 0.01, '#6B707B'),                            # Leisten
           plate(w, w + 0.10, hoehe - 0.03, hoehe + 0.01, '#6B707B'),
           quader(-w - 0.12, w + 0.12, y_front - 0.30, y_front, 0.0, hoehe + 0.12 + rise, '#2B2E36'),   # Motorhaube
           quader(-w - 0.12, w + 0.12, y1 - 0.06, y1 + 0.03, 0.0, 0.03, '#2B2E36')]                # Fuß hinten
    for sx in (-1, 1):
        x = sx * (w + 0.06)
        out.append(rohr([x, y_front - 0.15, hoehe + 0.10 + rise], [x, y_front - 0.10, 1.30 + rise], 0.03, '#3A3E48'))
        out.append(rohr([x, y_front - 0.10, 1.00 + rise], [x, y_front + 0.45, 1.00 + rise - 0.55 * t], 0.018,
                        '#9AA0AB', 0.6))
        out.append(rohr([x, y_front + 0.45, 1.00 + rise - 0.55 * t], [x, y_front + 0.45, 0.94 + rise - 0.55 * t],
                        0.018, '#9AA0AB', 0.6))
    out.append(kipp_quader([0.0, y_front - 0.10, 1.36 + rise], [w + 0.10, 0.12, 0.05], 35, '#1E2128'))   # Konsole
    out.append(quader(-0.20, 0.20, y_front - 0.03, y_front + 0.0, 1.30 + rise, 1.42 + rise, '#0F7FA8'))
    return out


def springseil(pt='JR', n=24, griff='JH'):
    """Springseil (seile.md, #1913): Seil Ø 3 mm (als 8 mm dicke Linie, damit es im Bild sichtbar bleibt) über die
    Pose-Punkte <pt>0 … <pt>n (vom linken zum rechten Griff), Griffe 15 cm, Ø 2,5 cm zwischen <griff>L0/1 bzw. R0/1
    (Seilaustritt am Punkt 1)."""
    out = [rohr('p:%s%d' % (pt, k), 'p:%s%d' % (pt, k + 1), 0.004, '#8A909B') for k in range(n)]
    out += [{'t': 'ball', 'r': 0.004, 'pt': '%s%d' % (pt, k), 'color': '#8A909B'} for k in range(1, n)]
    for sd in 'LR':
        out.append(rohr('p:%s%s0' % (griff, sd), 'p:%s%s1' % (griff, sd), 0.0125, '#0F7FA8'))
    return out


# ---------- Rückenstrecker, Roman Chair 90° (rueckenstrecker.md, #1908) ----------
def roman_chair(kante_x, rollen, mitte_y=0.0, oben=0.90):
    """Roman Chair waagerecht: Hüftpolster 40 cm lang (von kante_x nach +x) × 35 cm breit, Oberkante oben;
    Fersenrollen Ø 10 cm, 24 cm breit, Achse quer (y), Mitten rollen = [(x, z), …] an einem Pfosten 6 cm weiter +x;
    Gestell schwarz: Längsholm 30 cm hoch vom Polster zum Rollenpfosten, T-Füße 60 cm breit."""
    y = mitte_y
    out = [quader(kante_x, kante_x + 0.40, y - 0.175, y + 0.175, oben - 0.08, oben, POLSTER),
           quader(kante_x + 0.02, kante_x + 0.38, y - 0.12, y + 0.12, oben - 0.11, oben - 0.08, SCHWARZ)]
    px = kante_x + 0.20
    rx = max(x for x, _ in rollen) + 0.06
    top = max(z for _, z in rollen)
    out.append(rohr([px, y, 0.04], [px, y, oben - 0.11], 0.035))                         # Pfosten unter dem Polster
    out.append(rohr([rx, y + 0.16, 0.04], [rx, y + 0.16, top + 0.06], 0.03))             # Rollenpfosten (hinten)
    out.append(rohr([px, y, 0.30], [rx, y, 0.30], 0.035))                                # Längsholm
    out.append(rohr([rx, y, 0.30], [rx, y + 0.16, 0.30], 0.03))
    for xx in (px, rx):
        out.append(quader(xx - 0.03, xx + 0.03, y - 0.30, y + 0.30, 0.0, 0.05, SCHWARZ))   # T-Füße
    for x, z in rollen:                                                                  # Fersenrollen am Arm
        out.append(rohr([rx, y + 0.16, z], [x, y + 0.16, z], 0.015))
        out.append(rohr([x, y + 0.12, z], [x, y + 0.20, z], 0.012, METALL, 0.6))
        out.append(rohr([x, y - 0.12, z], [x, y + 0.12, z], 0.05, POLSTER))
    return out


# ---------- Klimmzugstange (klimmzugstange.md, #1900) ----------
def klimmzugstange(y, oben=2.25, mitte_x=0.0, breit=1.20):
    """Schwarze Stange Ø 32 mm, 120 cm breit, Oberkante oben (225 cm); schlanke Ständer 70 cm neben der Mitte mit
    Fußplatten."""
    z = oben - 0.016
    x = mitte_x
    out = [rohr([x - breit / 2, y, z], [x + breit / 2, y, z], 0.016, SCHWARZ, 0.3)]
    for sx in (-1, 1):
        out.append(rohr([x + sx * 0.70, y, 0.03], [x + sx * 0.70, y, z + 0.05], 0.03, SCHWARZ))
        out.append(rohr([x + sx * (breit / 2 - 0.02), y, z], [x + sx * 0.70, y, z], 0.02, SCHWARZ))
        out.append(quader(x + sx * 0.70 - 0.05, x + sx * 0.70 + 0.05, y - 0.30, y + 0.30, 0.0, 0.03, SCHWARZ))
    return out


# ---------- Air Bike (cardiogeraete.md, #1890) ----------
def _ring_yz(cx, cy, cz, r, tube, n, color):
    """Ring in der Ebene x = cx (Achse quer) aus n kurzen Rohren."""
    import math
    out = []
    for k in range(n):
        a0, a1 = 2 * math.pi * (k - 0.3) / n, 2 * math.pi * (k + 1.3) / n
        out.append(rohr([cx, cy + r * math.cos(a0), cz + r * math.sin(a0)],
                        [cx, cy + r * math.cos(a1), cz + r * math.sin(a1)], tube, color))
    return out


def air_bike(bb, sattel, drehpunkt, luefter, r_luefter=0.325):
    """Air Bike wie ein Fahrradergometer: Tretlager bb = (y, z), Sattel 26 × 16 cm mit Oberseite bei sattel = (y, z)
    (Mitte der Sitzfläche), Lüfterrad Ø 65 cm mit Gitter vorn (Mitte luefter = (y, z), Achse quer), Drehpunkte der
    Armhebel bei drehpunkt = (y, z) außen am Rahmen. Bewegte Teile (Kurbeln, Pedale, Hebel, Lüfterflügel) kommen aus
    den Pose-Punkten der Bewegung (air_bike_teile)."""
    by, bz = bb
    sy, sz = sattel
    py, pz = drehpunkt
    fy, fz = luefter
    dunkel, grau = '#1B1E24', '#3A3E48'
    out = [quader(-0.30, 0.30, sy + 0.30, sy + 0.37, 0.0, 0.06, dunkel),                    # hinterer Standfuß
           quader(-0.30, 0.30, fy - 0.10, fy - 0.03, 0.0, 0.06, dunkel),                    # vorderer Standfuß
           rohr([0.0, sy + 0.33, 0.07], [0.0, fy - 0.06, 0.07], 0.035, dunkel),              # Bodenholm
           rohr([0.0, sy + 0.12, 0.07], [0.0, sy + 0.02, sz - 0.12], 0.035, grau),          # Sattelstütze
           rohr([0.0, sy + 0.08, 0.40], [0.0, by, bz], 0.035, grau),                        # zum Tretlager
           rohr([0.0, by, bz], [0.0, fy, fz], 0.045, dunkel),                               # Kettenkasten
           rohr([-0.07, by, bz], [0.07, by, bz], 0.045, dunkel),                            # Tretlager
           rohr([0.0, fy, 0.07], [0.0, fy, fz], 0.035, dunkel),                             # Lüfterstütze
           rohr([0.0, fy + 0.10, fz + r_luefter - 0.02], [0.0, py, pz + 0.55], 0.04, grau),  # Säule zur Konsole
           rohr([-0.26, py, pz], [0.26, py, pz], 0.025, grau),                              # Querachse der Hebel
           rohr([0.0, py, pz], [0.0, py - 0.10, pz - 0.05], 0.03, grau),
           kipp_quader([0.0, py - 0.02, pz + 0.62], [0.12, 0.09, 0.03], -30, '#1E2128'),     # Konsole
           # Sattel: hinten 16 cm breit, Nase 8 cm breit, 26 cm lang
           quader(-0.08, 0.08, sy - 0.01, sy + 0.13, sz - 0.06, sz, '#20232A'),
           quader(-0.04, 0.04, sy - 0.13, sy - 0.01, sz - 0.055, sz - 0.005, '#20232A'),
           rohr([-0.11, fy, fz], [0.11, fy, fz], 0.04, METALL, 0.6)]                       # Nabe
    for sx in (-1, 1):                                                                     # Gitterkorb
        out += _ring_yz(sx * 0.11, fy, fz, r_luefter, 0.018, 96, '#2A2E37')
    for k in range(12):
        import math
        a = 2 * math.pi * k / 12
        yy, zz = fy + r_luefter * math.cos(a), fz + r_luefter * math.sin(a)
        out.append(rohr([-0.11, yy, zz], [0.11, yy, zz], 0.008, '#2A2E37'))
    return out


# ---------- Fahrradergometer aufrecht (cardiogeraete.md, #1890) ----------
def ergometer(bb, sattel, lenker, breit=0.46):
    """Aufrechtes Fahrradergometer: Tretlager bb = (y, z), Sattel 26 × 16 cm mit Oberseite bei sattel = (y, z),
    Lenker quer (Rohr breit) bei lenker = (y, z); Schwungrad vorn in einer Verkleidung. Kurbeln und Pedale aus den
    Pose-Punkten der Bewegung."""
    by, bz = bb
    sy, sz = sattel
    ly, lz = lenker
    dunkel, grau, hell = '#1B1E24', '#3A3E48', '#2B2E36'
    return [quader(-0.28, 0.28, sy + 0.25, sy + 0.32, 0.0, 0.06, dunkel),                   # hinterer Standfuß
            quader(-0.28, 0.28, by - 0.60, by - 0.53, 0.0, 0.06, dunkel),                   # vorderer Standfuß
            rohr([0.0, sy + 0.28, 0.07], [0.0, by - 0.56, 0.07], 0.035, dunkel),             # Bodenholm
            rohr([0.0, sy + 0.10, 0.07], [0.0, sy + 0.02, sz - 0.12], 0.035, grau),         # Sattelstütze
            rohr([0.0, sy + 0.06, 0.35], [0.0, by, bz], 0.035, grau),
            # Verkleidung des Schwungrads: Halbschale vor dem Tretlager
            quader(-0.06, 0.06, by - 0.56, by - 0.24, 0.10, 0.60, hell),
            kipp_quader([0.0, by - 0.40, 0.62], [0.06, 0.17, 0.04], -20, hell),
            rohr([0.0, by - 0.24, 0.30], [0.0, by, bz], 0.035, grau),                        # Tretlager zur Verkleidung
            rohr([-0.07, by, bz], [0.07, by, bz], 0.045, dunkel),                           # Tretlager
            rohr([0.0, by - 0.36, 0.62], [0.0, ly + 0.02, lz - 0.08], 0.035, grau),         # Lenkersäule
            rohr([0.0, ly + 0.02, lz - 0.08], [0.0, ly, lz], 0.03, grau),
            rohr([-breit / 2, ly, lz], [breit / 2, ly, lz], 0.016, grau),                   # Lenker
            rohr([-breit / 2 - 0.10, ly, lz], [-breit / 2, ly, lz], 0.02, '#15171C'),       # Griffe
            rohr([breit / 2, ly, lz], [breit / 2 + 0.10, ly, lz], 0.02, '#15171C'),
            kipp_quader([0.0, ly + 0.02, lz + 0.10], [0.10, 0.07, 0.02], -35, '#1E2128'),    # Konsole
            quader(-0.08, 0.08, sy - 0.01, sy + 0.13, sz - 0.06, sz, '#20232A'),            # Sattel
            quader(-0.04, 0.04, sy - 0.13, sy - 0.01, sz - 0.055, sz - 0.005, '#20232A')]


# ---------- Liegeergometer (cardiogeraete.md, #1890) ----------
def liegeergometer(sitz, lehne, bb, griff_y, breit=0.50):
    """Liegeergometer: Schalensitz 46 × 42 cm mit Oberseite bei sitz = (y, z), Lehne lehne Grad zurück (60 cm lang),
    Tretlager bb = (y, z) in einer Verkleidung vorn mit Schwungrad; Griffe seitlich am Sitz bei griff_y (Bügel 50 cm
    auseinander). Kurbeln und Pedale aus den Pose-Punkten der Bewegung."""
    sy, sz = sitz
    by, bz = bb
    a = math.radians(lehne)
    dunkel, grau, hell = '#1B1E24', '#3A3E48', '#2B2E36'
    lm = [0.0, sy + 0.21 + 0.30 * math.sin(a) + 0.04 * math.cos(a), sz + 0.03 + 0.30 * math.cos(a) - 0.04 * math.sin(a)]
    out = [quader(-0.30, 0.30, sy + 0.30, sy + 0.37, 0.0, 0.06, dunkel),                   # hinterer Standfuß
           quader(-0.30, 0.30, by - 0.22, by - 0.15, 0.0, 0.06, dunkel),                   # vorderer Standfuß
           rohr([0.0, sy + 0.33, 0.08], [0.0, by - 0.18, 0.08], 0.04, dunkel),             # Längsholm
           rohr([0.0, sy, 0.08], [0.0, sy, sz - 0.06], 0.04, grau),                        # Sitzstütze
           rohr([0.0, sy + 0.25, 0.08], [0.0, lm[1] + 0.04, lm[2] - 0.20], 0.03, grau),     # Lehnenstütze
           quader(-0.23, 0.23, sy - 0.21, sy + 0.21, sz - 0.07, sz, '#20232A'),            # Sitzschale
           kipp_quader(lm, [0.23, 0.035, 0.30], lehne, '#20232A'),                         # Lehne
           rohr([0.0, sy - 0.15, 0.08], [0.0, by + 0.20, bz - 0.12], 0.04, grau),           # Rahmen nach vorn
           quader(-0.06, 0.06, by - 0.25, by + 0.18, 0.06, bz + 0.15, hell),               # Verkleidung Schwungrad
           kipp_quader([0.0, by - 0.05, bz + 0.40], [0.04, 0.04, 0.25], 15, grau),          # Konsolensäule
           kipp_quader([0.0, by - 0.10, bz + 0.68], [0.14, 0.08, 0.02], 40, '#1E2128'),     # Konsole
           rohr([-0.07, by, bz], [0.07, by, bz], 0.045, dunkel)]                          # Tretlager
    for sx in (-1, 1):
        x = sx * breit / 2
        out += [rohr([sx * 0.20, griff_y + 0.10, sz - 0.05], [x, griff_y + 0.10, sz - 0.05], 0.018, grau),
                rohr([x, griff_y + 0.10, sz - 0.05], [x, griff_y - 0.06, sz - 0.05], 0.022, '#15171C')]
    return out


# ---------- Rudergerät (cardiogeraete.md, #1890) ----------
def rudergeraet(fuss_y, hinten_y, sitz_z=0.35, rad=(-0.95, 0.52), sitz_pt='SEAT', griff='HD'):
    """Rudergerät: Schiene (Oberkante sitz_z − 0,06) von fuss_y − 0,35 bis hinten_y, Rollsitz 30 × 25 cm am Pose-Punkt
    sitz_pt (Mitte der Oberseite), Fußbretter vorn um die Sprunggelenke bei fuss_y (30° geneigt, Schlaufen über dem
    Rist), Lüftergehäuse Ø 50 cm um rad = (y, z); Griffstange 55 cm zwischen den Pose-Punkten <griff>L/<griff>R, Kette vom
    Gehäuse zur Griffmitte <griff>M."""
    ry, rz = rad
    dunkel, grau, hell = '#1B1E24', '#3A3E48', '#2B2E36'
    top = sitz_z - 0.06
    out = [rohr([0.0, fuss_y - 0.35, top - 0.03], [0.0, hinten_y, top - 0.03], 0.035, '#9AA0AB', 0.5),   # Schiene
           quader(-0.03, 0.03, fuss_y - 0.35, hinten_y, top - 0.07, top - 0.03, grau),
           quader(-0.25, 0.25, hinten_y - 0.08, hinten_y, 0.0, 0.05, dunkel),                    # hinterer Fuß
           rohr([0.0, hinten_y - 0.04, 0.05], [0.0, hinten_y - 0.04, top - 0.07], 0.03, dunkel),
           quader(-0.28, 0.28, ry - 0.05, ry + 0.30, 0.0, 0.05, dunkel),                          # vorderer Fuß
           quader(-0.06, 0.06, ry - 0.02, ry + 0.22, 0.05, rz - 0.24, dunkel),                    # Ständer
           rohr([0.0, ry + 0.25, rz - 0.20], [0.0, fuss_y - 0.20, top - 0.05], 0.045, dunkel),    # Holm zum Gehäuse
           quader(-0.10, 0.10, ry - 0.25, ry + 0.25, rz - 0.25, rz + 0.25, hell),                 # Lüftergehäuse
           rohr([-0.11, ry, rz], [0.11, ry, rz], 0.20, '#20232A'),
           rohr([0.0, ry + 0.10, rz + 0.25], [0.0, ry + 0.05, rz + 0.55], 0.02, grau),            # Monitorarm
           kipp_quader([0.0, ry + 0.08, rz + 0.62], [0.09, 0.03, 0.07], 20, '#1E2128'),            # Monitor
           {'t': 'box', 'loc': [0.0, 0.0, -0.035], 'scale': [0.15, 0.125, 0.035], 'color': '#20232A', 'pt': sitz_pt},
           {'t': 'box', 'loc': [0.0, 0.0, -0.09], 'scale': [0.06, 0.10, 0.02], 'color': grau, 'pt': sitz_pt},
           rohr([0.0, ry + 0.26, rz + 0.03], 'p:%sM' % griff, 0.006, '#6B707B', 0.6),               # Kette
           rohr('p:%sL' % griff, 'p:%sR' % griff, 0.014, '#9AA0AB', 0.6),                          # Griffstange
           rohr('p:%sL' % griff, 'p:%sL2' % griff, 0.017, '#15171C'),
           rohr('p:%sR' % griff, 'p:%sR2' % griff, 0.017, '#15171C')]
    a = math.radians(60.0)                       # Brett 30° gegen die Senkrechte geneigt (Oberkante hinten)
    for sx in (-1, 1):
        x = sx * 0.11
        c = [x, fuss_y - 0.04, top + 0.02]
        out.append(kipp_quader(c, [0.06, 0.012, 0.16], -30, '#2B2E36'))
        out.append(rohr([x - 0.06, fuss_y + 0.02, top + 0.05], [x + 0.06, fuss_y + 0.02, top + 0.05], 0.012, '#15171C'))
    return out


# ---------- Fahrrad Straße/Trekking (cardiogeraete.md, #1890) ----------
def fahrrad(bb, sattel, lenker, hinten_y, vorn_y, r_rad=0.35, breit=0.45):
    """Fahrrad: Tretlager bb = (y, z), Sattel mit Oberseite bei sattel = (y, z) (Mitte der Sitzfläche), Lenker quer
    bei lenker = (y, z) (Griffe breit auseinander), Achsen bei hinten_y/vorn_y auf r_rad Höhe; Reifen Ø 70 cm,
    Rahmen grau. Speichen kommen aus Pose-Punkten der Bewegung."""
    by, bz = bb
    sy, sz = sattel
    ly, lz = lenker
    rahmen, dunkel, reifen = '#3A3F4A', '#1B1E24', '#15171C'
    sc = (sy + 0.10, sz - 0.12)                       # Sitzknoten
    ht, hb = (vorn_y + 0.16, lz - 0.12), (vorn_y + 0.11, 0.62)   # Steuerrohr oben/unten
    out = []
    for cy in (hinten_y, vorn_y):
        out += _ring_yz(0.0, cy, r_rad, r_rad - 0.015, 0.016, 90, reifen)
        out += _ring_yz(0.0, cy, r_rad, r_rad - 0.04, 0.006, 60, '#6B707B')        # Felge
        out.append(rohr([-0.05, cy, r_rad], [0.05, cy, r_rad], 0.02, METALL, 0.6))
    out += [rohr([0.0, by, bz], [0.0, sc[0], sc[1]], 0.018, rahmen),                 # Sitzrohr
            rohr([0.0, sc[0], sc[1]], [0.0, sy + 0.02, sz - 0.05], 0.012, METALL, 0.6),   # Sattelstütze
            rohr([0.0, sc[0], sc[1]], [0.0, ht[0], ht[1]], 0.017, rahmen),           # Oberrohr
            rohr([0.0, by, bz], [0.0, hb[0], hb[1]], 0.02, rahmen),                  # Unterrohr
            rohr([0.0, ht[0], ht[1]], [0.0, hb[0], hb[1]], 0.022, rahmen),           # Steuerrohr
            rohr([0.0, hb[0], hb[1]], [0.0, vorn_y, r_rad], 0.014, rahmen),          # Gabel
            rohr([0.0, ht[0], ht[1]], [0.0, ly, lz], 0.014, METALL, 0.6),           # Vorbau
            rohr([-breit / 2, ly, lz], [breit / 2, ly, lz], 0.012, METALL, 0.6),    # Lenker
            rohr([-breit / 2 - 0.05, ly, lz], [-breit / 2 + 0.06, ly, lz], 0.016, dunkel),
            rohr([breit / 2 - 0.06, ly, lz], [breit / 2 + 0.05, ly, lz], 0.016, dunkel)]
    for sx in (-1, 1):
        out.append(rohr([sx * 0.04, by, bz], [sx * 0.05, hinten_y, r_rad], 0.011, rahmen))       # Kettenstreben
        out.append(rohr([sx * 0.03, sc[0], sc[1]], [sx * 0.05, hinten_y, r_rad], 0.010, rahmen))  # Sitzstreben
    out += _ring_yz(-0.07, by, bz, 0.10, 0.008, 40, '#6B707B')                       # Kettenblatt
    out.append(rohr([-0.07, by, bz + 0.10], [-0.07, hinten_y, r_rad + 0.04], 0.005, '#4A4F5A'))   # Kette
    out.append(rohr([-0.07, by, bz - 0.10], [-0.07, hinten_y, r_rad - 0.04], 0.005, '#4A4F5A'))
    out += [quader(-0.075, 0.075, sy - 0.01, sy + 0.12, sz - 0.05, sz, '#20232A'),       # Sattel
            quader(-0.035, 0.035, sy - 0.14, sy - 0.01, sz - 0.045, sz - 0.005, '#20232A')]
    return out


# ---------- Crosstrainer (cardiogeraete.md, #1890) ----------
def crosstrainer(drehpunkt, rad, hinten_y=0.75):
    """Crosstrainer: Schwungradgehäuse vorn (Mitte rad = (y, z)), Säule zur Konsole, Querachse der Armstangen bei
    drehpunkt = (y, z), Bodenrahmen bis hinten_y mit Laufschiene. Pedale, Pedalarme und Armstangen aus Pose-Punkten."""
    py, pz = drehpunkt
    ry, rz = rad
    dunkel, grau, hell = '#1B1E24', '#3A3E48', '#2B2E36'
    return [quader(-0.28, 0.28, ry - 0.30, ry - 0.22, 0.0, 0.06, dunkel),                     # vorderer Standfuß
            quader(-0.28, 0.28, hinten_y - 0.04, hinten_y + 0.04, 0.0, 0.06, dunkel),         # hinterer Standfuß
            rohr([0.0, ry - 0.26, 0.07], [0.0, hinten_y, 0.07], 0.04, dunkel),                # Bodenholm
            quader(-0.06, 0.06, 0.0, hinten_y, 0.07, 0.12, grau),                           # Laufschiene
            quader(-0.09, 0.09, ry - 0.25, ry + 0.25, 0.10, rz + 0.25, hell),               # Schwungradgehäuse
            rohr([0.0, ry + 0.10, rz + 0.20], [0.0, py, pz + 0.95], 0.04, grau),            # Säule
            rohr([-0.27, py, pz], [0.27, py, pz], 0.025, grau),                             # Querachse unten
            rohr([0.0, py + 0.02, pz], [0.0, ry + 0.10, rz], 0.03, grau),
            kipp_quader([0.0, py - 0.02, pz + 1.02], [0.12, 0.08, 0.03], -35, '#1E2128')]   # Konsole


# ---------- Ski-Ergometer (cardiogeraete.md, #1890): Turm 210 cm, Griffe an Seilen, Ruhelage 170 cm, 40 cm auseinander
def ski_erg(front_y, pt='SE', mitte_x=0.0):
    """Turm mit der Vorderseite bei front_y (intern, vorn = −y), Fuß am Boden, Schwungradgehäuse oben; Seile laufen aus
    zwei Rollen vorn oben (x ±20 cm, 202 cm hoch) zu den Griffen an den Pose-Punkten <pt>L/R a (Hand) und b (Seilende)."""
    x0, x1 = mitte_x - 0.17, mitte_x + 0.17
    out = [quader(mitte_x - 0.35, mitte_x + 0.35, front_y - 0.35, front_y + 0.15, 0.0, 0.04, SCHWARZ),
           quader(x0, x1, front_y - 0.22, front_y, 0.04, 1.85, SCHWARZ),
           quader(mitte_x - 0.25, mitte_x + 0.25, front_y - 0.30, front_y + 0.02, 1.85, 2.10, '#2A2E36')]
    for sd, sx in (('L', 1), ('R', -1)):
        rolle = [mitte_x + sx * 0.20, front_y + 0.03, 2.02]
        out.append(rohr([mitte_x + sx * 0.20, front_y + 0.01, 1.96], rolle, 0.03, '#5A606C'))
        out.append(rohr(rolle, 'p:%s%sb' % (pt, sd), 0.004, '#8A909B'))
        out.append(rohr('p:%s%sa' % (pt, sd), 'p:%s%sb' % (pt, sd), 0.017, '#1E2128'))
    return out


# ---------- Treppensteiger (cardiogeraete.md, #1890): Trittplatten 35 × 20 cm an Hebeln, gegenläufig, Handläufe ----------
def treppensteiger(front_y, platte='TP', mitte_x=0.0, breit=0.12):
    """Säule mit Konsole vorn bei front_y (intern, vorn = −y), Hebel vom Drehpunkt unten an der Säule zu den Platten;
    die Platten folgen den Pose-Punkten <platte>L/R (Mitte der Oberseite, Plattenmitte bei x ±breit), die Hebel enden
    an <platte>L/R f (Vorderkante unten). Handläufe 100 cm hoch beidseits."""
    out = [quader(mitte_x - 0.38, mitte_x + 0.38, front_y - 0.10, front_y + 0.75, 0.0, 0.05, SCHWARZ),
           quader(mitte_x - 0.14, mitte_x + 0.14, front_y - 0.18, front_y, 0.05, 1.05, SCHWARZ),
           kipp_quader([mitte_x, front_y - 0.05, 1.15], [0.22, 0.04, 0.13], -30.0, '#2A2E36')]
    for sd, sx in (('L', 1), ('R', -1)):
        x = mitte_x + sx * breit
        out.append({'t': 'box', 'loc': [0.0, 0.0, -0.02], 'scale': [0.10, 0.175, 0.02], 'color': '#2E323B',
                    'pt': '%s%s' % (platte, sd)})
        out.append(rohr([x, front_y + 0.02, 0.22], 'p:%s%sf' % (platte, sd), 0.03, '#4A505C'))
        hx = mitte_x + sx * 0.36
        out += [rohr([mitte_x + sx * 0.14, front_y - 0.05, 1.00], [hx, front_y - 0.05, 1.00], 0.017, '#9AA3B2', 0.6),
                rohr([hx, front_y - 0.05, 1.00], [hx, front_y + 0.55, 1.00], 0.017, '#9AA3B2', 0.6),
                rohr([hx, front_y + 0.55, 1.00], [hx, front_y + 0.70, 0.05], 0.02, SCHWARZ)]
    return out


# ---------- Stepmill (cardiogeraete.md, #1890): Endlostreppe, Stufen 20/25 cm, 55 cm breit, Handläufe ----------
def stepmill_rahmen(front_y, z_hand, mitte_x=0.0):
    """Gehäuse vorn ab front_y (intern, vorn = −y; die Stufen laufen dort hinein), Konsole oben, Handläufe beidseits auf
    Höhe z_hand, Fußblende hinten. Die Stufen selbst kommen als Pose-Punkte (ablauf_cardio.st_props)."""
    out = [quader(mitte_x - 0.42, mitte_x + 0.42, front_y - 0.70, front_y, 0.0, 1.70, SCHWARZ),
           kipp_quader([mitte_x, front_y - 0.10, 1.80], [0.25, 0.05, 0.15], -25.0, '#2A2E36'),
           quader(mitte_x - 0.42, mitte_x + 0.42, front_y, front_y + 1.60, 0.0, 0.08, SCHWARZ)]
    for sx in (1, -1):
        hx = mitte_x + sx * 0.36
        out += [quader(hx - 0.03, hx + 0.03, front_y, front_y + 1.60, 0.0, 0.08, SCHWARZ),
                rohr([hx, front_y, z_hand], [hx, front_y + 1.05, z_hand], 0.018, '#9AA3B2', 0.6),
                rohr([hx, front_y + 1.05, z_hand], [hx, front_y + 1.35, 0.08], 0.022, SCHWARZ)]
    return out


# ---------- Belt-Squat-Maschine (belt-squat.md, #1889) ----------
LEDER = '#6B4423'


def belt_squat(platte=0.20, griff_y=-0.35, griff_z=1.25, breit=0.70, gurt='BELT', kette='CH'):
    """Plattform 120 × 80 × 20 cm mit Schlitz in der Mitte (Hebelarm darunter, verdeckt), U-Bügel vorn auf griff_z;
    Hüftgurt (Leder, 10 cm breit) als kurzer Zylinder zwischen den Pose-Punkten <gurt>T/<gurt>B, Ketten vom Gurt
    vorn (<gurt>F) und hinten (<gurt>H) zum Karabiner <kette>K und von dort senkrecht in den Schlitz (<kette>S)."""
    out = [quader(-0.60, 0.60, -0.40, 0.40, 0.0, platte, SCHWARZ),
           quader(-0.035, 0.035, -0.22, 0.22, platte, platte + 0.002, '#050608')]
    for sx in (-1, 1):
        out.append(rohr([sx * breit / 2, griff_y - 0.02, platte], [sx * breit / 2, griff_y, griff_z], 0.022))
    out.append(rohr([-breit / 2, griff_y, griff_z], [breit / 2, griff_y, griff_z], 0.016, METALL, 0.9))
    out.append(rohr({'at': 'p:' + gurt + 'T'}, {'at': 'p:' + gurt + 'B'}, 0.165, LEDER))
    for a in ('F', 'H'):
        out.append(rohr({'at': 'p:' + gurt + a}, {'at': 'p:' + kette + 'K'}, 0.009, METALL, 0.9))
    out.append(rohr({'at': 'p:' + kette + 'K'}, {'at': 'p:' + kette + 'S'}, 0.010, METALL, 0.9))
    return out


def rack_band(pt='BB', x=0.70, y=-0.06, haken=0.10, farbe='#C8283A', breit=0.022):
    """Loop-Band (band.md, mittel, rot) je Seite vom Bandhaken des Racks (Bodenrahmen, haken hoch) zur Hülse der
    Langhantel am Pose-Punkt pt, x von der Stangenmitte (innen an der Scheibe); Schlaufe aus zwei Strängen."""
    out = []
    for sx in (-1, 1):
        out.append(quader(sx * 0.6375 - 0.0375, sx * 0.6375 + 0.0375, y - 0.30, y + 0.30, 0.0, 0.05, SCHWARZ))
        out.append(rohr([sx * 0.675, y, haken], [sx * (x + 0.04), y, haken], 0.012, METALL, 0.8))
        for dy in (-breit / 2, breit / 2):
            out.append(rohr([sx * x, y + dy, haken + 0.012], {'at': 'p:' + pt, 'off': [sx * x, dy, -0.022]}, 0.006,
                            farbe))
    return out


# ---------- Trap Bar (trap-bar.md, #1917) ----------
def trap_bar(pt, scheibe=(0.225, 0.06, '#1C1E24')):
    """Trap Bar mit der Griffmitte am Pose-Punkt pt (Mitte zwischen den Griffen, auf Griffhöhe): regelmäßiges Sechseck
    aus Rohr Ø 32 mm, Griffe als Seiten bei x = ±32 cm (je 25 cm gerändelt, silber), Spitzen vorn und hinten
    (Innenlänge 80 cm); Hülsen Ø 50 mm in Verlängerung der Querachse von 52,5 bis 82,5 cm, je eine Scheibe innen."""
    def rel(x, y, z=0.0):
        return {'at': 'p:' + pt, 'off': [x, y, z]}
    a, c = 0.32, 0.3695
    pts = [(0.0, c), (a, c / 2), (a, -c / 2), (0.0, -c), (-a, -c / 2), (-a, c / 2)]
    out = []
    for k in range(6):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % 6]
        out.append(rohr(rel(x0, y0), rel(x1, y1), 0.016, SCHWARZ, 0.3))
    for sg in (-1, 1):
        out.append(rohr(rel(sg * a, -0.125), rel(sg * a, 0.125), 0.0165, METALL, 0.9))
        out.append(rohr(rel(sg * a, 0.0), rel(sg * 0.525, 0.0), 0.016, SCHWARZ, 0.3))
        out.append(rohr(rel(sg * 0.525, 0.0), rel(sg * 0.535, 0.0), 0.03, METALL, 0.9))
        out.append(rohr(rel(sg * 0.535, 0.0), rel(sg * 0.825, 0.0), 0.025, METALL, 0.9))
        if scheibe:
            r, d, col = scheibe
            out.append({'t': 'line', 'from': rel(sg * 0.54, 0.0), 'to': rel(sg * (0.54 + d), 0.0), 'r': r, 'color': col})
    return out


# ---------- Bauchmaschine (stapelmaschine-oberkoerper.md) ----------
def bauchmaschine(hip_y, sitz=0.45, achse=(0.0, 0.68), stapel_pt='STK', fussrollen=True):
    """Bauchmaschine, Blick nach vorn (−y): Sitz 40 × 38 cm (Hinterkante hip_y + 0,12), Lehne 60 × 35 cm senkrecht
    dahinter, Fußrollen vorn unten, Gewichtsstapel (20 × 5 kg) hinter der Lehne; die oberen 6 Platten folgen dem
    Pose-Punkt stapel_pt (Oberkante). Seitliche Naben der Drehachse bei x ±0,30, (y, z) = achse; Hebel, Armpolster
    und Griffe hängen an Pose-Punkten der Bewegung. Ohne fussrollen stehen die Füße auf dem Boden."""
    y1 = hip_y + 0.12
    y0 = y1 - 0.38
    ay, az = achse
    out = [quader(-0.20, 0.20, y0, y1, sitz - 0.07, sitz, POLSTER),
           quader(-0.04, 0.04, y0 + 0.10, y1 - 0.05, 0.05, sitz - 0.07, SCHWARZ),
           quader(-0.175, 0.175, y1, y1 + 0.06, sitz + 0.05, sitz + 0.65, POLSTER),          # Lehne
           quader(-0.03, 0.03, y1 + 0.06, y1 + 0.12, 0.05, sitz + 0.60, SCHWARZ),
           quader(-0.40, 0.40, y0 - 0.45, y1 + 0.70, 0.0, 0.05, SCHWARZ)]                    # Rahmen am Boden
    sy = y1 + 0.45
    out.append(quader(-0.20, 0.20, sy - 0.10, sy + 0.15, 0.05, 1.80, '#16181E'))             # Säule mit Abdeckung
    for i in range(14):
        z0 = 0.08 + i * 0.026
        out.append(quader(-0.12, 0.12, sy - 0.19, sy - 0.07, z0, z0 + 0.025, '#24272F'))
    out.append({'t': 'box', 'loc': [0.0, 0.0, -0.078], 'scale': [0.12, 0.06, 0.078], 'color': '#24272F',
                'pt': stapel_pt})
    for x in (-0.06, 0.06):
        out.append(rohr([x, sy - 0.13, 0.05], [x, sy - 0.13, 1.75], 0.0125, METALL, 0.8))
    for sx in (-1, 1):                                                                        # Naben der Achse
        out.append(quader(sx * 0.30 - 0.03, sx * 0.30 + 0.03, ay - 0.04, ay + 0.04, 0.05, az, SCHWARZ))
        out.append(rohr([sx * 0.27, ay, az], [sx * 0.34, ay, az], 0.05, METALL, 0.8))
    if not fussrollen:
        return out
    fy = y0 - 0.32                                                                             # Fußrollen vorn
    out.append(rohr([-0.18, fy, 0.20], [0.18, fy, 0.20], 0.05, POLSTER))
    out.append(rohr([0.0, fy, 0.20], [0.0, fy + 0.05, 0.05], 0.025, SCHWARZ, 0.3))
    out.append(quader(-0.18, 0.18, fy - 0.05, fy + 0.25, 0.05, 0.07, SCHWARZ))                 # Fußplatte
    return out


def rudermaschine(hip_y, sitz, polster, neig, achse, griffe=('GL', 'GR'), stapel_pt='STK', breit=0.20):
    """Rudermaschine mit Brustpolster (stapelmaschine-oberkoerper.md, #1914), Blick nach vorn (−y): Sitz 40 × 38 cm
    (Mitte unter den Hüftgelenken, hip_y), Brustpolster 60 × 35 × 6 cm mit Mitte polster = (y, z), oben neig° nach vorn
    geneigt, auf einem Träger; zwei Hebel von der Achse (y, z) = achse bei x ±0,30 zu den Griffen (Pose-Punkte griffe,
    senkrechte Griffe Ø 32 mm, 14 cm) bei x ±breit; Gewichtsstapel (20 × 5 kg) vor der Maschine, die oberen 6 Platten
    folgen dem Pose-Punkt stapel_pt (Oberkante)."""
    import math
    ay, az = achse
    py, pz = polster
    out = [quader(-0.20, 0.20, hip_y - 0.19, hip_y + 0.19, sitz - 0.07, sitz, POLSTER),
           quader(-0.04, 0.04, hip_y - 0.05, hip_y + 0.05, 0.05, sitz - 0.07, SCHWARZ),
           kipp_quader([0.0, py, pz], [0.175, 0.03, 0.30], neig, POLSTER)]
    a = math.radians(neig)
    by, bz = py - 0.03 * math.cos(a) - 0.10, pz - 0.10
    out.append(rohr([0.0, py - 0.03 * math.cos(a), pz], [0.0, by, bz], 0.03))                  # Träger des Polsters
    out.append(rohr([0.0, by, bz], [0.0, by - 0.15, 0.05], 0.035))
    sy = ay - 0.45                                                                              # Säule vor der Achse
    out.append(quader(-0.40, 0.40, sy - 0.20, hip_y + 0.25, 0.0, 0.05, SCHWARZ))               # Rahmen am Boden
    for sx in (-1, 1):
        out.append(rohr([sx * 0.36, ay, 0.05], [sx * 0.36, ay, az + 0.10], 0.04))             # Ständer der Achse
        out.append(rohr([sx * 0.27, ay, az], [sx * 0.40, ay, az], 0.05, METALL, 0.8))          # Nabe
    out.append(rohr([-0.36, ay, az + 0.10], [0.36, ay, az + 0.10], 0.04))
    out.append(rohr([0.0, ay, az + 0.10], [0.0, sy, az + 0.10], 0.04))
    out.append(quader(-0.20, 0.20, sy - 0.15, sy + 0.10, 0.05, 1.80, '#16181E'))              # Säule mit Abdeckung
    for i in range(14):
        z0 = 0.08 + i * 0.026
        out.append(quader(-0.12, 0.12, sy + 0.10, sy + 0.22, z0, z0 + 0.025, '#24272F'))
    out.append({'t': 'box', 'loc': [0.0, 0.0, -0.078], 'scale': [0.12, 0.06, 0.078], 'color': '#24272F',
                'pt': stapel_pt})
    for x in (-0.06, 0.06):
        out.append(rohr([x, sy + 0.16, 0.05], [x, sy + 0.16, 1.75], 0.0125, METALL, 0.8))
    for sx, g in ((1, griffe[0]), (-1, griffe[1])):
        top = {'at': 'p:' + g, 'off': [0.0, 0.0, 0.07]}
        out.append(rohr({'at': 'p:' + g, 'off': [0.0, 0.0, -0.07]}, top, 0.016, '#2A2E37'))   # Griff
        out.append(rohr(top, {'at': 'p:' + g, 'off': [sx * (0.30 - breit), 0.0, 0.07]}, 0.02))
        out.append(rohr({'at': 'p:' + g, 'off': [sx * (0.30 - breit), 0.0, 0.07]}, [sx * 0.30, ay, az], 0.025))
    return out


def hebel_rudern(hip_y, sitz, polster, achse, griffe=('GL', 'GR'), hoerner=('HL', 'HR'), breit=0.24):
    """Rudern an der Hebelmaschine mit Scheiben (Iso Row, hebelmaschine.md, #1895), Blick nach vorn (−y): Sitz
    40 × 38 cm (Mitte unter den Hüftgelenken, hip_y, Höhe sitz) auf einer Säule, senkrechtes Brustpolster 30 × 35 × 6 cm
    (Mitte polster = (y, z), schmal 30 cm, damit die Arme vorbeigehen) auf einem Träger zum Rahmen; je Seite ein Hebelarm (Rohr Ø 6 cm) von seinem Lager auf der
    Achse (y, z) = achse bei x ±(breit + 0,08) zum senkrechten Griff (Pose-Punkte griffe, Ø 32 mm, 14 cm, bei x ±breit)
    und ein Scheibenhorn (Ø 5 cm, 25 cm nach außen) am Pose-Punkt hoerner mit einer 20-kg-Scheibe (Ø 45 cm). Die Arme
    bewegen sich unabhängig."""
    ay, az = achse
    py, pz = polster
    out = [quader(-0.20, 0.20, hip_y - 0.19, hip_y + 0.19, sitz - 0.07, sitz, POLSTER),
           quader(-0.04, 0.04, hip_y - 0.05, hip_y + 0.05, 0.05, sitz - 0.07, SCHWARZ),
           quader(-0.15, 0.15, py - 0.03, py + 0.03, pz - 0.175, pz + 0.175, POLSTER)]
    out.append(rohr([0.0, py - 0.03, pz], [0.0, py - 0.15, pz], 0.03))                          # Träger des Polsters
    out.append(rohr([0.0, py - 0.15, pz], [0.0, py - 0.15, 0.05], 0.035))
    out.append(quader(-0.06, 0.06, min(ay, py - 0.15) - 0.10, hip_y + 0.25, 0.0, 0.05, SCHWARZ))    # Längsträger
    lx = breit + 0.08
    out.append(quader(-lx - 0.06, lx + 0.06, ay - 0.06, ay + 0.06, 0.0, 0.05, SCHWARZ))           # Querträger am Boden
    for sx in (-1, 1):
        out.append(rohr([sx * (lx + 0.04), ay, 0.05], [sx * (lx + 0.04), ay, az], 0.035))          # Lagerbock
        out.append(rohr([sx * (lx - 0.03), ay, az], [sx * (lx + 0.07), ay, az], 0.05, METALL, 0.8))  # Lager
    for sx, g, h in ((1, griffe[0], hoerner[0]), (-1, griffe[1], hoerner[1])):
        top = {'at': 'p:' + g, 'off': [0.0, 0.0, 0.07]}
        out.append(rohr({'at': 'p:' + g, 'off': [0.0, 0.0, -0.07]}, top, 0.016, '#2A2E37'))   # Griff
        out.append(rohr({'at': 'p:' + g, 'off': [sx * 0.08, 0.0, -0.07]}, {'at': 'p:' + g, 'off': [0.0, 0.0, -0.07]},
                        0.02))
        out.append(rohr({'at': 'p:' + g, 'off': [sx * 0.08, 0.0, -0.07]}, [sx * lx, ay, az], 0.03))     # Hebelarm
        out.append(rohr('p:' + h, {'at': 'p:' + h, 'off': [sx * 0.25, 0.0, 0.0]}, 0.025, METALL, 0.8))  # Horn
        out.append({'t': 'line', 'from': {'at': 'p:' + h, 'off': [sx * 0.03, 0.0, 0.0]},
                    'to': {'at': 'p:' + h, 'off': [sx * 0.09, 0.0, 0.0]}, 'r': 0.225, 'color': '#24272F'})
    return out


def hebel_tbar_liegend(pad_unten, pad_deg, fuss, achse, griff_pt='TB', horn_pt='TH', breit=0.20):
    """T-Bar-Rudern liegend an der Hebelmaschine (hebelmaschine.md, #1895), Blick nach vorn (−y): Brustpolster
    85 × 30 × 6 cm, Oberfläche vom unteren Ende pad_unten = (y, z) unter pad_deg nach vorn ansteigend, auf zwei
    Stützenpaaren beidseits des Hebels;
    Fußplatte 40 × 25 cm (Oberkante fuss = (y, z)), 15° nach vorn geneigt; ein Hebelarm (Rohr Ø 6 cm) vom Lager
    vorn am Boden (achse = (y, z)) zum Quergriff am Pose-Punkt griff_pt (Rohr 2 × breit mit zwei senkrechten Griffen
    Ø 32 mm, 14 cm); Scheibenhorn quer durch den Arm am Pose-Punkt horn_pt mit je einer 20-kg-Scheibe (Ø 45 cm)."""
    import math
    a = math.radians(pad_deg)
    d, n = (-math.cos(a), math.sin(a)), (math.sin(a), math.cos(a))     # entlang (nach vorn oben), Normale (oben hinten)
    y0, z0 = pad_unten
    c = (y0 + 0.425 * d[0] - 0.03 * n[0], z0 + 0.425 * d[1] - 0.03 * n[1])
    out = [kipp_quader([0.0, c[0], c[1]], [0.15, 0.425, 0.03], -pad_deg, POLSTER)]
    top = (y0 + 0.75 * d[0] - 0.08 * n[0], z0 + 0.75 * d[1] - 0.08 * n[1])
    bot = (y0 + 0.10 * d[0] - 0.08 * n[0], z0 + 0.10 * d[1] - 0.08 * n[1])
    fy, fz = fuss
    ay, az = achse
    out.append(quader(-0.05, 0.05, ay - 0.10, fy + 0.20, 0.0, 0.06, SCHWARZ))                   # Längsträger
    for y, z in (top, bot):                                                                     # Stützen beidseits
        for sx in (-1, 1):                                                                      # des Hebels
            out.append(rohr([sx * 0.12, y, z], [sx * 0.12, y, 0.06], 0.03))
        out.append(quader(-0.15, 0.15, y - 0.04, y + 0.04, 0.0, 0.05, SCHWARZ))
    b = math.radians(15.0)
    out.append(kipp_quader([0.0, fy, fz - 0.02 * math.cos(b)], [0.20, 0.125, 0.02], -15.0, SCHWARZ))   # Fußplatte
    out.append(rohr([0.0, fy, 0.06], [0.0, fy, fz - 0.04], 0.03))
    out.append(quader(-0.30, 0.30, ay - 0.08, ay + 0.08, 0.0, 0.05, SCHWARZ))                  # Querträger vorn
    for sx in (-1, 1):
        out.append(rohr([sx * 0.10, ay, 0.05], [sx * 0.10, ay, az], 0.035))                     # Lagerbock
    out.append(rohr([-0.12, ay, az], [0.12, ay, az], 0.05, METALL, 0.8))                         # Lager
    out.append(rohr([0.0, ay, az], 'p:' + griff_pt, 0.03))                                      # Hebelarm
    out.append(rohr({'at': 'p:' + griff_pt, 'off': [-breit, 0.0, 0.0]}, {'at': 'p:' + griff_pt, 'off': [breit, 0.0, 0.0]},
                    0.02))
    for sx in (-1, 1):
        out.append(rohr({'at': 'p:' + griff_pt, 'off': [sx * breit, 0.0, -0.07]},
                        {'at': 'p:' + griff_pt, 'off': [sx * breit, 0.0, 0.07]}, 0.016, '#2A2E37'))
        out.append(rohr('p:' + horn_pt, {'at': 'p:' + horn_pt, 'off': [sx * 0.30, 0.0, 0.0]}, 0.025, METALL, 0.8))
        out.append({'t': 'line', 'from': {'at': 'p:' + horn_pt, 'off': [sx * 0.20, 0.0, 0.0]},
                    'to': {'at': 'p:' + horn_pt, 'off': [sx * 0.26, 0.0, 0.0]}, 'r': 0.225, 'color': '#24272F'})
    return out


def captains_chair(pad_x, elb_y, elb_z, back_y):
    """Captain's Chair (dip-barren.md): Unterarmpolster 60 × 10 cm bei x ±pad_x mit der Oberkante 4,5 cm unter den
    Ellbogengelenken (elb_z), hinten 5 cm hinter dem Ellbogen; senkrechte Handgriffe (15 cm) vorn; Rückenpolster
    55 × 30 cm von 110 bis 165 cm, Vorderfläche bei back_y; zwei Pfosten dahinter, Seitenrahmen und Fußtritte 40 cm."""
    top = elb_z - 0.045
    y0, y1 = elb_y + 0.05, elb_y - 0.55          # hinten, vorn (vorn = −y)
    out = []
    post_y = back_y + 0.14
    for sx in (1, -1):
        x = sx * pad_x
        out.append(quader(x - 0.05, x + 0.05, y1, y0, top - 0.07, top, POLSTER))                    # Unterarmpolster
        out.append(quader(x - 0.03, x + 0.03, y1 + 0.02, y0, top - 0.11, top - 0.07, SCHWARZ))      # Träger
        out.append(rohr([x, y1 + 0.03, top], [x, y1 + 0.03, top + 0.15], 0.016, '#2B2F38'))         # Griff
        out.append(rohr([x, y1 + 0.03, top - 0.11], [x, y1 + 0.03, top], 0.02, SCHWARZ))
        px = sx * (pad_x + 0.08)
        out.append(rohr([px, post_y, 0.0], [px, post_y, 1.75], 0.035, SCHWARZ))                    # Pfosten
        out.append(rohr([px, post_y, top - 0.09], [x, y0 - 0.02, top - 0.09], 0.025, SCHWARZ))     # Arm zum Polster
        out.append(rohr([x, y1 + 0.08, top - 0.11], [px, y1 + 0.08, top - 0.11], 0.025, SCHWARZ))  # Querstück
        out.append(rohr([px, y1 + 0.08, top - 0.11], [px, post_y + 0.05, 0.45], 0.025, SCHWARZ))   # Strebe außen
        out.append(quader(px - 0.04, px + 0.04, post_y - 0.55, post_y + 0.25, 0.0, 0.05, SCHWARZ))  # Fuß
        out.append(quader(x - 0.06 + sx * 0.02, x + 0.06 + sx * 0.02, post_y - 0.30, post_y - 0.08, 0.37, 0.40,
                          SCHWARZ))                                                                   # Fußtritt
        out.append(rohr([px, post_y - 0.19, 0.0], [px, post_y - 0.19, 0.38], 0.02, SCHWARZ))
    out.append(quader(-0.15, 0.15, back_y, back_y + 0.08, 1.10, 1.65, POLSTER))                     # Rückenpolster
    out.append(quader(-(pad_x + 0.08), pad_x + 0.08, post_y - 0.06, post_y - 0.02, 1.30, 1.40, SCHWARZ))
    out.append(quader(-(pad_x + 0.08), pad_x + 0.08, post_y - 0.03, post_y + 0.03, 1.72, 1.78, SCHWARZ))
    return out


# ---------- Unterstützte Klimmzug-/Dip-Maschine (stapelmaschine-oberkoerper.md, #1914) ----------
def unterstuetzte_dip_maschine(griff_x, griff_y, griff_z, front_y, polster_pt='KP', stapel_pt='STK',
                               achse=(0.30, 0.35)):
    """Unterstützte Klimmzug-/Dip-Maschine, die Figur blickt zur Maschine (−y): zwei Ständer (8 × 8 cm, 230 cm) bei
    x ±0,45 in front_y mit Querholm oben und Klimmzuggriffen (210 cm); Dipgriffe als waagrechte Rohre Ø 40 mm, 30 cm
    lang in Blickrichtung, Mitten bei x ±griff_x, (griff_y, griff_z), je über einen Ausleger am Ständer; Kniepolster
    40 × 30 × 6 cm (lang in y) mit der Oberseite am Pose-Punkt polster_pt, auf einem Hebel zur Drehachse (y = front_y +
    achse[0], z = achse[1]); Gewichtsstapel (20 × 5 kg) vor den Ständern, die oberen 6 Platten folgen stapel_pt
    (Oberkante); Tritte zum Aufsteigen 45 cm hoch seitlich."""
    fy = front_y
    out = [quader(-0.55, 0.55, fy - 0.45, fy + 0.10, 0.0, 0.05, SCHWARZ),                       # Rahmen am Boden
           quader(-0.06, 0.06, fy, griff_y + 0.45, 0.0, 0.05, SCHWARZ)]
    for sx in (-1, 1):
        out.append(quader(sx * 0.45 - 0.04, sx * 0.45 + 0.04, fy - 0.04, fy + 0.04, 0.05, 2.30, SCHWARZ))  # Ständer
        out.append(rohr([sx * 0.45, fy, griff_z], [sx * griff_x, griff_y - 0.15, griff_z], 0.025))      # Ausleger
        out.append(rohr([sx * griff_x, griff_y - 0.16, griff_z], [sx * griff_x, griff_y + 0.15, griff_z], 0.02,
                        '#2A2E37'))                                                                      # Dipgriff
        out.append(rohr([sx * 0.45, fy, 2.10], [sx * 0.45, fy + 0.25, 2.10], 0.02))                     # Klimmzuggriff
        out.append(rohr([sx * 0.45, fy + 0.25, 2.10], [sx * 0.62, fy + 0.25, 2.10], 0.016, '#2A2E37'))
        out.append(quader(sx * 0.30 - 0.10, sx * 0.30 + 0.10, griff_y + 0.30, griff_y + 0.50, 0.42, 0.45, SCHWARZ))
        out.append(rohr([sx * 0.30, griff_y + 0.40, 0.42], [sx * 0.30, griff_y + 0.40, 0.05], 0.025))   # Tritt
    out.append(rohr([-0.45, fy, 2.28], [0.45, fy, 2.28], 0.04))                                         # Querholm
    ay, az = fy + achse[0], achse[1]
    out.append({'t': 'box', 'loc': [0.0, 0.0, -0.03], 'scale': [0.15, 0.20, 0.03], 'color': POLSTER, 'pt': polster_pt})
    under = {'at': 'p:' + polster_pt, 'off': [0.0, -0.12, -0.07]}
    out.append(rohr({'at': 'p:' + polster_pt, 'off': [0.0, 0.08, -0.06]}, under, 0.03))               # Träger
    out.append(rohr(under, [0.0, ay, az], 0.035))                                                       # Hebel
    out.append(quader(-0.05, 0.05, ay - 0.05, ay + 0.05, 0.05, az, SCHWARZ))
    out.append(rohr([-0.07, ay, az], [0.07, ay, az], 0.05, METALL, 0.8))                                # Achse
    sy = fy - 0.25                                                                                       # Stapel
    out.append(quader(-0.20, 0.20, sy - 0.15, sy + 0.10, 0.05, 2.00, '#16181E'))
    for i in range(14):
        z0 = 0.08 + i * 0.026
        out.append(quader(-0.12, 0.12, sy + 0.10, sy + 0.22, z0, z0 + 0.025, '#24272F'))
    out.append({'t': 'box', 'loc': [0.0, 0.0, -0.078], 'scale': [0.12, 0.06, 0.078], 'color': '#24272F', 'pt': stapel_pt})
    for x in (-0.06, 0.06):
        out.append(rohr([x, sy + 0.16, 0.05], [x, sy + 0.16, 1.95], 0.0125, METALL, 0.8))
    return out


def brustpresse(hip_y, sitz, lehne, lehne_deg, achsen, griffe=('GL', 'GR'), stapel_pt='STK'):
    """Brustpresse (stapelmaschine-oberkoerper.md, #1914), Blick nach vorn (−y): Sitz 40 × 38 cm (Höhe sitz, Mitte
    10 cm vor den Hüftgelenken hip_y), Rückenlehne 60 × 35 × 6 cm mit Mitte lehne = (y, z), oben lehne_deg° nach hinten
    geneigt; je Seite ein Hebel vom Lager oben (achsen = {'L': [x, y, z], 'R': …}) hinab zum äußeren Ende des
    waagerechten Griffs (15 cm, Ø 32 mm, Mitte am Pose-Punkt griffe); oben ein Querrohr zwischen den Lagern und ein
    Träger nach hinten zur Säule hinter der Lehne mit dem Gewichtsstapel (20 × 5 kg), dessen obere 6 Platten dem
    Pose-Punkt stapel_pt (Oberkante) folgen."""
    import math
    ly, lz = lehne
    a = math.radians(lehne_deg)
    sy = ly + 0.03 * math.cos(a) + 0.30                                                        # Säule hinter der Lehne
    out = [quader(-0.20, 0.20, hip_y - 0.30, hip_y + 0.08, sitz - 0.07, sitz, POLSTER),
           quader(-0.04, 0.04, hip_y - 0.15, hip_y - 0.05, 0.05, sitz - 0.07, SCHWARZ),
           kipp_quader([0.0, ly, lz], [0.175, 0.03, 0.30], -lehne_deg, POLSTER)]
    out.append(rohr([0.0, ly + 0.03 * math.cos(a) + 0.02, lz], [0.0, sy - 0.15, lz], 0.03))  # Träger der Lehne
    out.append(quader(-0.06, 0.06, hip_y - 0.15, sy, 0.0, 0.05, SCHWARZ))                     # Längsträger am Boden
    out.append(quader(-0.40, 0.40, sy - 0.10, sy + 0.30, 0.0, 0.05, SCHWARZ))
    L, R = achsen['L'], achsen['R']
    top = max(L[2], R[2])
    out.append(rohr([L[0] + 0.06, L[1], L[2]], [R[0] - 0.06, R[1], R[2]], 0.035))             # Querrohr der Lager
    my, mz = (L[1] + R[1]) / 2, (L[2] + R[2]) / 2
    out.append(rohr([0.0, my, mz], [0.0, sy - 0.10, top + 0.05], 0.04))                        # Träger nach hinten
    out.append(quader(-0.20, 0.20, sy - 0.15, sy + 0.10, 0.05, top + 0.12, '#16181E'))         # Säule mit Abdeckung
    for i in range(14):
        z0 = 0.08 + i * 0.026
        out.append(quader(-0.12, 0.12, sy + 0.10, sy + 0.22, z0, z0 + 0.025, '#24272F'))
    out.append({'t': 'box', 'loc': [0.0, 0.0, -0.078], 'scale': [0.12, 0.06, 0.078], 'color': '#24272F',
                'pt': stapel_pt})
    for x in (-0.06, 0.06):
        out.append(rohr([x, sy + 0.16, 0.05], [x, sy + 0.16, top + 0.05], 0.0125, METALL, 0.8))
    for sx, g, A in ((1, griffe[0], L), (-1, griffe[1], R)):
        out.append(rohr([A[0] - 0.07, A[1], A[2]], [A[0] + 0.07, A[1], A[2]], 0.05, METALL, 0.8))   # Lager
        end = {'at': 'p:' + g, 'off': [sx * 0.075, 0.0, 0.0]}
        out.append(rohr({'at': 'p:' + g, 'off': [-sx * 0.075, 0.0, 0.0]}, end, 0.016, '#2A2E37'))  # Griff
        out.append(rohr(end, {'at': 'p:' + g, 'off': [sx * 0.11, 0.0, 0.0]}, 0.022))
        out.append(rohr({'at': 'p:' + g, 'off': [sx * 0.11, 0.0, 0.0]}, A, 0.03))                # Hebel
    return out


def dip_maschine_sitzend(hip_y, sitz, lehne, lehne_deg, achsen, griffe=('GL', 'GR'), stapel_pt='STK'):
    """Dip-Maschine sitzend (stapelmaschine-oberkoerper.md, #1914), Blick nach vorn (−y): Sitz 40 × 38 cm (Höhe sitz),
    Rückenlehne 60 × 35 × 6 cm (Mitte lehne = (y, z), lehne_deg° zurück geneigt); je Seite ein Hebel von der Drehachse
    hinten unten (achsen = {'L': [x, y, z], 'R': …}) nach vorn oben zum Griff; Griff in Blickrichtung (Neutralgriff,
    Ø 32 mm) zwischen den Pose-Punkten <griff>a (vorn) und <griff>b (hinten), der Hebel setzt außen am Punkt <griff>c an.
    Säule mit Gewichtsstapel (20 × 5 kg) hinter der Lehne, die oberen 6 Platten folgen stapel_pt (Oberkante)."""
    import math
    ly, lz = lehne
    a = math.radians(lehne_deg)
    sy = ly + 0.03 * math.cos(a) + 0.32
    out = [quader(-0.20, 0.20, hip_y - 0.30, hip_y + 0.08, sitz - 0.07, sitz, POLSTER),
           quader(-0.04, 0.04, hip_y - 0.15, hip_y - 0.05, 0.05, sitz - 0.07, SCHWARZ),
           kipp_quader([0.0, ly, lz], [0.175, 0.03, 0.30], -lehne_deg, POLSTER)]
    out.append(rohr([0.0, ly + 0.03 * math.cos(a) + 0.02, lz], [0.0, sy - 0.15, lz], 0.03))
    out.append(quader(-0.06, 0.06, hip_y - 0.15, sy, 0.0, 0.05, SCHWARZ))
    out.append(quader(-0.45, 0.45, sy - 0.10, sy + 0.30, 0.0, 0.05, SCHWARZ))
    L, R = achsen['L'], achsen['R']
    out.append(rohr([L[0] + 0.05, L[1], L[2]], [R[0] - 0.05, R[1], R[2]], 0.035))          # Achsrohr
    for A in (L, R):
        out.append(quader(A[0] - 0.03, A[0] + 0.03, A[1] - 0.04, A[1] + 0.04, 0.0, A[2], SCHWARZ))  # Lagerbock
        out.append(rohr([A[0] - 0.05, A[1], A[2]], [A[0] + 0.05, A[1], A[2]], 0.05, METALL, 0.8))
    top = lz + 0.45
    out.append(quader(-0.20, 0.20, sy - 0.15, sy + 0.10, 0.05, top, '#16181E'))
    out.append(rohr([0.0, L[1], L[2]], [0.0, sy - 0.15, L[2]], 0.03))                       # Verbindung zur Säule
    for i in range(14):
        z0 = 0.08 + i * 0.026
        out.append(quader(-0.12, 0.12, sy + 0.10, sy + 0.22, z0, z0 + 0.025, '#24272F'))
    out.append({'t': 'box', 'loc': [0.0, 0.0, -0.078], 'scale': [0.12, 0.06, 0.078], 'color': '#24272F',
                'pt': stapel_pt})
    for x in (-0.06, 0.06):
        out.append(rohr([x, sy + 0.16, 0.05], [x, sy + 0.16, top], 0.0125, METALL, 0.8))
    for g, A in ((griffe[0], L), (griffe[1], R)):
        out.append({'t': 'line', 'from': 'p:%sa' % g, 'to': 'p:%sb' % g, 'r': 0.016, 'color': '#2A2E37'})
        out.append({'t': 'line', 'from': 'p:%sb' % g, 'to': 'p:%sc' % g, 'r': 0.022, 'color': SCHWARZ})
        out.append(rohr({'at': 'p:%sc' % g, 'off': [0.0, 0.0, 0.0]}, A, 0.03))                  # Hebel
    return out


def dip_barren(gx, y_hand, z=1.25, vorn=0.40, hinten=0.20):
    """Dip-Barren (dip-barren.md) als freistehende Dipstation: zwei gummierte Holme Ø 45 mm in x ±gx, Oberkante z, von
    y_hand − vorn bis y_hand + hinten (Hände bei y_hand); je Holm zwei Pfosten nach unten, Bodenkufen außen, vorn unten
    eine Querstrebe (die Beine hängen nach hinten frei)."""
    r = 0.0225
    zc = z - r
    y0, y1 = y_hand - vorn, y_hand + hinten
    out = []
    for sx in (1, -1):
        x = sx * gx
        out.append(rohr([x, y0, zc], [x, y1, zc], r, '#22252C'))                          # Holm, gummiert
        xo = sx * (gx + 0.12)
        for yy in (y0 + 0.05, y1 - 0.05):
            out.append(rohr([x, yy, zc - r], [x, yy, zc - 0.12], 0.025))                  # Holmträger
            out.append(rohr([x, yy, zc - 0.12], [xo, yy, zc - 0.22], 0.025))
            out.append(rohr([xo, yy, zc - 0.22], [xo, yy, 0.05], 0.03))                   # Pfosten
        out.append(rohr([xo, y0 + 0.05, 0.62], [xo, y1 - 0.05, 0.62], 0.025))             # Längsstrebe
        out.append(quader(xo - 0.04, xo + 0.04, y0 - 0.15, y1 + 0.15, 0.0, 0.05, SCHWARZ))  # Bodenkufe
    out.append(rohr([-(gx + 0.12), y0 + 0.05, 0.10], [gx + 0.12, y0 + 0.05, 0.10], 0.025))  # Querstrebe vorn
    return out


def hebel_brustpresse_negativ(hip_y, sitz, lehne, lehne_deg, lager, griffe=('GL', 'GR'), hoerner=('HL', 'HR'),
                              knie=None):
    """Negativ-Brustpresse an der Hebelmaschine mit Scheiben (hebelmaschine.md, #1895), Blick nach vorn (−y): Sitz
    40 × 38 cm (Höhe sitz, Mitte 10 cm vor den Hüftgelenken hip_y), Rückenlehne 60 × 35 × 6 cm (Mitte lehne = (y, z),
    lehne_deg° zurück); Oberschenkelpolster quer über den Knien (knie = (y, z) der Polsterunterkante, Rolle Ø 10 cm,
    44 cm breit) auf einem Träger vom Sitz. Je Seite ein Hebelarm (Rohr Ø 6 cm) vom Lager oben vor dem Kopf
    (lager = {'L': [x, y, z], 'R': …}, auf zwei Säulen neben den Knien, oben ein Querrohr) hinab zum äußeren Ende des
    waagerechten Griffs (15 cm, Ø 32 mm, Mitte am Pose-Punkt griffe); über das Lager hinaus verlängert bis zum
    Pose-Punkt hoerner, dort das Scheibenhorn (Ø 5 cm, 25 cm nach außen) mit einer 20-kg-Scheibe (Ø 45 cm). Beim
    Drücken sinken die Griffe, die Scheiben steigen. Die Arme bewegen sich unabhängig."""
    import math
    ly, lz = lehne
    a = math.radians(lehne_deg)
    by = ly + 0.03 * math.cos(a) + 0.18                                                       # Rahmen hinter der Lehne
    out = [quader(-0.20, 0.20, hip_y - 0.30, hip_y + 0.08, sitz - 0.07, sitz, POLSTER),
           quader(-0.04, 0.04, hip_y - 0.15, hip_y - 0.05, 0.05, sitz - 0.07, SCHWARZ),
           kipp_quader([0.0, ly, lz], [0.175, 0.03, 0.30], -lehne_deg, POLSTER)]
    out.append(rohr([0.0, ly + 0.03 * math.cos(a) + 0.02, lz], [0.0, by, lz], 0.03))          # Träger der Lehne
    out.append(rohr([0.0, by, lz], [0.0, by, 0.05], 0.035))
    L, R = lager['L'], lager['R']
    fy = (L[1] + R[1]) / 2
    xs = max(abs(L[0]), abs(R[0])) + 0.10
    out.append(quader(-0.06, 0.06, fy - 0.10, by + 0.10, 0.0, 0.05, SCHWARZ))                  # Längsträger am Boden
    out.append(quader(-xs - 0.06, xs + 0.06, fy - 0.10, fy + 0.10, 0.0, 0.05, SCHWARZ))        # Querträger vorn
    for A, sx in ((L, 1), (R, -1)):
        out.append(rohr([sx * xs, A[1], 0.05], [sx * xs, A[1], A[2] + 0.08], 0.045))           # Säule
        out.append(rohr([sx * xs, A[1], A[2]], [A[0] - sx * 0.04, A[1], A[2]], 0.035))         # Ausleger zum Lager
        out.append(rohr([A[0] - 0.06, A[1], A[2]], [A[0] + 0.06, A[1], A[2]], 0.05, METALL, 0.8))  # Lager
    out.append(rohr([-xs, fy, max(L[2], R[2]) + 0.08], [xs, fy, max(L[2], R[2]) + 0.08], 0.035))  # Querrohr oben
    if knie:
        ky, kz = knie
        out.append(rohr([-0.22, ky, kz + 0.05], [0.22, ky, kz + 0.05], 0.05, POLSTER))          # Oberschenkelpolster
        out.append(rohr([0.0, ky, kz + 0.10], [0.0, ky + 0.02, sitz - 0.07], 0.025))
        out.append(rohr([0.0, ky + 0.02, sitz - 0.07], [0.0, hip_y - 0.15, sitz - 0.07], 0.025))
    for sx, g, h, A in ((1, griffe[0], hoerner[0], L), (-1, griffe[1], hoerner[1], R)):
        end = {'at': 'p:' + g, 'off': [sx * 0.075, 0.0, 0.0]}
        out.append(rohr({'at': 'p:' + g, 'off': [-sx * 0.075, 0.0, 0.0]}, end, 0.016, '#2A2E37'))  # Griff
        out.append(rohr(end, {'at': 'p:' + g, 'off': [sx * 0.11, 0.0, 0.0]}, 0.022))
        out.append(rohr({'at': 'p:' + g, 'off': [sx * 0.11, 0.0, 0.0]}, A, 0.03))              # Hebelarm
        out.append(rohr(A, 'p:' + h, 0.03))                                                     # Verlängerung
        out.append(rohr('p:' + h, {'at': 'p:' + h, 'off': [sx * 0.25, 0.0, 0.0]}, 0.025, METALL, 0.8))  # Horn
        out.append({'t': 'line', 'from': {'at': 'p:' + h, 'off': [sx * 0.03, 0.0, 0.0]},
                    'to': {'at': 'p:' + h, 'off': [sx * 0.09, 0.0, 0.0]}, 'r': 0.225, 'color': '#24272F'})
    return out


def hebel_brustpresse(hip_y, sitz, lehne, lehne_deg, lager, griffe=('GL', 'GR'), hoerner=('HL', 'HR')):
    """Brustpresse flach an der Hebelmaschine mit Scheiben (hebelmaschine.md, #1895): Aufbau wie
    hebel_brustpresse_negativ (Sitz, Lehne, je Seite ein Hebelarm vom Lager zum Griff, über das Lager hinaus verlängert
    bis zum Scheibenhorn), ohne Oberschenkelpolster; die Lager liegen über dem Kopf, so dass die Griffe auf
    Brusthöhe einen flachen Bogen nach vorn beschreiben."""
    return hebel_brustpresse_negativ(hip_y, sitz, lehne, lehne_deg, lager, griffe, hoerner, knie=None)


def hebel_brustpresse_schraeg(hip_y, sitz, lehne, lehne_deg, lager, griffe=('GL', 'GR'), hoerner=('HL', 'HR')):
    """Schräge Brustpresse an der Hebelmaschine mit Scheiben (hebelmaschine.md, #1895), Blick nach vorn (−y): Sitz
    40 × 38 cm (Höhe sitz, Mitte 10 cm vor den Hüftgelenken hip_y), Rückenlehne 60 × 35 × 6 cm (Mitte lehne = (y, z),
    lehne_deg° zurück). Hinter der Lehne eine Säule bis über den Kopf, von dort ein Ausleger nach vorn zu einem
    Querrohr mit den Lagern oben über dem Kopf (lager = {'L': [x, y, z], 'R': …}). Je Seite ein Hebelarm (Rohr Ø 6 cm)
    vom Lager schräg hinab zum äußeren Ende des waagerechten Griffs (15 cm, Ø 32 mm, Mitte am Pose-Punkt griffe); auf
    dem Hebel am Pose-Punkt hoerner ein Scheibenhorn (Ø 5 cm, 25 cm nach außen) mit einer 20-kg-Scheibe (Ø 45 cm),
    die mit dem Hebel steigt. Die Arme bewegen sich unabhängig."""
    import math
    ly, lz = lehne
    a = math.radians(lehne_deg)
    by = ly + 0.03 * math.cos(a) + 0.22                                                       # Säule hinter der Lehne
    L, R = lager['L'], lager['R']
    top = max(L[2], R[2]) + 0.10
    xs = max(abs(L[0]), abs(R[0])) + 0.06
    fy = (L[1] + R[1]) / 2
    out = [quader(-0.20, 0.20, hip_y - 0.30, hip_y + 0.08, sitz - 0.07, sitz, POLSTER),
           quader(-0.04, 0.04, hip_y - 0.15, hip_y - 0.05, 0.05, sitz - 0.07, SCHWARZ),
           kipp_quader([0.0, ly, lz], [0.175, 0.03, 0.30], -lehne_deg, POLSTER)]
    out.append(rohr([0.0, ly + 0.03 * math.cos(a) + 0.02, lz], [0.0, by, lz], 0.03))          # Träger der Lehne
    out.append(quader(-0.06, 0.06, hip_y - 0.20, by + 0.10, 0.0, 0.05, SCHWARZ))              # Längsträger am Boden
    out.append(quader(-0.35, 0.35, by - 0.08, by + 0.08, 0.0, 0.05, SCHWARZ))                 # Querträger hinten
    out.append(rohr([0.0, by, 0.05], [0.0, by, top], 0.05))                                  # Säule
    out.append(rohr([0.0, by, top], [0.0, fy, top], 0.04))                                   # Ausleger nach vorn
    out.append(rohr([-xs, fy, top], [xs, fy, top], 0.035))                                   # Querrohr
    for A, sx in ((L, 1), (R, -1)):
        out.append(rohr([sx * xs, fy, top], [sx * xs, A[1], A[2]], 0.035))                    # Lagerbock
        out.append(rohr([A[0] - 0.06, A[1], A[2]], [A[0] + 0.06, A[1], A[2]], 0.05, METALL, 0.8))  # Lager
    for sx, g, h, A in ((1, griffe[0], hoerner[0], L), (-1, griffe[1], hoerner[1], R)):
        end = {'at': 'p:' + g, 'off': [sx * 0.075, 0.0, 0.0]}
        out.append(rohr({'at': 'p:' + g, 'off': [-sx * 0.075, 0.0, 0.0]}, end, 0.016, '#2A2E37'))  # Griff
        out.append(rohr(end, {'at': 'p:' + g, 'off': [sx * 0.11, 0.0, 0.0]}, 0.022))
        out.append(rohr({'at': 'p:' + g, 'off': [sx * 0.11, 0.0, 0.0]}, A, 0.03))              # Hebelarm
        out.append(rohr('p:' + h, {'at': 'p:' + h, 'off': [sx * 0.25, 0.0, 0.0]}, 0.025, METALL, 0.8))  # Horn
        out.append({'t': 'line', 'from': {'at': 'p:' + h, 'off': [sx * 0.04, 0.0, 0.0]},
                    'to': {'at': 'p:' + h, 'off': [sx * 0.10, 0.0, 0.0]}, 'r': 0.225, 'color': '#24272F'})
    return out


def schulterpresse_diagonal(start, neig, weg, bar_pt='BAR', stapel_pt='STK', stapel_y=0.80, breit=0.42):
    """Schulterpresse mit gerader Griffstange (stapelmaschine-oberkoerper.md, #1914), Blick nach vorn (−y): die Stange
    läuft auf zwei Führungsstangen (Ø 40 mm, x = ±breit), die neig° vor der Senkrechten nach vorn oben stehen; start =
    (y, z) der Stangenmitte unten, weg = Länge der Führung über start. Gerade Griffstange Ø 32 mm zwischen zwei
    Laufwagen, Mitte am Pose-Punkt bar_pt; oben ein Querrohr und ein Träger nach hinten zur Säule mit dem
    Gewichtsstapel (20 × 5 kg) bei stapel_y, dessen obere 6 Platten dem Pose-Punkt stapel_pt (Oberkante) folgen.
    Sitz und Lehne liefert die verstellbare Bank (hantelbank) in der Maschine."""
    import math
    a = math.radians(neig)
    d = (-math.sin(a), math.cos(a))
    y0, z0 = start
    lo = (y0 - 0.20 * d[0], z0 - 0.20 * d[1])
    hi = (y0 + weg * d[0], z0 + weg * d[1])
    out = []
    for x in (-breit, breit):
        out.append(rohr([x, lo[0], lo[1]], [x, hi[0], hi[1]], 0.02, METALL, 0.8))           # Führung
        out.append(rohr([x, lo[0], 0.05], [x, lo[0], lo[1]], 0.035))                          # Fuß der Führung
        out.append(quader(x - 0.05, x + 0.05, lo[0] - 0.25, lo[0] + 0.10, 0.0, 0.05, SCHWARZ))
        out.append(rohr([x, hi[0], hi[1]], [x, stapel_y - 0.10, hi[1]], 0.035))               # Träger nach hinten
        out.append({'t': 'box', 'loc': [x, 0.0, 0.0], 'scale': [0.04, 0.05, 0.08], 'color': '#2A2E37',
                    'pt': bar_pt})                                                             # Laufwagen
    out.append(rohr([-breit, hi[0], hi[1]], [breit, hi[0], hi[1]], 0.035))                     # Querrohr oben
    out.append(rohr([-breit, lo[0], 0.05], [breit, lo[0], 0.05], 0.035))                       # Querrohr unten
    out.append(quader(-breit - 0.05, breit + 0.05, lo[0] + 0.05, stapel_y, 0.0, 0.05, SCHWARZ))   # Bodenrahmen
    top = hi[1] + 0.05
    out.append(rohr([-breit, stapel_y - 0.10, hi[1]], [breit, stapel_y - 0.10, hi[1]], 0.035))
    out.append(quader(-0.20, 0.20, stapel_y - 0.15, stapel_y + 0.10, 0.05, top, '#16181E'))   # Säule mit Abdeckung
    for i in range(14):
        z = 0.08 + i * 0.026
        out.append(quader(-0.12, 0.12, stapel_y + 0.10, stapel_y + 0.22, z, z + 0.025, '#24272F'))
    out.append({'t': 'box', 'loc': [0.0, 0.0, -0.078], 'scale': [0.12, 0.06, 0.078], 'color': '#24272F',
                'pt': stapel_pt})
    for x in (-0.06, 0.06):
        out.append(rohr([x, stapel_y + 0.16, 0.05], [x, stapel_y + 0.16, top], 0.0125, METALL, 0.8))
    rel = lambda o: {'at': 'p:' + bar_pt, 'off': [o, 0.0, 0.0]}
    out.append(rohr(rel(-breit), rel(breit), 0.016, METALL, 0.8))                              # Griffstange
    for sg in (-1, 1):
        out.append(rohr(rel(sg * 0.12), rel(sg * 0.36), 0.019, '#2A2E37'))                    # Griffbezug
    return out


def hebel_schulterpresse(hip_y, sitz, lehne, lehne_deg, lager, griffe=('GL', 'GR'), hoerner=('HL', 'HR')):
    """Schulterpresse an der Hebelmaschine mit Scheiben (hebelmaschine.md, #1895), Blick nach vorn (−y): Sitz und
    Lehne wie hebel_brustpresse_schraeg; hinter der Lehne eine Säule, oben ein Querrohr mit den Lagern hinter dem Kopf
    über Schulterhöhe (lager = {'L': [x, y, z], 'R': …}, außen neben dem Kopf). Je Seite ein Hebelarm vom Lager nach
    vorn unten zum äußeren Ende des waagerechten Griffs (Mitte am Pose-Punkt griffe) mit Scheibenhorn und
    20-kg-Scheibe am Pose-Punkt hoerner; beim Drücken schwenken die Griffe im Bogen nach oben und leicht vor."""
    return hebel_brustpresse_schraeg(hip_y, sitz, lehne, lehne_deg, lager, griffe, hoerner)


def latstange(pt, breit=0.90, rot=0.0):
    """Latzugstange am Pose-Punkt pt (Mitte): gerade 90 cm, Enden 30° nach unten gekröpft (120 cm), Ø 28 mm, quer."""
    def rel(x, z=0.0):
        return {'at': 'p:' + pt, 'off': [x, 0.0, z]}
    h = breit / 2
    out = [rohr(rel(-h), rel(h), 0.014, METALL, 0.8)]
    for d in (-1, 1):
        out.append(rohr(rel(d * h), rel(d * (h + 0.13), -0.075), 0.014, METALL, 0.8))
    out.append(rohr(rel(-0.02, 0.0), rel(0.02, 0.0), 0.025, '#2B2F38'))               # Öse
    return out


def parallelgriff(pt, abstand=0.55):
    """Breiter Parallelgriff am Pose-Punkt pt (Öse, Mitte des Querholms): Querholm 70 cm; zwei Neutralgriffe (Ø 3 cm,
    14 cm lang, längs) abstand auseinander, 8 cm unter dem Holm, je zwei Streben zum Holm."""
    def rel(x, y=0.0, z=0.0):
        return {'at': 'p:' + pt, 'off': [x, y, z]}
    h = abstand / 2
    out = [rohr(rel(-0.35), rel(0.35), 0.014, METALL, 0.8)]
    for d in (-1, 1):
        out.append(rohr(rel(d * h, -0.07, -0.08), rel(d * h, 0.07, -0.08), 0.016, '#2B2F38'))
        for yy in (-0.07, 0.07):
            out.append(rohr(rel(d * h, yy, -0.08), rel(d * h), 0.008, METALL, 0.8))
    out.append(rohr(rel(-0.02), rel(0.02), 0.025, '#2B2F38'))                         # Öse
    return out


# ---------- Unterstützte Klimmzugmaschine (stapelmaschine-oberkoerper.md, #1914) ----------
KZM_GRIFF = 2.30       # Griffe oben (Mitte)
KZM_KINN_Y = -0.20     # gerade Mittelstange für den Untergriff 20 cm vor den Schultern (Kopf frei)


def klimmzugmaschine(pad0, schiene_y=0.62, stapel_pt='ST', pad_pt='PD'):
    """Blick der knienden Person nach vorn (−y). Kniepolster 40 × 30 × 6 cm auf einem Schlitten, der an einer senkrechten
    Schiene hinter den Unterschenkeln (schiene_y) gleitet; es folgt dem Pose-Punkt pad_pt (Mitte der Oberseite,
    Ausgangslage pad0). Säule mit Stapel und zwei Ständer hinten, Ausleger oben, vorn offen; die obersten 6 Platten folgen stapel_pt (Ausgangslage 0, sie heben sich,
    wenn das Polster sinkt). Oben: Weitgriffe (Obergriff, Mitten 75 cm), Neutralgriffe innen (55 cm, 5 cm tiefer),
    gerade Mittelstange 20 cm vor den Schultern."""
    g = KZM_GRIFF
    out = [quader(-0.60, 0.60, -0.50, 0.90, 0.0, 0.04, SCHWARZ)]                       # Grundplatte 120 × 140
    for sx in (-1, 1):                                       # Ausleger oben von den hinteren Ständern nach vorn (vorn offen)
        out.append(quader(sx * 0.55 - 0.04, sx * 0.55 + 0.04, -0.34, 0.98, 2.66, 2.74, SCHWARZ))
    out.append(quader(-0.59, 0.59, -0.34, -0.26, 2.66, 2.74, SCHWARZ))                  # Querträger vorn
    # Säule mit Gewichtsstapel hinten
    sy = 0.80
    out.append(quader(-0.25, 0.25, sy + 0.10, sy + 0.18, 0.04, 2.74, SCHWARZ))
    out.append(quader(-0.59, 0.59, sy + 0.10, sy + 0.18, 2.66, 2.74, SCHWARZ))           # Querträger hinten
    for sx in (-1, 1):                                                                  # hintere Ständer
        out.append(quader(sx * 0.55 - 0.04, sx * 0.55 + 0.04, sy + 0.10, sy + 0.18, 0.04, 2.70, SCHWARZ))
    out.append(quader(-0.20, 0.20, sy + 0.08, sy + 0.10, 0.04, 2.20, '#16181E'))
    for x in (-0.06, 0.06):
        out.append(rohr([x, sy, 0.05], [x, sy, 2.10], 0.0125, METALL, 0.8))
    for i in range(20):
        z0 = 0.08 + i * 0.026
        pl = quader(-0.12, 0.12, sy - 0.06, sy + 0.06, z0, z0 + 0.025, '#24272F')
        if i >= 14:
            pl = dict(pl, pt=stapel_pt)
        out.append(pl)
    # Griffe: Weitgriff vom Längsträger nach innen, Neutralgriffe an Bügeln, Mittelstange am Querträger
    for sx in (-1, 1):
        out.append(rohr([sx * 0.51, 0.0, 2.70], [sx * 0.51, 0.0, g], 0.016, SCHWARZ))
        out.append(rohr([sx * 0.51, 0.0, g], [sx * 0.30, 0.0, g], 0.016, '#2A2E37'))
        out.append(rohr([sx * 0.275, 0.10, 2.66], [sx * 0.275, 0.10, g - 0.05], 0.014, SCHWARZ))
        out.append(rohr([sx * 0.275, 0.10, g - 0.05], [sx * 0.275, 0.22, g - 0.05], 0.016, '#2A2E37'))
        out.append(rohr([sx * 0.275, 0.22, g - 0.05], [sx * 0.275, 0.22, 2.66], 0.014, SCHWARZ))
        out.append(rohr([sx * 0.28, -0.30, 2.68], [sx * 0.28, KZM_KINN_Y, g], 0.016, SCHWARZ))
    out.append(rohr([-0.28, KZM_KINN_Y, g], [0.28, KZM_KINN_Y, g], 0.016, '#2A2E37'))
    # senkrechte Schiene hinter den Unterschenkeln, Schlitten mit Arm unter das Polster
    out.append(quader(-0.03, 0.03, schiene_y - 0.03, schiene_y + 0.03, 0.04, 1.50, SCHWARZ))
    out.append(quader(-0.03, 0.03, schiene_y + 0.03, sy - 0.06, 1.44, 1.50, SCHWARZ))
    px, py, pz = pad0
    pad = [quader(-0.20, 0.20, py - 0.15, py + 0.15, pz - 0.06, pz, POLSTER),
           quader(-0.03, 0.03, py - 0.02, schiene_y - 0.03, pz - 0.12, pz - 0.06, SCHWARZ),
           quader(-0.05, 0.05, schiene_y - 0.05, schiene_y + 0.05, pz - 0.20, pz - 0.04, '#2B2F38')]
    out += [dict(o, loc=[o['loc'][i] - pad0[i] for i in range(3)], pt=pad_pt) for o in pad]
    return out


def drehen_z90(props, um):
    """Requisiten aus achsparallelen Quadern (ohne Kippung) und Linien um +90° um die Hochachse durch um = (x, y)
    drehen (+x wird +y), z. B. einen Kabelturm, der sonst seitlich steht, hinter die Figur. Enden, die an Knochen oder
    Pose-Punkten hängen, bleiben."""
    cx, cy = um

    def rot(v):
        if isinstance(v, list) and len(v) == 3 and all(isinstance(c, (int, float)) for c in v):
            return [cx - (v[1] - cy), cy + (v[0] - cx), v[2]]
        return v
    out = []
    for o in props:
        o = dict(o)
        if o['t'] == 'box':
            assert not o.get('rot'), 'gekippte Quader lassen sich so nicht drehen'
            o['loc'] = rot(o['loc'])
            o['scale'] = [o['scale'][1], o['scale'][0], o['scale'][2]]
        elif o['t'] == 'line':
            o['from'], o['to'] = rot(o['from']), rot(o['to'])
        out.append(o)
    return out


def gerade_stange(pt, breit=0.50):
    """Gerade Stange des Kabelzugs (kabelzug.md): 50 cm, Ø 28 mm, mittige Öse; quer am Pose-Punkt pt (Mitte)."""
    def rel(x):
        return {'at': 'p:' + pt, 'off': [x, 0.0, 0.0]}
    return [rohr(rel(-breit / 2), rel(breit / 2), 0.014, METALL, 0.8), rohr(rel(-0.02), rel(0.02), 0.025, '#2B2F38')]


def hebel_hochrudern(hip_y, sitz, rolle, achse, griffe=('GL', 'GR'), hoerner=('HL', 'HR'), breit=0.30):
    """Hohes Rudern an der Hebelmaschine (hebelmaschine.md, #1895), Blick nach vorn (−y): Sitz 40 × 38 cm (Mitte unter
    den Hüftgelenken, hip_y, Höhe sitz) auf einer Säule, Knierollen (Ø 12 cm, 2 × 20 cm quer) mit Unterkante rolle =
    (y, z); Rahmen vorn: zwei Säulen bis zur Achse (y, z) = achse oben vorn, Lager bei x ±(breit + 0,08); je Seite ein
    Hebelarm von der Achse schräg nach hinten unten zum waagerechten Griff (Pose-Punkte griffe, Ø 32 mm, 20 cm quer,
    Hand bei x ±breit) und ein Scheibenhorn (Pose-Punkt hoerner, 25 cm nach außen) mit einer 20-kg-Scheibe (Ø 45 cm)."""
    ay, az = achse
    ry, rz = rolle
    out = [quader(-0.20, 0.20, hip_y - 0.19, hip_y + 0.19, sitz - 0.07, sitz, POLSTER),
           quader(-0.04, 0.04, hip_y - 0.05, hip_y + 0.05, 0.05, sitz - 0.07, SCHWARZ)]
    for x in (-0.11, 0.11):
        out.append({'t': 'line', 'from': [x - 0.10, ry, rz + 0.06], 'to': [x + 0.10, ry, rz + 0.06], 'r': 0.06,
                    'color': POLSTER})
    out.append(rohr([0.0, ry, rz + 0.06], [0.0, hip_y - 0.05, sitz - 0.07], 0.03))         # Rollenstütze
    out.append(quader(-0.06, 0.06, ay - 0.10, hip_y + 0.25, 0.0, 0.05, SCHWARZ))            # Längsträger
    lx = breit + 0.08
    out.append(quader(-lx - 0.06, lx + 0.06, ay - 0.06, ay + 0.06, 0.0, 0.05, SCHWARZ))     # Querträger am Boden
    for sx in (-1, 1):
        out.append(rohr([sx * (lx + 0.04), ay, 0.05], [sx * (lx + 0.04), ay, az], 0.035))    # Säule zum Lager
        out.append(rohr([sx * (lx - 0.03), ay, az], [sx * (lx + 0.07), ay, az], 0.05, METALL, 0.8))
    out.append(rohr([-(lx + 0.04), ay, az + 0.05], [lx + 0.04, ay, az + 0.05], 0.03))       # Querrohr oben
    for sx, g, h in ((1, griffe[0], hoerner[0]), (-1, griffe[1], hoerner[1])):
        out.append(rohr({'at': 'p:' + g, 'off': [-sx * 0.06, 0.0, 0.0]}, {'at': 'p:' + g, 'off': [sx * 0.14, 0.0, 0.0]},
                        0.016, '#2A2E37'))                                                      # Griff quer
        out.append(rohr({'at': 'p:' + g, 'off': [sx * 0.14, 0.0, 0.0]}, [sx * lx, ay, az], 0.03))     # Hebelarm
        out.append(rohr('p:' + h, {'at': 'p:' + h, 'off': [sx * 0.25, 0.0, 0.0]}, 0.025, METALL, 0.8))
        out.append({'t': 'line', 'from': {'at': 'p:' + h, 'off': [sx * 0.03, 0.0, 0.0]},
                    'to': {'at': 'p:' + h, 'off': [sx * 0.09, 0.0, 0.0]}, 'r': 0.225, 'color': '#24272F'})
    return out


# ---------- Überzug-Maschine (stapelmaschine-oberkoerper.md) ----------
def ueberzug_maschine(sitz, achse, lehne_y=0.14, polster=('PL', 'PR'), griffe=('handL', 'handR'), breit=0.50,
                      stapel_pt='STK'):
    """Überzug-Maschine, Blick nach vorn (−y): Sitz 40 × 40 cm (Höhe sitz) mit Beckengurt, Rückenlehne bei lehne_y bis
    90 cm; Achse (y, z) seitlich auf Höhe der Schultergelenke mit Kurvenscheiben (Ø 24 cm) außen bei x ±breit; je Seite
    ein Hebel von der Achse zum Ellbogenpolster (Pose-Punkte polster, Polster Ø 10 cm, 12 cm quer); Querstange zwischen
    den Händen mit Streben zu den Polstern; Turm mit Gewichtsstapel (20 × 5 kg) hinter der Lehne, die oberen 6 Platten
    folgen dem Pose-Punkt stapel_pt (Oberkante)."""
    ay, az = achse
    out = [quader(-0.20, 0.20, lehne_y - 0.40, lehne_y, sitz - 0.07, sitz, POLSTER),
           quader(-0.04, 0.04, lehne_y - 0.25, lehne_y - 0.15, 0.05, sitz - 0.07, SCHWARZ),
           quader(-0.20, 0.20, lehne_y, lehne_y + 0.08, sitz, 0.90, POLSTER),                  # Lehne
           quader(-0.21, 0.21, lehne_y - 0.24, lehne_y - 0.18, sitz + 0.10, sitz + 0.14, SCHWARZ),  # Gurt
           quader(-0.50, 0.50, lehne_y - 0.45, lehne_y + 0.75, 0.0, 0.05, SCHWARZ)]           # Rahmen am Boden
    for sx in (-1, 1):
        x = sx * (breit + 0.10)
        out.append(rohr([x, ay, 0.05], [x, ay, az], 0.035))                                  # Säule zur Achse
        out.append(rohr([x, ay, 0.05], [x, lehne_y + 0.55, 0.05], 0.03))
        out.append({'t': 'line', 'from': [sx * (breit + 0.02), ay, az], 'to': [sx * (breit + 0.05), ay, az],
                    'r': 0.12, 'color': '#24272F'})                                             # Kurvenscheibe
        out.append(rohr([sx * breit, ay, az], [x, ay, az], 0.03, METALL, 0.8))
        pt = polster[0] if sx > 0 else polster[1]
        out.append(rohr([sx * breit, ay, az], 'p:' + pt, 0.025))                              # Hebel
        out.append({'t': 'line', 'from': {'at': 'p:' + pt, 'off': [-sx * 0.12, 0.0, 0.0]}, 'to': 'p:' + pt,
                    'r': 0.05, 'color': POLSTER})
        h = griffe[0] if sx > 0 else griffe[1]
        out.append(rohr({'at': 'p:' + pt, 'off': [-sx * 0.06, 0.0, 0.0]}, h, 0.012, METALL, 0.8))
    out.append(rohr({'at': griffe[0], 'off': [0.06, 0.0, 0.0]}, {'at': griffe[1], 'off': [-0.06, 0.0, 0.0]}, 0.016,
                    '#2A2E37'))                                                               # Querstange
    sy = lehne_y + 0.55                                                                       # Turm mit Stapel
    out.append(quader(-0.20, 0.20, sy - 0.10, sy + 0.15, 0.05, 1.80, '#16181E'))
    for i in range(14):
        z0 = 0.08 + i * 0.026
        out.append(quader(-0.12, 0.12, sy - 0.19, sy - 0.07, z0, z0 + 0.025, '#24272F'))
    out.append({'t': 'box', 'loc': [0.0, 0.0, -0.078], 'scale': [0.12, 0.06, 0.078], 'color': '#24272F',
                'pt': stapel_pt})
    for x in (-0.06, 0.06):
        out.append(rohr([x, sy - 0.13, 0.05], [x, sy - 0.13, 1.75], 0.0125, METALL, 0.8))
    return out
