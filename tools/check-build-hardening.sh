#!/usr/bin/env bash
# Prüft die Härtung des Maven-Builds aus ADR 0003 (Issue #27) mit Negativtests.
# Jeder Test arbeitet auf einer Kopie von pom.xml, Wrapper und Quellen in einem temporären
# Verzeichnis; das Repository bleibt unverändert. Braucht Docker und Netzzugriff.
# Aufruf: ./tools/check-build-hardening.sh  (zusätzliche Maven-Argumente werden durchgereicht,
# z. B. "-Dtrivy.docker.options=…")
set -uo pipefail

repo_dir="$(cd "$(dirname "$0")/.." && pwd)"
work_dir="$(mktemp -d)"
trap 'rm -rf "$work_dir"' EXIT
failures=0
maven_args=("$@")

# Kopie des Backends ohne Frontend-Build (das Frontend prüft frontend/tools/check-pnpm-hardening.sh).
copy_project() {
  local dir="$work_dir/$1"
  mkdir -p "$dir/frontend"
  cp -R "$repo_dir/pom.xml" "$repo_dir/mvnw" "$repo_dir/.mvn" "$repo_dir/src" "$repo_dir/trivy.yaml" "$repo_dir/.trivyignore.yaml" "$dir/"
  cp "$repo_dir/frontend/package.json" "$repo_dir/frontend/pnpm-lock.yaml" "$dir/frontend/"
  echo "$dir"
}

expect_failure() {
  local name="$1" pattern="$2"
  shift 2
  local output
  if output="$("$@" 2>&1)"; then
    echo "FEHLER  $name: Build war erfolgreich, erwartet war ein Abbruch"
    failures=$((failures + 1))
  elif grep -q -- "$pattern" <<<"$output"; then
    echo "OK      $name"
  else
    echo "FEHLER  $name: Abbruch ohne erwartete Meldung \"$pattern\""
    echo "$output" | tail -5 | sed 's/^/        /'
    failures=$((failures + 1))
  fi
}

# Fügt vor </dependencies> (erstes Vorkommen) eine Abhängigkeit ein.
add_dependency() {
  local pom="$1" group="$2" artifact="$3" version="$4"
  python3 - "$pom" "$group" "$artifact" "$version" <<'PY'
import sys
pom, group, artifact, version = sys.argv[1:]
s = open(pom).read()
dep = f"<dependency><groupId>{group}</groupId><artifactId>{artifact}</artifactId><version>{version}</version></dependency>\n    </dependencies>"
open(pom, "w").write(s.replace("</dependencies>", dep, 1))
PY
}

# 1. Falsche Prüfsumme der Maven-Distribution: der Wrapper lädt neu und bricht ab.
dir="$(copy_project wrapper)"
sed -i.bak 's/^distributionSha256Sum=.*/distributionSha256Sum=0000000000000000000000000000000000000000000000000000000000000000/' "$dir/.mvn/wrapper/maven-wrapper.properties"
# Der Wrapper lädt die Distribution von Maven Central; scheitert schon der Download (z. B. 429 bei vielen
# gleichzeitigen CI-Jobs), fehlt die erwartete Meldung ohne Fehler in der Härtung: bis zu dreimal versuchen.
wrapper_check() {
  local attempt output status
  for attempt in 1 2 3; do
    output="$(env MAVEN_USER_HOME="$work_dir/maven-home-$attempt" "$dir/mvnw" -f "$dir/pom.xml" -q -v 2>&1)"
    status=$?
    if [ "$status" -eq 0 ] || grep -q -- "Failed to validate Maven distribution SHA-256" <<<"$output"; then
      break
    fi
    echo "Hinweis: Wrapper-Prüfung, Versuch $attempt ohne Prüfsummenmeldung (Download?)" >&2
    echo "$output" | tail -3 | sed 's/^/        /' >&2
    [ "$attempt" -lt 3 ] && sleep 20
  done
  printf '%s\n' "$output"
  return "$status"
}
expect_failure "Prüfsumme des Maven Wrappers" "Failed to validate Maven distribution SHA-256" wrapper_check

# 2. Versionsbereich: Enforcer (banDynamicVersions) bricht ab.
dir="$(copy_project dynamic)"
add_dependency "$dir/pom.xml" org.apache.commons commons-lang3 "[3.0,)"
expect_failure "Dynamische Version (Enforcer)" "BanDynamicVersions" \
  "$dir/mvnw" -f "$dir/pom.xml" -B validate "${maven_args[@]}"

# 3. Absichtlich verwundbares Artefakt (Log4Shell): die Trivy-Prüfung bricht ab.
dir="$(copy_project vulnerable)"
add_dependency "$dir/pom.xml" org.apache.logging.log4j log4j-core 2.14.1
"$dir/mvnw" -f "$dir/pom.xml" -B -q dependency:resolve >/dev/null 2>&1
expect_failure "Verwundbares Artefakt log4j-core 2.14.1 (Trivy)" "CVE-2021-44228" \
  "$dir/mvnw" -f "$dir/pom.xml" -B exec:exec@trivy-scan "${maven_args[@]}"

if [ "$failures" -gt 0 ]; then
  echo "$failures Prüfung(en) fehlgeschlagen"
  exit 1
fi
echo "Alle Prüfungen bestanden"
