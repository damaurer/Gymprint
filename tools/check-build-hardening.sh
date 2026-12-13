#!/usr/bin/env bash
# Prüft die Härtung des Maven-Builds aus ADR 0003 (Issue #27) mit Negativtests.
# Jeder Test arbeitet auf einer Kopie von pom.xml, Wrapper und Quellen in einem temporären
# Verzeichnis; das Repository bleibt unverändert. Braucht Docker; Maven läuft offline gegen ~/.m2
# (die Trivy-Datenbank kommt weiter aus dem Netz).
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
# Ohne Netz: Die Distribution kommt von einem lokalen HTTP-Server (beliebiger Inhalt, die Prüfsumme 000… passt
# ohnehin nie). Früher lud jeder Lauf das ZIP von Maven Central und scheiterte bei 429 ohne Fehler in der Härtung.
dir="$(copy_project wrapper)"
mkdir -p "$work_dir/dist"
echo "keine echte Distribution" >"$work_dir/dist/apache-maven-bin.zip"
port="$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$work_dir/dist" >/dev/null 2>&1 &
dist_server=$!
trap 'kill "$dist_server" 2>/dev/null; rm -rf "$work_dir"' EXIT
for _ in $(seq 1 50); do
  python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:$port/apache-maven-bin.zip')" 2>/dev/null && break
  sleep 0.1
done
sed -i.bak \
  -e 's/^distributionSha256Sum=.*/distributionSha256Sum=0000000000000000000000000000000000000000000000000000000000000000/' \
  -e "s#^distributionUrl=.*#distributionUrl=http://127.0.0.1:$port/apache-maven-bin.zip#" \
  "$dir/.mvn/wrapper/maven-wrapper.properties"
wrapper_check() {
  env MAVEN_USER_HOME="$work_dir/maven-home" "$dir/mvnw" -f "$dir/pom.xml" -q -v
}
expect_failure "Prüfsumme des Maven Wrappers" "Failed to validate Maven distribution SHA-256" wrapper_check

# 2. Versionsbereich: Enforcer (banDynamicVersions) bricht ab.
# Offline: Der Bereich zeigt auf ein Artefakt in einem Datei-Repository im Arbeitsverzeichnis, damit der
# Abgleich keine Metadaten von Maven Central braucht (sonst Abbruch bei 429 vor der Enforcer-Regel).
dir="$(copy_project dynamic)"
fake="$dir/hardening-repo/test/hardening/dynamic"
mkdir -p "$fake/1.0"
cat >"$fake/maven-metadata.xml" <<'XML'
<metadata><groupId>test.hardening</groupId><artifactId>dynamic</artifactId><versioning><release>1.0</release><versions><version>1.0</version></versions></versioning></metadata>
XML
cat >"$fake/1.0/dynamic-1.0.pom" <<'XML'
<project><modelVersion>4.0.0</modelVersion><groupId>test.hardening</groupId><artifactId>dynamic</artifactId><version>1.0</version></project>
XML
add_dependency "$dir/pom.xml" test.hardening dynamic "[1.0,)"
python3 - "$dir/pom.xml" "file://$dir/hardening-repo" <<'PY2'
import sys
pom, url = sys.argv[1:]
s = open(pom).read()
repo = f"<repositories><repository><id>hardening-test</id><url>{url}</url></repository></repositories>\n</project>"
i = s.rindex("</project>")
open(pom, "w").write(s[:i] + repo + s[i + len("</project>"):])
PY2
expect_failure "Dynamische Version (Enforcer)" "BanDynamicVersions" \
  "$dir/mvnw" -f "$dir/pom.xml" -B -o -Daether.offline.protocols=file validate "${maven_args[@]}"

# 3. Absichtlich verwundbares Artefakt (Log4Shell): die Trivy-Prüfung bricht ab.
# Offline: log4j-core 2.14.1 legt der CI-Job „Maven-Abhängigkeiten“ in den Cache (lokal einmal mit dependency:get holen).
dir="$(copy_project vulnerable)"
add_dependency "$dir/pom.xml" org.apache.logging.log4j log4j-core 2.14.1
"$dir/mvnw" -f "$dir/pom.xml" -B -q -o dependency:resolve >/dev/null 2>&1
expect_failure "Verwundbares Artefakt log4j-core 2.14.1 (Trivy)" "CVE-2021-44228" \
  "$dir/mvnw" -f "$dir/pom.xml" -B -o exec:exec@trivy-scan "${maven_args[@]}"

if [ "$failures" -gt 0 ]; then
  echo "$failures Prüfung(en) fehlgeschlagen"
  exit 1
fi
echo "Alle Prüfungen bestanden"
