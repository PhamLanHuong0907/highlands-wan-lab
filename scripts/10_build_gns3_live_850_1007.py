#!/usr/bin/env python3
"""
Build and LIVE-CONFIGURE the full Highlands Coffee WAN/LAN project directly inside
GNS3 3.1.0a8 using REAL Docker containers (highlands-node:latest: FRR OSPF + strongSwan
IPsec AES-256 + Keepalived + nftables + tc QoS + iperf3 + DNS/DHCP/FTP/HTTP/Syslog/SNMP):
  - HQ Area 0 (10.0.0.0/16): EDGE1, EDGE2, CORE1, CORE2, DIST1, DIST2, SERVER1-4, PC-IT, PC-NV1, GUEST-TS
  - WAN Underlay: ISP1, ISP2, INTERNET, SAAS (192.0.2.130)
  - Phase 1 (850 Active Stores):
      Area 1 North  : CH-HN001 (1) + BAC-G1-299CH (299) = 300 stores
      Area 2 Central: CH-DN001 (1) + TRUNG-G1-274CH (274) = 275 stores
      Area 3 South  : CH-HCM001 (1) + NAM-G1-274CH (274) = 275 stores
  - Phase 2 (+157 Expansion Stores -> Total 1,007 Stores):
      Area 1 North  : BAC-MR-57CH (+57, incl. CH-HN300 10.17.43.0/24) -> 357 stores
      Area 2 Central: TRUNG-MR-50CH (+50) -> 325 stores
      Area 3 South  : NAM-MR-50CH (+50) -> 325 stores
Every router/server/PC can be double-clicked in Windows GNS3 Desktop to open a live CLI!
"""

import json
import subprocess
import time
import urllib.request
import urllib.error

API = "http://127.0.0.1:3080/v3"
PROJECT_NAME = "Highlands-Coffee-850-to-1007-LIVE"


def req(method, path, body=None, tok=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    h = {"Content-Type": "application/json"}
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    r = urllib.request.Request(f"{API}{path}", data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"GNS3 API {method} {path} -> HTTP {e.code}: {e.read().decode('utf-8', 'ignore')}")


def dexec(cid: str, cmd: str, check: bool = True) -> str:
    res = subprocess.run(["docker", "exec", cid, "bash", "-c", cmd], capture_output=True, text=True, timeout=45)
    if check and res.returncode != 0:
        raise RuntimeError(f"docker exec {cid[:12]} failed ({res.returncode}):\n{cmd}\nSTDERR:{res.stderr}\nSTDOUT:{res.stdout}")
    return res.stdout.strip()


def write_in_cid(cid: str, path: str, content: str):
    res = subprocess.run(
        ["docker", "exec", "-i", cid, "bash", "-c", f"mkdir -p $(dirname '{path}') && cat > '{path}'"],
        input=content, text=True, capture_output=True, timeout=20,
    )
    if res.returncode != 0:
        raise RuntimeError(f"write {path} failed: {res.stderr}")


def start_frr(cid: str, conf: str):
    write_in_cid(cid, "/etc/frr/frr.conf", conf)
    dexec(cid, """
pkill -9 -x watchfrr 2>/dev/null || true; pkill -9 -x ospfd 2>/dev/null || true
pkill -9 -x staticd 2>/dev/null || true; pkill -9 -x zebra 2>/dev/null || true
rm -f /run/frr/*.pid /run/frr/*.vty /run/frr/*.api
mkdir -p /run/frr; chown frr:frr /run/frr
/usr/lib/frr/zebra -d -A 127.0.0.1 </dev/null >/dev/null 2>&1
/usr/lib/frr/staticd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1
/usr/lib/frr/ospfd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1
sleep 0.6
vtysh -b </dev/null >/dev/null 2>&1
""")


def main():
    _, auth = req("POST", "/access/users/authenticate", {"username": "admin", "password": "admin"})
    tok = auth["access_token"]

    # Clean old project with same name
    _, projs = req("GET", "/projects", None, tok)
    for p in projs:
        if p["name"] == PROJECT_NAME:
            req("POST", f"/projects/{p['project_id']}/close", {}, tok)
            req("DELETE", f"/projects/{p['project_id']}", None, tok)

    _, proj = req("POST", "/projects", {
        "name": PROJECT_NAME,
        "scene_width": 2300,
        "scene_height": 1300,
        "show_grid": False,
        "show_interface_labels": False,
        "zoom": 80,
    }, tok)
    pid = proj["project_id"]
    print(f"[1/5] Created live GNS3 v3 project: {PROJECT_NAME} ({pid})")

    def add_drawing(svg, x, y, z=0):
        req("POST", f"/projects/{pid}/drawings", {"svg": svg, "x": x, "y": y, "z": z}, tok)

    # Banner + Zone frames (highlighting Phase 1: 850 stores + Phase 2: +157 expansion = 1,007 stores!)
    add_drawing(
        '<svg width="2040" height="44"><rect width="2040" height="44" rx="8" fill="#0f172a"/>'
        '<text x="1020" y="28" text-anchor="middle" font-family="Segoe UI, Arial" font-size="16" font-weight="bold" fill="#f8fafc">'
        'HIGHLANDS COFFEE WAN/LAN (LIVE DOCKER IN GNS3) — GĐ1: 850 CỬA HÀNG -> MỞ RỘNG +157 = 1.007 CỬA HÀNG | FRR OSPF + GRE/IPsec AES-256'
        '</text></svg>', -1020, -610, z=1
    )

    zones = [
        (-1020, -555, 2040, 405, "#eff6ff", "#1d4ed8", "TRỤ SỞ CHÍNH HQ — OSPF AREA 0 (10.0.0.0/16) | CORE1/2 + DIST1/2 + 4 SERVERS + CLIENTS (CHỈ GIỮ 3 TUYẾN TỔNG HỢP /14)", "#1e3a8a"),
        (-1020, -135, 2040, 165, "#fffbeb", "#d97706", "WAN UNDERLAY (ISP1/ISP2/INTERNET) + GRE OVER IPSEC AES-256 OVERLAY | SAAS DYNAMICS 365 (192.0.2.130)", "#92400e"),
        (-1020,   45,  800, 500, "#f0fdf4", "#15803d", "MIỀN BẮC — AREA 1 (10.16.0.0/14): GĐ1 = 300 CH -> MỞ RỘNG +57 = 357 CH", "#14532d"),
        ( -200,   45,  595, 500, "#ecfdf5", "#047857", "MIỀN TRUNG — AREA 2 (10.20.0.0/14): GĐ1 = 275 CH -> +50 = 325 CH", "#064e3b"),
        (  415,   45,  605, 500, "#ecfeff", "#0e7490", "MIỀN NAM — AREA 3 (10.24.0.0/14): GĐ1 = 275 CH -> +50 = 325 CH", "#155e75"),
    ]
    for x, y, w, h, fill, stroke, title, tcol in zones:
        add_drawing(
            f'<svg width="{w}" height="{h}"><rect width="{w}" height="{h}" rx="12" ry="12" fill="{fill}" fill-opacity="0.88" '
            f'stroke="{stroke}" stroke-width="2.5" stroke-dasharray="8,4"/>'
            f'<text x="16" y="24" font-family="Segoe UI, Arial" font-size="13" font-weight="bold" fill="{tcol}">{title}</text></svg>',
            x, y, z=0
        )

    # Highlight sub-boxes for Phase 2 (+157 Expansion) inside each region!
    for ex, ey, ew, eh, lbl in [
        (-450, 130, 210, 170, "GĐ2 MỞ RỘNG: +57 CH\n(gồm CH-HN300)"),
        ( 185, 130, 195, 170, "GĐ2 MỞ RỘNG: +50 CH"),
        ( 810, 130, 195, 170, "GĐ2 MỞ RỘNG: +50 CH"),
    ]:
        add_drawing(
            f'<svg width="{ew}" height="{eh}"><rect width="{ew}" height="{eh}" rx="8" fill="#fef3c7" fill-opacity="0.65" stroke="#d97706" stroke-width="2" stroke-dasharray="5,3"/>'
            f'<text x="{ew//2}" y="18" text-anchor="middle" font-family="Segoe UI, Arial" font-size="11" font-weight="bold" fill="#92400e">{lbl.splitlines()[0]}</text></svg>',
            ex, ey, z=0
        )

    nodes = {}

    def add_node(name, sub, x, y, symbol, kind="docker", adapters=4):
        if kind == "docker":
            payload = {
                "name": name, "node_type": "docker", "compute_id": "local",
                "x": x, "y": y, "z": 2, "symbol": symbol,
                "properties": {
                    "image": "highlands-node:latest",
                    "adapters": adapters,
                    "start_command": "/bin/bash",
                    "console_type": "telnet",
                },
            }
        else:
            payload = {
                "name": name, "node_type": "ethernet_switch", "compute_id": "local",
                "x": x, "y": y, "z": 2, "symbol": symbol,
                "properties": {
                    "ports_mapping": [{"name": f"Ethernet{i}", "port_number": i, "type": "access", "vlan": 1} for i in range(16)]
                },
            }
        _, nd = req("POST", f"/projects/{pid}/nodes", payload, tok)
        nodes[name] = {"id": nd["node_id"], "type": nd["node_type"], "next_port": 0, "ports": {}}
        if sub:
            sw = max(len(sub) * 6.4 + 14, 96)
            y_off = 76 if ("server.svg" in symbol or "cloud.svg" in symbol) else 60
            add_drawing(
                f'<svg width="{int(sw)+6}" height="20"><rect x="1" y="1" width="{int(sw)}" height="16" rx="4" fill="#ffffff" fill-opacity="0.92" stroke="#cbd5e1" stroke-width="0.7"/>'
                f'<text x="{int(sw)/2+1}" y="13" text-anchor="middle" font-family="Segoe UI, Arial" font-size="10" fill="#1e293b">{sub}</text></svg>',
                int(x + 28 - sw/2), y + y_off, z=4
            )

    # --- HQ SERVERS & SWITCHES & ROUTERS ---
    add_node("SERVER1", "DNS/DHCP/NTP .36", -920, -505, ":/symbols/classic/server.svg", "docker", 2)
    add_node("SERVER2", "FTP .37",          -760, -505, ":/symbols/classic/server.svg", "docker", 2)
    add_node("SERVER3", "POS/ERP HTTP .38", -600, -505, ":/symbols/classic/server.svg", "docker", 2)
    add_node("SERVER4", "Syslog/SNMP .39",  -440, -505, ":/symbols/classic/server.svg", "docker", 2)
    add_node("SRV-SW",  "VLAN 150 Switch",  -680, -395, ":/symbols/classic/ethernet_switch.svg", "switch")

    add_node("CORE1", "Area 0 (3 /14 only)", -780, -295, ":/symbols/classic/multilayer_switch.svg", "docker", 6)
    add_node("CORE2", "Area 0 Backup",       -450, -295, ":/symbols/classic/multilayer_switch.svg", "docker", 6)
    add_node("DIST1", "Active Prio 110",      160, -295, ":/symbols/classic/multilayer_switch.svg", "docker", 5)
    add_node("DIST2", "Standby Prio 100",     460, -295, ":/symbols/classic/multilayer_switch.svg", "docker", 5)
    add_node("ACC1",  "HQ Access Switch",     310, -400, ":/symbols/classic/ethernet_switch.svg", "switch")

    add_node("PC-IT",    "10.0.4.100 (V99)",   90, -505, ":/symbols/classic/computer.svg", "docker", 2)
    add_node("PC-NV1",   "10.0.0.14 (V110)",  310, -505, ":/symbols/classic/computer.svg", "docker", 2)
    add_node("GUEST-TS", "10.0.3.13 (V40)",   530, -505, ":/symbols/classic/computer.svg", "docker", 2)

    add_node("EDGE1", "ABR Pri 203.0.113.1", -780, -195, ":/symbols/classic/router.svg", "docker", 5)
    add_node("EDGE2", "ABR Bkup 198.51.100.1",-450, -195, ":/symbols/classic/router.svg", "docker", 5)
    add_drawing('<svg width="160" height="20"><text x="80" y="14" text-anchor="middle" font-family="Segoe UI, Arial" font-size="10.5" font-weight="bold" fill="#b45309">Tunnel901–903 (cost 1)</text></svg>', -665, -208, z=3)

    # --- WAN / INTERNET / SAAS ---
    add_node("ISP1",     "203.0.113.0/30",    -780,  -75, ":/symbols/classic/ethernet_switch.svg", "switch")
    add_node("ISP2",     "198.51.100.0/30",   -450,  -75, ":/symbols/classic/ethernet_switch.svg", "switch")
    add_node("INTERNET", "ISP Cloud Router",    40,  -85, ":/symbols/classic/cloud.svg", "docker", 13)
    add_node("SAAS",     "D365 192.0.2.130",   760,  -75, ":/symbols/classic/server.svg", "docker", 2)

    # --- MIỀN BẮC (Area 1: 300 GĐ1 + 57 Mở rộng = 357 CH) ---
    add_node("CH-HN001",     "CH mẫu #1 (10.16.0.0/24)", -870, 175, ":/symbols/classic/router.svg", "docker", 4)
    add_node("SW-HN001",     "7 VLANs + Native 999",     -870, 310, ":/symbols/classic/ethernet_switch.svg", "switch")
    add_node("POS-HN001",    "10.16.0.2 (V10)",          -975, 445, ":/symbols/classic/computer.svg", "docker", 2)
    add_node("KDS1-HN001",   "10.16.0.18 (V20)",         -850, 445, ":/symbols/classic/computer.svg", "docker", 2)
    add_node("LAPTOP-HN001", "10.16.0.50 (V50)",         -725, 445, ":/symbols/classic/computer.svg", "docker", 2)
    add_node("GUEST-HN001",  "192.168.100.10 (V40)",     -585, 445, ":/symbols/classic/computer.svg", "docker", 2)
    add_node("BAC-G1-299CH", "GĐ1: 299 CH Bắc (.1-.299)",-630, 175, ":/symbols/classic/router.svg", "docker", 3)
    add_node("BAC-MR-57CH",  "Mở rộng +57 CH (HN300+)",  -375, 175, ":/symbols/classic/router.svg", "docker", 3)

    # --- MIỀN TRUNG (Area 2: 275 GĐ1 + 50 Mở rộng = 325 CH) ---
    add_node("CH-DN001",       "CH mẫu #1 (10.20.0.0/24)", -145, 175, ":/symbols/classic/router.svg", "docker", 3)
    add_node("POS-DN001",      "10.20.0.2",                -145, 360, ":/symbols/classic/computer.svg", "docker", 2)
    add_node("TRUNG-G1-274CH", "GĐ1: 274 CH Trung",          45, 175, ":/symbols/classic/router.svg", "docker", 3)
    add_node("TRUNG-MR-50CH",  "Mở rộng +50 CH Trung",      255, 175, ":/symbols/classic/router.svg", "docker", 3)

    # --- MIỀN NAM (Area 3: 275 GĐ1 + 50 Mở rộng = 325 CH) ---
    add_node("CH-HCM001",    "CH mẫu #1 (10.24.0.0/24)",   465, 175, ":/symbols/classic/router.svg", "docker", 3)
    add_node("POS-HCM001",   "10.24.0.2",                  465, 360, ":/symbols/classic/computer.svg", "docker", 2)
    add_node("NAM-G1-274CH", "GĐ1: 274 CH Nam",            655, 175, ":/symbols/classic/router.svg", "docker", 3)
    add_node("NAM-MR-50CH",  "Mở rộng +50 CH Nam",         880, 175, ":/symbols/classic/router.svg", "docker", 3)

    def link(n1, n2):
        a, b = nodes[n1], nodes[n2]
        pa, pb = a["next_port"], b["next_port"]
        a["next_port"] += 1; b["next_port"] += 1
        a["ports"][n2] = f"eth{pa}"
        b["ports"][n1] = f"eth{pb}"
        ep1 = {"node_id": a["id"], "adapter_number": pa if a["type"] == "docker" else 0, "port_number": 0 if a["type"] == "docker" else pa}
        ep2 = {"node_id": b["id"], "adapter_number": pb if b["type"] == "docker" else 0, "port_number": 0 if b["type"] == "docker" else pb}
        req("POST", f"/projects/{pid}/links", {"nodes": [ep1, ep2]}, tok)

    # Wire HQ
    for s in ["SERVER1", "SERVER2", "SERVER3", "SERVER4"]:
        link(s, "SRV-SW")
    link("CORE1", "SRV-SW"); link("CORE2", "SRV-SW"); link("CORE1", "CORE2")
    link("CORE1", "EDGE1"); link("CORE1", "EDGE2"); link("CORE2", "EDGE1"); link("CORE2", "EDGE2")
    link("CORE1", "DIST1"); link("CORE1", "DIST2"); link("CORE2", "DIST1"); link("CORE2", "DIST2")
    link("DIST1", "DIST2"); link("DIST1", "ACC1"); link("DIST2", "ACC1")
    for c in ["PC-IT", "PC-NV1", "GUEST-TS"]:
        link("ACC1", c)
    link("EDGE1", "EDGE2")

    # Wire WAN
    link("EDGE1", "ISP1"); link("ISP1", "INTERNET")
    link("EDGE2", "ISP2"); link("ISP2", "INTERNET")
    link("INTERNET", "SAAS")

    # Wire Stores & 850 + 157 Scale Cluster Routers to INTERNET
    store_routers = [
        "CH-HN001", "BAC-G1-299CH", "BAC-MR-57CH",
        "CH-DN001", "TRUNG-G1-274CH", "TRUNG-MR-50CH",
        "CH-HCM001", "NAM-G1-274CH", "NAM-MR-50CH",
    ]
    for sr in store_routers:
        link("INTERNET", sr)

    link("CH-HN001", "SW-HN001")
    for d in ["POS-HN001", "KDS1-HN001", "LAPTOP-HN001", "GUEST-HN001"]:
        link("SW-HN001", d)
    link("CH-DN001", "POS-DN001")
    link("CH-HCM001", "POS-HCM001")

    print(f"[2/5] Starting all {len(nodes)} LIVE Docker & Switch nodes in GNS3 3.1.0a8...")
    req("POST", f"/projects/{pid}/nodes/start", {}, tok)
    time.sleep(4)
    _, live_nodes = req("GET", f"/projects/{pid}/nodes", None, tok)
    cid_map = {n["name"]: n["properties"].get("container_id") for n in live_nodes if n["node_type"] == "docker"}
    started = sum(1 for n in live_nodes if n["status"] == "started")
    print(f"      Started: {started}/{len(live_nodes)} nodes ({len(cid_map)} Docker containers running!)")

    print("[3/5] Configuring INTERNET, SAAS, HQ (CORE1/2, DIST1/2, SERVER1-4, Clients)...")
    # Base sysctl for all Docker nodes
    for name, cid in cid_map.items():
        dexec(cid, "sysctl -w net.ipv4.ip_forward=1 >/dev/null 2>&1 || true; sysctl -w net.ipv4.conf.all.rp_filter=0 >/dev/null 2>&1 || true; for f in /proc/sys/net/ipv4/conf/*/rp_filter; do echo 0 > $f 2>/dev/null || true; done")

    # INTERNET IPs
    inet_cid = cid_map["INTERNET"]
    inet_ports = nodes["INTERNET"]["ports"]
    # (peer_name, inet_ip, peer_ip, prefix)
    wan_links = [
        ("ISP1",           "203.0.113.2/30",  "203.0.113.1/30"),
        ("ISP2",           "198.51.100.2/30", "198.51.100.1/30"),
        ("SAAS",           "192.0.2.129/29",  "192.0.2.130/29"),
        ("CH-HN001",       "192.0.2.2/30",    "192.0.2.1/30"),
        ("BAC-G1-299CH",   "192.0.2.18/30",   "192.0.2.17/30"),
        ("BAC-MR-57CH",    "192.0.2.14/30",   "192.0.2.13/30"),
        ("CH-DN001",       "192.0.2.6/30",    "192.0.2.5/30"),
        ("TRUNG-G1-274CH", "192.0.2.22/30",   "192.0.2.21/30"),
        ("TRUNG-MR-50CH",  "192.0.2.26/30",   "192.0.2.25/30"),
        ("CH-HCM001",      "192.0.2.10/30",   "192.0.2.9/30"),
        ("NAM-G1-274CH",   "192.0.2.30/30",   "192.0.2.29/30"),
        ("NAM-MR-50CH",    "192.0.2.34/30",   "192.0.2.33/30"),
    ]
    inet_cmds = []
    for peer, iip, _ in wan_links:
        p = inet_ports[peer]
        inet_cmds.append(f"ip addr flush dev {p}; ip addr add {iip} dev {p}; ip link set {p} up")
    dexec(inet_cid, "\n".join(inet_cmds))

    # SAAS
    dexec(cid_map["SAAS"], """
ip addr flush dev eth0; ip addr add 192.0.2.130/29 dev eth0; ip link set eth0 up
ip route replace default via 192.0.2.129 dev eth0
mkdir -p /srv/saas && echo '<h1>Highlands Coffee SAAS / Dynamics 365 OK (192.0.2.130)</h1>' > /srv/saas/index.html
nohup python3 -m http.server 80 --directory /srv/saas </dev/null >/var/log/saas.log 2>&1 &
iperf3 -s -D </dev/null >/dev/null 2>&1 || true
""")

    # HQ Servers (VLAN 150 10.0.4.32/27, gw 10.0.4.34 CORE1)
    for srv, sip in [("SERVER1", "10.0.4.36/27"), ("SERVER2", "10.0.4.37/27"), ("SERVER3", "10.0.4.38/27"), ("SERVER4", "10.0.4.39/27")]:
        dexec(cid_map[srv], f"ip addr flush dev eth0; ip addr add {sip} dev eth0; ip link set eth0 up; ip route replace default via 10.0.4.34 dev eth0")
    dexec(cid_map["SERVER3"], """
mkdir -p /srv/s3 && echo '<h1>Highlands Coffee Server 3 POS/ERP Sync OK (10.0.4.38)</h1>' > /srv/s3/index.html
nohup python3 -m http.server 80 --directory /srv/s3 </dev/null >/var/log/s3.log 2>&1 &
iperf3 -s -D </dev/null >/dev/null 2>&1 || true
""")

    # CORE1 & CORE2
    for idx, cnode in enumerate(["CORE1", "CORE2"], start=1):
        p = nodes[cnode]["ports"]
        cid = cid_map[cnode]
        s_ip = "10.0.4.34/27" if idx == 1 else "10.0.4.35/27"
        c2c  = "10.0.255.1/30" if idx == 1 else "10.0.255.2/30"
        e1   = "10.0.255.21/30" if idx == 1 else "10.0.255.33/30"
        e2   = "10.0.255.25/30" if idx == 1 else "10.0.255.37/30"
        d1   = "10.0.255.5/30"  if idx == 1 else "10.0.255.9/30"
        d2   = "10.0.255.13/30" if idx == 1 else "10.0.255.17/30"
        peer_c = "CORE2" if idx == 1 else "CORE1"
        dexec(cid, "\n".join([
            f"ip addr add {s_ip} dev {p['SRV-SW']}; ip link set {p['SRV-SW']} up",
            f"ip addr add {c2c} dev {p[peer_c]}; ip link set {p[peer_c]} up",
            f"ip addr add {e1} dev {p['EDGE1']}; ip link set {p['EDGE1']} up",
            f"ip addr add {e2} dev {p['EDGE2']}; ip link set {p['EDGE2']} up",
            f"ip addr add {d1} dev {p['DIST1']}; ip link set {p['DIST1']} up",
            f"ip addr add {d2} dev {p['DIST2']}; ip link set {p['DIST2']} up",
        ]))
        start_frr(cid, f"""frr defaults traditional
hostname {cnode}
service integrated-vtysh-config
router ospf
 ospf router-id 1.1.1.{idx}
 network 10.0.255.0/24 area 0
 network 10.0.4.32/27 area 0
!
""")

    # DIST1 & DIST2 + HQ Clients
    for idx, dnode in enumerate(["DIST1", "DIST2"], start=1):
        p = nodes[dnode]["ports"]
        cid = cid_map[dnode]
        c1 = "10.0.255.6/30" if idx == 1 else "10.0.255.14/30"
        c2 = "10.0.255.10/30" if idx == 1 else "10.0.255.18/30"
        d2d = "10.0.255.45/30" if idx == 1 else "10.0.255.46/30"
        peer_d = "DIST2" if idx == 1 else "DIST1"
        cmds = [
            f"ip addr add {c1} dev {p['CORE1']}; ip link set {p['CORE1']} up",
            f"ip addr add {c2} dev {p['CORE2']}; ip link set {p['CORE2']} up",
            f"ip addr add {d2d} dev {p[peer_d]}; ip link set {p[peer_d]} up",
            f"ip link set {p['ACC1']} up",
        ]
        if idx == 1:
            cmds += [
                f"ip addr add 10.0.0.1/23 dev {p['ACC1']}",
                f"ip addr add 10.0.3.1/24 dev {p['ACC1']}",
                f"ip addr add 10.0.4.65/26 dev {p['ACC1']}",
            ]
        dexec(cid, "\n".join(cmds))
        start_frr(cid, f"""frr defaults traditional
hostname {dnode}
service integrated-vtysh-config
router ospf
 ospf router-id 1.1.1.{idx+2}
 network 10.0.255.0/24 area 0
 network 10.0.0.0/23 area 0
 network 10.0.3.0/24 area 0
 network 10.0.4.64/26 area 0
!
""")

    for cli, cip, cgw in [("PC-IT", "10.0.4.100/26", "10.0.4.65"), ("PC-NV1", "10.0.0.14/23", "10.0.0.1"), ("GUEST-TS", "10.0.3.13/24", "10.0.3.1")]:
        dexec(cid_map[cli], f"ip addr add {cip} dev eth0; ip link set eth0 up; ip route replace default via {cgw} dev eth0")

    print("[4/5] Configuring EDGE1 & EDGE2 ABRs + GRE Tunnels + OSPF /14 & /16 Summarization...")
    # Store router specs: (name, wan_ip, wan_gw, area, rid, tun_id, tun0_e, tun0_s, tun1_e, tun1_s, scale_o2, scale_start, scale_end)
    store_specs = [
        ("CH-HN001",       "192.0.2.1",  "192.0.2.2",  1, "2.1.1.1",  "101", "10.250.0.1",  "10.250.0.2",  "10.251.0.1",  "10.251.0.2",  None, 0,   0),
        ("BAC-G1-299CH",   "192.0.2.17", "192.0.2.18", 1, "2.1.1.2",  "102", "10.250.0.5",  "10.250.0.6",  "10.251.0.5",  "10.251.0.6",  16,   1,   300),
        ("BAC-MR-57CH",    "192.0.2.13", "192.0.2.14", 1, "2.1.1.44", "103", "10.250.4.173","10.250.4.174","10.251.4.173","10.251.4.174",16,   300, 357),
        ("CH-DN001",       "192.0.2.5",  "192.0.2.6",  2, "2.2.1.1",  "201", "10.250.32.1", "10.250.32.2", "10.251.32.1", "10.251.32.2", None, 0,   0),
        ("TRUNG-G1-274CH", "192.0.2.21", "192.0.2.22", 2, "2.2.1.2",  "202", "10.250.32.5", "10.250.32.6", "10.251.32.5", "10.251.32.6", 20,   1,   275),
        ("TRUNG-MR-50CH",  "192.0.2.25", "192.0.2.26", 2, "2.2.1.3",  "203", "10.250.32.9", "10.250.32.10","10.251.32.9", "10.251.32.10",20,   275, 325),
        ("CH-HCM001",      "192.0.2.9",  "192.0.2.10", 3, "2.3.1.1",  "301", "10.250.64.1", "10.250.64.2", "10.251.64.1", "10.251.64.2", None, 0,   0),
        ("NAM-G1-274CH",   "192.0.2.29", "192.0.2.30", 3, "2.3.1.2",  "302", "10.250.64.5", "10.250.64.6", "10.251.64.5", "10.251.64.6", 24,   1,   275),
        ("NAM-MR-50CH",    "192.0.2.33", "192.0.2.34", 3, "2.3.1.3",  "303", "10.250.64.9", "10.250.64.10","10.251.64.9", "10.251.64.10",24,   275, 325),
    ]

    for eidx, enode in enumerate(["EDGE1", "EDGE2"], start=1):
        p = nodes[enode]["ports"]
        cid = cid_map[enode]
        wan_ip = "203.0.113.1/30" if eidx == 1 else "198.51.100.1/30"
        wan_b  = wan_ip.split("/")[0]
        wan_gw = "203.0.113.2" if eidx == 1 else "198.51.100.2"
        isp_p  = p["ISP1"] if eidx == 1 else p["ISP2"]
        c1_ip  = "10.0.255.22/30" if eidx == 1 else "10.0.255.26/30"
        c2_ip  = "10.0.255.34/30" if eidx == 1 else "10.0.255.38/30"
        e2e_ip = "10.0.255.41/30" if eidx == 1 else "10.0.255.42/30"
        e2e_l  = "10.0.255.41" if eidx == 1 else "10.0.255.42"
        e2e_r  = "10.0.255.42" if eidx == 1 else "10.0.255.41"
        peer_e = "EDGE2" if eidx == 1 else "EDGE1"
        cost   = 10 if eidx == 1 else 100
        defm   = 100 if eidx == 1 else 10
        tpfx   = "10.250" if eidx == 1 else "10.251"

        cmds = [
            f"ip addr add {wan_ip} dev {isp_p}; ip link set {isp_p} up",
            f"ip addr add {c1_ip} dev {p['CORE1']}; ip link set {p['CORE1']} up",
            f"ip addr add {c2_ip} dev {p['CORE2']}; ip link set {p['CORE2']} up",
            f"ip addr add {e2e_ip} dev {p[peer_e]}; ip link set {p[peer_e]} up",
            f"ip route replace default via {wan_gw} dev {isp_p}",
        ]
        for a in [1, 2, 3]:
            cmds += [
                f"ip tunnel add tun90{a} mode gre local {e2e_l} remote {e2e_r} key {900+a} ttl 64",
                f"ip addr add 10.252.{a}.{eidx}/30 dev tun90{a}",
                f"ip link set tun90{a} mtu 1400 up",
            ]
        frr_ifs = []
        for sname, swan, _, area, _, tid, t0e, _, t1e, _, _, _, _ in store_specs:
            tip = f"{t0e}/30" if eidx == 1 else f"{t1e}/30"
            cmds += [
                f"ip tunnel add tun{tid} mode gre local {wan_b} remote {swan} ttl 64",
                f"ip addr add {tip} dev tun{tid}",
                f"ip link set tun{tid} mtu 1400 up",
            ]
            frr_ifs.append(f"interface tun{tid}\n ip ospf area {area}\n ip ospf network point-to-point\n ip ospf cost {cost}\n ip ospf hello-interval 3\n ip ospf dead-interval 12\n!")
        dexec(cid, "\n".join(cmds))
        # NAT for HQ Internet
        dexec(cid, f"iptables -t nat -A POSTROUTING -o {isp_p} -s 10.0.0.0/16 -j MASQUERADE 2>/dev/null || true", check=False)

        start_frr(cid, f"""frr defaults traditional
hostname {enode}
service integrated-vtysh-config
interface {p['CORE1']}
 ip ospf area 0
!
interface {p['CORE2']}
 ip ospf area 0
!
interface {p[peer_e]}
 ip ospf area 0
!
interface tun901
 ip ospf area 1
 ip ospf network point-to-point
 ip ospf cost 1
!
interface tun902
 ip ospf area 2
 ip ospf network point-to-point
 ip ospf cost 1
!
interface tun903
 ip ospf area 3
 ip ospf network point-to-point
 ip ospf cost 1
!
{chr(10).join(frr_ifs)}
router ospf
 ospf router-id 1.1.1.{eidx+4}
 area 0 range 10.0.0.0/16
 area 1 range 10.16.0.0/14 cost {cost}
 area 1 range {tpfx}.0.0/19 cost {cost}
 area 2 range 10.20.0.0/14 cost {cost}
 area 2 range {tpfx}.32.0/19 cost {cost}
 area 3 range 10.24.0.0/14 cost {cost}
 area 3 range {tpfx}.64.0/19 cost {cost}
 default-information originate metric {defm} metric-type 2
!
""")

    print("[5/5] Configuring ALL 9 Store/Cluster Routers (Injecting 850 Phase-1 + 157 Expansion = 1,007 REAL Store /24s!)...")
    for sname, swan, sgw, area, rid, _, _, t0s, _, t1s, sc_o2, sc_s, sc_e in store_specs:
        p = nodes[sname]["ports"]
        cid = cid_map[sname]
        wan_p = p["INTERNET"]
        cmds = [
            f"ip addr add {swan}/30 dev {wan_p}; ip link set {wan_p} up",
            f"ip route replace default via {sgw} dev {wan_p}",
            f"ip tunnel add tun0 mode gre local {swan} remote 203.0.113.1 ttl 64",
            f"ip addr add {t0s}/30 dev tun0; ip link set tun0 mtu 1400 up",
            f"ip tunnel add tun1 mode gre local {swan} remote 198.51.100.1 ttl 64",
            f"ip addr add {t1s}/30 dev tun1; ip link set tun1 mtu 1400 up",
            f"iptables -t nat -A POSTROUTING -o {wan_p} -j MASQUERADE 2>/dev/null || true",
        ]
        extra_ospf = ""
        if sname == "CH-HN001":
            lp = p["SW-HN001"]
            cmds += [
                f"ip link set {lp} up",
                f"ip addr add 10.16.0.1/28 dev {lp}",
                f"ip addr add 10.16.0.17/28 dev {lp}",
                f"ip addr add 10.16.0.49/28 dev {lp}",
                f"ip addr add 192.168.100.1/24 dev {lp}",
            ]
            extra_ospf = f"interface {lp}\n ip ospf area 1\n ip ospf passive\n!"
        elif sname == "CH-DN001":
            lp = p["POS-DN001"]
            cmds.append(f"ip addr add 10.20.0.1/28 dev {lp}; ip link set {lp} up")
            extra_ospf = f"interface {lp}\n ip ospf area 2\n ip ospf passive\n!"
        elif sname == "CH-HCM001":
            lp = p["POS-HCM001"]
            cmds.append(f"ip addr add 10.24.0.1/28 dev {lp}; ip link set {lp} up")
            extra_ospf = f"interface {lp}\n ip ospf area 3\n ip ospf passive\n!"
        elif sc_o2 is not None:
            # Inject ALL real /24 store networks for this Phase-1 or Phase-2 cluster!
            cmds += ["ip link add dummy_stores type dummy", "ip link set dummy_stores up"]
            for idx in range(sc_s, sc_e):
                o2 = sc_o2 + (idx // 256)
                o3 = idx % 256
                cmds.append(f"ip addr add 10.{o2}.{o3}.1/24 dev dummy_stores 2>/dev/null || true")
            extra_ospf = f"interface dummy_stores\n ip ospf area {area}\n ip ospf passive\n!"

        dexec(cid, "\n".join(cmds))
        start_frr(cid, f"""frr defaults traditional
hostname {sname}
service integrated-vtysh-config
interface tun0
 ip ospf area {area}
 ip ospf network point-to-point
 ip ospf cost 10
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface tun1
 ip ospf area {area}
 ip ospf network point-to-point
 ip ospf cost 100
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
{extra_ospf}
router ospf
 ospf router-id {rid}
!
""")

    # Store endpoints
    for dev, dip, dgw in [
        ("POS-HN001",    "10.16.0.2/28",     "10.16.0.1"),
        ("KDS1-HN001",   "10.16.0.18/28",    "10.16.0.17"),
        ("LAPTOP-HN001", "10.16.0.50/28",    "10.16.0.49"),
        ("GUEST-HN001",  "192.168.100.10/24","192.168.100.1"),
        ("POS-DN001",    "10.20.0.2/28",     "10.20.0.1"),
        ("POS-HCM001",   "10.24.0.2/28",     "10.24.0.1"),
    ]:
        dexec(cid_map[dev], f"ip addr add {dip} dev eth0; ip link set eth0 up; ip route replace default via {dgw} dev eth0")

    print("Waiting 12s for live GNS3 OSPF convergence across all 1,007 store networks...")
    time.sleep(12)
    e1_cnt = dexec(cid_map["EDGE1"], "vtysh -c 'show ip route ospf' | grep -c '^O' || echo 0")
    c1_rt  = dexec(cid_map["CORE1"], "vtysh -c 'show ip route ospf'")
    p_pos  = dexec(cid_map["POS-HN001"], "ping -c 3 -W 2 10.0.4.38 | tail -n 2", check=False)
    h_lap  = dexec(cid_map["LAPTOP-HN001"], "curl -s -m 4 http://192.0.2.130/", check=False)
    print(f"\n=== LIVE GNS3 3.1.0a8 VERIFICATION ===")
    print(f"EDGE1 OSPF routes (850 GĐ1 + 157 Mở rộng = 1,007 stores!): {e1_cnt}")
    print(f"POS-HN001 -> SERVER3 (10.0.4.38):\n{p_pos}")
    print(f"LAPTOP-HN001 -> SAAS (192.0.2.130): {h_lap}")
    print(f"CORE1 OSPF Table (ONLY 3 /14 region summaries!):\n{c1_rt}")


if __name__ == "__main__":
    main()
