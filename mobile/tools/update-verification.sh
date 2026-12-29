#!/usr/bin/env bash
# Schreibt gradle/verification-metadata.xml neu (SHA-256 aller Abhängigkeiten, ADR 0129). Nach jeder Änderung an
# gradle/libs.versions.toml ausführen, den Unterschied ansehen und mit einchecken. Braucht Netz und das Android-SDK.
# Lädt alles neu in einen leeren Gradle-Ordner: Aus einem gefüllten Zwischenspeicher fehlen übergeordnete POMs.
set -euo pipefail
cd "$(dirname "$0")/.."

file=gradle/verification-metadata.xml
previous=$(mktemp)
cp "$file" "$previous"
GRADLE_USER_HOME=$(mktemp -d)
export GRADLE_USER_HOME
trap 'status=$?; [ "$status" -eq 0 ] || cp "$previous" "$file"; rm -rf "$previous" "$GRADLE_USER_HOME"; exit "$status"' EXIT

# Alte Einträge entfernen, Einstellungen und vertraute Dateien behalten
sed '/<components>/,/<\/components>/{/components>/!d;}' "$previous" > "$file"

./gradlew --no-daemon --write-verification-metadata sha256 --no-configuration-cache --rerun-tasks --no-build-cache \
  resolveHostTools :shared:allTests :shared:compileKotlinIosArm64 :shared:compileTestKotlinIosSimulatorArm64 \
  :android:assembleDebug :android:assembleRelease :android:assembleLocalDebugAndroidTest \
  :android:test :android:lint "$@"
