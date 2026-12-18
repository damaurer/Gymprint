"""Schreibt alle Bewegungen als uebungen/m-*.json. Aufruf: python3 tools/animation/bewegungen/bauen.py"""
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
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
            out[mid] = {**m, 'spec': spec[mid]}
    return out


def main():
    target = os.path.join(os.path.dirname(HERE), 'uebungen')
    for mid, m in motions().items():
        with open(os.path.join(target, mid + '.json'), 'w') as f:
            json.dump({'id': mid, **m}, f, separators=(',', ':'))
            f.write('\n')
    print(len(motions()), 'Bewegungen')


if __name__ == '__main__':
    main()
