#!/bin/bash
# Kontaktbogen einer Charge zur Durchsicht: je Übung Start, Arbeitsphase und Mitte des Rückwegs in einer Zeile.
# Aufruf: bin/kontaktbogen.sh <arbeitsordner> <ausgabe.png> [slug ...]
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
work=${1:?Arbeitsordner angeben}; target=${2:?Ausgabedatei angeben}; shift 2
slugs=("$@")
if [ ${#slugs[@]} -eq 0 ]; then for d in "$work"/out/*/; do slugs+=("$(basename "$d")"); done; fi
rows=()
for slug in "${slugs[@]}"; do
  ex="$here/uebungen/$slug.json"; frames="$work/out/$slug/frames"
  [ -d "$frames" ] || continue
  read -r a b c < <(python3 -c "import sys;sys.path.insert(0,'$here');from exfile import load;s=load(sys.argv[1])['seq'];i=0;o=[]
for x in s: o.append(i); i+=x[2]
mid=o[2]+s[2][2]//2 if len(s)>2 else i-1
print(o[0], o[1] if len(o)>1 else i//2, mid)" "$ex")
  row="$work/preview/row-$slug.png"; mkdir -p "$work/preview"
  ffmpeg -loglevel error -y -i "$(printf "%s/f%03d.png" "$frames" "$a")" -i "$(printf "%s/f%03d.png" "$frames" "$b")" \
    -i "$(printf "%s/f%03d.png" "$frames" "$c")" \
    -filter_complex "[0][1][2]hstack=inputs=3,scale=720:-1,drawtext=text='$slug':x=12:y=12:fontsize=22:fontcolor=white" "$row"
  rows+=(-i "$row")
done
if [ ${#rows[@]} -eq 2 ]; then cp "${rows[1]}" "$target"
else ffmpeg -loglevel error -y "${rows[@]}" -filter_complex "vstack=inputs=$(( ${#rows[@]} / 2 ))" "$target"; fi
echo "$target"
