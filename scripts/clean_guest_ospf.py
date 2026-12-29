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
for e in ["EDGE1", "EDGE2"]:
    subprocess.run(["docker", "exec", cm[e], "vtysh", "-c", "conf t", "-c", "router ospf", "-c", "area 1 range 192.168.100.0/24 not-advertise"], check=True)
out = subprocess.run(["docker", "exec", cm["CORE1"], "vtysh", "-c", "show ip route 192.168.100.0/24"], capture_output=True, text=True).stdout.strip()
print("CORE1 check 192.168.100.0/24:", out)
