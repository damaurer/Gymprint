#!/bin/bash
# Baut das Image des Render-Dienstes (ADR 0118). Aufruf: tools/animation/service/build.sh <tag> [arbeitsordner]
# Das Rig entsteht mit bin/rig.sh (git, Node, Python 3.13 mit bpy) und kommt in einen eigenen Build-Kontext.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
tag=${1:?Tag angeben, z. B. ghcr.io/damaurer/gymprint-renderer:1}
work=${2:-$(mktemp -d)}
[ -f "$work/rig_oa.blend" ] || "$here/bin/rig.sh" "$work"
context=$(mktemp -d)
trap 'rm -rf "$context"' EXIT
cp "$here/render.py" "$here/haende.py" "$here/exfile.py" "$here/variante.py" "$here/zuordnung.py" "$here/zuordnung.json" "$work/rig_oa.blend" "$work/rig_oa_info.json" "$context/"
mkdir "$context/bewegungen" && cp "$here/bewegungen/lib.py" "$context/bewegungen/"
# Clips, die die App schon mitbringt (Stapellauf), rendert der Dienst nicht noch einmal
cp "$here/../../frontend/public/exercise-media/manifest.json" "$context/app-manifest.json"
cp -r "$here/uebungen" "$context/uebungen"
mkdir "$context/service" && cp "$here/service/renderer.py" "$context/service/"
docker build -f "$here/service/Dockerfile" -t "$tag" "$context"
echo "Image: $tag (Digest nach dem Push in GYMPRINT_RENDERER_IMAGE eintragen)"
