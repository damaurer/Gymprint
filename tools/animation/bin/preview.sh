#!/bin/bash
# Schnelle Vorschau beim Bauen einer Pose: rendert den Beginn der ersten drei Abschnitte klein nebeneinander.
# Aufruf: bin/preview.sh <arbeitsordner> <slug>  → <arbeitsordner>/preview/<slug>.png
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
work=${1:?Arbeitsordner angeben}; slug=${2:?Slug angeben}
ex="$here/uebungen/$slug.json"; out="$work/preview/$slug"
rm -rf "$out"; mkdir -p "$out"
frames=$(python3 -c "import sys;sys.path.insert(0,'$here');from exfile import load;s=load(sys.argv[1])['seq'];i=0;o=[]
for a,b,n in s: o.append(i); i+=n
print(','.join(map(str,o[:3])))" "$ex")
RIG="$work/rig_oa.blend" EX="$ex" OUTDIR="$out" FRAMES=$frames RES=300 SAMPLES=8 python3 "$here/render.py" > "$out/log" 2>&1
inputs=(); for f in "$out"/f*.png; do inputs+=(-i "$f"); done
ffmpeg -loglevel error -y "${inputs[@]}" -filter_complex "hstack=inputs=$(( ${#inputs[@]} / 2 ))" "$work/preview/$slug.png"
echo "$work/preview/$slug.png"
