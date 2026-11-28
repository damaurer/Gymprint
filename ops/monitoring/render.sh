#!/bin/sh
# Setzt ${GYMPRINT_…}-Platzhalter einer Vorlage aus der Umgebung ein (#124, ADR 0097). Prometheus, Alertmanager und
# Blackbox lesen keine Umgebungsvariablen in ihrer Konfiguration; die Container rufen dieses Skript beim Start auf und
# schreiben das Ergebnis in ihr tmpfs. Fehlt eine Variable, bricht der Start ab (kein stiller Leerwert).
# Aufruf: render.sh <vorlage> <ziel> [<vorlage> <ziel> …]
set -eu
while [ "$#" -ge 2 ]; do
    template=$1 target=$2
    shift 2
    # shellcheck disable=SC2016 # Muster für die Platzhalter, keine Ersetzung
    missing=$(grep -o '\${GYMPRINT_[A-Z0-9_]*}' "$template" | sort -u | while read -r ref; do
        name=${ref#\$\{}
        name=${name%\}}
        value=
        eval "set +u; value=\${$name-__unset__}"
        [ "$value" = "__unset__" ] && echo "$name"
    done || true)
    if [ -n "$missing" ]; then
        echo "render.sh: $template braucht $(echo "$missing" | tr '\n' ' ')" >&2
        exit 1
    fi
    awk '{
        line = $0
        while (match(line, /\$\{GYMPRINT_[A-Z0-9_]*\}/)) {
            name = substr(line, RSTART + 2, RLENGTH - 3)
            line = substr(line, 1, RSTART - 1) ENVIRON[name] substr(line, RSTART + RLENGTH)
        }
        print line
    }' "$template" > "$target"
done
