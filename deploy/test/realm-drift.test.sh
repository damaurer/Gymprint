#!/usr/bin/env bash
# Tests für bin/gymprint-realm-drift (#125): ein Export, der dem Realm im Repository entspricht, ergibt keine
# Abweichung; verstellte Werte und fehlende Clients werden mit Pfad, aber ohne Wert gemeldet.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT="$ROOT/deploy/bin/gymprint-realm-drift"
EXPECTED="$ROOT/keycloak/realm/gymprint.yaml"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

FAILURES=0
check() { if eval "$2"; then printf 'ok    %s\n' "$1"; else printf 'FAIL  %s\n' "$1"; FAILURES=$((FAILURES + 1)); fi; }

# Export wie Keycloak ihn liefern würde: Inhalt der Datei, Geheimnisse geschwärzt, zusätzliche Felder von Keycloak
python3 - "$EXPECTED" "$WORK" <<'PY'
import copy, json, sys, yaml
realm = yaml.safe_load(open(sys.argv[1], encoding="utf-8"))
export = copy.deepcopy(realm)
export.pop("users", None)
export["id"] = "a1b2"
for client in export.get("clients", []):
    if "secret" in client:
        client["secret"] = "**********"
    client["id"] = "c-" + client["clientId"]
json.dump(export, open(f"{sys.argv[2]}/same.json", "w"))
changed = copy.deepcopy(export)
changed["registrationAllowed"] = True
changed["clients"] = [client for client in changed["clients"] if client["clientId"] != "gymprint-admin-client"]
next(mapping for mapping in changed["scopeMappings"] if mapping.get("client") == "gymprint-mobile")["roles"].append("ROLE_NEU")
json.dump(changed, open(f"{sys.argv[2]}/changed.json", "w"))
PY

check "gleicher Stand ohne Abweichung" "'$SCRIPT' --expected '$EXPECTED' --export '$WORK/same.json' > '$WORK/out'"
check "verstellte Einstellung erkannt" "! '$SCRIPT' --expected '$EXPECTED' --export '$WORK/changed.json' > '$WORK/out' && grep -q 'Abweichung: /registrationAllowed' '$WORK/out'"
check "fehlender Client erkannt" "grep -q 'clientId=gymprint-admin-client\] fehlt' '$WORK/out'"
check "zusätzliche Rolle in Tokens der Apps erkannt" "grep -q 'scopeMappings\\[client=gymprint-mobile\\]/roles' '$WORK/out'"
check "keine Werte in der Ausgabe" "! grep -qi 'true' '$WORK/out'"
rc=0
"$SCRIPT" --expected "$EXPECTED" --export "$WORK/fehlt.json" > "$WORK/out" 2>&1 || rc=$?
check "Fehler bei unlesbarem Export (Ende 2)" "[[ $rc == 2 ]] && grep -q 'nicht möglich' '$WORK/out'"

if ((FAILURES > 0)); then
    printf '\n%d Prüfung(en) fehlgeschlagen\n' "$FAILURES"
    exit 1
fi
printf '\nAlle Prüfungen bestanden\n'
