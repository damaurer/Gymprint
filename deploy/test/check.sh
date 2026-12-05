#!/usr/bin/env bash
# Prüft die Betriebsdateien unter deploy/ und ops/photon/ (#53, #81, ADR 0028): Skript-Tests, shellcheck, Caddyfile
# und compose.yaml.
# Braucht Docker. Aufruf: deploy/test/check.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

SHELLCHECK=koalaman/shellcheck:v0.11.0@sha256:61862eba1fcf09a484ebcc6feea46f1782532571a34ed51fedf90dd25f925a8d
CADDY=$(sed -n 's/^ *image: \(caddy:.*\)$/\1/p' compose.yaml)

echo "== Tests für bin/gymprint-deploy"
test/gymprint-deploy.test.sh

echo "== Tests für ops/photon/photon-index.sh"
../ops/photon/test/photon-index.test.sh

echo "== shellcheck"
docker run --rm -v "$PWD/..:/mnt:ro" -w /mnt/deploy "$SHELLCHECK" bin/gymprint-deploy test/gymprint-deploy.test.sh test/check.sh \
    ../ops/photon/photon-index.sh ../ops/photon/healthcheck.sh ../ops/photon/test/photon-index.test.sh

echo "== Caddyfile"
docker run --rm -e GYMPRINT_DOMAIN=staging.example.org -e GYMPRINT_ACME_EMAIL=ops@example.org \
    -e 'GYMPRINT_ROBOTS=noindex, nofollow' -v "$PWD/Caddyfile:/etc/caddy/Caddyfile:ro" "$CADDY" \
    caddy validate --config /etc/caddy/Caddyfile 2>&1 | tail -n 1

echo "== compose.yaml"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
printf 'GYMPRINT_DOMAIN=staging.example.org\nGYMPRINT_ACME_EMAIL=ops@example.org\nGYMPRINT_DB_PASSWORD=x\n' > "$tmp/.env"
printf 'GYMPRINT_IMAGE=ghcr.io/damaurer/gymprint@sha256:%064d\n' 0 > "$tmp/image.env"
cp gymprint.env.example "$tmp/gymprint.env"
config=$(docker compose -f compose.yaml --project-directory "$tmp" --env-file "$tmp/.env" --env-file "$tmp/image.env" config)
# Alle Images mit Digest, PostgreSQL nicht veröffentlicht, App nur auf 127.0.0.1
grep -E '^\s+image: ' <<< "$config" | grep -v '@sha256:' && { echo "Image ohne Digest"; exit 1; }
grep -A12 '^  postgresql:' <<< "$config" | grep -q 'published' && { echo "PostgreSQL ist veröffentlicht"; exit 1; }
grep -A40 '^  gymprint:' <<< "$config" | grep -q 'host_ip: 127.0.0.1' || { echo "App nicht auf 127.0.0.1 beschränkt"; exit 1; }
# Ohne image.env startet nichts
if docker compose -f compose.yaml --project-directory "$tmp" --env-file "$tmp/.env" config > /dev/null 2>&1; then
    echo "compose.yaml startet ohne GYMPRINT_IMAGE"; exit 1
fi
echo "compose.yaml in Ordnung"
