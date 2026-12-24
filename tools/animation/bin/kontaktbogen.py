"""Kontaktbogen einer Charge zur Durchsicht (ADR 0118): je Clip Start, Arbeitsposition und Mitte des Rückwegs, darunter
Bewegung, Gerät und die Übungen, die ihn zeigen. Liest das Ergebnis des Stapellaufs (stapel.py).

Aufruf: python3 tools/animation/bin/kontaktbogen.py <media> <ausgabe.jpg> [bewegung ...]
Mehr als 40 Clips werden auf mehrere Seiten verteilt (<ausgabe>-1.jpg, -2.jpg, …).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from exfile import load  # noqa: E402
from variante import look  # noqa: E402

LIB = os.path.join(HERE, '..', '..', 'docs', 'daten', 'uebungen-grundbestand.json')
CELL, COLS, PER_PAGE, TEXT = 200, 2, 40, 64


def frames_of(motion):
    """Bildnummern: Start, Arbeitsposition (Beginn des zweiten Abschnitts) und Mitte des Rückwegs. Zwischenposen eines
    Verlaufs (`O_1`, `O_2`, … der Bewegungsabläufe) beginnen keinen Abschnitt."""
    starts, i = [], 0
    for segment in motion['seq']:
        if not re.search(r'_\d+$', segment[0]):
            starts.append(i)
        i += segment[2]
    starts.append(i)
    work = starts[1] if len(starts) > 2 else i // 2
    back = (starts[2] + starts[3]) // 2 if len(starts) > 3 else i - 1
    return [0, min(work, i - 1), min(back, i - 1)]


def grab(video, numbers, work):
    out = []
    for n in numbers:
        target = os.path.join(work, f'{os.path.basename(video)}-{n}.png')
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', video, '-vf', f'select=eq(n\\,{n})', '-frames:v', '1',
                        target], check=True)
        out.append(Image.open(target).convert('RGB').resize((CELL, CELL)))
    return out


def font(size):
    for path in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/dejavu/DejaVuSans.ttf'):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap(draw, text, width, f):
    lines, line = [], ''
    for word in text.split(' '):
        probe = (line + ' ' + word).strip()
        if draw.textlength(probe, font=f) > width and line:
            lines.append(line)
            line = word
        else:
            line = probe
    return lines + [line]


def main():
    media, target = sys.argv[1], sys.argv[2]
    only = set(sys.argv[3:])
    manifest = json.load(open(os.path.join(media, 'manifest.json')))
    assignment = json.load(open(os.path.join(HERE, 'zuordnung.json')))
    exercises = {e['id']: e for e in json.load(open(LIB))['exercises']}
    clips = {}
    for slug, entry in manifest['clips'].items():
        a = assignment.get(slug) or {}
        if not a.get('motion') or (only and a['motion'] not in only):
            continue
        eq = (a.get('gear') or look(exercises[slug]['equipment'])) + (' Neutralgriff' if a.get('axis') == 'y' else '')
        clip = clips.setdefault(entry['video'], {'motion': a['motion'], 'eq': eq, 'names': []})
        clip['names'].append(exercises[slug]['nameDe'])
    items = sorted(clips.items(), key=lambda c: (c[1]['motion'], c[1]['eq']))
    pages = [items[i:i + PER_PAGE] for i in range(0, len(items), PER_PAGE)]
    title, small = font(15), font(12)
    written = []
    with tempfile.TemporaryDirectory() as work:
        for number, page in enumerate(pages, 1):
            rows = (len(page) + COLS - 1) // COLS
            sheet = Image.new('RGB', (COLS * 3 * CELL + (COLS - 1) * 12, rows * (CELL + TEXT)), '#0B0E14')
            draw = ImageDraw.Draw(sheet)
            for k, (video, clip) in enumerate(page):
                x0, y0 = (k % COLS) * (3 * CELL + 12), (k // COLS) * (CELL + TEXT)
                motion = load(os.path.join(HERE, 'uebungen', clip['motion'] + '.json'))
                for j, image in enumerate(grab(os.path.join(media, video), frames_of(motion), work)):
                    sheet.paste(image, (x0 + j * CELL, y0))
                draw.text((x0 + 6, y0 + CELL + 4), f"{clip['motion']} · {clip['eq']}", fill='#5CE1E6', font=title)
                names = wrap(draw, ', '.join(sorted(set(clip['names']))), 3 * CELL - 12, small)
                if len(names) > 3:
                    names = names[:3]
                    names[-1] += ' …'
                for n, line in enumerate(names):
                    draw.text((x0 + 6, y0 + CELL + 22 + n * 14), line, fill='#D8DEE9', font=small)
            out = target if len(pages) == 1 else target.replace('.jpg', f'-{number}.jpg')
            sheet.save(out, quality=82)
            written.append(out)
    print('\n'.join(written))


if __name__ == '__main__':
    main()
