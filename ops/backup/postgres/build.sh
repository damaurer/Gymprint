#!/usr/bin/env bash
# Baut das Datenbank-Image mit pgBackRest (#125, ADR 0098), prüft es mit Trivy (gleiches Trivy-Image und dieselben
# Ausnahmen wie das Image der Anwendung, trivy.yaml) und überträgt es auf Wunsch.
#
#   ops/backup/postgres/build.sh                     bauen und prüfen (lokal, CI-Job Sicherheit)
#   ops/backup/postgres/build.sh --push <image:tag>  zusätzlich übertragen; Digest danach in target/db-image.digest
#
# Signiert wird in der CI mit cosign (schlüssellos), wie die Anwendung; bin/gymprint-deploy prüft die Signatur.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
CONTEXT="$ROOT/ops/backup/postgres"
TAG=gymprint-postgres:local
TRIVY_IMAGE="$(sed -n 's|.*<trivy.image>\(.*\)</trivy.image>.*|\1|p' "$ROOT/pom.xml")"
[[ -n "$TRIVY_IMAGE" ]] || { echo "trivy.image fehlt in pom.xml" >&2; exit 1; }

mkdir -p "$ROOT/target"
# Reproduzierbarer Zeitstempel aus dem letzten Commit
SOURCE_DATE_EPOCH="$(git -C "$ROOT" log -1 --format=%ct 2>/dev/null || date +%s)"
export SOURCE_DATE_EPOCH
docker build --pull --build-arg SOURCE_DATE_EPOCH --tag "$TAG" "$CONTEXT"
docker save "$TAG" -o "$ROOT/target/db-image.tar"

if [[ "${GYMPRINT_SKIP_TRIVY:-}" != true ]]; then
    # shellcheck disable=SC2086 # TRIVY_DOCKER_OPTIONS darf mehrere Wörter enthalten
    docker run --rm ${TRIVY_DOCKER_OPTIONS:-} -v "$ROOT:/src:ro" -v gymprint-trivy-cache:/root/.cache/trivy -w /src \
        "$TRIVY_IMAGE" image --config trivy.yaml --ignore-unfixed --input target/db-image.tar
fi

if [[ "${1:-}" == --push ]]; then
    target="${2:?Aufruf: build.sh --push <image:tag>}"
    docker tag "$TAG" "$target"
    docker push "$target" | tee "$ROOT/target/db-image.push"
    digest="$(grep -o 'sha256:[0-9a-f]\{64\}' "$ROOT/target/db-image.push" | tail -n 1)"
    [[ -n "$digest" ]] || { echo "Kein Digest nach dem Übertragen" >&2; exit 1; }
    printf '%s\n' "$digest" > "$ROOT/target/db-image.digest"
    echo "Übertragen: ${target%:*}@$digest"
fi
