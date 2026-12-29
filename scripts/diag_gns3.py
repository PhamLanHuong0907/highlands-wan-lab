#!/usr/bin/env python3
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
print("=== CORE2 ip addr ===")
print(subprocess.run(["docker", "exec", cm["CORE2"], "ip", "-br", "addr"], capture_output=True, text=True).stdout)
print("=== CORE1 neigh & route ===")
print(subprocess.run(["docker", "exec", cm["CORE1"], "bash", "-c", "ip neigh show; ip -s link show eth1"], capture_output=True, text=True).stdout)
print("=== CORE2 eth1 stats ===")
print(subprocess.run(["docker", "exec", cm["CORE2"], "bash", "-c", "ip -s link show eth1"], capture_output=True, text=True).stdout)
# Test ping after disabling tx checksum offload on eth1
subprocess.run(["docker", "exec", cm["CORE1"], "ethtool", "-K", "eth1", "tx", "off", "rx", "off"], capture_output=True)
subprocess.run(["docker", "exec", cm["CORE2"], "ethtool", "-K", "eth1", "tx", "off", "rx", "off"], capture_output=True)
print("=== PING AFTER ETHTOOL TX OFF ===")
print(subprocess.run(["docker", "exec", cm["CORE1"], "ping", "-c", "2", "-W", "1", "10.0.255.2"], capture_output=True, text=True).stdout)
print("=== TCPDUMP CORE2 eth1 (3s) ===")
p = subprocess.Popen(["docker", "exec", cm["CORE2"], "timeout", "3", "tcpdump", "-n", "-i", "eth1", "-c", "4"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
subprocess.run(["docker", "exec", cm["CORE1"], "ping", "-c", "2", "-W", "1", "10.0.255.2"], capture_output=True)
out, err = p.communicate()
print(out, err)
