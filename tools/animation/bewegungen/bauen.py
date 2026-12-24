"""Schreibt alle Bewegungen als uebungen/m-*.json bzw. a-*.json. Aufruf: python3 tools/animation/bewegungen/bauen.py
[modul ...] (ohne Module alle)."""
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import feinschliff  # noqa: E402
import armfluss  # noqa: E402
import griffseite  # noqa: E402
import handrichtung  # noqa: E402
import sitzfuss  # noqa: E402
from lib import continuous, feet_on_floor, floor_vias, hands_on_floor  # noqa: E402
MODULES = ['arme', 'mobilitaet', 'druecken', 'schulter', 'beine', 'ziehen', 'rumpf', 'kondition', 'beinisolation']
# Neubau nach den Bewegungsabläufen (Epic #1861): je Übung eine Bewegung a-<slug> mit Messprüfung (SOLL, messung.py)
ABLAUF = ['ablauf_hip_abduction', 'ablauf_hip_adduction', 'ablauf_knee_extension', 'ablauf_knee_flexion', 'ablauf_calf_raise',
          'ablauf_chest_fly', 'ablauf_carry', 'ablauf_anti_extension', 'ablauf_anti_rotation', 'ablauf_lunge',
          'ablauf_sprint', 'ablauf_rotation', 'ablauf_cardio', 'ablauf_jump', 'ablauf_olympic', 'ablauf_squat',
          'ablauf_core_flexion', 'ablauf_core_flexion2', 'ablauf_hinge',
          'ablauf_horizontal_pull', 'ablauf_horizontal_press', 'ablauf_vertical_press',
          'ablauf_shoulder_raise', 'ablauf_mobility', 'ablauf_mobility2',
          'ablauf_vertical_pull', 'ablauf_elbow_extension', 'ablauf_elbow_flexion']


def soll_pruefen(mid, m, soll):
    """Posen gegen die Werte der Beschreibung messen; 'Weg': {Punkt: (von, nach, (dx, dy, dz))} in cm."""
    from messung import pruefe, punkte
    fehler = []
    for name, werte in soll.items():
        if name == 'Weg':
            for k, (a, b, d) in werte.items():
                pa, _ = punkte(m['poses'][a], m['anchor'])
                pb, _ = punkte(m['poses'][b], m['anchor'])
                for i, axis in enumerate('xyz'):
                    ist = pb[k][i] - pa[k][i]
                    if d[i] is not None and abs(ist - d[i]) > 2.0:
                        fehler.append(f'{mid} Weg {k}.{axis} {a}→{b}: {ist:.1f} cm statt {d[i]} cm')
        else:
            fehler += pruefe(mid, name, m['poses'][name], m['anchor'], werte)
    return fehler


def spec_posen(spec, poses):
    """Texte der Spezifikation an vorhandene Posen: Bei dichten Zwischenposen fehlt oft genau das genannte Bild, dann das nächste."""
    def nahe(k):
        zahl = lambda p: int(p[1:]) if p[1:].isdigit() else 0
        gleich = [p for p in poses if p[0] == k[0]]
        return k if k in poses or not gleich else min(gleich, key=lambda p: abs(zahl(p) - (zahl(k) or 999)))
    return {**spec, 'pose': {nahe(k): v for k, v in spec['pose'].items()}} if 'pose' in spec else spec


def motions(only=None):
    out = {}
    fehler = []
    for name in only or MODULES + ABLAUF:
        module = importlib.import_module(name)
        spec = getattr(module, 'SPEC', {})
        for mid, m in module.M.items():
            if mid in out:
                raise SystemExit(f'{mid} doppelt')
            if mid not in spec:
                raise SystemExit(f'{mid}: Spezifikation fehlt')
            m = sitzfuss.stellen(mid, m)
            if name in griffseite.MODULE and mid[2:] not in griffseite.EIGEN:
                m, _ = griffseite.richten(mid, m)
            if m.get('ground') == 'none':  # ohne Bodenkorrektur: Füße und Hände nie unter den Boden
                # "knoechel": kleinste Höhe von Sprung- und Zehengelenk, wenn nicht die Sohle, sondern die Ferse aufliegt
                fix = lambda p, an=m.get('anchor'), k=m.get('knoechel', (0.088, 0.045)): hands_on_floor(
                    feet_on_floor(p, an, *k), an)
                if name in griffseite.MODULE:
                    fix = griffseite.boden(m, fix, mid)
                m = {**m, 'poses': {k: fix(p) for k, p in m['poses'].items()}}
            m = {**m, 'poses': continuous(m['poses'], m['seq'])}  # Überblendung ohne Umweg über ±180 Grad
            if m.get('ground') == 'none':
                m = floor_vias(m, fix)
            if name in ABLAUF:
                fehler += soll_pruefen(mid, m, module.SOLL[mid])
            if name in handrichtung.MODULE:  # ältere Muster: Hände und Arme gegen die Griffart, Fluss, Sohle, Bildausschnitt
                m = feinschliff.schleifen(mid, handrichtung.richten(mid, feinschliff.zwischenposen(mid, m))[0])
            if name in ('ablauf_mobility', 'ablauf_mobility2'):  # Unterarme und Hände ohne Umklappen
                m = armfluss.glatt(m)
            if name in griffseite.MODULE and len(m['poses']) > feinschliff.DICHT:
                m = {**m, 'standbild': min(feinschliff.standbild(m), sum(s[2] for s in m['seq']) - 1)}  # dichte Zwischenposen: weiteste Pose statt fast der Ausgangslage
            out[mid] = {**m, 'spec': spec_posen(spec[mid], m['poses'])}
    if fehler:
        raise SystemExit('Abweichung von der Beschreibung:\n' + '\n'.join(fehler))
    return out


def main():
    target = os.path.join(os.path.dirname(HERE), 'uebungen')
    all_motions = motions(sys.argv[1:] or None)  # nur diese Module, z. B. ablauf_hip_abduction
    for mid, m in all_motions.items():
        with open(os.path.join(target, mid + '.json'), 'w') as f:
            json.dump({'id': mid, **m}, f, separators=(',', ':'))
            f.write('\n')
    print(len(all_motions), 'Bewegungen')


if __name__ == '__main__':
    main()
