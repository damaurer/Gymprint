#!/usr/bin/env bash
# Prüft die Lasttest-Suite (#126, ADR 0099) ohne laufende App: Tests der Werkzeuge (node --test), k6-Szenarien
# (k6 inspect mit Platzhalter-Sitzungen), shellcheck und Compose-Datei. Braucht Docker. Aufruf: tools/loadtest/test/check.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

NODE=$(sed -n 's/^NODE_IMAGE="\(.*\)"$/\1/p' bin/gymprint-loadtest)
K6=$(sed -n 's/^K6_IMAGE="\(.*\)"$/\1/p' bin/gymprint-loadtest)
SHELLCHECK=koalaman/shellcheck:v0.11.0@sha256:61862eba1fcf09a484ebcc6feea46f1782532571a34ed51fedf90dd25f925a8d

echo "== node --test"
docker run --rm -u "$(id -u):$(id -g)" -v "$PWD:/loadtest:ro" -w /loadtest "$NODE" node --test test/loadtest.test.mjs

echo "== k6 inspect"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
printf '[{"index":0,"cookies":{"SESSION":"x","XSRF-TOKEN":"y"}}]' > "$tmp/sessions.json"
printf '{"seed":126,"exercises":[{"id":"x","name":"x"}],"gyms":[],"rivalHubs":[0]}' > "$tmp/fixtures.json"
chmod 644 "$tmp"/*.json
chmod 755 "$tmp"
for scenario in k6/scenarios/*.js; do
  docker run --rm -u "$(id -u):$(id -g)" -v "$PWD/k6:/k6:ro" -v "$tmp:/state:ro" -e LOADTEST_STATE=/state -w /k6/scenarios "$K6" \
    inspect "$(basename "$scenario")" > /dev/null
  echo "$scenario in Ordnung"
done

echo "== shellcheck"
docker run --rm -v "$PWD:/mnt:ro" -w /mnt "$SHELLCHECK" bin/gymprint-loadtest test/check.sh

echo "== compose.yaml"
docker compose -f compose.yaml --profile lokal config --quiet
docker compose -f compose.yaml -f compose.staging.yaml config --quiet
echo "Lasttest-Suite in Ordnung"
