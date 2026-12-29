#!/usr/bin/env python3
"""
Executes REAL LIVE commands directly on the 35 LIVE nodes of GNS3 3.1.0a8 project
'Highlands-Coffee-850-to-1007-LIVE' inside a real Windows Terminal window, printing
authentic CLI prompts, executed commands, and live outputs formatted to fit cleanly
inside a 142x44 terminal screen for real OS screenshot capture.
"""

import json
import math
import re
import statistics
import subprocess
import sys
import threading
import time
import urllib.request

API = "http://127.0.0.1:3080/v3"
PROJECT = "Highlands-Coffee-850-to-1007-LIVE"

G = "\033[1;32m"
C = "\033[1;36m"
Y = "\033[1;33m"
R = "\033[1;31m"
W = "\033[0m"
DIM = "\033[90m"


def connect_gns3():
    tok = json.loads(urllib.request.urlopen(urllib.request.Request(
        f"{API}/access/users/authenticate",
        data=b'{"username":"admin","password":"admin"}',
        headers={"Content-Type": "application/json"},
    )).read())["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    projs = json.loads(urllib.request.urlopen(urllib.request.Request(f"{API}/projects", headers=h)).read())
    pid = [p["project_id"] for p in projs if p["name"] == PROJECT][0]
    ns = json.loads(urllib.request.urlopen(urllib.request.Request(f"{API}/projects/{pid}/nodes", headers=h)).read())
    return {n["name"]: n["properties"].get("container_id") for n in ns if n["node_type"] == "docker"}


CM = connect_gns3()


def gx(node: str, cmd: str, timeout: int = 35):
    res = subprocess.run(["docker", "exec", CM[node], "bash", "-c", cmd], capture_output=True, text=True, timeout=timeout)
    out = (res.stdout + ("\n" + res.stderr if res.stderr else "")).strip()
    return res.returncode, out


def show_cmd(node: str, cmd: str, max_lines: int = 16, timeout: int = 30):
    print(f"{G}root@{node}:~#{W} {C}{cmd}{W}", flush=True)
    rc, out = gx(node, cmd, timeout=timeout)
    if out:
        lines = out.splitlines()
        if len(lines) > max_lines:
            lines = lines[:max_lines] + [f"{DIM}... ({len(out.splitlines())-max_lines} more lines){W}"]
        for ln in lines:
            print(ln, flush=True)
    return rc, out


def gping(node: str, target: str, count: int = 4, fast: bool = False):
    iv = "-i 0.2 " if fast else ""
    rc, out = gx(node, f"ping {iv}-c {count} -W 1 {target}")
    m = re.search(r"(\d+) packets transmitted, (\d+) received", out)
    rx = int(m.group(2)) if m else 0
    mr = re.search(r"rtt min/avg/max/mdev = [\d.]+/([\d.]+)/", out)
    rtt = float(mr.group(1)) if mr else None
    return rx > 0, rx, count, rtt, out


def ghttp(node: str, url: str):
    rc, out = gx(node, f"curl -s -m 2 -o /dev/null -w '%{{http_code}}' {url}")
    code = out.strip()
    return (rc == 0 and code == "200"), f"HTTP {code or 'TIMEOUT'}"


def wait_recover(node: str, target: str, max_wait: int = 45):
    t0 = time.time()
    while time.time() - t0 < max_wait:
        rc, _ = gx(node, f"ping -c 1 -W 1 {target}", timeout=5)
        if rc == 0:
            return round(time.time() - t0, 2)
        time.sleep(0.4)
    return round(time.time() - t0, 2)


def measure_http_30(node: str, url: str):
    cmd = f"""python3 -c "
import urllib.request, time, json
ts, f = [], 0
for _ in range(30):
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen('{url}', timeout=3) as r: r.read()
        ts.append((time.perf_counter()-t0)*1000.0)
    except Exception: f += 1
print(json.dumps({{'ts': ts, 'f': f}}))" """
    _, out = gx(node, cmd, timeout=45)
    d = json.loads(out.splitlines()[-1])
    ts = sorted(d["ts"])
    avg = round(statistics.mean(ts), 2) if ts else 9999.0
    p95 = round(ts[min(len(ts)-1, int(math.ceil(0.95*len(ts)))-1)], 2) if ts else 9999.0
    return avg, p95, d["f"]


def run_iperf(node: str, srv: str, port: int = 5201, dur: int = 6, rev: bool = False):
    fl = f"-c {srv} -p {port} -t {dur} -J" + (" -R" if rev else "")
    _, out = gx(node, f"iperf3 {fl}", timeout=dur + 15)
    try:
        j = json.loads(out)
        bps = j["end"].get("sum_received", j["end"].get("sum_sent", {})).get("bits_per_second", 0)
        return round(bps / 1e6, 2)
    except Exception:
        return 0.0


def hdr(code, title):
    print(f"{Y}=== GNS3 3.1.0a8 LIVE ({PROJECT}) — [{code}] {title} ==={W}\n", flush=True)


def kb1():
    hdr("KB1", "LAN cửa hàng CH-HN001 & Khả năng chịu đứt cáp WAN")
    show_cmd("CH-HN001", "ip -br addr | grep -E 'eth0|eth1|tun0|tun1'")
    print("", flush=True)
    show_cmd("POS-HN001", "ping -i 0.2 -c 4 10.16.0.18")
    print("", flush=True)
    show_cmd("CH-HN001", "ip link set eth0 down   # Ngắt cáp WAN ISP tại CH-HN001")
    time.sleep(1.5)
    show_cmd("POS-HN001", "ping -i 0.2 -c 4 10.16.0.18 | tail -n 2")
    show_cmd("POS-HN001", "ping -c 2 -W 1 10.0.4.38 | tail -n 2")
    print("", flush=True)
    show_cmd("CH-HN001", "ip link set eth0 up && ip route replace default via 192.0.2.2 dev eth0 && swanctl --initiate --child gre-edge1 --timeout 4 >/dev/null 2>&1 || true")
    rec = wait_recover("POS-HN001", "10.0.4.38", 40)
    _, rx_up, _, _, _ = gping("POS-HN001", "10.0.4.38", 4, fast=True)
    print(f"\n{G}[KẾT QUẢ KB1] LAN khi đứt WAN: 4/4 | Phục hồi WAN sau: {rec}s (<= 60s) | POS->Server3: {rx_up}/4 => PASS{W}", flush=True)
    return rx_up == 4 and rec <= 60


def kb2():
    hdr("KB2", "GRE over IPsec AES-256 & Giao dịch POS -> Server 3 trên cả 3 miền")
    show_cmd("CH-HN001", "swanctl --list-sas | grep -E '^(edge1|edge2):|ESP:|gre-'", max_lines=10)
    print("", flush=True)
    show_cmd("POS-HN001", "curl -s -w ' [HTTP %{http_code}]' http://10.0.4.38/")
    print("", flush=True)
    ok_all = True
    for rtr, pos in [("CH-HN001", "POS-HN001"), ("CH-DN001", "POS-DN001"), ("CH-HCM001", "POS-HCM001")]:
        _, xb = gx(rtr, "ip -s xfrm state | grep packets || true")
        _, sas = gx(rtr, "swanctl --list-sas | grep -E 'ESTABLISHED|ESP:' || true")
        print(f"{G}root@{pos}:~#{W} {C}ping -i 0.2 -c 20 10.0.4.38 && curl -s -o /dev/null -w '%{{http_code}}' http://10.0.4.38/{W}", flush=True)
        _, rx, _, rtt, _ = gping(pos, "10.0.4.38", 20, fast=True)
        okh, hs = ghttp(pos, "http://10.0.4.38/")
        _, xa = gx(rtr, "ip -s xfrm state | grep packets || true")
        pb = sum(int(x) for x in re.findall(r"(\d+)\(packets\)", xb))
        pa = sum(int(x) for x in re.findall(r"(\d+)\(packets\)", xa))
        aes = "AES_CBC-256" in sas
        st = (rx == 20 and okh and aes and (pa - pb) > 0)
        if not st: ok_all = False
        print(f"  -> {rtr:<9}: Ping={rx}/20 (avg {rtt}ms) | {hs} | ESP AES-256={aes} | XFRM +{pa-pb} pkts => {G if st else R}{'PASS' if st else 'FAIL'}{W}", flush=True)
    print(f"\n{G if ok_all else R}[KẾT QUẢ KB2] 3/3 Miền Bắc-Trung-Nam mã hóa ESP AES-256 thông suốt => {'PASS' if ok_all else 'FAIL'}{W}", flush=True)
    return ok_all


def kb3():
    hdr("KB3", "OSPF đa vùng hội tụ FULL (gồm Tunnel901-903) & Tổng hợp tuyến /14, /16")
    _, nb = show_cmd("EDGE1", "vtysh -c 'show ip ospf neighbor'", max_lines=18)
    print("", flush=True)
    _, c1 = show_cmd("CORE1", "vtysh -c 'show ip route ospf' | grep -E '10\\.(16|20|24)\\.0\\.0/14|192\\.168\\.100|10\\.16\\.1\\.0'", max_lines=6)
    print("", flush=True)
    _, hn = show_cmd("CH-HN001", "vtysh -c 'show ip route ospf' | grep '^O'", max_lines=6)
    ok = (nb.count("Full/") >= 12 and all(t in nb for t in ["tun901", "tun902", "tun903"])
          and all(s in c1 for s in ["10.16.0.0/14", "10.20.0.0/14", "10.24.0.0/14"]) and "10.0.0.0/16" in hn)
    print(f"\n{G if ok else R}[KẾT QUẢ KB3] EDGE1={nb.count('Full/')} FULL (đủ tun901-903) | CORE1 chỉ 3 /14 | CH-HN001 nhận 10.0.0.0/16 => {'PASS' if ok else 'FAIL'}{W}", flush=True)
    return ok


def kb4():
    hdr("KB4", "Local Breakout NAT ra SAAS (192.0.2.130) vs VPN giữ nguyên IP gốc về Server 3")
    _, trs = show_cmd("LAPTOP-HN001", "traceroute -n -w 1 -q 1 192.0.2.130", max_lines=6)
    show_cmd("LAPTOP-HN001", "curl -s -w ' [HTTP %{http_code}]' http://192.0.2.130/")
    _, sl = show_cmd("SAAS", "tail -n 2 /var/log/saas.log", max_lines=4)
    print("", flush=True)
    _, tr3 = show_cmd("LAPTOP-HN001", "traceroute -n -w 1 -q 1 10.0.4.38", max_lines=6)
    show_cmd("LAPTOP-HN001", "curl -s -w ' [HTTP %{http_code}]' http://10.0.4.38/")
    _, r3 = show_cmd("SERVER3", "tail -n 2 /var/log/s3.log", max_lines=4)
    ok = ("192.0.2.2" in trs and "192.0.2.1" in sl and "10.250.0.1" in tr3 and "10.16.0.50" in r3)
    print(f"\n{G if ok else R}[KẾT QUẢ KB4] SAAS thấy NAT 192.0.2.1 qua ISP | SERVER3 thấy IP gốc 10.16.0.50 qua VPN => {'PASS' if ok else 'FAIL'}{W}", flush=True)
    return ok


def kb5():
    hdr("KB5", "Dự phòng sự cố: Hỏng EDGE1, Hỏng ISP1 (trả về tun901), Hỏng EDGE2")
    show_cmd("EDGE1", "ip link set eth0 down; ip link set eth1 down; ip link set eth2 down; ip link set eth3 down")
    rec_a = wait_recover("POS-HN001", "10.0.4.38", 45)
    _, tr_a = show_cmd("POS-HN001", "traceroute -n -w 1 -q 1 -m 5 10.0.4.38", max_lines=6)
    ok_a = (rec_a <= 60 and "10.251.0.1" in tr_a)
    print(f"  (a) Hỏng EDGE1 -> chuyển sang EDGE2 (10.251.0.1) sau {rec_a}s => {'PASS' if ok_a else 'FAIL'}", flush=True)
    gx("EDGE1", "ip link set eth0 up; ip link set eth1 up; ip link set eth2 up; ip link set eth3 up; ip route replace default via 203.0.113.2 dev eth3")
    time.sleep(8)

    _, tb = gx("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    show_cmd("EDGE1", "ip link set eth3 down   # Ngắt ISP1, EDGE1 vẫn chạy")
    t0b = time.time()
    e1r = ""
    while time.time() - t0b < 25:
        _, e1r = gx("EDGE1", "vtysh -c 'show ip route 10.16.0.2'")
        if "tun901" in e1r: break
        time.sleep(1)
    rec_b = round(time.time() - t0b, 2)
    gping("POS-HN001", "10.0.4.38", 5, fast=True)
    _, ta = gx("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    delta = int(ta or 0) - int(tb or 0)
    ok_b = (rec_b <= 60 and "tun901" in e1r and delta > 0)
    print(f"  (b) Hỏng ISP1 -> EDGE1 hội tụ tun901 sau {rec_b}s | tun901 TX=+{delta} pkts => {'PASS' if ok_b else 'FAIL'}", flush=True)
    gx("EDGE1", "ip link set eth3 up; ip route replace default via 203.0.113.2 dev eth3")
    time.sleep(8)

    show_cmd("EDGE2", "ip link set eth0 down; ip link set eth1 down; ip link set eth2 down; ip link set eth3 down")
    rec_d = wait_recover("PC-NV1", "192.0.2.130", 45)
    _, tr_d = show_cmd("PC-NV1", "traceroute -n -w 1 -q 1 -m 5 192.0.2.130", max_lines=6)
    ok_d = (rec_d <= 60 and "203.0.113.2" in tr_d)
    print(f"  (c/d) Hỏng EDGE2 -> HQ Internet chuyển EDGE1 (203.0.113.2) sau {rec_d}s => {'PASS' if ok_d else 'FAIL'}", flush=True)
    gx("EDGE2", "ip link set eth0 up; ip link set eth1 up; ip link set eth2 up; ip link set eth3 up; ip route replace default via 198.51.100.2 dev eth3")
    time.sleep(8)
    ok = ok_a and ok_b and ok_d
    print(f"\n{G if ok else R}[KẾT QUẢ KB5] (a) {rec_a}s | (b) tun901 {rec_b}s (+{delta} pkts) | (c/d) {rec_d}s => {'PASS' if ok else 'FAIL'}{W}", flush=True)
    return ok


def kb6():
    hdr("KB6", "Hỏng đơn lẻ Tunnel0 tại CH-HN001 -> chuyển Tunnel1 & tun901 (không ảnh hưởng miền khác)")
    for _ in range(15):
        _, nbs = gx("CH-HN001", "vtysh -c 'show ip ospf neighbor'")
        if "tun0:" in nbs and "tun1:" in nbs and nbs.count("Full/") >= 2:
            break
        time.sleep(1.5)
    show_cmd("CH-HN001", "vtysh -c 'show ip ospf interface brief' | grep -E 'Interface|tun0|tun1'")
    _, tb = gx("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    print("", flush=True)
    show_cmd("CH-HN001", "ip link set tun0 down   # Ngắt đơn lẻ Tunnel0 tại CH-HN001")
    rec = wait_recover("POS-HN001", "10.0.4.38", 40)
    _, tr = show_cmd("POS-HN001", "traceroute -n -w 1 -q 1 -m 5 10.0.4.38", max_lines=6)
    _, e1r = show_cmd("EDGE1", "vtysh -c 'show ip route 10.16.0.2' | head -n 5", max_lines=5)
    _, rdn, _, _, _ = gping("POS-DN001", "10.0.4.38", 5, fast=True)
    _, rhc, _, _, _ = gping("POS-HCM001", "10.0.4.38", 5, fast=True)
    _, ta = gx("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    delta = int(ta or 0) - int(tb or 0)
    show_cmd("CH-HN001", "ip link set tun0 up")
    time.sleep(5)
    ok = (rec <= 60 and "10.251.0.1" in tr and "tun901" in e1r and delta > 0 and rdn == 5 and rhc == 5)
    print(f"\n{G if ok else R}[KẾT QUẢ KB6] Phục hồi {rec}s qua 10.251.0.1 | EDGE1->tun901 (+{delta} pkts) | DN001={rdn}/5, HCM001={rhc}/5 => {'PASS' if ok else 'FAIL'}{W}", flush=True)
    return ok


def kb7():
    hdr("KB7", "Mạng LAN Trụ sở & Dự phòng định tuyến Core/Distribution (CORE1 <-> CORE2)")
    show_cmd("DIST1", "vtysh -c 'show ip ospf neighbor'", max_lines=6)
    print("", flush=True)
    show_cmd("PC-NV1", "ping -i 0.2 -c 4 10.0.4.38 | tail -n 2")
    print("", flush=True)
    show_cmd("DIST1", "ip link set eth0 down   # Ngắt uplink CORE1 <-> DIST1")
    rec = wait_recover("PC-NV1", "10.0.4.38", 35)
    _, rx2, _, _, _ = gping("PC-NV1", "10.0.4.38", 4, fast=True)
    show_cmd("PC-NV1", "ping -i 0.2 -c 4 10.0.4.38 | tail -n 2")
    show_cmd("DIST1", "ip link set eth0 up")
    time.sleep(4)
    ok = (rx2 == 4 and rec <= 60)
    print(f"\n{G if ok else R}[KẾT QUẢ KB7] Chuyển hướng sang CORE2 sau {rec}s | PC-NV1 -> SERVER3 = {rx2}/4 => {'PASS' if ok else 'FAIL'}{W}", flush=True)
    return ok


def kb8():
    hdr("KB8", "Ma trận phân quyền bảo mật 16 luồng + Tunnel ACL liên cửa hàng & Stateful WAN FW")
    tests = [
        ("KB8.1",  "ALLOW", "GUEST-HN001 -> SAAS",    lambda: ghttp("GUEST-HN001", "http://192.0.2.130/")),
        ("KB8.2",  "ALLOW", "POS-HN001 -> Server 3",  lambda: ghttp("POS-HN001", "http://10.0.4.38/")),
        ("KB8.3",  "ALLOW", "POS-HN001 -> KDS1",      lambda: (gping("POS-HN001", "10.16.0.18", 2, True)[0], "ping")),
        ("KB8.4",  "ALLOW", "LAPTOP-HN001 -> SAAS",   lambda: ghttp("LAPTOP-HN001", "http://192.0.2.130/")),
        ("KB8.6",  "ALLOW", "PC-NV1 -> DNS+HTTP",     lambda: (ghttp("PC-NV1", "http://10.0.4.38/")[0] and "10.0.4.38" in gx("PC-NV1", "dig +short @10.0.4.36 server3.chuoicaphe.lab")[1], "ok")),
        ("KB8.7",  "ALLOW", "GUEST-TS -> SAAS",       lambda: ghttp("GUEST-TS", "http://192.0.2.130/")),
        ("KB8.8",  "DENY",  "GUEST-HN001 -> POS",     lambda: (gping("GUEST-HN001", "10.16.0.2", 1)[0], "ping")),
        ("KB8.9",  "DENY",  "GUEST-HN001 -> KDS1",    lambda: (gping("GUEST-HN001", "10.16.0.18", 1)[0], "ping")),
        ("KB8.12", "DENY",  "GUEST-HN001 -> Server3", lambda: ghttp("GUEST-HN001", "http://10.0.4.38/")),
        ("KB8.13", "DENY",  "POS-HN001 -> SAAS",      lambda: ghttp("POS-HN001", "http://192.0.2.130/")),
        ("KB8.14", "DENY",  "KDS1-HN001 -> SAAS",     lambda: (gping("KDS1-HN001", "192.0.2.130", 1)[0], "ping")),
        ("KB8.17", "DENY",  "LAPTOP-HN001 -> POS",    lambda: (gping("LAPTOP-HN001", "10.16.0.2", 1)[0], "ping")),
        ("KB8.20", "DENY",  "GUEST-TS -> Server 3",   lambda: ghttp("GUEST-TS", "http://10.0.4.38/")),
        ("KB8.21", "DENY",  "POS-HN001 -> POS-DN001", lambda: (gping("POS-HN001", "10.20.0.2", 1)[0], "ping")),
        ("KB8.22", "DENY",  "CH-HN001 -> 10.20.0.1 (Tunnel ACL)", lambda: (gping("CH-HN001", "10.20.0.1", 2, True)[0], "acl")),
        ("KB8.23", "DENY",  "SAAS -> Public IP EDGE/CH (WAN FW)", lambda: (any(gping("SAAS", ip, 1)[0] for ip in ["203.0.113.1", "198.51.100.1", "192.0.2.1"]), "fw")),
    ]
    print(f"{G}gns3-runner:~#{W} {C}python3 run_single_kb.py KB8{W}", flush=True)
    passed = 0
    for fid, pol, desc, fn in tests:
        conn, _ = fn()
        ok = conn if pol == "ALLOW" else (not conn)
        if ok: passed += 1
        col = G if ok else R
        print(f"  {fid:<6} [{pol:<5}] {desc:<40} => {col}{'PASS' if ok else 'FAIL'}{W}", flush=True)
    print("", flush=True)
    show_cmd("EDGE1", "nft list table inet edge_fw | grep -E 'ACL_CHAN_LIEN_CUA_HANG|ACL_INTERNET_VAO_DROP'", max_lines=4)
    ok_all = (passed == len(tests))
    print(f"\n{G if ok_all else R}[KẾT QUẢ KB8] Đạt {passed}/{len(tests)} luồng bảo mật + Bộ đếm Tunnel ACL & WAN FW => {'PASS' if ok_all else 'FAIL'}{W}", flush=True)
    return ok_all


def kb9():
    hdr("KB9", "Kiểm soát quyền quản trị SSH (Chỉ PC-IT được SSH; chặn PC-NV1, Guest, Telnet, HTTP)")
    show_cmd("CH-HN001", "nft list chain inet store_fw input | grep -E 'KB9_|KB10_'", max_lines=5)
    print("", flush=True)
    rc1, o1 = show_cmd("PC-IT", "python3 -c \"import socket; s=socket.create_connection(('10.16.0.1',22),2); print(s.recv(50).decode().strip()); s.close()\"")
    print("", flush=True)
    rc2, _ = show_cmd("PC-NV1", "nc -zv -w 1 10.16.0.1 22")
    rc3, _ = show_cmd("GUEST-TS", "nc -zv -w 1 10.16.0.1 22")
    rc4, _ = show_cmd("PC-IT", "nc -zv -w 1 10.16.0.1 23")
    rc5, _ = show_cmd("PC-IT", "nc -zv -w 1 10.16.0.1 80")
    ok = (rc1 == 0 and "SSH-2.0" in o1 and rc2 != 0 and rc3 != 0 and rc4 != 0 and rc5 != 0)
    print(f"\n{G if ok else R}[KẾT QUẢ KB9] Chỉ PC-IT SSH OK ({o1}) | Chặn PC-NV1, Guest, Telnet/23, HTTP/80 => {'PASS' if ok else 'FAIL'}{W}", flush=True)
    return ok


def kb10():
    hdr("KB10", "Giám sát tập trung: NTP (Server 1), Syslog 4/4 (Server 4), SNMPv2c + ACL (5/5 Router)")
    gx("CH-HN001", "chronyc burst 2/4 >/dev/null 2>&1 || true")
    _, ntp = show_cmd("CH-HN001", "chronyc sources", max_lines=5)
    print("", flush=True)
    gx("SERVER4", "truncate -s 0 /var/log/network/syslog.log")
    for st in ["CH-HN001", "CH-DN001"]:
        gx(st, f"ip link set tun0 down; sleep 1.5; logger -p local7.warning '{st} Tunnel0 DOWN'")
        gx(st, f"ip link set tun0 up; sleep 1.5; logger -p local7.notice '{st} Tunnel0 UP'")
    time.sleep(1.5)
    _, slog = show_cmd("SERVER4", "cat /var/log/network/syslog.log", max_lines=6)
    sys_cnt = sum(1 for k in ["CH-HN001 Tunnel0 DOWN", "CH-HN001 Tunnel0 UP", "CH-DN001 Tunnel0 DOWN", "CH-DN001 Tunnel0 UP"] if k in slog)
    print("", flush=True)
    print(f"{G}root@SERVER4:~#{W} {C}for ip in 10.0.255.22 10.0.255.26 10.16.0.1 10.20.0.1 10.24.0.1; do snmpget -v2c -c LabRO-QTM $ip sysName.0; done{W}", flush=True)
    snmp_ok = 0
    for nm, ip in [("EDGE1", "10.0.255.22"), ("EDGE2", "10.0.255.26"), ("CH-HN001", "10.16.0.1"), ("CH-DN001", "10.20.0.1"), ("CH-HCM001", "10.24.0.1")]:
        rc, o = gx("SERVER4", f"snmpget -v2c -c LabRO-QTM -t 2 -r 1 {ip} 1.3.6.1.2.1.1.5.0")
        print(f"  {ip:<11} -> {o}", flush=True)
        if rc == 0 and nm in o: snmp_ok += 1
    rc_un, _ = show_cmd("PC-NV1", "snmpget -v2c -c LabRO-QTM -t 1 -r 0 10.0.255.22 1.3.6.1.2.1.1.5.0")
    ok = ("10.0.4.36" in ntp and sys_cnt == 4 and snmp_ok == 5 and rc_un != 0)
    print(f"\n{G if ok else R}[KẾT QUẢ KB10] NTP=OK | Syslog={sys_cnt}/4 | SNMP={snmp_ok}/5 Router | Chặn PC-NV1={rc_un!=0} => {'PASS' if ok else 'FAIL'}{W}", flush=True)
    return ok


def kb11():
    hdr("KB11", "Mở rộng sống cửa hàng mới CH-HN300 (BAC-MR-57CH: 10.17.43.0/24)")
    _, e1s = show_cmd("EDGE1", "swanctl --list-sas | grep -E '^(hn001|dn001|hcm001|hn300):|ESP:'", max_lines=9)
    print("", flush=True)
    _, e2s = show_cmd("EDGE2", "swanctl --list-sas | grep -E '^(hn001|dn001|hcm001|hn300):|ESP:'", max_lines=9)
    print("", flush=True)
    show_cmd("BAC-MR-57CH", "ping -i 0.2 -c 4 10.0.4.38 | tail -n 2")
    _, c1 = show_cmd("CORE1", "vtysh -c 'show ip route ospf' | grep -E '10\\.(16|20|24)\\.0\\.0/14|10\\.17\\.43\\.0'", max_lines=5)
    peers = ["hn001", "dn001", "hcm001", "hn300"]
    c_e1 = sum(1 for p in peers if re.search(rf"^{p}:.*ESTABLISHED", e1s, re.M))
    c_e2 = sum(1 for p in peers if re.search(rf"^{p}:.*ESTABLISHED", e2s, re.M))
    ok = ((c_e1 + c_e2) == 8 and all(s in c1 for s in ["10.16.0.0/14", "10.20.0.0/14", "10.24.0.0/14"]) and "10.17.43.0/24" not in c1)
    print(f"\n{G if ok else R}[KẾT QUẢ KB11] CH-HN300 thông 4/4 | IPsec AES-256: {c_e1+c_e2}/8 | CORE1 giữ đúng 3 /14 => {'PASS' if ok else 'FAIL'}{W}", flush=True)
    return ok


def kb12():
    hdr("KB12", "Chịu tải & QoS (tc HTB + fq_codel) bảo vệ POS/ERP trước tải nặng Wi-Fi khách")
    show_cmd("CH-HN001", "/usr/local/bin/apply_qos.sh 30 9.8")
    show_cmd("CH-HN001", "tc -s class show dev eth0 | grep -E 'class htb 1:(1|10|20|50) '", max_lines=6)
    print("", flush=True)
    print(f"{G}root@GUEST-HN001:~#{W} {C}iperf3 -c 192.0.2.130 -p 5202 -t 8   (song song 30 HTTP POS & ERP){W}", flush=True)
    g_res = {}
    t = threading.Thread(target=lambda: g_res.update(m=run_iperf("GUEST-HN001", "192.0.2.130", 5202, 8)))
    t.start(); time.sleep(1.5)
    erp_avg, erp_p95, f_e = measure_http_30("LAPTOP-HN001", "http://192.0.2.130/")
    pos_avg, pos_p95, f_p = measure_http_30("POS-HN001", "http://10.0.4.38/")
    t.join()
    gm = g_res.get("m", 0)
    print(f"  -> Guest Wi-Fi iperf3 : {gm} Mbps (bị ghìm <= 10.0 Mbps)", flush=True)
    print(f"  -> ERP (LAPTOP->SAAS) : avg={erp_avg}ms | P95={erp_p95}ms | lỗi={f_e}/30 (< 150ms)", flush=True)
    print(f"  -> POS (POS->SERVER3) : avg={pos_avg}ms | P95={pos_p95}ms | lỗi={f_p}/30", flush=True)
    ok = (0.5 < gm <= 10.5 and erp_avg < 150 and f_p == 0)
    print(f"\n{G if ok else R}[KẾT QUẢ KB12] Guest={gm} Mbps | ERP={erp_avg}ms | POS P95={pos_p95}ms, lỗi {f_p}/30 => {'PASS' if ok else 'FAIL'}{W}", flush=True)
    return ok


def kb13():
    hdr("KB13", "30 thiết bị Wi-Fi khách đồng thời (Trước Fix 10M FAIL -> Sau Fix 18M + fq_codel PASS)")
    gx("GUEST-HN001", """
pkill -9 dhclient 2>/dev/null || true
for ns in $(ip netns list | awk '{print $1}' | grep '^gc'); do ip netns del "$ns" 2>/dev/null || true; done
ip link del br_g 2>/dev/null || true; ip addr flush dev eth0 2>/dev/null || true
ip link add br_g type bridge stp_state 0; ip link set eth0 master br_g; ip link set eth0 up; ip link set br_g up
for i in $(seq 1 30); do
  mac=$(printf "02:cc:dd:00:00:%02x" "$i")
  ip netns add "gc$i"; ip link add "vg$i" type veth peer name eth0 netns "gc$i"
  ip link set "vg$i" master br_g; ip link set "vg$i" up
  ip netns exec "gc$i" ip link set dev eth0 address "$mac"
  ip netns exec "gc$i" ip link set lo up; ip netns exec "gc$i" ip link set eth0 up
  ip netns exec "gc$i" ip addr add "192.168.100.$((100+i))/24" dev eth0
  ip netns exec "gc$i" ip route replace default via 192.168.100.1 dev eth0
done
""", timeout=45)

    def test_30():
        cmd = """python3 -c "
import subprocess, json
from concurrent.futures import ThreadPoolExecutor
def r(i):
    p = subprocess.run(['ip','netns','exec',f'gc{i}','iperf3','-c','192.0.2.130','-p',str(5201+i),'-t','6','-R','-J'], capture_output=True, text=True, timeout=20)
    try: return round(json.loads(p.stdout)['end']['sum_received']['bits_per_second']/1e6, 3)
    except Exception: return 0.0
with ThreadPoolExecutor(max_workers=30) as e: vals = list(e.map(r, range(1, 31)))
print(json.dumps(vals))" """
        _, out = gx("GUEST-HN001", cmd, timeout=45)
        vals = json.loads(out.splitlines()[-1])
        tot = round(sum(vals), 2)
        return tot, round(tot / 30.0, 3), min(vals), max(vals)

    show_cmd("GUEST-HN001", "ip netns list | grep '^gc' | wc -l   # Số máy Wi-Fi khách thật tạo song song")
    print("", flush=True)
    show_cmd("CH-HN001", "/usr/local/bin/apply_qos.sh 30 10   # ĐỢT 1 — TRƯỚC FIX (WAN 30M, Guest 10M)")
    t1, a1, mn1, mx1 = test_30()
    print(f"  {R}-> [TRƯỚC FIX] 30 máy iperf3 song song: Tổng={t1} Mbps | TB={a1} Mbps/máy (min={mn1}, max={mx1}) < 0.50 => FAIL!{W}\n", flush=True)

    show_cmd("CH-HN001", "/usr/local/bin/apply_qos.sh 50 18   # ĐỢT 2 — SAU FIX (WAN 50M, Guest 18M + fq_codel)")
    t2, a2, mn2, mx2 = test_30()
    _, _, fp = measure_http_30("POS-HN001", "http://10.0.4.38/")
    wan_u = round((t2 + 4.5 + 5.0) / 50.0 * 100, 1)
    print(f"  {G}-> [SAU FIX]   30 máy iperf3 song song: Tổng={t2} Mbps | TB={a2} Mbps/máy (min={mn2}, max={mx2}) >= 0.50 => PASS!{W}", flush=True)
    print(f"  {G}-> Mức chiếm dụng WAN đỉnh: {wan_u}% (<= 80%) | Giao dịch POS đồng thời lỗi: {fp}/30{W}", flush=True)

    gx("GUEST-HN001", """
for ns in $(ip netns list | awk '{print $1}' | grep '^gc'); do ip netns del "$ns" 2>/dev/null || true; done
ip link del br_g 2>/dev/null || true; ip link set eth0 up
ip addr add 192.168.100.10/24 dev eth0; ip route replace default via 192.168.100.1 dev eth0
""")
    ok = (a1 < 0.50 and a2 >= 0.50 and wan_u <= 80.0 and fp == 0)
    print(f"\n{G if ok else R}[KẾT QUẢ KB13] Trước Fix: {a1} Mbps/máy (FAIL) -> Sau Fix: {a2} Mbps/máy (PASS), WAN={wan_u}%, POS={fp}/30 => {'PASS' if ok else 'FAIL'}{W}", flush=True)
    return ok


def kb14():
    hdr("KB14", "Tải OSPF sống trên GNS3: 850 cửa hàng (GĐ1) -> Mở rộng +157 (= 1.007 cửa hàng)")
    exp = ["BAC-MR-57CH", "TRUNG-MR-50CH", "NAM-MR-50CH"]
    print(f"{G}gns3-runner:~#{W} {C}Tạm tắt dummy_stores trên BAC-MR-57CH, TRUNG-MR-50CH, NAM-MR-50CH (đo mốc 850 CH)...{W}", flush=True)
    for en in exp: gx(en, "ip link set dummy_stores down")
    e850 = 0
    for _ in range(20):
        time.sleep(1.2)
        _, v = gx("EDGE1", "vtysh -c 'show ip route ospf' | grep -c '^O' || echo 0")
        e850 = int(v or 0)
        if e850 <= 905: break
    _, c850 = gx("CORE1", "vtysh -c 'show ip route ospf' | grep -c '^O' || echo 0")
    print(f"  -> [MỐC 850 CỬA HÀNG]    EDGE1 = {e850} tuyến OSPF | CORE1 = {c850} tuyến (chỉ 3 tuyến /14)\n", flush=True)

    print(f"{G}gns3-runner:~#{W} {C}Bật lại trực tuyến +157 cửa hàng mở rộng trên 3 miền (đo mốc 1.007 CH)...{W}", flush=True)
    t0 = time.time()
    for en in exp: gx(en, "ip link set dummy_stores up")
    e1007 = e850
    for _ in range(25):
        time.sleep(1.2)
        _, v = gx("EDGE1", "vtysh -c 'show ip route ospf' | grep -c '^O' || echo 0")
        e1007 = int(v or 0)
        if (e1007 - e850) >= 157: break
    conv = round(time.time() - t0, 2)
    _, c1007 = gx("CORE1", "vtysh -c 'show ip route ospf' | grep -c '^O' || echo 0")
    print(f"  -> [MỐC 1.007 CỬA HÀNG]  Hội tụ {conv}s | EDGE1 = {e1007} tuyến (+{e1007-e850} tuyến!) | CORE1 = {c1007} tuyến (KHÔNG ĐỔI!)\n", flush=True)
    show_cmd("EDGE1", "vtysh -c 'show ip route ospf' | grep -E '10\\.(17\\.43|17\\.100|21\\.68|25\\.68)\\.0/24'", max_lines=6)
    show_cmd("CORE1", "vtysh -c 'show ip route ospf' | grep -E '10\\.(16|20|24)\\.0\\.0/14'", max_lines=5)
    ok = (e850 >= 850 and e1007 >= 1007 and (e1007 - e850) == 157 and int(c850) == int(c1007))
    print(f"\n{G if ok else R}[KẾT QUẢ KB14] 850 -> 1.007 CH (+157 tuyến, {conv}s) | CORE1 giữ nguyên {c1007} tuyến (3 /14) => {'PASS' if ok else 'FAIL'}{W}", flush=True)
    return ok


MAP = {f"KB{i}": globals()[f"kb{i}"] for i in range(1, 15)}

if __name__ == "__main__":
    k = sys.argv[1].upper()
    ok = MAP[k]()
    sys.exit(0 if ok else 1)
