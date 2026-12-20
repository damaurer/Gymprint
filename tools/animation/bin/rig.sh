#!/bin/bash
# Baut das Rig aus Open Anatomy 3D (CC BY 4.0). Aufruf: [HEAD=<kopf>] bin/rig.sh <arbeitsordner> (Köpfe: koepfe.py)
# Braucht git, Node (npx) und Python 3.13 mit bpy (pip install bpy).
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
work=${1:?Arbeitsordner angeben}
mkdir -p "$work"
if [ ! -d "$work/open-anatomy-3d" ]; then
  git clone --depth 1 https://github.com/MervinR07/open-anatomy-3d.git "$work/open-anatomy-3d"
fi
# Die GLB-Dateien sind meshopt-komprimiert; Blender liest sie erst entpackt.
npx -y @gltf-transform/cli@4 copy "$work/open-anatomy-3d/packages/open-anatomy-3d/models/anatomy-male.glb" "$work/oa_male.glb"
OA="$work/oa_male.glb" OUT="$work/rig_oa.blend" LOGO="$here/gymprint-logo.png" python3 "$here/build_oa.py"
echo "Rig: $work/rig_oa.blend"
