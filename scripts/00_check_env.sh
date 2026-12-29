#!/usr/bin/env bash
set -e
echo "=== CHECK DOCKER ==="
docker info --format 'Docker={{.ServerVersion}} OS={{.OSType}} Mem={{.MemTotal}}' 2>&1 || true
echo "=== CHECK CONTAINERLAB ==="
which containerlab clab 2>&1 || echo "not installed"
echo "=== CHECK INTERNET ==="
curl -sI --max-time 5 https://archive.ubuntu.com | head -n 1 || true
curl -sI --max-time 5 https://get.containerlab.dev | head -n 1 || true
echo "=== CHECK APT CACHE ==="
apt-cache policy frr strongswan keepalived iperf3 snmpd snmp rsyslog chrony dnsmasq vsftpd openssh-server nftables traceroute | grep -E '^[a-z]|Candidate:' || true
