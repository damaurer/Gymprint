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
