#!/bin/bash
set -euo pipefail
[[ $EUID == 0 && -t 1 ]] || { echo 'Run as root in a private terminal' >&2; exit 1; }
cd /opt/smartcast/private
ip=$(sed -n 's/^PUBLIC_IP=//p' service.env)
token=$(sed -n 's/^DESKTOP_TOKEN=//p' service.env)
fp=$(openssl x509 -in server.crt -noout -fingerprint -sha256 | cut -d= -f2 | tr -d ':' | tr A-F a-f)
[[ "$ip" =~ ^[0-9.]+$ && "$fp" =~ ^[0-9a-f]{64}$ && "$token" =~ ^[0-9a-fA-F]{64}$ ]]
printf '%s|%s|%s\n' "$ip" "$fp" "$token"
