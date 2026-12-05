#!/usr/bin/env bash
# Tests für ops/photon/photon-index.sh mit Platzhaltern für docker, curl und zstd (#81).
# Aufruf: ops/photon/test/photon-index.test.sh  (braucht nur bash und coreutils)
set -euo pipefail

SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/photon-index.sh"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

FAILURES=0
pass() { printf 'ok    %s\n' "$1"; }
failed() { printf 'FAIL  %s\n' "$1"; FAILURES=$((FAILURES + 1)); }
check() { if eval "$2"; then pass "$1"; else failed "$1"; fi; }

setup() {
    STUBS="$WORK/stubs-$RANDOM"
    mkdir -p "$STUBS"
    touch "$STUBS/calls"
    # docker: Container sind sofort gesund; die Stichprobe findet nur Postleitzahlen aus $STUBS/index
    cat > "$STUBS/docker" <<STUB
#!/usr/bin/env bash
echo "docker \$*" >> "$STUBS/calls"
case "\$1" in
    inspect) echo healthy ;;
    exec)
        q=\$(printf '%s\n' "\$@" | sed -n 's/^q=//p')
        line=\$(grep -F "\$q|" "$STUBS/index" 2>/dev/null || true)
        [[ -n "\$line" ]] && echo "{\"postcode\":\"\${line##*|}\"}"
        ;;
    run) if [[ "\$*" == *" import "* ]]; then cat > /dev/null; [[ ! -f "$STUBS/import-fails" ]] || exit 1; fi ;;
esac
exit 0
STUB
    # shellcheck disable=SC2016
    printf '#!/usr/bin/env bash\nwhile [[ $# -gt 0 ]]; do [[ $1 == -o ]] && : > "$2"; shift; done\n' > "$STUBS/curl"
    printf '#!/usr/bin/env bash\necho dump\n' > "$STUBS/zstd"
    chmod +x "$STUBS/docker" "$STUBS/curl" "$STUBS/zstd"
    printf 'Teststraße 1, Köln | 50672\n# Kommentar\nAndere Straße 2, Wien | 1060\n' > "$STUBS/samples"
}

run() {
    PHOTON_CONFIG=/nonexistent PHOTON_DOCKER="$STUBS/docker" PHOTON_CURL="$STUBS/curl" PHOTON_ZSTD="$STUBS/zstd" \
        PHOTON_STATE="$STUBS/state/photon-index" PHOTON_WORK="$STUBS/work" PHOTON_SAMPLES="$STUBS/samples" \
        PHOTON_READY_TIMEOUT=5 PHOTON_READY_INTERVAL=0 PHOTON_DUMP_URLS="${URLS-https://example.org/photon-dump-de.jsonl.zst}" \
        "$SCRIPT" "$@" > "$STUBS/out" 2>&1
}

state() { cat "$STUBS/state/photon-index" 2>/dev/null || true; }

line_of() { grep -n -- "$1" "$STUBS/calls" | tail -1 | cut -d: -f1; }

# --- Erster Index: Stichprobe besteht, umgeschaltet
setup
printf 'Teststraße 1, Köln|50672\nAndere Straße 2, Wien|1060\n' > "$STUBS/index"
check "update baut den ersten Index und schaltet um" "run update && [[ \$(state) == index-* ]]"
check "photon-next heißt erst nach der Stichprobe photon" "(( \$(line_of 'network connect --alias photon') > \$(line_of 'exec photon-next') ))"
check "Import mit Ländern und Sprachen" "grep -q 'import -import-file - -data-dir /photon/index-.* -languages de,en,fr,it -country-codes de,at,ch' '$STUBS/calls'"
check "kein zweiter Container auf demselben Index (Sperre der OpenSearch)" "! grep -q 'run -d --name photon ' '$STUBS/calls'"
check "photon-next wird nach dem Entfernen des alten zu photon" "(( \$(line_of 'rename photon-next photon') > \$(line_of 'rm -f photon$') ))"

# --- Zweiter Index: alter wird gelöscht
mkdir -p "$STUBS/state" && echo "index-200001010000" > "$STUBS/state/photon-index"
: > "$STUBS/calls"
check "update löscht den alten Index nach dem Umschalten" "run update && grep -q -- '-rf /photon/index-200001010000' '$STUBS/calls'"

# --- Stichprobe scheitert: alter bleibt aktiv, neuer wird gelöscht
setup
mkdir -p "$STUBS/state" && echo "index-alt" > "$STUBS/state/photon-index"
printf 'Teststraße 1, Köln|50672\n' > "$STUBS/index"
check "fehlgeschlagene Stichprobe bricht ab" "! run update"
check "der alte Index bleibt aktiv" "[[ \$(state) == index-alt ]]"
check "kein Umschalten" "! grep -q 'network connect' '$STUBS/calls'"
check "der neue Index wird gelöscht" "grep -q -- '-rf /photon/index-2' '$STUBS/calls'"
check "der alte Index bleibt erhalten" "! grep -q -- '-rf /photon/index-alt' '$STUBS/calls'"

# --- Import scheitert
setup
mkdir -p "$STUBS/state" && echo "index-alt" > "$STUBS/state/photon-index"
touch "$STUBS/import-fails"
check "fehlgeschlagener Import bricht ab, alter Index bleibt" "! run update && [[ \$(state) == index-alt ]] && ! grep -q 'name photon-next' '$STUBS/calls'"

# --- Ohne Adressen der Auszüge
setup
check "ohne PHOTON_DUMP_URLS kein Lauf" "! URLS='' run update && grep -q PHOTON_DUMP_URLS '$STUBS/out'"

(( FAILURES == 0 )) || { echo "$FAILURES Test(s) fehlgeschlagen"; exit 1; }
echo "Alle Tests bestanden"
