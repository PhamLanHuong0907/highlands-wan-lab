#!/usr/bin/env bash
set -e
export LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
pkill -x gns3server 2>/dev/null || true
sleep 0.5
nohup /opt/gns3-v3-venv/bin/gns3server --host 0.0.0.0 --port 3080 </dev/null >/var/log/gns3server_v3.log 2>&1 &
sleep 4

echo "=== CHECK LOG ==="
tail -n 15 /var/log/gns3server_v3.log || true

echo "=== CHECK AUTH & IMPORT PROJECT ==="
python3 - << 'PYEOF'
import json, urllib.request, urllib.parse, os

# 1. Authenticate admin/admin on GNS3 v3
data = urllib.parse.urlencode({"username": "admin", "password": "admin"}).encode()
req = urllib.request.Request("http://127.0.0.1:3080/v3/access/users/authenticate", data=data, method="POST")
with urllib.request.urlopen(req, timeout=10) as r:
    tok = json.loads(r.read().decode())["access_token"]
print("AUTH_OK: admin/admin token acquired!")

headers = {"Authorization": f"Bearer {tok}"}
# 2. Check version
req_v = urllib.request.Request("http://127.0.0.1:3080/v3/version", headers=headers)
with urllib.request.urlopen(req_v, timeout=10) as r:
    print("VERSION:", r.read().decode())

# 3. Check existing projects
req_p = urllib.request.Request("http://127.0.0.1:3080/v3/projects", headers=headers)
with urllib.request.urlopen(req_p, timeout=10) as r:
    projs = json.loads(r.read().decode())
print("PROJECTS_BEFORE:", [p["name"] for p in projs])

# 4. Import Highlands-Coffee-WAN-GNS3.gns3project if not present
if not any(p["name"] == "Highlands-Coffee-WAN-850-to-1007" for p in projs):
    proj_file = os.path.join(os.environ["LAB_DIR"], "Highlands-Coffee-WAN-GNS3.gns3project")
    import uuid
    new_pid = str(uuid.uuid4())
    with open(proj_file, "rb") as f:
        raw = f.read()
    imp_url = f"http://127.0.0.1:3080/v3/projects/{new_pid}/import?name=Highlands-Coffee-WAN-850-to-1007"
    req_i = urllib.request.Request(imp_url, data=raw, headers={**headers, "Content-Type": "application/octet-stream"}, method="POST")
    with urllib.request.urlopen(req_i, timeout=30) as r:
        print("IMPORT_OK:", r.status, r.read().decode()[:200])
else:
    print("PROJECT_ALREADY_PRESENT")
PYEOF
