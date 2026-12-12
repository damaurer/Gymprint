#!/bin/bash
# Rendert Übungen und kodiert Clip und Standbild (ADR 0118).
# Aufruf: bin/render.sh <arbeitsordner> [slug ...]   (ohne Slug: alle unter uebungen/, Fertiges wird übersprungen)
# Ergebnis je Übung: <arbeitsordner>/out/<slug>/clip.mp4, poster.webp, meta.json; danach
#   node frontend/tools/exercise-media.mjs publish <arbeitsordner>/out
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
work=${1:?Arbeitsordner angeben}; shift
RES=${RES:-480}; SAMPLES=${SAMPLES:-16}; FPS=24
slugs=("$@")
if [ ${#slugs[@]} -eq 0 ]; then
  for f in "$here"/uebungen/*.json; do slugs+=("$(basename "$f" .json)"); done
fi
for slug in "${slugs[@]}"; do
  ex="$here/uebungen/$slug.json"; out="$work/out/$slug"
  [ -f "$out/clip.mp4" ] && [ "$out/clip.mp4" -nt "$ex" ] && continue
  rm -rf "$out"; mkdir -p "$out/frames"
  RIG="$work/rig_oa.blend" EX="$ex" OUTDIR="$out/frames" FRAMES=all RES=$RES SAMPLES=$SAMPLES BLOOM=1 \
    python3 "$here/render.py" > "$out/render.log" 2>&1 || { echo "Fehler bei $slug, siehe $out/render.log"; continue; }
  # Standbild: Beginn des zweiten Abschnitts (Arbeitsphase); Länge aus dem Ablauf
  read -r poster frames < <(python3 -c "import sys;sys.path.insert(0,'$here');from exfile import load;e=load(sys.argv[1]);s=e['seq'];print(s[0][2] if len(s)>1 else 0, sum(x[2] for x in s))" "$ex")
  ffmpeg -loglevel error -y -framerate $FPS -i "$out/frames/f%03d.png" -c:v libx264 -profile:v main -pix_fmt yuv420p \
    -crf 27 -preset slow -movflags +faststart -an "$out/clip.mp4"
  ffmpeg -loglevel error -y -framerate $FPS -i "$out/frames/f%03d.png" -c:v libvpx-vp9 -b:v 0 -crf 40 -pix_fmt yuv420p \
    -row-mt 1 -deadline good -cpu-used 2 -an "$out/clip.webm"
  ffmpeg -loglevel error -y -i "$(printf "%s/frames/f%03d.png" "$out" "$poster")" -c:v libwebp -quality 78 "$out/poster.webp"
  printf '{"frames": %d, "fps": %d, "size": %d}\n' "$frames" $FPS "$RES" > "$out/meta.json"
  echo "$slug: $(stat -c%s "$out/clip.mp4") Bytes"
done
