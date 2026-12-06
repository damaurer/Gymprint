#!/usr/bin/env bash
# Probe der Überwachung (#124, ADR 0097): startet den ganzen Stapel aus ops/monitoring/compose.yaml gegen einen
# Platzhalter für Gymprint (gymprint-stub.py) und eine Datenbank, löst Probealarme für Erreichbarkeit, Fehlerquote und
# Anonymisierung aus und prüft, dass sie per E-Mail (Mailpit) mit Verweis auf die Störungsbehebung ankommen. Prüft
# außerdem Grafana (Datenquellen, Dashboards) und Logs in Loki (Korrelations-ID, Abfrageparameter entfernt).
# Braucht Docker mit journald (Log-Treiber). Dauer etwa 10 Minuten. Aufruf: ops/monitoring/test/probe.test.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

PYTHON=python:3.13-alpine@sha256:9ef1a599f863231c3d91e941389bfdc4a2d6070557243d54df1a4e57015b960e
CURL=curlimages/curl:8.17.0@sha256:935d9100e9ba842cdb060de42472c7ca90cfe9a7c96e4dacb55e79e560b3ff40
MAILPIT=axllent/mailpit:v1.34.0@sha256:23a2ef85bc50853ab3093645d1d64679afd8887e89da5e48a88940c172591a4e
POSTGRES=postgres:18.7@sha256:64c8b0d31e4ab6ea665e8426ea406a94bf52de3c05b3a4a8bf713704eefa9328
PROJECT=gymprint-monitoring-probe
TOKEN=probe-scrape-token-$RANDOM$RANDOM

tmp=$(mktemp -d)
cleanup() {
    if [[ -n "${KEEP:-}" ]]; then echo "Stapel bleibt stehen (KEEP), Verzeichnis $tmp"; return; fi
    docker compose -p "$PROJECT" -f "$tmp/monitoring/compose.yaml" --env-file "$tmp/.env" --env-file "$tmp/monitoring/monitoring.env" down -v > /dev/null 2>&1 || true
    docker rm -f gymprint-gymprint-1 probe-postgresql probe-mailpit > /dev/null 2>&1 || true
    docker network rm gymprint_app gymprint_internal > /dev/null 2>&1 || true
    rm -rf "$tmp"
}
trap cleanup EXIT

# Aufbau wie auf dem Server: /opt/gymprint/{.env,gymprint.env,secrets/,monitoring/}
cp -r . "$tmp/monitoring"
rm -rf "$tmp/monitoring/test"
mkdir -p "$tmp/secrets"
printf '%s' "$TOKEN" > "$tmp/secrets/GYMPRINT_METRICS_TOKEN"
printf 'unbenutzt' > "$tmp/secrets/GYMPRINT_SMTP_PASSWORD"
printf 'probe-grafana-passwort' > "$tmp/secrets/GYMPRINT_GRAFANA_ADMIN_PASSWORD"
printf 'probe-monitor-passwort' > "$tmp/secrets/GYMPRINT_DB_MONITOR_PASSWORD"
chgrp -R 10001 "$tmp/secrets" 2> /dev/null || true
chmod 0750 "$tmp/secrets" && chmod 0440 "$tmp/secrets"/*
printf 'GYMPRINT_DOMAIN=staging.example.org\nGYMPRINT_ACME_EMAIL=ops@example.org\n' > "$tmp/.env"
printf 'GYMPRINT_OIDC_ISSUER_URI=https://login.example.org/realms/gymprint-staging\n' > "$tmp/gymprint.env"
sed -e 's/^GYMPRINT_SMTP_HOST=.*/GYMPRINT_SMTP_HOST=mailpit:1025/' -e 's/^GYMPRINT_SMTP_USER=.*/GYMPRINT_SMTP_USER=/' \
    -e 's/^GYMPRINT_SMTP_REQUIRE_TLS=.*/GYMPRINT_SMTP_REQUIRE_TLS=false/' \
    -e "s/^GYMPRINT_JOURNAL_GID=.*/GYMPRINT_JOURNAL_GID=$(getent group systemd-journal | cut -d: -f3)/" \
    monitoring.env.example > "$tmp/monitoring/monitoring.env"

docker network create --internal gymprint_app > /dev/null
docker network create --internal gymprint_internal > /dev/null
docker run -d --name gymprint-gymprint-1 --network gymprint_app --network-alias gymprint --read-only --cap-drop ALL \
    --user 65532 --log-driver journald --log-opt 'tag={{.Name}}' -e TOKEN="$TOKEN" \
    -v "$PWD/test/gymprint-stub.py:/stub.py:ro" "$PYTHON" python -u /stub.py > /dev/null
docker run -d --name probe-postgresql --network gymprint_internal --network-alias postgresql -e POSTGRES_DB=gymprint \
    -e POSTGRES_USER=gymprint_monitor -e POSTGRES_PASSWORD=probe-monitor-passwort "$POSTGRES" > /dev/null

compose() { docker compose -p "$PROJECT" -f "$tmp/monitoring/compose.yaml" --env-file "$tmp/.env" --env-file "$tmp/monitoring/monitoring.env" "$@"; }
compose up -d --quiet-pull 2>&1 | grep -v -E 'Creat|Start|Running|Pull' || true
docker run -d --name probe-mailpit --network "${PROJECT}_outbound" --network-alias mailpit "$MAILPIT" > /dev/null

# Hilfen: curl im Netz der Überwachung bzw. von Gymprint
inside() { docker run --rm --network "${PROJECT}_monitoring" "$CURL" -sS --max-time 10 "$@"; }
mail() { docker run --rm --network "${PROJECT}_outbound" "$CURL" -sS --max-time 10 "$@"; }
stub() { docker run --rm --network gymprint_app "$CURL" -sS --max-time 10 -X POST "http://gymprint:8080/stub/$1" > /dev/null; }
wait_for() { # Beschreibung, Sekunden, Befehl
    local what=$1 seconds=$2
    shift 2
    for _ in $(seq 1 "$((seconds / 5))"); do
        if eval "$*" > /dev/null 2>&1; then echo "ok   $what"; return 0; fi
        sleep 5
    done
    echo "FEHLER $what"; compose ps; compose logs --tail 30 prometheus alertmanager alloy 2>&1 | tail -60; exit 1
}
fails=0
check() { if eval "$2" > /dev/null 2>&1; then echo "ok   $1"; else echo "FEHLER $1"; fails=$((fails + 1)); fi; }

wait_for "Prometheus erreicht Gymprint mit Token" 120 \
    "inside 'http://prometheus:9090/api/v1/query?query=up%7Bjob%3D%22gymprint%22%7D' | grep -q '\"1\"\\]'"
wait_for "postgres_exporter erreicht die Datenbank" 90 \
    "inside 'http://prometheus:9090/api/v1/query?query=pg_up' | grep -q '\"1\"\\]'"
check "Prometheus hat alle Regeln geladen" "[[ \$(inside http://prometheus:9090/api/v1/rules | grep -o '\"type\":\"alerting\"' | wc -l) -ge 47 ]]"
check "Grafana: Datenquellen Prometheus und Loki gesund" \
    "inside -u betrieb:probe-grafana-passwort http://grafana:3000/api/datasources/uid/prometheus/health | grep -q OK && inside -u betrieb:probe-grafana-passwort http://grafana:3000/api/datasources/uid/loki/health | grep -q OK"
check "Grafana: neun Dashboards per Provisioning" \
    "[[ \$(inside -u betrieb:probe-grafana-passwort 'http://grafana:3000/api/search?tag=gymprint' | grep -o '\"uid\"' | wc -l) -eq 9 ]]"
check "Grafana: ohne Anmeldung kein Zugriff" "[[ \$(inside -o /dev/null -w '%{http_code}' http://grafana:3000/api/search) == 401 ]]"
wait_for "Loki: Logzeile von Gymprint mit Stufe und Korrelations-ID" 120 \
    "inside -G http://loki:3100/loki/api/v1/query_range --data-urlencode 'query={container=\"gymprint-gymprint-1\", level=\"WARN\"}' --data-urlencode 'start=$(($(date +%s) - 600))000000000' | grep -q 'probe-0000-1111'"
check "Loki: Abfrageparameter aus Adressen entfernt" \
    "! inside -G http://loki:3100/loki/api/v1/query_range --data-urlencode 'query={container=\"gymprint-gymprint-1\"}' --data-urlencode 'start=$(($(date +%s) - 600))000000000' | grep -q 'code=123456'"

subjects() { mail http://mailpit:8025/api/v1/messages | grep -o '"Subject":"[^"]*"'; }
mailed() { # Alarmname: Betreff und Verweis auf docs/03 B10a im Text
    local id
    id=$(mail http://mailpit:8025/api/v1/messages | python3 -c "import json,sys; m=[x['ID'] for x in json.load(sys.stdin)['messages'] if '$1' in x['Subject'] and 'FIRING' in x['Subject']]; print(m[0] if m else '')")
    [[ -n "$id" ]] && mail "http://mailpit:8025/api/v1/message/$id" | grep -q "03-betriebshandbuch.md#$(echo "$1" | tr '[:upper:]' '[:lower:]')"
}

echo "== Probealarm Anonymisierung"
stub anonymization
wait_for "E-Mail AnonymizationCheckFailed mit Verweis" 150 "mailed AnonymizationCheckFailed"
echo "== Probealarm Fehlerquote (5xx über 1 % für 5 Minuten)"
stub errors
wait_for "E-Mail ApiErrorRateHigh mit Verweis" 600 "mailed ApiErrorRateHigh"
stub ok
echo "== Probealarm Erreichbarkeit (2 Fehlversuche in Folge)"
stub down
wait_for "E-Mail GymprintDown mit Verweis" 180 "mailed GymprintDown"
stub up
echo "== Eingegangene Alarme"
subjects | sed 's/^/     /'
[[ $fails -eq 0 ]] || { echo "$fails Prüfungen fehlgeschlagen"; exit 1; }
echo "Probe der Überwachung bestanden"
