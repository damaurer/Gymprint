"""Schreibt alle Bewegungen als uebungen/m-*.json. Aufruf: python3 tools/animation/bewegungen/bauen.py"""
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import continuous, feet_on_floor, floor_vias, hands_on_floor  # noqa: E402
MODULES = ['arme', 'mobilitaet', 'druecken', 'schulter', 'beine', 'ziehen', 'rumpf', 'kondition', 'beinisolation']


def motions():
    out = {}
    for name in MODULES:
        module = importlib.import_module(name)
        spec = getattr(module, 'SPEC', {})
        for mid, m in module.M.items():
            if mid in out:
                raise SystemExit(f'{mid} doppelt')
            if mid not in spec:
                raise SystemExit(f'{mid}: Spezifikation fehlt')
            if m.get('ground') == 'none':  # ohne Bodenkorrektur: Füße und Hände nie unter den Boden
                fix = lambda p, an=m.get('anchor'): hands_on_floor(feet_on_floor(p, an), an)
                m = {**m, 'poses': {k: fix(p) for k, p in m['poses'].items()}}
            m = {**m, 'poses': continuous(m['poses'], m['seq'])}  # Überblendung ohne Umweg über ±180 Grad
            if m.get('ground') == 'none':
                m = floor_vias(m, fix)
            out[mid] = {**m, 'spec': spec[mid]}
    return out


def main():
    target = os.path.join(os.path.dirname(HERE), 'uebungen')
    all_motions = motions()
    for mid, m in all_motions.items():
        with open(os.path.join(target, mid + '.json'), 'w') as f:
            json.dump({'id': mid, **m}, f, separators=(',', ':'))
            f.write('\n')
    print(len(all_motions), 'Bewegungen')


if __name__ == '__main__':
    main()
