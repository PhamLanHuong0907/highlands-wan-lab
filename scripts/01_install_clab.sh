#!/usr/bin/env bash
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive

echo "=== [1/4] Updating apt and installing docker.io + prerequisites ==="
apt-get update -qq
apt-get install -y -qq docker.io curl gnupg ca-certificates iproute2 jq python3-matplotlib python3-pip >/dev/null 2>&1 || \
  apt-get install -y docker.io curl gnupg ca-certificates iproute2 jq python3

echo "=== [2/4] Starting Docker daemon ==="
systemctl enable docker >/dev/null 2>&1 || true
systemctl start docker || (dockerd >/var/log/dockerd.log 2>&1 & sleep 4)
docker info --format 'Docker={{.ServerVersion}} Storage={{.Driver}} CPUs={{.NCPU}} Mem={{.MemTotal}}'

echo "=== [3/4] Installing Containerlab ==="
if ! command -v containerlab >/dev/null 2>&1; then
  curl -sL https://containerlab.dev/setup | bash -s "all"
fi
containerlab version

echo "=== [4/4] Verifying kernel modules ==="
for m in ip_gre xfrm_user esp4 8021q bridge sch_htb sch_netem sch_prio; do
  modprobe "$m" 2>/dev/null || true
done
echo "INSTALL_COMPLETE"
