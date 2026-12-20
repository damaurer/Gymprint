#!/usr/bin/env python3
"""Vergleichsbogen der Köpfe (koepfe.py): je Kopf ein Rig, Porträt vorn, Porträt links vorn und Kniebeuge.

Aufruf: python3 bin/koepfe.py <arbeitsordner> <out.png> [kopf ...]   (Arbeitsordner wie bei bin/rig.sh, mit oa_male.glb)
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(here, 'bin'))
from kontaktbogen import font  # noqa: E402

TITLE = {'marshmallow': 'Marshmallow mit Orbit', 'luchador': 'Luchador', 'fuchs': 'Origami-Fuchs', 'fechten': 'Fechtmaske',
         'visier': 'Visierhelm', 'gasmaske': 'Gasmaske', 'taucher': 'Taucherhelm', 'disco': 'Spiegelkugel',
         'visier_schwarz': 'Visier schwarz', 'visier_gold': 'Visier Gold', 'visier_augen': 'Visier Pixelaugen',
         'visier_logo': 'Visier Logo', 'visier_scanner': 'Visier Scanner', 'visier_katze': 'Visier Katze',
         'visier_kuppel': 'Visier Kuppel', 'schwarz_cyan': 'Schwarz Cyan', 'schwarz_streifen': 'Schwarz Streifen',
         'schwarz_verlauf': 'Schwarz Verlauf', 'schwarz_welle': 'Schwarz Welle', 'scanner_cyan': 'Scanner Cyan',
         'scanner_gold': 'Scanner Gold', 'scanner_doppel': 'Scanner Doppel', 'scanner_kamm': 'Scanner Kamm'}
VIEWS = [('vorn', 'ex-curl', {'cam': [.75, -1.45, 1.78], 'target': [0, .01, 1.63], 'lens': 70}, 0),
         ('links', 'ex-curl', {'cam': [-1.1, -1.2, 1.8], 'target': [0, .01, 1.63], 'lens': 70}, 0),
         ('kniebeuge', 'ex-squat', {}, 22)]


def main():
    work, out = sys.argv[1], sys.argv[2]
    heads = sys.argv[3:] or list(TITLE)
    tmp = os.path.join(work, 'koepfe'); os.makedirs(tmp, exist_ok=True)
    for name, base, over, _ in VIEWS:
        ex = {**json.load(open(os.path.join(here, 'uebungen', base + '.json'))), **over}
        json.dump(ex, open(os.path.join(tmp, name + '.json'), 'w'))
    for h in heads:
        rig = os.path.join(tmp, f'rig_{h}.blend')
        env = {**os.environ, 'OA': os.path.join(work, 'oa_male.glb'), 'OUT': rig, 'LOGO': os.path.join(here, 'gymprint-logo.png'), 'HEAD': h}
        subprocess.run([sys.executable, os.path.join(here, 'build_oa.py')], env=env, check=True, capture_output=True)
        for name, _, _, frame in VIEWS:
            env = {**os.environ, 'RIG': rig, 'EX': os.path.join(tmp, name + '.json'), 'OUTDIR': os.path.join(tmp, h, name),
                   'FRAMES': str(frame), 'RES': '480', 'SAMPLES': '16', 'BLOOM': '1'}
            subprocess.run([sys.executable, os.path.join(here, 'render.py')], env=env, check=True, capture_output=True)
        print(h, flush=True)
    W, th = 480, 480 + 240 + 50
    cols = 5 if len(heads) % 5 == 0 else min(4, len(heads)); rows = (len(heads) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * W, rows * th), (6, 7, 12)); d = ImageDraw.Draw(sheet); f = font(28)
    for i, h in enumerate(heads):
        x, y = (i % cols) * W, (i // cols) * th
        d.text((x + 14, y + 10), f'{i + 1} {TITLE[h]}', fill=(34, 230, 255), font=f)
        img = lambda v, fr: Image.open(os.path.join(tmp, h, v, f'f{fr:03d}.png'))  # noqa: E731
        sheet.paste(img('vorn', 0), (x, y + 50))
        sheet.paste(img('links', 0).resize((240, 240)), (x, y + 530))
        sheet.paste(img('kniebeuge', 22).crop((80, 60, 400, 380)).resize((240, 240)), (x + 240, y + 530))
    sheet.save(out)
    print(out)


if __name__ == '__main__':
    main()
