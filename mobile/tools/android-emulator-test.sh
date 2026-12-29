#!/usr/bin/env bash
# Startet einen Emulator, installiert die lokale Variante samt Tests und führt sie aus (CI, .github/workflows/mobile.yml).
# Vorher bauen: ./gradlew :android:assembleLocalDebug :android:assembleLocalDebugAndroidTest
# Ohne Gradle, damit Emulator und Gradle-Daemon sich nicht den Speicher teilen. Braucht Linux mit KVM und ANDROID_HOME.
set -euo pipefail
cd "$(dirname "$0")/.."

image=${1:?Aufruf: android-emulator-test.sh <Systemabbild>, z. B. "system-images;android-36;aosp_atd;x86_64"}
apks=android/app/build/outputs/apk
adb="$ANDROID_HOME/platform-tools/adb"
log=$(mktemp)
# avdmanager und Emulator suchen sonst je nach XDG_CONFIG_HOME in verschiedenen Ordnern
ANDROID_AVD_HOME=$(mktemp -d)
export ANDROID_AVD_HOME

# Auf den GitHub-Maschinen gehört /dev/kvm nur root
[ -w /dev/kvm ] || sudo chmod 666 /dev/kvm

echo no | "$ANDROID_HOME/cmdline-tools/latest/bin/avdmanager" create avd --force --name gymprint-ci --package "$image" --device pixel_6
"$ANDROID_HOME/emulator/emulator" -avd gymprint-ci -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect > "$log" 2>&1 &
emulator=$!
trap 'status=$?; [ "$status" -eq 0 ] || tail -50 "$log"; "$adb" emu kill > /dev/null 2>&1 || kill "$emulator" 2> /dev/null || true; exit "$status"' EXIT

until "$adb" get-state > /dev/null 2>&1; do
  kill -0 "$emulator" 2> /dev/null || { echo "Emulator startet nicht"; exit 1; }
  sleep 1
done
timeout 300 "$adb" shell 'while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 1; done'

"$adb" install -r "$apks/local/debug/android-local-debug.apk"
"$adb" install -r "$apks/androidTest/local/debug/android-local-debug-androidTest.apk"
result=$("$adb" shell am instrument -w app.gymprint.local.test/androidx.test.runner.AndroidJUnitRunner)
echo "$result"
# am instrument endet auch bei roten Tests mit 0
grep -qE '^OK \([1-9][0-9]* tests?\)' <<< "$result"
