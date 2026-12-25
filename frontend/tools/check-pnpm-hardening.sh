#!/usr/bin/env bash
# Prüft die pnpm-Härtung aus ADR 0002 (Issue #26) mit Negativtests.
# Jeder Test läuft in einem eigenen temporären Verzeichnis mit den Einstellungen
# aus frontend/pnpm-workspace.yaml und frontend/.npmrc; das Repository bleibt unverändert.
# Braucht Netzzugriff auf die npm-Registry (Test 4). Aufruf: cd frontend && ./tools/check-pnpm-hardening.sh
set -uo pipefail

frontend_dir="$(cd "$(dirname "$0")/.." && pwd)"
work_dir="$(mktemp -d)"
trap 'rm -rf "$work_dir"' EXIT
failures=0

# Legt ein leeres Projekt mit den Härtungseinstellungen an und gibt den Pfad aus.
new_project() {
  local dir="$work_dir/$1"
  mkdir -p "$dir"
  cp "$frontend_dir/pnpm-workspace.yaml" "$frontend_dir/.npmrc" "$dir/"
  printf '{ "name": "%s", "version": "0.0.0", "private": true }\n' "$1" > "$dir/package.json"
  echo "$dir"
}

# expect_failure <Name> <erwartete Meldung> <Befehl…>: Test besteht, wenn der Befehl fehlschlägt
# und die Ausgabe die erwartete Meldung enthält.
expect_failure() {
  local name="$1" pattern="$2"
  shift 2
  local output
  if output="$("$@" 2>&1)"; then
    echo "FEHLER  $name: Befehl war erfolgreich, erwartet war ein Abbruch"
    failures=$((failures + 1))
  elif grep -q -- "$pattern" <<<"$output"; then
    echo "OK      $name"
  else
    echo "FEHLER  $name: Abbruch ohne erwartete Meldung \"$pattern\""
    echo "$output" | tail -5 | sed 's/^/        /'
    failures=$((failures + 1))
  fi
}

# 1. package.json geändert, Lockdatei nicht: --frozen-lockfile bricht ab.
dir="$work_dir/frozen"
mkdir -p "$dir"
cp "$frontend_dir/package.json" "$frontend_dir/pnpm-lock.yaml" "$frontend_dir/pnpm-workspace.yaml" "$frontend_dir/.npmrc" "$dir/"
node -e 'const f=process.argv[1],p=require(f);p.dependencies["left-pad"]="1.3.0";require("fs").writeFileSync(f,JSON.stringify(p,null,2))' "$dir/package.json"
expect_failure "Lockdatei passt nicht zu package.json" "ERR_PNPM_OUTDATED_LOCKFILE" \
  pnpm --dir "$dir" install --frozen-lockfile

# 2. Paket mit nicht freigegebenem Installationsskript: Installation bricht ab.
dir="$(new_project build-script)"
mkdir -p "$dir/test-package"
cat > "$dir/test-package/package.json" <<'JSON'
{ "name": "gp-test-install-script", "version": "1.0.0", "scripts": { "postinstall": "node -e \"require('fs').writeFileSync('ran','')\"" } }
JSON
node -e 'const f=process.argv[1],p=require(f);p.dependencies={"gp-test-install-script":"file:./test-package"};require("fs").writeFileSync(f,JSON.stringify(p,null,2))' "$dir/package.json"
expect_failure "Nicht freigegebenes Installationsskript" "ERR_PNPM_IGNORED_BUILDS" \
  pnpm --dir "$dir" install
if [ -e "$dir/test-package/ran" ] || [ -e "$dir/node_modules/gp-test-install-script/ran" ]; then
  echo "FEHLER  Installationsskript wurde trotzdem ausgeführt"
  failures=$((failures + 1))
fi

# 3. Version jünger als 7 Tage: wird nicht aufgelöst. Eine kleine lokale Registry liefert ein Paket mit einer
# 30 Tage und einer 6 Tage alten Version; so hängt der Test nicht davon ab, ob ein fremdes Paket gerade eine neue
# Version hat. Die alte Version muss sich auflösen lassen (Gegenprobe), die junge nicht.
dir="$(new_project release-age)"
cat > "$work_dir/registry.mjs" <<'JS'
import { createServer } from 'node:http';
import { writeFileSync } from 'node:fs';

const name = 'gp-test-release-age';
const daysAgo = (days) => new Date(Date.now() - days * 86_400_000).toISOString();
const server = createServer((request, response) => {
  const { port } = server.address();
  const version = (number) => ({
    name,
    version: number,
    dist: {
      tarball: `http://127.0.0.1:${port}/${name}/-/${name}-${number}.tgz`,
      integrity: `sha512-${Buffer.alloc(64).toString('base64')}`,
    },
  });
  const found = request.url === `/${name}`;
  response.writeHead(found ? 200 : 404, { 'content-type': 'application/json' });
  response.end(
    JSON.stringify(
      found
        ? {
            name,
            'dist-tags': { latest: '1.1.0' },
            versions: { '1.0.0': version('1.0.0'), '1.1.0': version('1.1.0') },
            time: { created: daysAgo(30), modified: daysAgo(6), '1.0.0': daysAgo(30), '1.1.0': daysAgo(6) },
          }
        : {},
    ),
  );
});
server.listen(0, '127.0.0.1', () => writeFileSync(process.argv[2], String(server.address().port)));
JS
node "$work_dir/registry.mjs" "$work_dir/port" &
registry_pid=$!
trap 'kill "$registry_pid" 2>/dev/null; rm -rf "$work_dir"' EXIT
for _ in $(seq 50); do
  [ -s "$work_dir/port" ] && break
  sleep 0.1
done
registry="http://127.0.0.1:$(cat "$work_dir/port")/"
if output="$(pnpm --dir "$dir" add gp-test-release-age@1.0.0 --lockfile-only --registry "$registry" 2>&1)"; then
  expect_failure "Version jünger als 7 Tage" "ERR_PNPM_NO_MATURE_MATCHING_VERSION" \
    pnpm --dir "$dir" add gp-test-release-age@1.1.0 --lockfile-only --registry "$registry"
else
  echo "FEHLER  Version jünger als 7 Tage: Gegenprobe mit 30 Tage alter Version ließ sich nicht auflösen"
  echo "$output" | tail -5 | sed 's/^/        /'
  failures=$((failures + 1))
fi

# 4. Bekannte schwere Sicherheitslücke: pnpm audit --audit-level=high schlägt fehl.
dir="$(new_project audit)"
if pnpm --dir "$dir" add minimist@1.2.5 --lockfile-only >/dev/null 2>&1; then
  expect_failure "Audit mit schwerem Fund (minimist 1.2.5)" "critical" \
    pnpm --dir "$dir" audit --audit-level=high
else
  echo "FEHLER  Audit: Testpaket minimist 1.2.5 ließ sich nicht auflösen"
  failures=$((failures + 1))
fi

if [ "$failures" -gt 0 ]; then
  echo "$failures Prüfung(en) fehlgeschlagen"
  exit 1
fi
echo "Alle Prüfungen bestanden"
