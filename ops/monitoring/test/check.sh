#!/usr/bin/env bash
# Prüft die Überwachung unter ops/monitoring (#124, ADR 0097) ohne laufenden Stapel: Konfiguration von Prometheus,
# Alertmanager, Loki, Alloy und Blackbox, Regeltests mit promtool, Härtung der Compose-Dateien, Abdeckung von docs/03 B6
# und B10a, Dashboards und Metriknamen, shellcheck. Den laufenden Stapel samt Testalarmen per E-Mail prüft
# test/probe.test.sh. Braucht Docker und Python 3 mit PyYAML. Aufruf: ops/monitoring/test/check.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

image() { sed -n "s|^ *image: \\($1:.*\\)\$|\\1|p" compose.yaml | head -n 1; }
PROMETHEUS=$(image prom/prometheus)
ALERTMANAGER=$(image prom/alertmanager)
LOKI=$(image grafana/loki)
ALLOY=$(image grafana/alloy)
BLACKBOX=$(image prom/blackbox-exporter)
SHELLCHECK=koalaman/shellcheck:v0.11.0@sha256:61862eba1fcf09a484ebcc6feea46f1782532571a34ed51fedf90dd25f925a8d

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/secrets" "$tmp/external"
echo probe > "$tmp/secrets/GYMPRINT_METRICS_TOKEN"
echo probe > "$tmp/secrets/GYMPRINT_SMTP_PASSWORD"

echo "== Vorlagen einsetzen (render.sh)"
export GYMPRINT_ENVIRONMENT=staging GYMPRINT_DOMAIN=staging.example.org GYMPRINT_OIDC_ISSUER_URI=https://id.example.org/realms/gymprint \
    GYMPRINT_ALERT_EMAIL_TO=betrieb@example.org GYMPRINT_ALERT_EMAIL_FROM=alarm@example.org \
    GYMPRINT_SMTP_HOST=smtp.example.org:587 GYMPRINT_SMTP_USER=alarm@example.org GYMPRINT_SMTP_REQUIRE_TLS=true
sh render.sh prometheus/prometheus.yml.tmpl "$tmp/prometheus.yml" alertmanager/alertmanager.yml.tmpl "$tmp/alertmanager.yml" \
    external/prometheus.yml.tmpl "$tmp/external/prometheus.yml"
if (unset GYMPRINT_DOMAIN; sh render.sh prometheus/prometheus.yml.tmpl "$tmp/fehlt.yml" 2> /dev/null); then
    echo "render.sh setzt fehlende Variablen still leer ein"; exit 1
fi
# Die Werkzeuge in den Images laufen als nobody
chmod -R a+rX "$tmp"
# shellcheck disable=SC2016 # Muster, keine Ersetzung
grep -q '\${GYMPRINT_' "$tmp/prometheus.yml" "$tmp/alertmanager.yml" "$tmp/external/prometheus.yml" && { echo "Platzhalter übrig"; exit 1; }
echo "Vorlagen in Ordnung"

echo "== Prometheus (Konfiguration, Regeln, Tests)"
promtool() { docker run --rm -v "$PWD:/etc/prometheus/src:ro" -v "$tmp:/etc/prometheus/tmp:ro" \
    -v "$PWD/prometheus/rules:/etc/prometheus/rules:ro" -v "$tmp/secrets:/run/secrets/gymprint:ro" \
    -w /etc/prometheus/src --entrypoint promtool "$PROMETHEUS" "$@"; }
promtool check config /etc/prometheus/tmp/prometheus.yml
docker run --rm -v "$PWD/external/rules:/etc/prometheus/rules:ro" -v "$tmp/external:/etc/prometheus/tmp:ro" \
    --entrypoint promtool "$PROMETHEUS" check config /etc/prometheus/tmp/prometheus.yml
promtool check rules prometheus/rules/gymprint.yml external/rules/external.yml
for file in prometheus/tests/*.test.yml external/tests/*.test.yml; do
    echo "-- $file"
    promtool test rules "$file"
done

echo "== Alertmanager"
docker run --rm -v "$tmp/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro" -v "$PWD/alertmanager/templates:/etc/alertmanager/templates:ro" \
    --entrypoint amtool "$ALERTMANAGER" check-config /etc/alertmanager/alertmanager.yml

echo "== Loki, Alloy, Blackbox"
docker run --rm -v "$PWD/loki/loki.yml:/etc/loki/loki.yml:ro" "$LOKI" -config.file=/etc/loki/loki.yml -verify-config
echo "loki.yml in Ordnung"
docker run --rm -v "$PWD/alloy/config.alloy:/etc/alloy/config.alloy:ro" --entrypoint /bin/alloy "$ALLOY" validate /etc/alloy/config.alloy
echo "config.alloy in Ordnung"
docker run --rm -v "$PWD/blackbox/blackbox.yml:/etc/blackbox/blackbox.yml:ro" "$BLACKBOX" \
    --config.file=/etc/blackbox/blackbox.yml --config.check 2>&1 | tail -n 1

echo "== compose.yaml (Härtung, Netze)"
# Aufbau wie auf dem Server: /opt/gymprint/{.env,gymprint.env,monitoring/}
mkdir -p "$tmp/opt"
cp -r . "$tmp/opt/monitoring"
cp monitoring.env.example "$tmp/opt/monitoring/monitoring.env"
printf 'GYMPRINT_DOMAIN=staging.example.org\n' > "$tmp/opt/.env"
cp ../../deploy/gymprint.env.example "$tmp/opt/gymprint.env"
cp external/probe.env.example "$tmp/opt/monitoring/external/probe.env"
main=$(docker compose -f "$tmp/opt/monitoring/compose.yaml" --env-file "$tmp/opt/.env" --env-file "$tmp/opt/monitoring/monitoring.env" config --format json)
external=$(docker compose -f "$tmp/opt/monitoring/external/compose.yaml" --env-file "$tmp/opt/monitoring/external/probe.env" config --format json)
python3 - "$main" "$external" <<'PY'
import json, sys
errors = []
for label, text in (("compose.yaml", sys.argv[1]), ("external/compose.yaml", sys.argv[2])):
    config = json.loads(text)
    services, networks = config["services"], config["networks"]
    for name, service in services.items():
        where = f"{label} {name}"
        if "@sha256:" not in service["image"]:
            errors.append(f"{where}: Image ohne Digest")
        if not service.get("read_only"):
            errors.append(f"{where}: Wurzeldateisystem nicht schreibgeschützt")
        if service.get("cap_drop") != ["ALL"] or service.get("cap_add"):
            errors.append(f"{where}: Capabilities")
        if "no-new-privileges:true" not in service.get("security_opt", []):
            errors.append(f"{where}: no-new-privileges fehlt")
        if service.get("privileged"):
            errors.append(f"{where}: privileged")
        if "mem_limit" not in service or "cpus" not in service or "pids_limit" not in service:
            errors.append(f"{where}: Ressourcengrenzen fehlen")
        if any("docker.sock" in str(volume.get("source", "")) for volume in service.get("volumes", [])):
            errors.append(f"{where}: Docker-Socket eingehängt")
        if service.get("user", "0").split(":")[0] in ("", "0", "root"):
            errors.append(f"{where}: läuft als root")
        for port in service.get("ports", []):
            if port.get("host_ip") != "127.0.0.1":
                errors.append(f"{where}: Port {port['target']} nicht auf 127.0.0.1 beschränkt")
    if label == "compose.yaml":
        public = {name for name, network in networks.items() if not network.get("internal") and not network.get("external")}
        outbound = {name for name, service in services.items() if set(service.get("networks", {})) & public}
        if outbound != {"alertmanager", "grafana"}:
            errors.append(f"{label}: Verbindung nach außen nur für alertmanager und grafana, ist {sorted(outbound)}")
        for name in ("gymprint_app", "gymprint_internal"):
            if not any(network.get("name") == name and network.get("external") for network in networks.values()):
                errors.append(f"{label}: Netz {name} nicht als external eingebunden")
        if services["grafana"].get("ports") and any(p.get("host_ip") != "127.0.0.1" for p in services["grafana"]["ports"]):
            errors.append(f"{label}: Grafana öffentlich")
        env = services["grafana"].get("environment", {})
        if any(key.endswith("PASSWORD") for key in env):
            errors.append(f"{label}: Grafana-Passwort als Umgebungsvariable")
if errors:
    print("\n".join(errors))
    sys.exit(1)
print("compose.yaml und external/compose.yaml in Ordnung")
PY
for key in PASSWORD SECRET TOKEN; do
    grep -E "^[A-Z_]*${key}=" monitoring.env.example external/probe.env.example && { echo "Geheimnis in einer Vorlage"; exit 1; }
done

echo "== Abdeckung von docs/03 B6 und B10a, Dashboards, Metriknamen"
(cd ../.. && python3 ops/monitoring/test/consistency.py)

echo "== shellcheck"
docker run --rm -v "$PWD:/mnt:ro" -w /mnt "$SHELLCHECK" render.sh test/check.sh test/probe.test.sh bin/gymprint-monitoring
echo "Überwachung in Ordnung"
