#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
[[ $EUID == 0 ]]
base=/opt/smartcast/private
conf=$base/turnserver.conf
envfile=$base/service.env
backup=$base/bandwidth-backup
restore() {
    cp -p "$backup/turnserver.conf" "$conf"
    cp -p "$backup/service.env" "$envfile"
    systemctl restart smartcast-turn smartcast-signal
}
case "${1:-on}" in
    off) restore; echo "Previous limits restored"; exit ;;
    on) ;;
    *) exit 2 ;;
esac
bash update-debian.sh
if [[ ! -d "$backup" ]]; then
    mkdir -m 700 "$backup"
    cp -p "$conf" "$envfile" "$backup/"
fi
trap 'trap - ERR; restore; exit 1' ERR
sed -i -E '/^(max-bps|bps-capacity)=/d' "$conf"
sed -i '/^UNLIMITED_DESKTOP=/d' "$envfile"
echo 'UNLIMITED_DESKTOP=1' >> "$envfile"
systemctl restart smartcast-turn smartcast-signal
sleep 2
systemctl is-active --quiet smartcast-signal
/usr/bin/python3 check_turn.py
echo "Desktop bandwidth caps disabled"
