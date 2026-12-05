#!/bin/bash
# Gesundheit des Photon-Containers (#81): /status muss "Ok" melden. Ohne curl-Abhängigkeit über /dev/tcp.
set -euo pipefail
exec 3<>/dev/tcp/127.0.0.1/2322
printf 'GET /status HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n' >&3
grep -q '"status":"Ok"' <&3
