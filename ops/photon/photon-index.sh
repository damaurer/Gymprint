#!/usr/bin/env bash
# Photon-Index für Gymprint aufbauen und ohne Ausfall wechseln (#81, docs/03 B5, ADR 0054).
#
#   ops/photon/photon-index.sh image     Image aus ops/photon/Dockerfile bauen (Version und Prüfsumme dort)
#   ops/photon/photon-index.sh update    neuen OpenStreetMap-Stand laden, Index daneben aufbauen, Stichprobe
#                                        prüfen, umschalten, alten Index löschen (monatlich per systemd-Timer)
#   ops/photon/photon-index.sh status    aktiven Index und Container anzeigen
#
# Ablauf von update: Der neue Index entsteht im Volume neben dem laufenden. Ein zweiter Container photon-next
# startet darauf und muss die Stichprobe (samples.txt) bestehen. Dann bekommt er im internen Netz den Namen photon,
# der alte Container wird entfernt, und photon-next heißt fortan photon. Gymprint erreicht in jedem Moment einen
# Container unter photon:2322. Scheitert etwas vor dem Umschalten, bleibt der alte Index aktiv und der neue wird
# gelöscht. Kein Backup nötig: Der Index ist aus dem Auszug reproduzierbar (docs/03 B7).
#
# Einstellungen (Umgebung oder /opt/gymprint/photon.env): PHOTON_DUMP_URLS (Leerzeichen-getrennt, Pflicht für
# update), PHOTON_COUNTRIES, PHOTON_LANGUAGES, PHOTON_IMAGE, PHOTON_VOLUME, PHOTON_NETWORK, PHOTON_STATE.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG="${PHOTON_CONFIG:-/opt/gymprint/photon.env}"
# shellcheck source=/dev/null
[[ -f "$CONFIG" ]] && source "$CONFIG"

DOCKER="${PHOTON_DOCKER:-docker}"
CURL="${PHOTON_CURL:-curl}"
ZSTD="${PHOTON_ZSTD:-zstd}"
IMAGE="${PHOTON_IMAGE:-gymprint-photon:1.3.0}"
VOLUME="${PHOTON_VOLUME:-gymprint_photon-data}"
NETWORK="${PHOTON_NETWORK:-gymprint_internal}"
STATE="${PHOTON_STATE:-/opt/gymprint/state/photon-index}"
COUNTRIES="${PHOTON_COUNTRIES:-de,at,ch}"
LANGUAGES="${PHOTON_LANGUAGES:-de,en,fr,it}"
SAMPLES="${PHOTON_SAMPLES:-$HERE/samples.txt}"
WORK="${PHOTON_WORK:-/var/tmp/gymprint-photon}"
READY_TIMEOUT="${PHOTON_READY_TIMEOUT:-900}"
READY_INTERVAL="${PHOTON_READY_INTERVAL:-5}"
NAME=photon
NEXT=photon-next

log() { printf '%s %s\n' "$(date -u +%FT%TZ)" "$*"; }
fail() { log "FEHLER: $*"; exit 1; }

active_index() { [[ -f "$STATE" ]] && cat "$STATE" || true; }

# Wartet, bis der Healthcheck des Containers "healthy" meldet.
wait_healthy() {
    local container=$1 waited=0 health
    while (( waited < READY_TIMEOUT )); do
        health=$($DOCKER inspect -f '{{.State.Health.Status}}' "$container" 2>/dev/null || echo missing)
        [[ "$health" == healthy ]] && return 0
        [[ "$health" == missing ]] && return 1
        sleep "$READY_INTERVAL"
        waited=$((waited + (READY_INTERVAL > 0 ? READY_INTERVAL : 1)))
    done
    return 1
}

# Startet einen Photon-Container auf einem Index im internen Netz.
run_photon() {
    local container=$1 index=$2 alias=$3
    $DOCKER run -d --name "$container" --restart unless-stopped \
        --network "$NETWORK" --network-alias "$alias" \
        --cpus 2 --memory 4g --read-only --tmpfs /tmp \
        -e "PHOTON_INDEX=$index" -v "$VOLUME:/photon" "$IMAGE" > /dev/null
}

# Prüft die Stichprobe: Jede Adresse muss mit der erwarteten Postleitzahl unter den ersten fünf Treffern sein.
check_samples() {
    local container=$1 query postcode failed=0
    while IFS='|' read -r query postcode; do
        query="${query#"${query%%[![:space:]]*}"}"; query="${query%"${query##*[![:space:]]}"}"
        postcode="${postcode//[[:space:]]/}"
        [[ -z "$query" || "$query" == \#* ]] && continue
        if $DOCKER exec "$container" curl -fsS --max-time 5 --get --data-urlencode "q=$query" \
            --data 'limit=5' http://127.0.0.1:2322/api | grep -q "\"postcode\":\"$postcode\""; then
            log "Stichprobe in Ordnung: $postcode"
        else
            log "Stichprobe fehlgeschlagen: $postcode"
            failed=1
        fi
    done < "$SAMPLES"
    return "$failed"
}

remove_index() {
    local index=$1
    [[ -n "$index" ]] || return 0
    $DOCKER run --rm -v "$VOLUME:/photon" --entrypoint rm "$IMAGE" -rf "/photon/$index"
}

cmd_image() {
    $DOCKER build -t "$IMAGE" "$HERE"
}

cmd_update() {
    [[ -n "${PHOTON_DUMP_URLS:-}" ]] || fail "PHOTON_DUMP_URLS fehlt (docs/03 B5)"
    command -v "$ZSTD" > /dev/null || fail "zstd fehlt"
    local old new
    old=$(active_index)
    new="index-$(date -u +%Y%m%d%H%M)"
    mkdir -p "$WORK" "$(dirname "$STATE")"

    log "Auszug laden"
    local files=() url file
    for url in $PHOTON_DUMP_URLS; do
        file="$WORK/$(basename "$url")"
        $CURL -fL --retry 3 --silent --show-error -o "$file" "$url" || fail "Download fehlgeschlagen: $url"
        files+=("$file")
    done

    cleanup_new() {
        $DOCKER rm -f "$NEXT" > /dev/null 2>&1 || true
        remove_index "$new" || true
        rm -f "${files[@]}"
    }

    log "Index $new aufbauen (Länder $COUNTRIES)"
    if ! $ZSTD --stdout -dc "${files[@]}" | $DOCKER run -i --rm -v "$VOLUME:/photon" --entrypoint java "$IMAGE" \
        -jar /opt/photon/photon.jar import -import-file - -data-dir "/photon/$new" \
        -languages "$LANGUAGES" -country-codes "$COUNTRIES"; then
        cleanup_new
        fail "Import fehlgeschlagen; $old bleibt aktiv"
    fi
    rm -f "${files[@]}"

    log "Neuen Index prüfen"
    $DOCKER rm -f "$NEXT" > /dev/null 2>&1 || true
    run_photon "$NEXT" "$new" "$NEXT"
    if ! wait_healthy "$NEXT" || ! check_samples "$NEXT"; then
        cleanup_new
        fail "Neuer Index besteht die Prüfung nicht; $old bleibt aktiv"
    fi

    log "Umschalten auf $new"
    # photon-next bedient ab hier weiter und wird selbst zu photon: Ein zweiter Container auf demselben Index startete
    # nicht, weil die eingebettete OpenSearch ihr Datenverzeichnis sperrt. Erst den Netzwerknamen photon dazu (beide
    # antworten), dann den alten Container entfernen und photon-next umbenennen.
    $DOCKER network disconnect "$NETWORK" "$NEXT"
    $DOCKER network connect --alias "$NAME" "$NETWORK" "$NEXT"
    $DOCKER rm -f "$NAME" > /dev/null 2>&1 || true
    $DOCKER rename "$NEXT" "$NAME"
    printf '%s\n' "$new" > "$STATE.tmp"
    mv "$STATE.tmp" "$STATE"

    if [[ -n "$old" && "$old" != "$new" ]]; then
        log "Alten Index $old löschen"
        remove_index "$old"
    fi
    log "Fertig: $new aktiv"
}

cmd_status() {
    printf 'Aktiver Index: %s\n' "$(active_index || echo keiner)"
    $DOCKER ps --filter "name=^/($NAME|$NEXT)$" --format '{{.Names}}  {{.Status}}  {{.Image}}'
}

case "${1:-}" in
    image) cmd_image ;;
    update) cmd_update ;;
    status) cmd_status ;;
    *) echo "Aufruf: $0 image|update|status" >&2; exit 2 ;;
esac
