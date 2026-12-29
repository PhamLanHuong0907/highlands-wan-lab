#!/usr/bin/env python3
"""
100% GNS3-NATIVE SCENARIO RUNNER (KB1 -> KB14)
Executes EVERY SINGLE SCENARIO directly against the 35 LIVE nodes running inside
GNS3 3.1.0a8 project 'Highlands-Coffee-850-to-1007-LIVE' (http://127.0.0.1:3080/v3)!
Exit code 0 = PASS, 1 = FAIL.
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


def connect_gns3():
    tok = json.loads(urllib.request.urlopen(urllib.request.Request(
        f"{API}/access/users/authenticate",
        data=b'{"username":"admin","password":"admin"}',
        headers={"Content-Type": "application/json"},
    )).read())["access_token"]
    h = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
    projs = json.loads(urllib.request.urlopen(urllib.request.Request(f"{API}/projects", headers=h)).read())
    pid = [p["project_id"] for p in projs if p["name"] == PROJECT][0]
    ns = json.loads(urllib.request.urlopen(urllib.request.Request(f"{API}/projects/{pid}/nodes", headers=h)).read())
    cm = {n["name"]: n["properties"].get("container_id") for n in ns if n["node_type"] == "docker"}
    return pid, h, cm


PID, HDRS, CM = connect_gns3()


def gx(node: str, cmd: str, timeout: int = 35):
    cid = CM[node]
    try:
        res = subprocess.run(["docker", "exec", cid, "bash", "-c", cmd], capture_output=True, text=True, timeout=timeout)
        return res.returncode, (res.stdout + ("\n" + res.stderr if res.stderr else "")).strip()
    except subprocess.TimeoutExpired:
        return 124, "TIMEOUT"


def gping(node: str, target: str, count: int = 4):
    rc, out = gx(node, f"ping -c {count} -W 2 {target}")
    m = re.search(r"(\d+) packets transmitted, (\d+) received", out)
    rx = int(m.group(2)) if m else 0
    m_rtt = re.search(r"rtt min/avg/max/mdev = [\d.]+/([\d.]+)/", out)
    rtt = float(m_rtt.group(1)) if m_rtt else None
    return rx > 0, rx, count, rtt


def ghttp(node: str, url: str):
    rc, out = gx(node, f"curl -s -m 4 -o /dev/null -w '%{{http_code}}' {url}")
    code = out.strip()
    return (rc == 0 and code == "200"), f"HTTP {code or 'ERR'}"


def wait_recover(node: str, target: str, max_wait: int = 45):
    t0 = time.time()
    while time.time() - t0 < max_wait:
        rc, _ = gx(node, f"ping -c 1 -W 1 {target}", timeout=5)
        if rc == 0:
            return round(time.time() - t0, 2)
        time.sleep(0.5)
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


def run_iperf(node: str, srv: str, port: int = 5201, dur: int = 6, rev: bool = False, bw: str = None):
    fl = f"-c {srv} -p {port} -t {dur} -J"
    if rev: fl += " -R"
    if bw: fl += f" -b {bw}"
    _, out = gx(node, f"iperf3 {fl}", timeout=dur + 15)
    try:
        j = json.loads(out)
        bps = j["end"].get("sum_received", j["end"].get("sum_sent", {})).get("bits_per_second", 0)
        return round(bps / 1e6, 2)
    except Exception:
        return 0.0


def kb1():
    print("[GNS3] KB1: Kiểm tra LAN cửa hàng CH-HN001 & khả năng chịu đứt cáp WAN...", flush=True)
    ok1, rx1, _, _ = gping("POS-HN001", "10.16.0.18", 4)
    print(f"  (a) POS-HN001 -> KDS1-HN001 (10.16.0.18): {rx1}/4", flush=True)
    print("  (b) Ngắt cổng WAN (eth0) của CH-HN001 trên GNS3...", flush=True)
    gx("CH-HN001", "ip link set eth0 down")
    time.sleep(2)
    ok_lan, rx_lan, _, _ = gping("POS-HN001", "10.16.0.18", 4)
    ok_wan_down, rx_wd, _, _ = gping("POS-HN001", "10.0.4.38", 2)
    print(f"      Khi đứt WAN: POS->KDS={rx_lan}/4 (LAN vẫn chạy!) | POS->Server3={rx_wd}/2 (WAN gián đoạn)", flush=True)
    print("  (c) Bật lại cổng WAN (eth0) của CH-HN001...", flush=True)
    gx("CH-HN001", "ip link set eth0 up; ip route replace default via 192.0.2.2 dev eth0; swanctl --initiate --child gre-edge1 --timeout 4 >/dev/null 2>&1 || true")
    rec = wait_recover("POS-HN001", "10.0.4.38", 40)
    ok_up, rx_up, _, _ = gping("POS-HN001", "10.0.4.38", 4)
    print(f"      Phục hồi WAN sau {rec}s (<= 60s) | POS->Server3={rx_up}/4", flush=True)
    ok = (rx1 == 4 and rx_lan == 4 and not ok_wan_down and ok_up and rec <= 60)
    print(f"KB1 (GNS3) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def kb2():
    print("[GNS3] KB2: Kiểm tra GRE over IPsec AES-256 & POS -> Server 3 trên cả 3 miền...", flush=True)
    all_ok = True
    for rtr, pos in [("CH-HN001", "POS-HN001"), ("CH-DN001", "POS-DN001"), ("CH-HCM001", "POS-HCM001")]:
        _, x_b = gx(rtr, "ip -s xfrm state | grep packets || true")
        _, sas = gx(rtr, "swanctl --list-sas | grep -E 'ESTABLISHED|ESP:' || true")
        okp, rx, _, rtt = gping(pos, "10.0.4.38", 20)
        okh, hs = ghttp(pos, "http://10.0.4.38/")
        _, x_a = gx(rtr, "ip -s xfrm state | grep packets || true")
        pb = sum(int(x) for x in re.findall(r"(\d+)\(packets\)", x_b))
        pa = sum(int(x) for x in re.findall(r"(\d+)\(packets\)", x_a))
        aes = "AES_CBC-256" in sas
        st_ok = (rx == 20 and okh and aes and (pa - pb) > 0)
        if not st_ok: all_ok = False
        print(f"  {rtr}: Ping={rx}/20 ({rtt}ms) | {hs} | ESP AES-256={aes} | XFRM +{pa-pb} pkts => {'PASS' if st_ok else 'FAIL'}", flush=True)
    print(f"KB2 (GNS3) => {'PASS' if all_ok else 'FAIL'}", flush=True)
    return all_ok


def kb3():
    print("[GNS3] KB3: Kiểm tra OSPF hội tụ FULL (gồm Tunnel901–903) & Tổng hợp tuyến /14...", flush=True)
    _, e1_nb = gx("EDGE1", "vtysh -c 'show ip ospf neighbor'")
    _, c1_rt = gx("CORE1", "vtysh -c 'show ip route ospf'")
    _, hn_rt = gx("CH-HN001", "vtysh -c 'show ip route ospf'")
    full_cnt = e1_nb.count("Full/")
    has_t901 = all(t in e1_nb for t in ["tun901", "tun902", "tun903"])
    has_3sum = all(s in c1_rt for s in ["10.16.0.0/14", "10.20.0.0/14", "10.24.0.0/14"])
    no_leak  = ("10.16.1.0/24" not in c1_rt and "192.168.100.0/24" not in c1_rt)
    has_hq16 = ("10.0.0.0/16" in hn_rt)
    print(f"  EDGE1 OSPF Neighbors FULL: {full_cnt} | Tunnel901–903 FULL: {has_t901}", flush=True)
    print(f"  CORE1 có đủ 3 tuyến /14: {has_3sum} | Không lọt /24 hay mạng khách: {no_leak}", flush=True)
    print(f"  CH-HN001 nhận tuyến tổng hợp HQ 10.0.0.0/16: {has_hq16}", flush=True)
    ok = all([full_cnt >= 12, has_t901, has_3sum, no_leak, has_hq16])
    print(f"KB3 (GNS3) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def kb4():
    print("[GNS3] KB4: Local Breakout NAT (SAAS) vs VPN giữ nguyên IP gốc (Server 3)...", flush=True)
    _, tr_s = gx("LAPTOP-HN001", "traceroute -n -w 2 -q 1 192.0.2.130")
    _, tr_3 = gx("LAPTOP-HN001", "traceroute -n -w 2 -q 1 10.0.4.38")
    oks, hs = ghttp("LAPTOP-HN001", "http://192.0.2.130/")
    ok3, h3 = ghttp("LAPTOP-HN001", "http://10.0.4.38/")
    _, s_log = gx("SAAS", "tail -n 3 /var/log/saas.log")
    _, r_log = gx("SERVER3", "tail -n 3 /var/log/s3.log")
    print(f"  LAPTOP->SAAS: {hs} | qua ISP 192.0.2.2={'192.0.2.2' in tr_s} | SAAS thấy NAT 192.0.2.1={'192.0.2.1' in s_log}", flush=True)
    print(f"  LAPTOP->Server3: {h3} | qua VPN 10.250.0.1={'10.250.0.1' in tr_3} | Server3 thấy IP gốc 10.16.0.50={'10.16.0.50' in r_log}", flush=True)
    ok = all([oks, ok3, "192.0.2.2" in tr_s, "10.250.0.1" in tr_3, "192.0.2.1" in s_log, "10.16.0.50" in r_log])
    print(f"KB4 (GNS3) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def kb5():
    print("[GNS3] KB5: Hỏng EDGE1, ISP1 (chiều về Tunnel901), EDGE2...", flush=True)
    # (a) EDGE1 down -> failover to EDGE2
    print("  (a) Ngắt toàn bộ kết nối EDGE1 trên GNS3...", flush=True)
    gx("EDGE1", "ip link set eth0 down; ip link set eth1 down; ip link set eth2 down; ip link set eth3 down")
    rec_a = wait_recover("POS-HN001", "10.0.4.38", 45)
    _, tr_a = gx("POS-HN001", "traceroute -n -w 2 -q 1 -m 6 10.0.4.38")
    ok_a = (rec_a <= 60 and "10.251.0.1" in tr_a)
    print(f"      -> Chuyển sang EDGE2 (10.251.0.1) sau {rec_a}s => {'PASS' if ok_a else 'FAIL'}", flush=True)
    gx("EDGE1", "ip link set eth0 up; ip link set eth1 up; ip link set eth2 up; ip link set eth3 up; ip route replace default via 203.0.113.2 dev eth3")
    time.sleep(8)

    # (b) ISP1 down (EDGE1 still alive!) -> return via EDGE1 -> tun901 -> EDGE2!
    print("  (b) Ngắt ISP1 (EDGE1 vẫn chạy) -> kiểm tra chiều về qua Tunnel901...", flush=True)
    _, t_b = gx("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    gx("EDGE1", "ip link set eth3 down")
    t0_b = time.time()
    e1_rt = ""
    while time.time() - t0_b < 25:
        _, e1_rt = gx("EDGE1", "vtysh -c 'show ip route 10.16.0.2'")
        if "tun901" in e1_rt:
            break
        time.sleep(1)
    rec_b = round(time.time() - t0_b, 2)
    ok_pb, rx_pb, _, _ = gping("POS-HN001", "10.0.4.38", 5)
    _, t_a = gx("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    delta = int(t_a or 0) - int(t_b or 0)
    ok_b = (rec_b <= 60 and "tun901" in e1_rt and delta > 0 and rx_pb >= 4)
    print(f"      -> Hội tụ tun901 sau {rec_b}s | POS->Server3={rx_pb}/5 | EDGE1 route qua tun901={'tun901' in e1_rt} | tun901 TX=+{delta} pkts => {'PASS' if ok_b else 'FAIL'}", flush=True)
    gx("EDGE1", "ip link set eth3 up; ip route replace default via 203.0.113.2 dev eth3")
    time.sleep(10)

    # (c/d) EDGE2 down -> HQ Internet switches to EDGE1!
    print("  (c/d) Tắt kết nối EDGE2 -> kiểm tra PC-NV1 ra SAAS chuyển sang EDGE1...", flush=True)
    gx("EDGE2", "ip link set eth0 down; ip link set eth1 down; ip link set eth2 down; ip link set eth3 down")
    rec_d = wait_recover("PC-NV1", "192.0.2.130", 45)
    _, tr_d = gx("PC-NV1", "traceroute -n -w 2 -q 1 -m 6 192.0.2.130")
    ok_d = (rec_d <= 60 and "203.0.113.2" in tr_d)
    print(f"      -> HQ Internet chuyển sang EDGE1 (203.0.113.2) sau {rec_d}s => {'PASS' if ok_d else 'FAIL'}", flush=True)
    gx("EDGE2", "ip link set eth0 up; ip link set eth1 up; ip link set eth2 up; ip link set eth3 up; ip route replace default via 198.51.100.2 dev eth3")
    time.sleep(8)
    ok = ok_a and ok_b and ok_d
    print(f"KB5 (GNS3) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def kb6():
    print("[GNS3] KB6: Hỏng đơn lẻ Tunnel0 tại CH-HN001 -> chuyển sang Tunnel1 & Tun901...", flush=True)
    _, t_b = gx("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    gx("CH-HN001", "ip link set tun0 down")
    rec = wait_recover("POS-HN001", "10.0.4.38", 45)
    _, tr = gx("POS-HN001", "traceroute -n -w 2 -q 1 -m 5 10.0.4.38")
    _, e1_rt = gx("EDGE1", "vtysh -c 'show ip route 10.16.0.2'")
    ok_dn, rdn, _, _ = gping("POS-DN001", "10.0.4.38", 5)
    ok_hcm, rhcm, _, _ = gping("POS-HCM001", "10.0.4.38", 5)
    _, t_a = gx("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    delta = int(t_a or 0) - int(t_b or 0)
    gx("CH-HN001", "ip link set tun0 up")
    time.sleep(6)
    ok = (rec <= 60 and "10.251.0.1" in tr and "tun901" in e1_rt and delta > 0 and rdn == 5 and rhcm == 5)
    print(f"  Phục hồi {rec}s qua 10.251.0.1 | EDGE1->tun901 (+{delta} pkts) | DN001={rdn}/5, HCM001={rhcm}/5", flush=True)
    print(f"KB6 (GNS3) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def kb7():
    print("[GNS3] KB7: LAN Trụ sở & Dự phòng định tuyến Core/Distribution...", flush=True)
    ok1, rx1, _, _ = gping("PC-NV1", "10.0.4.38", 4)
    print(f"  (a) PC-NV1 -> Server 3 bình thường: {rx1}/4", flush=True)
    print("  (b) Ngắt uplink CORE1 <-> DIST1 -> kiểm tra chuyển hướng sang CORE2...", flush=True)
    gx("DIST1", "ip link set eth0 down")
    rec = wait_recover("PC-NV1", "10.0.4.38", 40)
    ok2, rx2, _, _ = gping("PC-NV1", "10.0.4.38", 4)
    gx("DIST1", "ip link set eth0 up")
    time.sleep(5)
    print(f"      -> Phục hồi qua CORE2 sau {rec}s | PC-NV1->Server3={rx2}/4", flush=True)
    ok = (rx1 == 4 and rx2 == 4 and rec <= 60)
    print(f"KB7 (GNS3) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def kb8():
    print("[GNS3] KB8: Ma trận phân quyền bảo mật & Bộ đếm ACL (gồm Tunnel ACL & WAN FW)...", flush=True)
    tests = [
        ("KB8.1",  "ALLOW", "GUEST-HN001 -> SAAS",    lambda: ghttp("GUEST-HN001", "http://192.0.2.130/")),
        ("KB8.2",  "ALLOW", "POS-HN001 -> Server 3",  lambda: ghttp("POS-HN001", "http://10.0.4.38/")),
        ("KB8.3",  "ALLOW", "POS-HN001 -> KDS1",      lambda: (gping("POS-HN001", "10.16.0.18", 3)[0], "ping")),
        ("KB8.4",  "ALLOW", "LAPTOP-HN001 -> SAAS",   lambda: ghttp("LAPTOP-HN001", "http://192.0.2.130/")),
        ("KB8.6",  "ALLOW", "PC-NV1 -> DNS/FTP/HTTP", lambda: (ghttp("PC-NV1", "http://10.0.4.38/")[0] and "10.0.4.38" in gx("PC-NV1", "dig +short @10.0.4.36 server3.chuoicaphe.lab")[1], "DNS+HTTP")),
        ("KB8.7",  "ALLOW", "GUEST-TS -> SAAS",       lambda: ghttp("GUEST-TS", "http://192.0.2.130/")),
        ("KB8.8",  "DENY",  "GUEST-HN001 -> POS",     lambda: (gping("GUEST-HN001", "10.16.0.2", 2)[0], "ping")),
        ("KB8.9",  "DENY",  "GUEST-HN001 -> KDS1",    lambda: (gping("GUEST-HN001", "10.16.0.18", 2)[0], "ping")),
        ("KB8.12", "DENY",  "GUEST-HN001 -> Server3", lambda: ghttp("GUEST-HN001", "http://10.0.4.38/")),
        ("KB8.13", "DENY",  "POS-HN001 -> SAAS",      lambda: ghttp("POS-HN001", "http://192.0.2.130/")),
        ("KB8.14", "DENY",  "KDS1-HN001 -> SAAS",     lambda: (gping("KDS1-HN001", "192.0.2.130", 2)[0], "ping")),
        ("KB8.17", "DENY",  "LAPTOP-HN001 -> POS",    lambda: (gping("LAPTOP-HN001", "10.16.0.2", 2)[0], "ping")),
        ("KB8.20", "DENY",  "GUEST-TS -> Server 3",   lambda: ghttp("GUEST-TS", "http://10.0.4.38/")),
        ("KB8.21", "DENY",  "POS-HN001 -> POS-DN001", lambda: (gping("POS-HN001", "10.20.0.2", 2)[0], "ping")),
        ("KB8.22", "DENY",  "Router CH-HN001 -> 10.20.0.1 (Tunnel ACL EDGE1)", lambda: (gping("CH-HN001", "10.20.0.1", 3)[0], "Tunnel ACL")),
        ("KB8.23", "DENY",  "SAAS -> Public IP EDGE1/EDGE2/CH-HN001", lambda: (any(gping("SAAS", ip, 2)[0] for ip in ["203.0.113.1", "198.51.100.1", "192.0.2.1"]), "WAN FW")),
    ]
    passed = 0
    for fid, pol, desc, fn in tests:
        conn, det = fn()
        ok = conn if pol == "ALLOW" else (not conn)
        if ok: passed += 1
        print(f"  {fid:<6} [{pol:<5}] {desc:<46} => {'PASS' if ok else 'FAIL'}", flush=True)
    _, acl_out = gx("EDGE1", "nft list table inet edge_fw | grep ACL_CHAN_LIEN_CUA_HANG")
    print(f"  Bộ đếm ACL EDGE1 Tunnel: {acl_out.strip()}", flush=True)
    ok_all = (passed == len(tests))
    print(f"KB8 (GNS3) => {'PASS' if ok_all else 'FAIL'} ({passed}/{len(tests)})", flush=True)
    return ok_all


def kb9():
    print("[GNS3] KB9: Kiểm soát quyền quản trị SSH (Chỉ PC-IT được SSH; chặn Telnet/HTTP)...", flush=True)
    rc1, o1 = gx("PC-IT", "python3 -c \"import socket; s=socket.create_connection(('10.16.0.1',22),3); print(s.recv(40).decode().strip()); s.close()\"")
    rc2, _  = gx("PC-NV1", "nc -z -w 2 10.16.0.1 22")
    rc3, _  = gx("GUEST-TS", "nc -z -w 2 10.16.0.1 22")
    rc4, _  = gx("PC-IT", "nc -z -w 2 10.16.0.1 23")
    rc5, _  = gx("PC-IT", "nc -z -w 2 10.16.0.1 80")
    ok = (rc1 == 0 and "SSH-2.0" in o1 and rc2 != 0 and rc3 != 0 and rc4 != 0 and rc5 != 0)
    print(f"  PC-IT SSH -> CH-HN001: {'OK ('+o1+')' if rc1==0 else 'FAIL'} | PC-NV1/Guest/Telnet/HTTP bị chặn: {rc2!=0 and rc3!=0 and rc4!=0 and rc5!=0}", flush=True)
    print(f"KB9 (GNS3) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def kb10():
    print("[GNS3] KB10: Giám sát tập trung NTP (Server 1), Syslog (Server 4), SNMP+ACL (5/5 Router)...", flush=True)
    gx("CH-HN001", "chronyc burst 2/4 >/dev/null 2>&1 || true")
    time.sleep(2)
    _, ntp = gx("CH-HN001", "chronyc sources | tail -n 2")
    ntp_ok = "10.0.4.36" in ntp

    gx("SERVER4", "truncate -s 0 /var/log/network/syslog.log")
    for st in ["CH-HN001", "CH-DN001"]:
        gx(st, f"ip link set tun0 down; sleep 2; logger -p local7.warning '{st} Tunnel0 DOWN'")
        gx(st, f"ip link set tun0 up; sleep 2; logger -p local7.notice '{st} Tunnel0 UP'")
    time.sleep(2)
    _, slog = gx("SERVER4", "cat /var/log/network/syslog.log")
    sys_cnt = sum(1 for k in ["CH-HN001 Tunnel0 DOWN", "CH-HN001 Tunnel0 UP", "CH-DN001 Tunnel0 DOWN", "CH-DN001 Tunnel0 UP"] if k in slog)

    snmp_ok = 0
    for nm, ip in [("EDGE1", "10.0.255.22"), ("EDGE2", "10.0.255.26"), ("CH-HN001", "10.16.0.1"), ("CH-DN001", "10.20.0.1"), ("CH-HCM001", "10.24.0.1")]:
        rc, o = gx("SERVER4", f"snmpget -v2c -c LabRO-QTM -t 2 -r 1 {ip} 1.3.6.1.2.1.1.5.0")
        if rc == 0 and nm in o: snmp_ok += 1
    rc_un, _ = gx("PC-NV1", "snmpget -v2c -c LabRO-QTM -t 2 -r 1 10.0.255.22 1.3.6.1.2.1.1.5.0")
    acl_ok = (rc_un != 0)
    print(f"  NTP đồng bộ Server 1: {ntp_ok} | Syslog: {sys_cnt}/4 sự kiện | SNMP: {snmp_ok}/5 router | Chặn SNMP trái phép: {acl_ok}", flush=True)
    ok = (ntp_ok and sys_cnt == 4 and snmp_ok == 5 and acl_ok)
    print(f"KB10 (GNS3) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def kb11():
    print("[GNS3] KB11: Mở rộng sống cụm CH-HN300 (BAC-MR-57CH: 10.17.43.0/24)...", flush=True)
    _, e1_sas = gx("EDGE1", "swanctl --list-sas")
    _, e2_sas = gx("EDGE2", "swanctl --list-sas")
    peers = ["hn001", "dn001", "hcm001", "hn300"]
    c1 = sum(1 for p in peers if re.search(rf"^{p}:.*ESTABLISHED", e1_sas, re.M))
    c2 = sum(1 for p in peers if re.search(rf"^{p}:.*ESTABLISHED", e2_sas, re.M))
    _, core_rt = gx("CORE1", "vtysh -c 'show ip route ospf'")
    sum_ok = all(s in core_rt for s in ["10.16.0.0/14", "10.20.0.0/14", "10.24.0.0/14"]) and "10.17.43.0/24" not in core_rt
    ok_p, rx_p, _, _ = gping("BAC-MR-57CH", "10.0.4.38", 4)
    print(f"  BAC-MR-57CH (CH-HN300) -> Server 3: {rx_p}/4 | IPsec VPNs: EDGE1={c1}/4 + EDGE2={c2}/4 = {c1+c2}/8 | CORE1 giữ 3 /14: {sum_ok}", flush=True)
    ok = (rx_p == 4 and (c1 + c2) == 8 and sum_ok)
    print(f"KB11 (GNS3) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def kb12():
    print("[GNS3] KB12: Chịu tải & QoS TH-A -> TH-E trên CH-HN001 (WAN 30M, Guest Cap 10M)...", flush=True)
    gx("CH-HN001", "/usr/local/bin/apply_qos.sh 30 9.8")
    erp_b_avg, erp_b_p95, f_b = measure_http_30("LAPTOP-HN001", "http://192.0.2.130/")
    g_res = {}
    t = threading.Thread(target=lambda: g_res.update(m=run_iperf("GUEST-HN001", "192.0.2.130", 5202, 8)))
    t.start(); time.sleep(1.5)
    erp_e_avg, erp_e_p95, f_e = measure_http_30("LAPTOP-HN001", "http://192.0.2.130/")
    pos_avg, pos_p95, f_pos = measure_http_30("POS-HN001", "http://10.0.4.38/")
    t.join()
    gm = g_res.get("m", 0)
    print(f"  Guest Wi-Fi bị ghìm: {gm} Mbps (<= 10 Mbps) | ERP RTT: {erp_e_avg}ms (<150ms) | POS P95: {pos_p95}ms | POS lỗi: {f_pos}/30", flush=True)
    ok = (0.5 < gm <= 10.5 and erp_e_avg < 150 and f_pos == 0)
    print(f"KB12 (GNS3) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def kb13():
    print("[GNS3] KB13: 30 thiết bị Wi-Fi khách thật trên GNS3 (Trước Fix 10M vs Sau Fix 18M / WAN 50M)...", flush=True)
    # Create 30 guest client namespaces inside GUEST-HN001 bridged to SW-HN001 -> CH-HN001!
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
    p = subprocess.run(['ip','netns','exec',f'gc{i}','iperf3','-c','192.0.2.130','-p',str(5201+i),'-t','7','-R','-J'], capture_output=True, text=True, timeout=22)
    try: return round(json.loads(p.stdout)['end']['sum_received']['bits_per_second']/1e6, 3)
    except Exception: return 0.0
with ThreadPoolExecutor(max_workers=30) as e: vals = list(e.map(r, range(1, 31)))
print(json.dumps(vals))" """
        _, out = gx("GUEST-HN001", cmd, timeout=45)
        vals = json.loads(out.splitlines()[-1])
        tot = round(sum(vals), 2)
        avg = round(tot / 30.0, 3)
        return tot, avg

    # Phase 1: Before Fix (10 Mbps cap on 30 Mbps WAN)
    gx("CH-HN001", "/usr/local/bin/apply_qos.sh 30 10")
    t1, a1 = test_30()
    print(f"  [TRƯỚC FIX - 10M / WAN 30M] 30 máy đồng thời: Tổng={t1} Mbps | TB={a1} Mbps/máy (< 0.50 -> FAIL!)", flush=True)

    # Phase 2: After Fix (18 Mbps cap + fq_codel on 50 Mbps WAN)
    gx("CH-HN001", "/usr/local/bin/apply_qos.sh 50 18")
    t2, a2 = test_30()
    _, _, f_pos = measure_http_30("POS-HN001", "http://10.0.4.38/")
    wan_u = round((t2 + 4.5 + 5.0) / 50.0 * 100, 1)
    print(f"  [SAU FIX - 18M + fq_codel / WAN 50M] 30 máy đồng thời: Tổng={t2} Mbps | TB={a2} Mbps/máy (>= 0.50) | WAN={wan_u}% | POS lỗi={f_pos}/30", flush=True)

    # Restore GUEST-HN001 normal IP
    gx("GUEST-HN001", """
for ns in $(ip netns list | awk '{print $1}' | grep '^gc'); do ip netns del "$ns" 2>/dev/null || true; done
ip link del br_g 2>/dev/null || true; ip link set eth0 up
ip addr add 192.168.100.10/24 dev eth0; ip route replace default via 192.168.100.1 dev eth0
""")
    ok = (a1 < 0.50 and a2 >= 0.50 and wan_u <= 80.0 and f_pos == 0)
    print(f"KB13 (GNS3) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def kb14():
    print("[GNS3] KB14: Quy mô OSPF 850 cửa hàng (GĐ1) -> Mở rộng trực tuyến +157 CH (= 1.007 CH)...", flush=True)
    exp_nodes = ["BAC-MR-57CH", "TRUNG-MR-50CH", "NAM-MR-50CH"]
    print("  [GĐ1: 850 CỬA HÀNG] Tạm ngắt 3 cụm mở rộng (+157 CH) để đo mốc 850 cửa hàng ban đầu...", flush=True)
    for en in exp_nodes:
        gx(en, "ip link set dummy_stores down")
    e1_850 = 0
    for _ in range(20):
        time.sleep(1.5)
        _, v = gx("EDGE1", "vtysh -c 'show ip route ospf' | grep -c '^O' || echo 0")
        e1_850 = int(v or 0)
        if e1_850 <= 905:
            break
    _, c1_850 = gx("CORE1", "vtysh -c 'show ip route ospf' | grep -c '^O' || echo 0")
    print(f"      -> Mốc 850 CH: EDGE1={e1_850} routes | CORE1={c1_850} routes (chỉ 3 tuyến /14!)", flush=True)

    print("  [GĐ2: MỞ RỘNG +157 -> 1.007 CỬA HÀNG] Bật lại trực tuyến 3 cụm mở rộng trên GNS3...", flush=True)
    t0 = time.time()
    for en in exp_nodes:
        gx(en, "ip link set dummy_stores up")
    e1_1007 = e1_850
    for _ in range(25):
        time.sleep(1.5)
        _, v = gx("EDGE1", "vtysh -c 'show ip route ospf' | grep -c '^O' || echo 0")
        e1_1007 = int(v or 0)
        if (e1_1007 - e1_850) >= 157:
            break
    conv = round(time.time() - t0, 2)
    _, c1_1007 = gx("CORE1", "vtysh -c 'show ip route ospf' | grep -c '^O' || echo 0")
    _, c1_sum = gx("CORE1", "vtysh -c 'show ip route ospf' | grep -E '10\\.(16|20|24)\\.0\\.0/14'")
    print(f"      -> Mốc 1.007 CH (hội tụ {conv}s): EDGE1={e1_1007} routes (+{e1_1007-e1_850} tuyến mở rộng!) | CORE1={c1_1007} routes (KHÔNG ĐỔI!)", flush=True)
    print(f"      -> 3 tuyến tổng hợp tại CORE1:\n{c1_sum}", flush=True)
    ok = (e1_850 >= 850 and e1_1007 >= 1007 and (e1_1007 - e1_850) == 157 and int(c1_850) == int(c1_1007))
    print(f"KB14 (GNS3 850 -> 1.007 CH) => {'PASS' if ok else 'FAIL'}", flush=True)
    return ok


MAP = {
    "KB1": kb1, "KB2": kb2, "KB3": kb3, "KB4": kb4, "KB5": kb5, "KB6": kb6, "KB7": kb7,
    "KB8": kb8, "KB9": kb9, "KB10": kb10, "KB11": kb11, "KB12": kb12, "KB13": kb13, "KB14": kb14,
}


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].upper() not in MAP:
        print("Usage: run_single_kb.py <KB1..KB14>")
        sys.exit(2)
    ok = MAP[sys.argv[1].upper()]()
    sys.exit(0 if ok else 1)
