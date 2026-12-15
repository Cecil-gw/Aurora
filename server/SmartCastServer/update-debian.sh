#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
[[ $EUID == 0 ]] || { echo "Run as root"; exit 1; }
base=/opt/smartcast
dest=/usr/local/lib/smartcast/signal_server.py
test -s "$dest"
systemctl is-active --quiet smartcast-turn
/usr/bin/python3 -m unittest -q test_server
/usr/bin/python3 check_turn.py
ip=$(sed -n 's/^PUBLIC_IP=//p' "$base/private/service.env")
[[ "$ip" =~ ^[0-9.]+$ ]]
backup=$(mktemp -d "$base/backup-XXXXXXXX")
cp -p "$dest" "$backup/signal_server.py"
cp -p "$base/server.py" "$backup/server.py"
echo "Backup: $backup"
rollback() {
    trap - ERR
    echo "Update failed. Restoring previous signal service."
    install -m 644 "$backup/signal_server.py" "$dest"
    install -m 644 "$backup/server.py" "$base/server.py"
    systemctl restart smartcast-signal
    exit 1
}
trap rollback ERR
install -d /etc/systemd/system/smartcast-signal.service.d
printf '[Service]\nStateDirectory=smartcast-access\nStateDirectoryMode=0700\n' > /etc/systemd/system/smartcast-signal.service.d/access.conf
systemctl daemon-reload
install -m 644 server.py "$dest.new"
mv -f "$dest.new" "$dest"
install -m 644 server.py "$base/server.py"
systemctl restart smartcast-signal
curl --noproxy '*' -fsS --max-time 5 --retry 6 --retry-connrefused --retry-delay 1 \
    --cacert "$base/private/server.crt" --connect-to "$ip:8443:127.0.0.1:8443" \
    "https://$ip:8443/health" | /usr/bin/python3 -c 'import json,sys; sys.exit(json.load(sys.stdin).get("release") != "0.5.0")'
trap - ERR
echo "SmartCast Server 0.5.0 HTTPS OK"
