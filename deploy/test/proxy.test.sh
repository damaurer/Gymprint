#!/usr/bin/env bash
# Probe von Caddy und dem ausgehenden Proxy mit den echten Konfigurationen (#123, ADR 0096). Braucht Docker.
#
#   deploy/test/proxy.test.sh                     Ereignisstrom 30 Sekunden
#   GYMPRINT_SSE_SECONDS=300 deploy/test/proxy.test.sh   Abnahme: 5 Minuten ohne Abbruch und ohne Pufferung
#
# Caddy (Caddyfile aus deploy/, Domain localhost mit lokalem Zertifikat, gehärtet wie in compose.yaml) leitet an einen
# Platzhalter für Gymprint (backend-stub.py) weiter. Geprüft werden Sicherheitsheader, das Zugriffsprotokoll (keine
# Abfrageparameter, Referer, Location, Tokens, Koordinaten; IP gekürzt), der Ereignisstrom und die Freigabeliste.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

SSE_SECONDS="${GYMPRINT_SSE_SECONDS:-30}"
CADDY=$(sed -n 's/^ *image: \(caddy:.*\)$/\1/p' compose.yaml)
SQUID=$(sed -n 's/^ *image: \(ubuntu\/squid:.*\)$/\1/p' compose.yaml)
PYTHON=python:3.13-alpine@sha256:9ef1a599f863231c3d91e941389bfdc4a2d6070557243d54df1a4e57015b960e
CURL=curlimages/curl:8.17.0@sha256:935d9100e9ba842cdb060de42472c7ca90cfe9a7c96e4dacb55e79e560b3ff40
NAME="gymprint-proxytest-$$"
WORK="$(mktemp -d)"
HARDENING=(--read-only --cap-drop ALL --security-opt no-new-privileges)

cleanup() {
    # Dateien von Caddy gehören Benutzer 65532: als Container entfernen, sonst bleiben sie ohne root liegen
    docker run --rm -v "$WORK:/work" --user 0 --entrypoint rm "$CADDY" -rf /work/data /work/config /work/logs > /dev/null 2>&1 || true
    docker rm -f "$NAME-gymprint" "$NAME-caddy" "$NAME-egress" > /dev/null 2>&1 || true
    docker network rm "$NAME" > /dev/null 2>&1 || true
    rm -rf "$WORK"
}
trap cleanup EXIT

FAILURES=0
pass() { printf 'ok    %s\n' "$1"; }
failed() { printf 'FAIL  %s\n' "$1"; FAILURES=$((FAILURES + 1)); }
check() { if eval "$2"; then pass "$1"; else failed "$1"; fi; }

mkdir -p "$WORK/data" "$WORK/config" "$WORK/logs" "$WORK/maintenance"
cp -r maintenance/www "$WORK/maintenance/"
chmod -R a+rX "$WORK/maintenance"
chmod 777 "$WORK/data" "$WORK/config" "$WORK/logs"
printf 'allowed.example.org\n' > "$WORK/egress.local.txt"

docker network create "$NAME" > /dev/null
docker run -d --name "$NAME-gymprint" --network "$NAME" --network-alias gymprint "${HARDENING[@]}" --user 65532 \
    -e SSE_SECONDS="$SSE_SECONDS" -v "$PWD/test/backend-stub.py:/stub.py:ro" "$PYTHON" python /stub.py > /dev/null
docker run -d --name "$NAME-caddy" --network "$NAME" "${HARDENING[@]}" --cap-add NET_BIND_SERVICE --user 65532:65532 \
    --sysctl net.ipv4.ip_unprivileged_port_start=0 --tmpfs /tmp \
    -e GYMPRINT_DOMAIN=localhost -e GYMPRINT_ACME_EMAIL=ops@example.org -e GYMPRINT_ROBOTS=all -e GYMPRINT_ACCESS_LOG_KEEP=168h \
    -v "$PWD/Caddyfile:/etc/caddy/Caddyfile:ro" -v "$WORK/data:/data" -v "$WORK/config:/config" -v "$WORK/logs:/var/log/caddy" \
    -v "$WORK/maintenance:/srv/maintenance:ro" "$CADDY" > /dev/null
docker run -d --name "$NAME-egress" --network "$NAME" "${HARDENING[@]}" --user 13:13 --tmpfs /tmp --tmpfs /var/spool/squid \
    -v "$PWD/egress/squid.conf:/etc/squid/gymprint.conf:ro" -v "$PWD/egress/allowlist.txt:/etc/squid/allowlist.txt:ro" \
    -v "$WORK/egress.local.txt:/etc/squid/allowlist.local.txt:ro" --entrypoint /usr/sbin/squid "$SQUID" -f /etc/squid/gymprint.conf -N > /dev/null

# curl im selben Netz; Caddy unter dem Namen localhost erreichbar
client() {
    local ip
    ip=$(docker inspect -f "{{(index .NetworkSettings.Networks \"$NAME\").IPAddress}}" "$NAME-caddy")
    docker run --rm --network "$NAME" "$CURL" -sS -k --max-time "$((SSE_SECONDS + 30))" \
        --resolve "localhost:443:$ip" --resolve "localhost:8080:$ip" "$@"
}

ready=0
for _ in $(seq 30); do
    if client -fo /dev/null https://localhost/management/health/readiness 2> /dev/null; then ready=1; break; fi
    sleep 1
done
((ready == 1)) || { docker logs "$NAME-caddy" 2>&1 | tail -n 20; echo "Caddy nicht bereit"; exit 1; }

echo "== Caddy: Header"
client -D - -o /dev/null https://localhost/ > "$WORK/app.headers"
client -D - -o /dev/null https://localhost/plain > "$WORK/plain.headers" || true
check "eigene CSP der App bleibt unverändert" "grep -qi \"^content-security-policy: default-src 'self'; frame-ancestors 'none'\" $WORK/app.headers"
check "HSTS, nosniff und Referrer-Policy für jede Antwort" \
    "grep -qi '^strict-transport-security: max-age=31536000' $WORK/plain.headers && grep -qi '^x-content-type-options: nosniff' $WORK/plain.headers && grep -qi '^referrer-policy: strict-origin-when-cross-origin' $WORK/plain.headers"
check "Antworten ohne CSP der App bekommen eine sperrende CSP" "grep -qi \"^content-security-policy: default-src 'none'; frame-ancestors 'none'\" $WORK/plain.headers"
check "kein Server-Header" "! grep -qi '^server:' $WORK/app.headers"
check "X-Robots-Tag aus der Umgebung" "grep -qi '^x-robots-tag: all' $WORK/app.headers"
client -H 'Accept-Encoding: gzip, br, zstd' -D - -o /dev/null https://localhost/ > "$WORK/encoding.headers"
check "keine Kompression am Proxy" "! grep -qi '^content-encoding:' $WORK/encoding.headers"
check "Gesundheitsprüfung auf Port 8080 nur für /management/health" \
    "[[ \$(client -o /dev/null -w '%{http_code}' http://localhost:8080/management/health/readiness) == 200 && \$(client -o /dev/null -w '%{http_code}' http://localhost:8080/) == 404 ]]"

echo "== Caddy: Wartungsseite (#130)"
GYMPRINT_HOME="$WORK" bin/gymprint-maintenance on > /dev/null
# Kopfzeilen und Inhalt zusammen (curl läuft im Container und schreibt nur auf die Standardausgabe)
client -D - https://localhost/workout | tr -d '\r' > "$WORK/maint.headers" || true
cp "$WORK/maint.headers" "$WORK/maint.html"
client -D - https://localhost/api/sync/changes | tr -d '\r' > "$WORK/maint-api.headers" || true
cp "$WORK/maint-api.headers" "$WORK/maint-api.json"
check "Seite mit 503 und Retry-After" "grep -q '^HTTP/[0-9.]* 503' $WORK/maint.headers && grep -qi '^retry-after: 300' $WORK/maint.headers"
check "Wartungsseite zweisprachig ausgeliefert" "grep -q 'wird gerade gewartet' $WORK/maint.html && grep -q 'under maintenance' $WORK/maint.html"
check "CSP der Wartungsseite ohne Skripte und ohne unsafe-inline" \
    "grep -qi \"^content-security-policy: default-src 'none'; style-src 'self'; frame-ancestors 'none'\" $WORK/maint.headers && ! grep -qi 'unsafe-inline' $WORK/maint.headers"
check "HSTS und nosniff auch in der Wartung" "grep -qi '^strict-transport-security:' $WORK/maint.headers && grep -qi '^x-content-type-options: nosniff' $WORK/maint.headers"
check "Stil der Wartungsseite erreichbar" "[[ \$(client -o /dev/null -w '%{http_code}' https://localhost/gymprint-maintenance.css) == 200 ]]"
check "API antwortet mit Problem Details 503" \
    "grep -q '^HTTP/[0-9.]* 503' $WORK/maint-api.headers && grep -qi '^content-type: application/problem+json' $WORK/maint-api.headers && grep -q '\"status\":503' $WORK/maint-api.json"
check "Gesundheitsprüfung auf 8080 bleibt erreichbar" "[[ \$(client -o /dev/null -w '%{http_code}' http://localhost:8080/management/health/readiness) == 200 ]]"
GYMPRINT_HOME="$WORK" bin/gymprint-maintenance off > /dev/null
check "nach dem Ausschalten wieder die App" "[[ \$(client -o /dev/null -w '%{http_code}' https://localhost/) == 200 ]]"

echo "== Caddy: Zugriffsprotokoll"
client -o /dev/null -H 'Referer: https://geheim.example.org/ref' -H 'Authorization: Bearer GEHEIMES-BEARER' -H 'Cookie: SESSION=GEHEIME-SITZUNG' \
    'https://localhost/api/gyms/near?lat=52.5208&lon=13.4094&token=GEHEIMES-TOKEN'
client -o /dev/null 'https://localhost/redirect'
client -o /dev/null 'https://localhost/login/oauth2/code/keycloak?code=GEHEIMER-CODE&state=GEHEIMER-STATE'
sleep 1
# Caddy legt das Protokoll mit Rechten 0600 für Benutzer 65532 an; ohne root nur im Container lesbar
log="$WORK/access.log"
docker exec "$NAME-caddy" cat /var/log/caddy/access.log > "$log" 2> /dev/null || true
check "Zugriffsprotokoll als Datei" "[[ -s $log ]]"
check "Pfad ohne Abfrageparameter" "grep -q '\"uri\":\"/api/gyms/near\"' $log"
check "keine Koordinaten, Tokens, Codes, Referer, Location oder Anmeldedaten" \
    "! grep -E '52\\.5208|13\\.4094|GEHEIM|geheim\\.example|login\\.example' $log"
check "IP-Adresse gekürzt" "grep -Eq '\"remote_ip\":\"[0-9]+\\.[0-9]+\\.[0-9]+\\.0\"' $log && ! grep -Eq '\"remote_ip\":\"[0-9]+\\.[0-9]+\\.[0-9]+\\.[1-9][0-9]*\"' $log"

echo "== Caddy: Ereignisstrom $SSE_SECONDS Sekunden"
# Jede Zeile "data:" mit der Ankunftszeit beim Client; Abstand höchstens Herzschlag + 5 s, erstes Ereignis sofort
client -N -H 'Accept: text/event-stream' https://localhost/api/ai/runs/1/events |
    while IFS= read -r line; do [[ "$line" == data:* ]] && printf '%s %s\n' "$(date +%s.%N)" "${line#data: }"; done > "$WORK/sse" || true
start=$(head -n 1 "$WORK/sse" | cut -d' ' -f2)
first_delay=$(head -n 1 "$WORK/sse" | awk '{ print $1 - $2 }')
max_gap=$(awk 'NR > 1 { gap = $1 - previous; if (gap > max) max = gap } { previous = $1 } END { print max + 0 }' "$WORK/sse")
span=$(tail -n 1 "$WORK/sse" | awk -v start="$start" '{ print $2 - start }')
printf '      %s Ereignisse, erstes nach %.2f s, größter Abstand %.1f s, Dauer %.0f s\n' "$(wc -l < "$WORK/sse")" "$first_delay" "$max_gap" "$span"
check "erstes Ereignis ohne Pufferung (unter 2 s)" "awk -v d=$first_delay 'BEGIN { exit !(d < 2) }'"
check "kein Ereignis gepuffert (Abstand unter 20 s)" "awk -v g=$max_gap 'BEGIN { exit !(g < 20) }'"
check "Strom läuft bis zum Ende ohne Abbruch" "awk -v s=$span -v want=$SSE_SECONDS 'BEGIN { exit !(s >= want - 1) }'"

echo "== Ausgehender Proxy"
egress() { docker run --rm --network "$NAME" "$CURL" -sS -o /dev/null -w '%{http_connect}' --max-time 15 --proxy "http://$NAME-egress:3128" "$@" 2> /dev/null || true; }
sleep 2
check "nicht freigegebene Domain abgelehnt" "[[ \$(egress https://example.com/) == 403 ]]"
check "Subdomain ohne Platzhalter abgelehnt" "[[ \$(egress https://evil.api.mistral.ai/) == 403 ]]"
check "freigegebene Domain aus dem Repository durchgelassen" "[[ \$(egress https://api.mistral.ai/) != 403 ]]"
check "Platzhalter-Domain durchgelassen" "[[ \$(egress https://web.push.apple.com/) != 403 ]]"
check "Freigabe der Umgebung durchgelassen" "[[ \$(egress https://allowed.example.org/) != 403 ]]"
check "nur Port 443" "[[ \$(egress https://api.mistral.ai:8443/) == 403 ]]"
check "unverschlüsseltes HTTP abgelehnt" \
    "[[ \$(docker run --rm --network $NAME $CURL -sS -o /dev/null -w '%{http_code}' --proxy http://$NAME-egress:3128 'http://api.mistral.ai/v1?token=GEHEIMES-TOKEN' 2> /dev/null) == 403 ]]"
docker logs "$NAME-egress" > "$WORK/egress.log" 2>&1
check "Protokoll des Proxys ohne Pfad und Abfrage" "grep -q 'CONNECT example.com:443 403 TCP_DENIED' $WORK/egress.log && ! grep -q 'GEHEIM' $WORK/egress.log"

if ((FAILURES > 0)); then
    printf '\n%d Prüfung(en) fehlgeschlagen\n' "$FAILURES"
    docker logs "$NAME-caddy" 2>&1 | tail -n 20
    exit 1
fi
printf '\nAlle Prüfungen bestanden\n'
