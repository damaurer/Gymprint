#!/bin/bash
# Prüft den Bodenkontakt ohne Rendern: tiefster Punkt des Körpers je Bild ohne Korrektur (ADR 0118).
# Aufruf: bin/boden.sh <arbeitsordner> [slug ...]   Ausgabe: slug, tiefster und höchster Tiefpunkt in Metern
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
work=${1:?Arbeitsordner angeben}; shift
slugs=("$@")
if [ ${#slugs[@]} -eq 0 ]; then
  for f in "$here"/uebungen/*.json; do slugs+=("$(basename "$f" .json)"); done
fi
for slug in "${slugs[@]}"; do
  RIG="$work/rig_oa.blend" EX="$here/uebungen/$slug.json" OUTDIR=/tmp/boden-unused FRAMES=all CHECK=1 \
    python3 "$here/render.py" 2>/dev/null | awk -v s="$slug" '$1=="low"{v=$3; if(n==0||v<lo)lo=v; if(n==0||v>hi)hi=v; n++}
      END{printf "%-40s %8.3f %8.3f\n", s, lo, hi}'
done
