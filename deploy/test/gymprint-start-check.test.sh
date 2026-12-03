#!/usr/bin/env bash
# Tests für bin/gymprint-start-check und bin/gymprint-maintenance mit Platzhaltern für docker, curl und die Geheimnisse
# (#130, docs/betrieb/start.md): fertiger Server = Go, jede Abweichung = No-Go mit der passenden Meldung, keine
# Inhalte in der Ausgabe. Aufruf: deploy/test/gymprint-start-check.test.sh  (braucht bash und coreutils)
set -euo pipefail

BIN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/bin"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
NOW=1764800000

FAILURES=0
pass() { printf 'ok    %s\n' "$1"; }
failed() { printf 'FAIL  %s\n' "$1"; FAILURES=$((FAILURES + 1)); }
check() { if eval "$2"; then pass "$1"; else failed "$1"; fi; }

# Ein fertig eingerichteter Produktionsserver; die Tests verderben danach je einen Punkt
setup() {
    HOME_DIR="$WORK/home-$RANDOM"
    STUBS="$WORK/stubs-$RANDOM"
    mkdir -p "$HOME_DIR/state/metrics" "$HOME_DIR/secrets" "$HOME_DIR/bin" "$HOME_DIR/maintenance/www" "$STUBS"
    cp "$BIN/gymprint-maintenance" "$HOME_DIR/bin/"
    touch "$HOME_DIR/maintenance/www/index.html" "$HOME_DIR/state/image.env"
    printf 'GYMPRINT_DOMAIN=gymprint.example.org\nGYMPRINT_ROBOTS=all\nGYMPRINT_BACKUP_S3_BUCKET=gymprint-prod\n' > "$HOME_DIR/.env"
    printf 'GYMPRINT_VAPID_PUBLIC_KEY=BPublic\nGYMPRINT_AI_MONTHLY_BUDGET=50\nGYMPRINT_FEEDBACK_URL=https://github.com/damaurer/Gymprint/issues\n' > "$HOME_DIR/gymprint.env"
    # shellcheck disable=SC2016 # wörtlich wie in deploy.env.example
    printf '%s\n' 'GYMPRINT_COSIGN_IDENTITY_REGEXP=^https://github\.com/damaurer/Gymprint/\.github/workflows/release\.yml@refs/tags/v[0-9]+\.[0-9]+\.[0-9]+$' > "$HOME_DIR/deploy.env"
    printf 'keycloak.example.org\n' > "$HOME_DIR/egress.local.txt"
    printf 'geheimer-wert-vapid\n' > "$HOME_DIR/secrets/GYMPRINT_VAPID_PRIVATE_KEY"
    printf 'geheimer-wert-ki\n' > "$HOME_DIR/secrets/GYMPRINT_AI_KEY_MISTRAL"
    printf '#!/usr/bin/env bash\nexit 0\n' > "$HOME_DIR/bin/gymprint-secret"
    chmod +x "$HOME_DIR/bin/gymprint-secret"
    cat > "$HOME_DIR/state/metrics/gymprint_backup.prom" <<EOF
gymprint_backup_last_full_success_timestamp_seconds{repo="1"} $((NOW - 3600))
gymprint_backup_last_full_success_timestamp_seconds{repo="2"} $((NOW - 7200))
gymprint_backup_wal_last_archived_timestamp_seconds $((NOW - 60))
gymprint_backup_wal_last_failed_timestamp_seconds 0
gymprint_backup_verify_result 1
gymprint_backup_probe_result 1
EOF
    # Antworten der Datenbank je Abfrage; answers enthält Zeilen "<Muster>|<Zahl>", die erste passende gewinnt
    : > "$STUBS/answers"
    cat > "$STUBS/docker" <<EOF
#!/usr/bin/env bash
echo "docker \$*" >> "$STUBS/calls"
while IFS='|' read -r pattern value; do
    [[ -n "\$pattern" && "\$*" == *"\$pattern"* ]] && { echo "\$value"; exit 0; }
done < "$STUBS/answers"
case "\$*" in
    *"from pg_extension"*) echo 2 ;;
    *"origin = 'library'"*) echo 1520 ;;
    *"purpose = 'chat'"*|*"purpose = 'voice'"*|*"from privacy_notice_version"*) echo 1 ;;
    *"as profiles"*) echo 2 ;;
    *) echo 0 ;;
esac
EOF
    printf '#!/usr/bin/env bash\necho "curl $*" >> "%s/calls"\n[[ -f "%s/curl-fails" ]] && exit 7\nexit 0\n' "$STUBS" "$STUBS" > "$STUBS/curl"
    chmod +x "$STUBS/docker" "$STUBS/curl"
}

# shellcheck disable=SC2120 # Argumente nur in den Prüfausdrücken von check (eval)
run() {
    GYMPRINT_HOME="$HOME_DIR" GYMPRINT_DOCKER="$STUBS/docker" GYMPRINT_CURL="$STUBS/curl" GYMPRINT_NOW="$NOW" \
        "$BIN/gymprint-start-check" "$@" > "$WORK/out" 2>&1
}
# shellcheck disable=SC2119
no_go() { ! run && grep -qF "FAIL  $1" "$WORK/out" && grep -q '^No-Go' "$WORK/out"; }

# --- Fertiger Server
setup
check "fertiger Server ergibt Go" "run && grep -q '^Go:' $WORK/out"
check "Ausgabe ohne Werte der Geheimnisse" "! grep -q geheimer-wert $WORK/out"
check "Datenbank über compose exec und psql" "grep -q 'compose .* exec -T postgresql psql -U gymprint -d gymprint' $STUBS/calls"
check "readiness über die Gesundheitsprüfung auf 127.0.0.1:8080" "grep -q 'http://127.0.0.1:8080/management/health/readiness' $STUBS/calls"

# --- Konfiguration
setup
sed -i 's/GYMPRINT_ROBOTS=all/GYMPRINT_ROBOTS=noindex, nofollow/' "$HOME_DIR/.env"
check "Testumgebung erkannt" "no_go 'GYMPRINT_ROBOTS'"
setup
sed -i '/S3_BUCKET/d' "$HOME_DIR/.env"
check "ohne zweite Ablage No-Go" "no_go 'GYMPRINT_BACKUP_S3_BUCKET'"
setup
printf 'GYMPRINT_COSIGN_IDENTITY=https://github.com/damaurer/Gymprint/.github/workflows/ci.yml@refs/heads/develop\n' > "$HOME_DIR/deploy.env"
check "Signatur der Testumgebung abgelehnt" "no_go 'deploy.env'"
setup
printf 'GYMPRINT_PUSH_ALLOWINSECURE=true\n' >> "$HOME_DIR/gymprint.env"
check "Einstellung der Lasttests in gymprint.env" "no_go 'Einstellungen der Lasttests'"
setup
printf 'ai-stub\n' >> "$HOME_DIR/egress.local.txt"
check "Stub in der Freigabeliste" "no_go 'Einstellungen der Lasttests'"
setup
printf 'GYMPRINT_FEEDBACK_URL=\n' >> "$HOME_DIR/gymprint.env"
check "leerer Feedback-Link" "no_go 'GYMPRINT_FEEDBACK_URL'"

setup
sed -i '/MONTHLY_BUDGET/d' "$HOME_DIR/gymprint.env"
check "ohne Monatsbudget No-Go" "no_go 'GYMPRINT_AI_MONTHLY_BUDGET'"
setup
echo "purpose = 'chat'|0" > "$STUBS/answers"
check "Hauptmodell ohne Tageskontingent oder Test" "no_go 'Hauptmodell aktiv, getestet, mit Tageskontingent (0)'"

# --- Geheimnisse
setup
printf '#!/usr/bin/env bash\nexit 1\n' > "$HOME_DIR/bin/gymprint-secret"
check "fehlende Pflichtwerte" "no_go 'bin/gymprint-secret check'"
setup
rm "$HOME_DIR/secrets/GYMPRINT_AI_KEY_MISTRAL"
check "ohne Schlüssel des LLM-Anbieters" "no_go 'kein GYMPRINT_AI_KEY'"
setup
printf 'x\n' > "$HOME_DIR/secrets/GYMPRINT_AI_KEY_LOADTEST"
check "Schlüssel der Lasttests übrig" "no_go 'Schlüssel der Lasttests'"

# --- Dienste und Wartungsseite
setup
touch "$STUBS/curl-fails"
check "App nicht bereit" "no_go 'readiness'"
setup
GYMPRINT_HOME="$HOME_DIR" "$HOME_DIR/bin/gymprint-maintenance" on > /dev/null
check "Wartungsseite an: Datei angelegt" "[[ -f $HOME_DIR/maintenance/active ]]"
check "status meldet an mit Exitcode 3" "GYMPRINT_HOME=$HOME_DIR $HOME_DIR/bin/gymprint-maintenance status > /dev/null; [[ \$? == 3 ]]"
check "Startprüfung bei aktiver Wartungsseite No-Go" "no_go 'Wartungsseite ist an'"
GYMPRINT_HOME="$HOME_DIR" "$HOME_DIR/bin/gymprint-maintenance" off > /dev/null
check "Wartungsseite aus" "[[ ! -f $HOME_DIR/maintenance/active ]] && GYMPRINT_HOME=$HOME_DIR $HOME_DIR/bin/gymprint-maintenance status > /dev/null"
check "unbekannter Befehl abgelehnt" "! GYMPRINT_HOME=$HOME_DIR $HOME_DIR/bin/gymprint-maintenance an > /dev/null 2>&1"
rm "$HOME_DIR/maintenance/www/index.html"
check "ohne Wartungsseite kein Einschalten" "! GYMPRINT_HOME=$HOME_DIR $HOME_DIR/bin/gymprint-maintenance on > /dev/null 2>&1 && [[ ! -f $HOME_DIR/maintenance/active ]]"

# --- Sicherung
setup
sed -i '/repo="2"/d' "$HOME_DIR/state/metrics/gymprint_backup.prom"
check "ohne Vollsicherung in repo2" "no_go 'keine Vollsicherung repo2'"
setup
sed -i "s/^gymprint_backup_last_full_success_timestamp_seconds{repo=\"1\"} .*/gymprint_backup_last_full_success_timestamp_seconds{repo=\"1\"} $((NOW - 100000))/" "$HOME_DIR/state/metrics/gymprint_backup.prom"
check "Vollsicherung repo1 zu alt" "no_go 'keine Vollsicherung repo1'"
setup
sed -i "s/^gymprint_backup_wal_last_failed_timestamp_seconds .*/gymprint_backup_wal_last_failed_timestamp_seconds $((NOW - 10))/" "$HOME_DIR/state/metrics/gymprint_backup.prom"
check "WAL-Archivierung zuletzt fehlgeschlagen" "no_go 'WAL-Archivierung'"
setup
sed -i '/probe_result/d' "$HOME_DIR/state/metrics/gymprint_backup.prom"
check "Wiederherstellung nicht geprobt" "no_go 'Wiederherstellungsprobe'"
setup
rm "$HOME_DIR/state/metrics/gymprint_backup.prom"
check "ohne Kennzahlen der Sicherung" "no_go 'keine Kennzahlen'"

# --- Datenbank
setup
echo "from pg_extension|1" > "$STUBS/answers"
check "Erweiterung fehlt" "no_go 'Erweiterungen'"
setup
echo "origin = 'library'|12" > "$STUBS/answers"
check "Übungsbibliothek unvollständig" "no_go 'Übungsbibliothek'"
setup
echo "@loadtest.invalid|20" > "$STUBS/answers"
check "Testkonten der Lasttests" "no_go 'keine Testkonten der Lasttests (20)'"
setup
echo "Lasttest-Gym|30" > "$STUBS/answers"
check "Gyms der Lasttests" "no_go 'keine Gyms der Lasttests'"
setup
echo "Lasttest Gerät|12" > "$STUBS/answers"
check "Gerätedatensätze der Lasttests" "no_go 'keine Gerätedatensätze'"
setup
echo "push-stub|5" > "$STUBS/answers"
check "Push-Abonnements beim Stub" "no_go 'keine Push-Abonnements'"
setup
echo "region = 'loadtest'|1" > "$STUBS/answers"
check "Modellkonfiguration der Lasttests" "no_go 'keine Modellkonfiguration'"
setup
echo "as profiles|4" > "$STUBS/answers"
check "zu viele Konten vor der Einladung" "no_go 'höchstens 3 Konten'"
check "--max-profiles erlaubt mehr" "run --max-profiles 5 && grep -q '^ok    höchstens 5 Konten' $WORK/out"
check "--max-profiles ohne Zahl abgelehnt" "! run --max-profiles viele"
setup
echo "purpose = 'voice'|0" > "$STUBS/answers"
check "ohne schnelles Modell (E-31)" "no_go 'schnelles Modell'"
setup
echo "from privacy_notice_version|0" > "$STUBS/answers"
check "ohne aktive Datenschutzhinweise" "no_go 'Datenschutzhinweise aktiv'"
setup
echo "origin = 'library'|ERROR" > "$STUBS/answers"
check "gescheiterte Abfrage ist No-Go" "no_go 'Übungsbibliothek geladen (mindestens 1520) (Abfrage gescheitert)'"

if ((FAILURES > 0)); then
    printf '\n%d Prüfung(en) fehlgeschlagen\n' "$FAILURES"
    exit 1
fi
printf '\nAlle Prüfungen bestanden\n'
