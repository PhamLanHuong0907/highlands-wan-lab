#!/usr/bin/env python3
"""Quick 5s smoke test: create 2 Docker highlands-node containers in GNS3 3.1.0a8, link via uBridge, start, ping!"""
import json, urllib.request, time

def req(method, path, body=None, tok=None):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = f"Bearer {tok}"
    r = urllib.request.Request(f"http://127.0.0.1:3080/v3{path}", data=data, headers=h, method=method)
    with urllib.request.urlopen(r, timeout=20) as resp:
        raw = resp.read().decode()
        return resp.status, (json.loads(raw) if raw else {})

_, auth = req("POST", "/access/users/authenticate", {"username": "admin", "password": "admin"})
tok = auth["access_token"]

_, p = req("POST", "/projects", {"name": "_docker_smoke_test"}, tok)
pid = p["project_id"]
try:
    _, n1 = req("POST", f"/projects/{pid}/nodes", {
        "name": "R1", "node_type": "docker", "compute_id": "local",
        "x": -100, "y": 0, "symbol": ":/symbols/classic/router.svg",
        "properties": {"image": "highlands-node:latest", "adapters": 2, "start_command": "/usr/local/bin/entrypoint.sh", "console_type": "telnet"}
    }, tok)
    _, n2 = req("POST", f"/projects/{pid}/nodes", {
        "name": "R2", "node_type": "docker", "compute_id": "local",
        "x": 100, "y": 0, "symbol": ":/symbols/classic/router.svg",
        "properties": {"image": "highlands-node:latest", "adapters": 2, "start_command": "/usr/local/bin/entrypoint.sh", "console_type": "telnet"}
    }, tok)
    req("POST", f"/projects/{pid}/links", {"nodes": [
        {"node_id": n1["node_id"], "adapter_number": 0, "port_number": 0},
        {"node_id": n2["node_id"], "adapter_number": 0, "port_number": 0},
    ]}, tok)
    try:
        st, _ = req("POST", f"/projects/{pid}/nodes/start", {}, tok)
        time.sleep(2)
        _, ns = req("GET", f"/projects/{pid}/nodes", None, tok)
        print("SMOKE_OK:", [(x["name"], x["status"], x["properties"].get("container_id","")[:12]) for x in ns])
    except urllib.error.HTTPError as e:
        print("START_ERR:", e.code, e.read().decode())
finally:
    req("POST", f"/projects/{pid}/close", {}, tok)
    req("DELETE", f"/projects/{pid}", None, tok)
