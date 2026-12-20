"""Geräte nach den Gerätebeschreibungen (docs/bewegungsablaeufe/geraete/*.md, Issues #1883–#1918) als Requisiten für
render.py: Quader ('box'), Zylinder zwischen zwei Punkten ('line') und die gehaltenen Geräte aus render.py. Maße in m,
Weltkoordinaten der Bewegungen (x nach links der Figur, vorn = −y, z nach oben).

Jedes Gerät wird erst gebaut, wenn eine Übung es braucht, und dann nach seiner Beschreibung.
"""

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
