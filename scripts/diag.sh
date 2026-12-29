#!/usr/bin/env bash
echo "=== CORE1 ZEBRA TEST ==="
docker exec clab-highlands-wan-CORE1 bash -c "ps aux | grep -E 'zebra|ospf'; /usr/lib/frr/zebra -d -A 127.0.0.1 2>&1; sleep 1; pgrep -a zebra; vtysh -c 'show ip route ospf' | head -n 15"
echo "=== CH-HN001 SWANCTL TEST ==="
docker exec clab-highlands-wan-CH-HN001 bash -c "swanctl --load-all 2>&1; swanctl --initiate --child gre-edge1 --timeout 5 2>&1; swanctl --list-sas 2>&1"
