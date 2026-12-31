#!/usr/bin/env bash
set -euo pipefail

LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Work inside Linux native path for containerlab state (faster & clean perms)
RUN_DIR="/root/highlands-wan-lab"
mkdir -p "$RUN_DIR"
cp -f "$LAB_DIR/highlands-wan.clab.yml" "$RUN_DIR/highlands-wan.clab.yml"

echo "=== [1/4] Ensuring Docker daemon & kernel modules ==="
systemctl start docker >/dev/null 2>&1 || true
docker info --format 'Docker={{.ServerVersion}} CPUs={{.NCPU}} Mem={{.MemTotal}}'
containerlab version | head -n 6
for m in ip_gre xfrm_user esp4 8021q bridge sch_htb sch_netem sch_prio; do
  modprobe "$m" 2>/dev/null || true
done

echo "=== [2/4] Building highlands-node:latest image ==="
docker build -t highlands-node:latest "$LAB_DIR/docker"

echo "=== [3/4] Deploying 40-node Containerlab topology ==="
cd "$RUN_DIR"
containerlab destroy -t highlands-wan.clab.yml --cleanup 2>/dev/null || true
containerlab deploy -t highlands-wan.clab.yml --reconfigure

echo "=== [4/4] Configuring all 40 nodes (FRR OSPF, strongSwan IPsec, Keepalived, VLANs, ACLs, QoS) ==="
python3 "$LAB_DIR/scripts/02_configure_lab.py"
