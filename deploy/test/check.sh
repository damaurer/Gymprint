#!/usr/bin/env bash
# Prüft die Betriebsdateien unter deploy/, ops/photon/ und ops/monitoring/ (#53, #81, #123, #124, ADR 0028, ADR 0096, ADR 0097): Skript-Tests,
# Prüfung mit shellcheck, Caddyfile, Squid, compose.yaml (Härtung, Netze) und die Probe von Caddy und Freigabeliste.
# Braucht Docker. Aufruf: deploy/test/check.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

SHELLCHECK=koalaman/shellcheck:v0.11.0@sha256:61862eba1fcf09a484ebcc6feea46f1782532571a34ed51fedf90dd25f925a8d
CADDY=$(sed -n 's/^ *image: \(caddy:.*\)$/\1/p' compose.yaml)

echo "== Tests für bin/gymprint-deploy"
test/gymprint-deploy.test.sh

echo "== Probe Caddy und ausgehender Proxy (Ereignisstrom ${GYMPRINT_SSE_SECONDS:-30} s)"
test/proxy.test.sh

echo "== Tests für ops/photon/photon-index.sh"
../ops/photon/test/photon-index.test.sh

echo "== Überwachung (ops/monitoring, #124)"
../ops/monitoring/test/check.sh

echo "== shellcheck"
docker run --rm -v "$PWD/..:/mnt:ro" -w /mnt/deploy "$SHELLCHECK" bin/gymprint-deploy bin/gymprint-secret bin/gymprint-smoke bin/gymprint-egress-check \
    test/gymprint-deploy.test.sh test/proxy.test.sh test/check.sh \
    ../ops/photon/photon-index.sh ../ops/photon/healthcheck.sh ../ops/photon/test/photon-index.test.sh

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
printf 'GYMPRINT_DOMAIN=staging.example.org\nGYMPRINT_ACME_EMAIL=ops@example.org\n' > "$tmp/.env"
printf 'GYMPRINT_IMAGE=ghcr.io/damaurer/gymprint@sha256:%064d\n' 0 > "$tmp/image.env"
cp gymprint.env.example "$tmp/gymprint.env"
config=$(docker compose -f compose.yaml --project-directory "$tmp" --env-file "$tmp/.env" --env-file "$tmp/image.env" config --format json)
# Härtung und Netze (ADR 0028, ADR 0096) über die aufgelöste Konfiguration
python3 - "$config" <<'PY'
import json, sys
config = json.loads(sys.argv[1])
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
for name in ("postgresql", "gymprint"):
    if set(services[name]["networks"]) & public:
        errors.append(f"{name}: hängt an einem Netz mit Verbindung nach außen")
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
