#!/usr/bin/env bash
# Prüft die Betriebsdateien unter deploy/, ops/monitoring/, ops/backup/ und tools/loadtest/ (#53,
# #123, #124, #125, #126, ADR 0028, ADR 0096, ADR 0097, ADR 0098, ADR 0099): Skript-Tests, Prüfung mit shellcheck,
# Caddyfile, Squid, compose.yaml (Härtung, Netze) und die Probe von Caddy und Freigabeliste.
# Seit #130 auch Startprüfung (bin/gymprint-start-check) und Wartungsseite (bin/gymprint-maintenance, maintenance/).
# Braucht Docker. Aufruf: deploy/test/check.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

SHELLCHECK=koalaman/shellcheck:v0.11.0@sha256:61862eba1fcf09a484ebcc6feea46f1782532571a34ed51fedf90dd25f925a8d
CADDY=$(sed -n 's/^ *image: \(caddy:.*\)$/\1/p' compose.yaml)

echo "== Tests für bin/gymprint-deploy"
test/gymprint-deploy.test.sh

echo "== Tests für bin/gymprint-backup und bin/gymprint-realm-drift (#125)"
test/gymprint-backup.test.sh
test/realm-drift.test.sh

echo "== Tests für bin/gymprint-start-check und bin/gymprint-maintenance (#130)"
test/gymprint-start-check.test.sh

echo "== Wartungsseite: Farben wie in frontend/src/styles/tokens.scss (#130)"
token_drift=0
while read -r name value; do
    grep -qF -- "$name: $value" ../frontend/src/styles/tokens.scss || { echo "FAIL  $name: $value fehlt in tokens.scss"; token_drift=1; }
done < <(sed -n 's/^ *\(--gp-[a-z-]*\): \(.*\)$/\1 \2/p' maintenance/www/gymprint-maintenance.css)
((token_drift == 0)) || exit 1
echo "ok    Werte der Wartungsseite stimmen mit den Tokens überein"

echo "== Probe Caddy und ausgehender Proxy (Ereignisstrom ${GYMPRINT_SSE_SECONDS:-30} s)"
test/proxy.test.sh

echo "== Überwachung (ops/monitoring, #124)"
../ops/monitoring/test/check.sh

echo "== Lasttest-Suite (tools/loadtest, #126)"
../tools/loadtest/test/check.sh

echo "== shellcheck"
docker run --rm -v "$PWD/..:/mnt:ro" -w /mnt/deploy "$SHELLCHECK" bin/gymprint-deploy bin/gymprint-secret bin/gymprint-smoke bin/gymprint-egress-check \
    bin/gymprint-backup bin/gymprint-start-check bin/gymprint-maintenance test/gymprint-start-check.test.sh test/gymprint-deploy.test.sh test/gymprint-backup.test.sh test/realm-drift.test.sh test/proxy.test.sh test/check.sh \
    ../ops/backup/postgres/gymprint-postgres-entrypoint ../ops/backup/postgres/build.sh

echo "== Caddyfile"
docker run --rm -e GYMPRINT_DOMAIN=staging.example.org -e GYMPRINT_ACME_EMAIL=ops@example.org \
    -e 'GYMPRINT_ROBOTS=noindex, nofollow' -v "$PWD/Caddyfile:/etc/caddy/Caddyfile:ro" "$CADDY" \
    caddy validate --config /etc/caddy/Caddyfile 2>&1 | tail -n 1

echo "== Squid"
SQUID=$(sed -n 's/^ *image: \(ubuntu\/squid:.*\)$/\1/p' compose.yaml)
docker run --rm --user 13:13 -v "$PWD/egress/squid.conf:/etc/squid/gymprint.conf:ro" -v "$PWD/egress/allowlist.txt:/etc/squid/allowlist.txt:ro" \
    -v "$PWD/egress.local.txt.example:/etc/squid/allowlist.local.txt:ro" --entrypoint /usr/sbin/squid "$SQUID" -k parse -f /etc/squid/gymprint.conf 2>&1 |
    grep -E 'ERROR|FATAL|WARNING' && { echo "squid.conf fehlerhaft"; exit 1; }
echo "squid.conf in Ordnung"

echo "== compose.yaml"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
printf 'GYMPRINT_DOMAIN=staging.example.org\nGYMPRINT_ACME_EMAIL=ops@example.org\nGYMPRINT_DB_IMAGE=ghcr.io/damaurer/gymprint-postgres@sha256:%064d\n' 0 > "$tmp/.env"
printf 'GYMPRINT_IMAGE=ghcr.io/damaurer/gymprint@sha256:%064d\n' 0 > "$tmp/image.env"
cp gymprint.env.example "$tmp/gymprint.env"
printf 'GYMPRINT_RENDERER_IMAGE=ghcr.io/damaurer/gymprint-renderer@sha256:%064d\n' 0 >> "$tmp/.env"
config=$(docker compose -f compose.yaml --project-directory "$tmp" --env-file "$tmp/.env" --env-file "$tmp/image.env" --profile renderer config --format json)
probe=$(docker compose -f probe.compose.yaml --project-directory "$tmp" --env-file "$tmp/.env" --env-file "$tmp/image.env" config --format json)
# Härtung und Netze (ADR 0028, ADR 0096) über die aufgelöste Konfiguration
python3 - "$config" "$probe" <<'PY'
import json, sys
config = json.loads(sys.argv[1])
probe = json.loads(sys.argv[2])
services, networks = config["services"], config["networks"]
errors = []
for name, service in services.items():
    if "@sha256:" not in service["image"]:
        errors.append(f"{name}: Image ohne Digest")
    if not service.get("read_only"):
        errors.append(f"{name}: Wurzeldateisystem nicht schreibgeschützt")
    if service.get("cap_drop") != ["ALL"]:
        errors.append(f"{name}: Capabilities nicht entfernt")
    if set(service.get("cap_add", [])) - {"NET_BIND_SERVICE"}:
        errors.append(f"{name}: zusätzliche Capabilities {service['cap_add']}")
    if "no-new-privileges:true" not in service.get("security_opt", []):
        errors.append(f"{name}: no-new-privileges fehlt")
    if service.get("privileged"):
        errors.append(f"{name}: privileged")
    if "mem_limit" not in service or "cpus" not in service or "pids_limit" not in service:
        errors.append(f"{name}: Ressourcengrenzen fehlen")
    if any("docker.sock" in str(volume.get("source", "")) for volume in service.get("volumes", [])):
        errors.append(f"{name}: Docker-Socket eingehängt")
    if name != "gymprint" and service.get("user", "0").split(":")[0] in ("", "0", "root"):
        errors.append(f"{name}: läuft als root")
public = {name for name, network in networks.items() if not network.get("internal")}
# PostgreSQL darf zusätzlich nur ins Netz backup (repo2, S3; feste Adressen für die Firewall, ADR 0098)
if set(services["postgresql"]["networks"]) & public - {"backup"}:
    errors.append("postgresql: hängt an einem Netz mit Verbindung nach außen außer backup")
if not networks.get("backup", {}).get("ipam", {}).get("config"):
    errors.append("Netz backup ohne feste Adressen")
if services["renderer"].get("network_mode") != "none":
    errors.append("renderer: hat Netz")
if set(services["gymprint"]["networks"]) & public:
    errors.append("gymprint: hängt an einem Netz mit Verbindung nach außen")
for name, service in services.items():
    if name != "postgresql" and any("secrets-backup" in str(volume.get("source", "")) for volume in service.get("volumes", [])):
        errors.append(f"{name}: sieht die Schlüssel der Datensicherung")
# Wiederherstellungsprobe: Gymprint ohne Zeitpläne und ohne Verbindung nach außen, alles gehärtet
probe_services, probe_networks = probe["services"], probe["networks"]
if set(probe_services["gymprint"]["networks"]) - {name for name, network in probe_networks.items() if network.get("internal")}:
    errors.append("probe.compose.yaml gymprint: hängt an einem Netz mit Verbindung nach außen")
if probe_services["gymprint"]["environment"].get("GYMPRINT_SCHEDULING_ENABLED") != "false":
    errors.append("probe.compose.yaml gymprint: geplante Aufgaben nicht abgeschaltet")
for name, service in probe_services.items():
    if not service.get("read_only") or service.get("cap_drop") != ["ALL"] or "no-new-privileges:true" not in service.get("security_opt", []):
        errors.append(f"probe.compose.yaml {name}: nicht gehärtet")
    if service["environment"].get("GYMPRINT_BACKUP_ARCHIVE", "off") != "off":
        errors.append(f"probe.compose.yaml {name}: archiviert in ein Repository")
for name, service in services.items():
    for port in service.get("ports", []):
        if name != "caddy":
            errors.append(f"{name}: veröffentlicht Port {port['target']}")
        elif port["target"] not in (80, 443) and port.get("host_ip") != "127.0.0.1":
            errors.append(f"caddy: Port {port['target']} nicht auf 127.0.0.1 beschränkt")
environment = services["gymprint"]["environment"]
if "egress" not in environment.get("JDK_JAVA_OPTIONS", ""):
    errors.append("gymprint: ausgehender Proxy nicht gesetzt")
if any(key.endswith(("PASSWORD", "SECRET", "PRIVATE_KEY")) or key.startswith("GYMPRINT_AI_KEY_") for key in environment):
    errors.append("gymprint: Geheimnis als Umgebungsvariable")
if errors:
    print("\n".join(errors))
    sys.exit(1)
PY
for key in PASSWORD SECRET PRIVATE_KEY; do
    grep -E "^[A-Z_]*${key}=" gymprint.env.example .env.example && { echo "Geheimnis in einer Vorlage"; exit 1; }
done
# Ohne image.env startet nichts
if docker compose -f compose.yaml --project-directory "$tmp" --env-file "$tmp/.env" config > /dev/null 2>&1; then
    echo "compose.yaml startet ohne GYMPRINT_IMAGE"; exit 1
fi
echo "compose.yaml in Ordnung"
