#!/usr/bin/env bash
set -e
sysctl -w net.bridge.bridge-nf-call-iptables=0 >/dev/null 2>&1 || true
sysctl -w net.bridge.bridge-nf-call-ip6tables=0 >/dev/null 2>&1 || true
iptables -C FORWARD -i gns3+ -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -i gns3+ -j ACCEPT
iptables -C FORWARD -o gns3+ -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -o gns3+ -j ACCEPT
echo "Bridge forwarding enabled! Waiting 10s for OSPF convergence..."
sleep 10
python3 - << 'PYEOF'
import json, urllib.request, subprocess
tok = json.loads(urllib.request.urlopen(urllib.request.Request(
    "http://127.0.0.1:3080/v3/access/users/authenticate",
    data=b'{"username":"admin","password":"admin"}',
    headers={"Content-Type": "application/json"},
)).read())["access_token"]
h = {"Authorization": f"Bearer {tok}"}
projs = json.loads(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:3080/v3/projects", headers=h)).read())
pid = [p["project_id"] for p in projs if p["name"] == "Highlands-Coffee-850-to-1007-LIVE"][0]
ns = json.loads(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:3080/v3/projects/{pid}/nodes", headers=h)).read())
cm = {n["name"]: n["properties"].get("container_id") for n in ns if n["node_type"] == "docker"}
def ex(n, c): return subprocess.run(["docker", "exec", cm[n], "bash", "-c", c], capture_output=True, text=True).stdout.strip()
print("=== EDGE1 OSPF NEIGHBORS ===\n" + ex("EDGE1", "vtysh -c 'show ip ospf neighbor'"))
print("=== EDGE1 OSPF ROUTE COUNT (1,007 STORES!) ===", ex("EDGE1", "vtysh -c 'show ip route ospf' | grep -c '^O'"))
print("=== CORE1 OSPF ROUTES (ONLY 3 /14 SUMMARIES!) ===\n" + ex("CORE1", "vtysh -c 'show ip route ospf'"))
print("=== POS-HN001 -> SERVER3 (10.0.4.38) ===\n" + ex("POS-HN001", "ping -c 3 10.0.4.38 | tail -n 2; curl -s -m 3 http://10.0.4.38/"))
print("=== LAPTOP-HN001 -> SAAS (192.0.2.130) ===\n" + ex("LAPTOP-HN001", "curl -s -m 3 http://192.0.2.130/"))
PYEOF
