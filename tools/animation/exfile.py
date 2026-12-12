"""Liest eine Übungs- oder Musterdatei; eine Variante mit "base" übernimmt die Grunddatei und überschreibt einzelne Schlüssel."""
import json
import os


def load(path):
    ex = json.load(open(path))
    if 'base' in ex:
        base = load(os.path.join(os.path.dirname(path), ex['base'] + '.json'))
        ex = {**base, **{k: v for k, v in ex.items() if k != 'base'}}
    return ex
