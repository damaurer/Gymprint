#!/usr/bin/env bash
# Tests für bin/gymprint-backup mit einem Platzhalter für docker (#125, ADR 0098): Sicherung vor dem Ausrollen,
# Vollsicherung je Repository, Prüfung, Kennzahlen, Probe, Wiederherstellung festhalten und Abgleich freigeben.
# Aufruf: deploy/test/gymprint-backup.test.sh  (braucht bash, flock, python3 und coreutils)
set -euo pipefail

SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/bin/gymprint-backup"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

FAILURES=0
pass() { printf 'ok    %s\n' "$1"; }
failed() { printf 'FAIL  %s\n' "$1"; FAILURES=$((FAILURES + 1)); }
check() { if eval "$2"; then pass "$1"; else failed "$1"; fi; }

setup() {
    HOME_DIR="$WORK/home-$RANDOM"
    STUBS="$WORK/stubs-$RANDOM"
    mkdir -p "$HOME_DIR/state" "$STUBS"
    touch "$HOME_DIR/.env" "$HOME_DIR/state/image.env" "$STUBS/calls" "$STUBS/fails"
    # docker: merkt sich jeden Aufruf; Antworten für info, pg_stat_archiver und df; scheitert, wenn ein Muster aus
    # fails im Aufruf vorkommt
    cat > "$STUBS/docker" <<EOF
#!/usr/bin/env bash
echo "docker \$*" >> "$STUBS/calls"
while read -r pattern; do
    [[ -n "\$pattern" && "\$*" == *"\$pattern"* ]] && exit 1
done < "$STUBS/fails"
case "\$*" in
    *"--output=json info"*)
        echo '[{"name":"gymprint","backup":[{"type":"full","timestamp":{"start":1764640000,"stop":1764643600},"database":{"id":1,"repo-key":1},"info":{"repository":{"delta":1000}}},{"type":"full","timestamp":{"start":1764640000,"stop":1764647200},"database":{"id":1,"repo-key":2},"info":{"repository":{"delta":4000}}},{"type":"incr","timestamp":{"start":1764650000,"stop":1764650100},"database":{"id":1,"repo-key":1},"info":{"repository":{"delta":10}}}]}]' ;;
    *"from pg_stat_archiver"*) echo '1764650000|1764640000' ;;
    *" df -B1 "*) printf '     1B-blocks         Used\n1000 250\n' ;;
    *"count(*) from databasechangelog"*) echo 420 ;;
    *"from restore_event order by"*) echo "6f1c-id 2026-12-02 dry_run 3 -" ;;
esac
EOF
    chmod +x "$STUBS/docker"
}

run() { GYMPRINT_HOME="$HOME_DIR" GYMPRINT_DOCKER="$STUBS/docker" GYMPRINT_PROBE_TIMEOUT=1 "$SCRIPT" "$@" > "$WORK/out" 2>&1; }
metric() { grep -E "^$1 " "$HOME_DIR/state/metrics/gymprint_backup.prom" | awk '{print $2}'; }

# --- Vor dem Ausrollen
setup
check "pre-deploy gelingt" "run pre-deploy 0123abcd4567"
check "inkrementelle Sicherung in repo1" "grep -q 'exec -T postgresql pgbackrest --stanza=gymprint --repo=1 --type=incr backup' $STUBS/calls"
check "Wiederherstellungspunkt release-<tag>" "grep -qF \"pg_create_restore_point('release-0123abcd4567')\" $STUBS/calls"
setup
check "ungültiger Name abgelehnt, nichts gesichert" "! run pre-deploy \"x'; drop table y; --\" && ! grep -q pgbackrest $STUBS/calls"
setup
echo "--type=incr backup" > "$STUBS/fails"
check "gescheiterte Sicherung endet mit Fehler" "! run pre-deploy v1.2.3 && grep -q 'Sicherung vor dem Ausrollen fehlgeschlagen' $WORK/out"
check "ohne Sicherung kein Wiederherstellungspunkt" "! grep -q pg_create_restore_point $STUBS/calls"

# --- Vollsicherung
setup
check "Vollsicherung nur repo1 ohne S3" "run full && grep -q -- '--repo=1 --type=full backup' $STUBS/calls && ! grep -q -- '--repo=2' $STUBS/calls"
setup
printf 'GYMPRINT_BACKUP_S3_BUCKET=gymprint-backup\nGYMPRINT_BACKUP_REPO2_QUOTA_BYTES=5000\n' > "$HOME_DIR/.env"
check "Vollsicherung repo1, danach repo2" \
    "run full && [[ \$(grep -n -- '--repo=1 --type=full' $STUBS/calls | cut -d: -f1) -lt \$(grep -n -- '--repo=2 --type=full' $STUBS/calls | cut -d: -f1) ]]"

# --- Kennzahlen
check "letzte Vollsicherung je Repository" \
    "[[ \$(metric 'gymprint_backup_last_full_success_timestamp_seconds{repo=\"1\"}') == 1764643600 && \$(metric 'gymprint_backup_last_full_success_timestamp_seconds{repo=\"2\"}') == 1764647200 ]]"
check "WAL-Archivierung" \
    "[[ \$(metric gymprint_backup_wal_last_archived_timestamp_seconds) == 1764650000 && \$(metric gymprint_backup_wal_last_failed_timestamp_seconds) == 1764640000 ]]"
check "Belegung repo1" "[[ \$(metric 'gymprint_backup_repo_usage_ratio{repo=\"1\"}') == 0.25 ]]"
check "Belegung repo2 gegen das Kontingent" "[[ \$(metric 'gymprint_backup_repo_usage_ratio{repo=\"2\"}') == 0.8 ]]"
check "Datei für node_exporter lesbar" "[[ \$(stat -c %a $HOME_DIR/state/metrics/gymprint_backup.prom) == 644 ]]"
check "Zeitpunkt der Kennzahlen" "[[ -n \$(metric gymprint_backup_metrics_timestamp_seconds) ]]"

# --- Prüfung
setup
check "Prüfung ohne Fehler" "run verify && [[ \$(metric gymprint_backup_verify_result) == 1 ]]"
echo "--repo=1 verify" > "$STUBS/fails"
check "Prüfung mit Fehlern endet mit Fehler und meldet 0" "! run verify && [[ \$(metric gymprint_backup_verify_result) == 0 ]]"

# --- Probe
setup
echo "run --rm restore" > "$STUBS/fails"
check "gescheiterte Probe endet mit Fehler" "! run probe"
check "gescheiterte Probe meldet 0" "[[ \$(metric gymprint_backup_probe_result) == 0 ]]"
check "Probe ohne S3 aus repo1, im eigenen Projekt" "grep -q 'repo2 nicht eingerichtet' $WORK/out && grep -q 'compose -p gymprint-probe' $STUBS/calls"
check "Probe löscht alles wieder" "[[ \$(grep -c 'gymprint-probe .* down -v' $STUBS/calls) -ge 2 ]]"
setup
check "bestandene Probe meldet 1" "run probe && [[ \$(metric gymprint_backup_probe_result) == 1 ]]"
check "Probe prüft mit pg_amcheck" "grep -q 'pg_amcheck -U gymprint -d gymprint --heapallindexed' $STUBS/calls"

# --- Nach der Wiederherstellung
setup
check "post-restore legt eine Wiederherstellung als Probelauf an" \
    "run post-restore release-0123abcd4567 && grep -qF \"values (gen_random_uuid(), now(), 'release-0123abcd4567', true)\" $STUBS/calls"
setup
check "ungültiges Ziel abgelehnt" "! run post-restore \"x'); delete from user_profile; --\" && ! grep -q restore_event $STUBS/calls"
setup
check "reconcile zeigt den Stand" "run reconcile && grep -q 'Abgleich dry_run, ohne Keycloak-Konto 3' $WORK/out"
check "reconcile --apply --allow gibt frei" \
    "run reconcile --apply --allow 3 && grep -qF 'reconcile_dry_run = false, reconcile_allow = 3' $STUBS/calls"
check "reconcile ohne Zahl abgelehnt" "! run reconcile --apply --allow viele"

check "unbekannter Befehl abgelehnt" "! run sh -c id"

if ((FAILURES > 0)); then
    printf '\n%d Prüfung(en) fehlgeschlagen\n' "$FAILURES"
    exit 1
fi
printf '\nAlle Prüfungen bestanden\n'
