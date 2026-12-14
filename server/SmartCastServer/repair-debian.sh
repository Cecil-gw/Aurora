#!/bin/bash
set -euo pipefail
[[ $EUID == 0 ]] || { echo "Run as root"; exit 1; }
cd /opt/smartcast
for f in server.py private/{service.env,server.crt,server.key,turnserver.conf}; do
  [[ -s "$f" ]] || { echo "Missing /opt/smartcast/$f"; exit 1; }
done
if systemctl is-active --quiet coturn.service; then
  echo "Existing coturn.service is active. Stopping installation to avoid a conflict."
  exit 1
fi
if ! test -f /etc/systemd/system/smartcast-signal.service && ss -H -lntu '( sport = :8443 or sport = :3478 )' | grep -q .; then
  echo "Port 3478 or 8443 is already in use."
  exit 1
fi
ip=$(sed -n 's/^PUBLIC_IP=//p' private/service.env)
local_ip=$(sed -n 's/^listening-ip=//p' private/turnserver.conf)
[[ "$ip" =~ ^[0-9.]+$ && "$local_ip" =~ ^[0-9.]+$ ]] || { echo "Check original instance IPs"; exit 1; }
umask 022
apt-get update
# Prevent the package's default instance from sharing ports with our private instance.
if ! systemctl is-enabled coturn.service 2>/dev/null | grep -q '^masked'; then
  systemctl mask coturn.service
fi
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends coturn python3-aiohttp curl openssl
umask 077
/usr/bin/python3 -c 'from aiohttp import web'
grep -q '/run/keys/server.key' server.py
openssl x509 -in private/server.crt -noout -checkend 60
install -d -m 755 /usr/local/lib/smartcast
sed 's|"/run/keys/server.crt", "/run/keys/server.key"|os.path.join(os.environ["CREDENTIALS_DIRECTORY"], "server.crt"), os.path.join(os.environ["CREDENTIALS_DIRECTORY"], "server.key")|' server.py > /usr/local/lib/smartcast/signal_server.py
chmod 644 /usr/local/lib/smartcast/signal_server.py
/usr/bin/python3 -m py_compile /usr/local/lib/smartcast/signal_server.py
for role in signal turn; do
  unit=/etc/systemd/system/smartcast-$role.service
  cat > "$unit" <<EOF
[Unit]
Description=SmartCast $role
After=network-online.target
Wants=network-online.target
[Service]
DynamicUser=yes
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
Restart=on-failure
RestartSec=5
UMask=0077
EOF
  if [[ $role == signal ]]; then
    cat >> "$unit" <<'EOF'
EnvironmentFile=/opt/smartcast/private/service.env
LoadCredential=server.crt:/opt/smartcast/private/server.crt
LoadCredential=server.key:/opt/smartcast/private/server.key
ExecStart=/usr/bin/python3 -B /usr/local/lib/smartcast/signal_server.py
EOF
  else
    cat >> "$unit" <<'EOF'
LoadCredential=turnserver.conf:/opt/smartcast/private/turnserver.conf
ExecStart=/usr/bin/turnserver -c %d/turnserver.conf
EOF
  fi
  printf '\n[Install]\nWantedBy=multi-user.target\n' >> "$unit"
  chmod 644 "$unit"
done
systemctl daemon-reload
systemctl enable smartcast-signal smartcast-turn
systemctl restart smartcast-signal smartcast-turn
curl --noproxy '*' -fsS --retry 8 --retry-connrefused --retry-delay 2 --cacert private/server.crt --connect-to "$ip:8443:127.0.0.1:8443" "https://$ip:8443/health"
echo
/usr/bin/python3 - "$local_ip" <<'PY'
import os, socket, sys
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.settimeout(2)
    for _ in range(5):
        tx = os.urandom(12)
        sock.sendto(bytes.fromhex("000100002112a442") + tx, (sys.argv[1], 3478))
        try:
            data, _ = sock.recvfrom(1024)
        except socket.timeout:
            continue
        if data[:2] == bytes.fromhex("0101") and data[8:20] == tx:
            print("STUN binding OK")
            break
    else:
        sys.exit("STUN failed. Check journalctl -u smartcast-turn -n 30")
PY
systemctl is-active --quiet smartcast-signal
systemctl is-active --quiet smartcast-turn
echo "SmartCast local checks passed"
