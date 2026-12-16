#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
[[ $EUID == 0 ]] || { echo "Run as root"; exit 1; }
ip=${1:?Pass the public IPv4 address as argument 1}
mode=${2:-docker}
case "$mode" in
  systemd|docker) ;;
  *) echo "Choose systemd or docker"; exit 1 ;;
esac
base=/opt/smartcast
src=$PWD
if [[ -e /etc/systemd/system/smartcast-signal.service || -e /etc/systemd/system/smartcast-turn.service ]]; then
  echo "Existing systemd installation. Use update-debian.sh."
  exit 1
fi
if [[ -e "$base/private/service.env" || -e "$base/private/server.key" || -e "$base/private/server.crt" || -d "$base/state" ]]; then
  echo "Existing installation. Follow the upgrade instructions in README.md."
  exit 1
fi
[[ "$ip" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || exit 1
umask 022
apt-get update
apt-get install -y iproute2 openssl curl ca-certificates
if [[ "$mode" == docker ]]; then
  if ! docker compose version >/dev/null 2>&1; then
    apt-get install -y docker.io docker-compose
  fi
  systemctl enable --now docker
  docker compose version
fi
umask 077
local_ip=$(ip -4 route get "$ip" | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1);exit}}')
[[ "$local_ip" =~ ^[0-9.]+$ && "$ip" =~ ^[0-9.]+$ ]] || { echo "Unexpected server address. Check install.sh"; exit 1; }
install -d -m 700 "$base" "$base/private"
for f in Dockerfile .dockerignore compose.yaml server.py README.md; do
  if [[ "$PWD" != "$base" ]]; then install -m 644 "$f" "$base/$f"; fi
done
cd "$base"
if [[ ! -s private/service.env ]]; then
  printf 'PUBLIC_IP=%s\nDESKTOP_TOKEN=%s\nTURN_SECRET=%s\n' "$ip" "$(openssl rand -hex 32)" "$(openssl rand -hex 32)" > private/service.env
fi
source private/service.env
[[ "$PUBLIC_IP" == "$ip" && ${#DESKTOP_TOKEN} == 64 && ${#TURN_SECRET} == 64 ]]
if [[ ! -s private/server.key || ! -s private/server.crt ]]; then
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 365 \
    -subj "/CN=$ip" -addext "subjectAltName=IP:$ip" -keyout private/server.key -out private/server.crt
fi
cat > private/turnserver.conf <<EOF
listening-ip=$local_ip
relay-ip=$local_ip
external-ip=$ip/$local_ip
listening-port=3478
min-port=49160
max-port=49179
realm=smartcast
fingerprint
use-auth-secret
static-auth-secret=$TURN_SECRET
no-cli
no-tls
no-dtls
no-tcp-relay
no-multicast-peers
no-software-attribute
user-quota=2
total-quota=4
max-bps=750000
bps-capacity=1000000
stale-nonce=600
pidfile=/tmp/turnserver.pid
log-file=stdout
simple-log
EOF
for net in 0.0.0.0-0.255.255.255 10.0.0.0-10.255.255.255 100.64.0.0-100.127.255.255 127.0.0.0-127.255.255.255 169.254.0.0-169.254.255.255 172.16.0.0-172.31.255.255 192.168.0.0-192.168.255.255 224.0.0.0-255.255.255.255; do
  echo "denied-peer-ip=$net" >> private/turnserver.conf
done
chown root:65534 private/server.key private/server.crt private/turnserver.conf
chmod 640 private/server.key private/server.crt private/turnserver.conf
openssl x509 -in private/server.crt -noout -fingerprint -sha256 > private/fingerprint.txt
if [[ "$mode" == systemd ]]; then
  exec bash "$src/repair-debian.sh"
fi
install -d -o 65534 -g 65534 -m 700 "$base/state"
docker compose config -q
docker compose up -d --build
curl --noproxy '*' -fsS --retry 8 --retry-connrefused --retry-delay 2 --cacert private/server.crt --connect-to "$ip:8443:127.0.0.1:8443" "https://$ip:8443/health"
echo
docker compose ps
docker compose exec -T signal python - "$local_ip" <<'PY'
import os, socket, sys, time
addr = (sys.argv[1], 3478)
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.settimeout(2)
    for _ in range(5):
        tx = os.urandom(12)
        packet = bytes.fromhex("000100002112a442") + tx
        sock.sendto(packet, addr)
        try:
            data, _ = sock.recvfrom(1024)
        except socket.timeout:
            time.sleep(1)
            continue
        if data[:2] == bytes.fromhex("0101") and data[8:20] == tx:
            print("STUN binding OK")
            break
    else:
        sys.exit("STUN check failed. Check docker compose logs turn")
PY
echo "Signal health OK. Client configuration stays in $base/private. See README.md for firewall rules."
