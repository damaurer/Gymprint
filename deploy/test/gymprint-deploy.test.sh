#!/usr/bin/env bash
# Tests für bin/gymprint-deploy und bin/gymprint-secret mit Platzhaltern für docker, cosign und curl (#53, ADR 0028).
# Aufruf: deploy/test/gymprint-deploy.test.sh  (braucht nur bash, flock und coreutils)
set -euo pipefail

SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/bin/gymprint-deploy"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

A="sha256:$(printf 'a%.0s' {1..64})"
B="sha256:$(printf 'b%.0s' {1..64})"
C="sha256:$(printf 'c%.0s' {1..64})"
REPO=registry.example/gymprint

FAILURES=0
pass() { printf 'ok    %s\n' "$1"; }
failed() { printf 'FAIL  %s\n' "$1"; FAILURES=$((FAILURES + 1)); }
check() { if eval "$2"; then pass "$1"; else failed "$1"; fi; }

setup() {
    HOME_DIR="$WORK/home-$RANDOM"
    STUBS="$WORK/stubs-$RANDOM"
    mkdir -p "$HOME_DIR" "$STUBS"
    touch "$HOME_DIR/.env" "$HOME_DIR/egress.local.txt" "$STUBS/unsigned" "$STUBS/unhealthy" "$STUBS/calls"
    mkdir -p "$HOME_DIR/secrets" && printf 'x' > "$HOME_DIR/secrets/GYMPRINT_DB_PASSWORD"

    # docker: merkt sich das gestartete Image, liefert eine Datenbank und einen Dump
    cat > "$STUBS/docker" <<EOF
#!/usr/bin/env bash
echo "docker \$*" >> "$STUBS/calls"
case "\$*" in
    *" up -d "*) grep -o 'sha256:[0-9a-f]*' "$HOME_DIR/state/image.env" > "$STUBS/running" ;;
    *" ps -q postgresql") echo db0 ;;
    *" exec -T postgresql pg_dump "*) echo DUMP ;;
esac
EOF
    # cosign: unsigniert sind die Digests in unsigned
    cat > "$STUBS/cosign" <<EOF
#!/usr/bin/env bash
echo "cosign \$*" >> "$STUBS/calls"
! grep -qF "\${2#*@}" "$STUBS/unsigned"
EOF
    # curl: bereit, solange das laufende Image nicht in unhealthy steht
    cat > "$STUBS/curl" <<EOF
#!/usr/bin/env bash
[[ -f "$STUBS/running" ]] && ! grep -qF "\$(cat "$STUBS/running")" "$STUBS/unhealthy"
EOF
    chmod +x "$STUBS"/docker "$STUBS"/cosign "$STUBS"/curl
}

run() {
    GYMPRINT_HOME="$HOME_DIR" GYMPRINT_DOCKER="$STUBS/docker" GYMPRINT_COSIGN="$STUBS/cosign" GYMPRINT_CURL="$STUBS/curl" \
        GYMPRINT_IMAGE_REPOSITORY="$REPO" GYMPRINT_COSIGN_IDENTITY="https://github.com/damaurer/Gymprint/.github/workflows/ci.yml@refs/heads/develop" \
        GYMPRINT_HEALTH_TIMEOUT=1 GYMPRINT_HEALTH_INTERVAL=0.2 GYMPRINT_BACKUP_KEEP="${KEEP:-14}" \
        "$SCRIPT" "$@" > "$WORK/out" 2>&1
}

state() { cat "$HOME_DIR/state/$1" 2>/dev/null || true; }

# --- Erstes Ausrollen
setup
check "erstes Ausrollen gelingt" "run deploy $A"
check "laufendes Image mit Digest in image.env" "[[ \$(state image.env) == GYMPRINT_IMAGE=$REPO@$A ]]"
check "current ist A, kein previous" "[[ \$(state current) == $A && -z \$(state previous) ]]"
check "Signatur mit Identität und Aussteller geprüft" \
    "grep -q -- 'cosign verify $REPO@$A --certificate-identity https://github.com/damaurer/Gymprint/.github/workflows/ci.yml@refs/heads/develop --certificate-oidc-issuer https://token.actions.githubusercontent.com' $STUBS/calls"
check "Pull per Digest" "grep -q -- 'docker pull --quiet $REPO@$A' $STUBS/calls"

# --- Zweites Ausrollen mit Sicherung
check "zweites Ausrollen gelingt" "run deploy $B"
check "current B, previous A" "[[ \$(state current) == $B && \$(state previous) == $A ]]"
check "Sicherung vor dem Ausrollen" "[[ \$(cat $HOME_DIR/backups/gymprint-*.dump) == DUMP ]]"
check "Sicherung nur für den Eigentümer lesbar" "[[ \$(stat -c %a $HOME_DIR/backups/gymprint-*.dump) == 600 ]]"

# --- Rücksprung
check "Rücksprung gelingt" "run rollback"
check "nach Rücksprung current A, previous B" "[[ \$(state current) == $A && \$(state previous) == $B ]]"
check "Rücksprung prüft die Signatur erneut" "[[ \$(grep -c 'cosign verify $REPO@$A' $STUBS/calls) == 2 ]]"
check "Verlauf enthält den Rücksprung" "grep -q 'rollback $A' $HOME_DIR/state/history.log"
check "status zeigt beide Images" "run status && grep -q \"laufend:   $A\" $WORK/out && grep -q \"vorherig:  $B\" $WORK/out"

# --- Neues Image startet nicht: automatischer Rücksprung
echo "$C" >> "$STUBS/unhealthy"
check "nicht startendes Image endet mit Fehler" "! run deploy $C"
check "danach läuft wieder A" "[[ \$(state image.env) == GYMPRINT_IMAGE=$REPO@$A && \$(cat $STUBS/running) == $A ]]"
check "current und previous unverändert" "[[ \$(state current) == $A && \$(state previous) == $B ]]"
check "Verlauf nennt Fehlschlag und Rücksprung" \
    "grep -q 'deploy-fehlgeschlagen $C' $HOME_DIR/state/history.log && grep -q 'auto-rollback $A' $HOME_DIR/state/history.log"

# --- Laufendes Image erneut ausrollen, das nicht mehr bereit wird (z. B. nach geänderten Dateien)
echo "$A" >> "$STUBS/unhealthy"
check "erneutes Ausrollen des laufenden Images endet mit Fehler" "! run deploy $A && grep -q 'bereits das laufende Image' $WORK/out"
check "previous bleibt für rollback erhalten" "[[ \$(state current) == $A && \$(state previous) == $B ]]"

# --- Unsigniertes Image
setup
run deploy "$A"
echo "$B" >> "$STUBS/unsigned"
check "unsigniertes Image abgelehnt" "! run deploy $B"
check "kein Pull und keine Änderung bei unsigniertem Image" \
    "! grep -q 'pull --quiet $REPO@$B' $STUBS/calls && [[ \$(state image.env) == GYMPRINT_IMAGE=$REPO@$A ]]"

# --- Eingaben
check "ungültiger Digest abgelehnt" "! run deploy sha256:abc && grep -q 'Ungültiger Digest' $WORK/out"
check "Tag statt Digest abgelehnt" "! run deploy latest"
check "unbekannter Befehl abgelehnt" "! run sh -c id"
check "SSH-Befehl mit angehängtem Befehl abgelehnt" \
    "! SSH_ORIGINAL_COMMAND=\"deploy $B; rm -rf /\" run && [[ \$(state current) == $A ]]"
check "SSH-Befehl deploy wird ausgeführt" "SSH_ORIGINAL_COMMAND=\"deploy $C\" run && [[ \$(state current) == $C ]]"
check "Rücksprung ohne vorheriges Image auf frischem Server abgelehnt" "setup; ! run rollback"

# --- Ohne Signaturprüfung kein Ausrollen
setup
check "ohne eingerichtete Prüfung abgelehnt" \
    "! GYMPRINT_HOME=$HOME_DIR GYMPRINT_DOCKER=$STUBS/docker GYMPRINT_COSIGN=$STUBS/cosign GYMPRINT_CURL=$STUBS/curl $SCRIPT deploy $A > $WORK/out 2>&1 && grep -q 'Keine Signaturprüfung' $WORK/out"

# --- Dateien nur auf dem Server (#123)
setup
rm "$HOME_DIR/secrets/GYMPRINT_DB_PASSWORD"
check "ohne Datenbank-Passwort in secrets/ abgelehnt" "! run deploy $A && grep -q 'GYMPRINT_DB_PASSWORD fehlt' $WORK/out && [[ -z \$(state current) ]]"
setup
rm "$HOME_DIR/egress.local.txt"
check "ohne egress.local.txt abgelehnt" "! run deploy $A && grep -q 'egress.local.txt fehlt' $WORK/out && ! grep -q 'pull' $STUBS/calls"

# --- Produktion: nur Images aus release.yml auf Tags (#123)
setup
RELEASE='^https://github\.com/damaurer/Gymprint/\.github/workflows/release\.yml@refs/tags/v[0-9]+\.[0-9]+\.[0-9]+$'
check "Identität als Muster hat Vorrang" "GYMPRINT_COSIGN_IDENTITY_REGEXP='$RELEASE' run deploy $A && grep -qF -- \"--certificate-identity-regexp $RELEASE --certificate-oidc-issuer\" $STUBS/calls"
check "Muster passt nur auf Release-Tags" \
    "[[ https://github.com/damaurer/Gymprint/.github/workflows/release.yml@refs/tags/v1.2.3 =~ \$RELEASE ]] && ! [[ https://github.com/damaurer/Gymprint/.github/workflows/ci.yml@refs/heads/develop =~ \$RELEASE ]] && ! [[ https://github.com/damaurer/Gymprint/.github/workflows/release.yml@refs/heads/v1 =~ \$RELEASE ]]"

# --- Geheimnisse (bin/gymprint-secret, #123)
SECRET="$(dirname "$SCRIPT")/gymprint-secret"
setup
GID="$(id -g)"
check "Geheimnis ablegen" "printf 'geheim\\n' | GYMPRINT_HOME=$HOME_DIR GYMPRINT_SECRETS_GID=$GID $SECRET set GYMPRINT_OIDC_CLIENT_SECRET > $WORK/out"
check "Datei ohne Zeilenende, Rechte 0440" \
    "[[ \$(cat $HOME_DIR/secrets/GYMPRINT_OIDC_CLIENT_SECRET) == geheim && \$(stat -c %a $HOME_DIR/secrets/GYMPRINT_OIDC_CLIENT_SECRET) == 440 ]]"
check "Wert erscheint nicht in der Ausgabe" "! grep -q geheim $WORK/out"
check "list nennt nur Namen" "GYMPRINT_HOME=$HOME_DIR $SECRET list | grep -qx GYMPRINT_OIDC_CLIENT_SECRET && ! GYMPRINT_HOME=$HOME_DIR $SECRET list | grep -q geheim"
check "check meldet fehlende Pflichtwerte" "! GYMPRINT_HOME=$HOME_DIR $SECRET check > $WORK/out 2>&1 && grep -q 'fehlt: GYMPRINT_KC_ADMIN_CLIENT_SECRET' $WORK/out"
check "ungültiger Name abgelehnt" "! printf 'x' | GYMPRINT_HOME=$HOME_DIR $SECRET set ../etc/passwd 2>/dev/null"
check "leerer Wert abgelehnt" "! printf '' | GYMPRINT_HOME=$HOME_DIR GYMPRINT_SECRETS_GID=$GID $SECRET set GYMPRINT_AI_KEY_MISTRAL 2>/dev/null"

# --- Aufbewahrung der Sicherungen
setup
run deploy "$A"
for i in 1 2 3; do touch "$HOME_DIR/backups/gymprint-2026010${i}T000000Z.dump"; done
check "Sicherung mit Aufbewahrung" "KEEP=2 run backup"
check "nur die zwei neuesten Sicherungen bleiben" \
    "[[ \$(ls $HOME_DIR/backups | wc -l) == 2 && ! -e $HOME_DIR/backups/gymprint-20260101T000000Z.dump && ! -e $HOME_DIR/backups/gymprint-20260102T000000Z.dump ]]"

if ((FAILURES > 0)); then
    printf '\n%d Prüfung(en) fehlgeschlagen\n' "$FAILURES"
    exit 1
fi
printf '\nAlle Prüfungen bestanden\n'
