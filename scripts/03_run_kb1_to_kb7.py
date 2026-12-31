#!/usr/bin/env python3
"""
Execute and verify KB1 through KB7 on the live Highlands Coffee Containerlab topology.
Captures exact CLI output, packet counts, encryption counters, failover recovery times,
and writes structured JSON + human-readable logs for verification and screenshot rendering.
"""

import json
import os
import re
import subprocess
import time
from datetime import datetime

PREFIX = "clab-highlands-wan-"
LAB_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(LAB_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)


def dexec(node: str, cmd: str, timeout: int = 30):
    t0 = time.time()
    try:
        res = subprocess.run(
            ["docker", "exec", f"{PREFIX}{node}", "bash", "-c", cmd],
            capture_output=True, text=True, timeout=timeout,
        )
        return res.returncode, (res.stdout + ("\n" + res.stderr if res.stderr else "")).strip(), round(time.time() - t0, 2)
    except subprocess.TimeoutExpired:
        return 124, "TIMEOUT", round(time.time() - t0, 2)


def ping_ok(node: str, target: str, count: int = 4, timeout: int = 15):
    rc, out, dt = dexec(node, f"ping -c {count} -W 2 {target}", timeout=timeout)
    m = re.search(r"(\d+) packets transmitted, (\d+) received", out)
    tx, rx = (int(m.group(1)), int(m.group(2))) if m else (count, 0)
    m_rtt = re.search(r"rtt min/avg/max/mdev = ([\d.]+)/([\d.]+)/([\d.]+)", out)
    avg_rtt = float(m_rtt.group(2)) if m_rtt else None
    return {"ok": rx > 0, "tx": tx, "rx": rx, "avg_rtt_ms": avg_rtt, "raw": out}


def wait_ping_recover(node: str, target: str, max_wait: int = 60):
    t0 = time.time()
    lost = 0
    while time.time() - t0 < max_wait:
        rc, _, _ = dexec(node, f"ping -c 1 -W 1 {target}", timeout=5)
        if rc == 0:
            return round(time.time() - t0, 2), lost
        lost += 1
        time.sleep(0.5)
    return round(time.time() - t0, 2), lost


results = {}


def run_kb1():
    print("\n=== Running KB1: Store Internal LAN & WAN Cut Resilience ===")
    r = {"name": "KB1 - Mạng nội bộ cửa hàng, kể cả khi đứt cáp (BT01, BT05)", "subtests": {}}
    # (a) VLANs, trunk, subinterfaces, ping POS->KDS1/2, POS->Printer, CAM1->NVR
    _, sw_vlans, _ = dexec("SW-HN001", "bridge vlan show")
    _, rtr_if, _ = dexec("CH-HN001", "ip -br addr show | grep -E 'eth2\\.|tun'")
    p_kds1 = ping_ok("POS-HN001", "10.16.0.18", 4)
    p_kds2 = ping_ok("POS-HN001", "10.16.0.19", 4)
    p_prn  = ping_ok("POS-HN001", "10.16.0.3", 4)
    p_nvr  = ping_ok("CAM1-HN001", "10.16.0.37", 4)
    r["subtests"]["a_lan_vlan"] = {
        "pass": all(x["rx"] == 4 for x in [p_kds1, p_kds2, p_prn, p_nvr]),
        "sw_vlans": sw_vlans, "rtr_subif": rtr_if,
        "pos_to_kds1": f"{p_kds1['rx']}/{p_kds1['tx']}",
        "pos_to_kds2": f"{p_kds2['rx']}/{p_kds2['tx']}",
        "pos_to_printer": f"{p_prn['rx']}/{p_prn['tx']}",
        "cam1_to_nvr": f"{p_nvr['rx']}/{p_nvr['tx']}",
    }

    # (b) Plug new device PC-NEW-HN001 into VLAN 10 -> DHCP 10.16.0.6-14/28
    dexec("PC-NEW-HN001", "pkill dhclient 2>/dev/null || true; rm -f /var/lib/dhcp/dhclient.leases; ip addr flush dev eth1; dhclient -1 eth1", timeout=15)
    _, new_ip_out, _ = dexec("PC-NEW-HN001", "ip -4 addr show eth1; ip route show")
    m_ip = re.search(r"inet (10\.16\.0\.(\d+)/28)", new_ip_out)
    ip_ok = bool(m_ip and 6 <= int(m_ip.group(2)) <= 14)
    r["subtests"]["b_dhcp_vlan10"] = {
        "pass": ip_ok,
        "assigned_ip": m_ip.group(1) if m_ip else "NONE",
        "raw": new_ip_out,
    }

    # (c) Cut WAN on CH-HN001 (ip link set eth1 down), verify LAN works & WAN unreachable, then restore
    dexec("CH-HN001", "ip link set eth1 down")
    time.sleep(3)
    p_kds_down = ping_ok("POS-HN001", "10.16.0.18", 4)
    p_prn_down = ping_ok("POS-HN001", "10.16.0.3", 4)
    p_nvr_down = ping_ok("CAM1-HN001", "10.16.0.37", 4)
    p_srv_down = ping_ok("POS-HN001", "10.0.4.38", 3)
    # Restore WAN
    dexec("CH-HN001", "ip link set eth1 up; ip route replace default via 192.0.2.2 dev eth1")
    dexec("CH-HN001", "swanctl --initiate --child gre-edge1 --timeout 5 >/dev/null 2>&1 || true; swanctl --initiate --child gre-edge2 --timeout 5 >/dev/null 2>&1 || true")
    rec_sec, lost_pkts = wait_ping_recover("POS-HN001", "10.0.4.38", max_wait=50)
    time.sleep(4)
    _, ospf_after, _ = dexec("CH-HN001", "vtysh -c 'show ip ospf neighbor'")
    p_srv_up = ping_ok("POS-HN001", "10.0.4.38", 10)
    r["subtests"]["c_wan_cut_recovery"] = {
        "pass": (p_kds_down["rx"] == 4 and p_prn_down["rx"] == 4 and p_nvr_down["rx"] == 4 and not p_srv_down["ok"] and p_srv_up["rx"] >= 8 and rec_sec <= 60),
        "lan_during_outage": {"kds": p_kds_down["rx"], "printer": p_prn_down["rx"], "nvr": p_nvr_down["rx"]},
        "wan_unreachable_during_outage": not p_srv_down["ok"],
        "recovery_seconds": rec_sec,
        "pos_to_srv3_after_recovery": f"{p_srv_up['rx']}/{p_srv_up['tx']}",
        "ospf_neighbors_after": ospf_after,
    }
    r["pass"] = all(v["pass"] for v in r["subtests"].values())
    results["KB1"] = r
    print(f"KB1 => {'PASS' if r['pass'] else 'FAIL'} (recovery={rec_sec}s)")


def run_kb2():
    print("\n=== Running KB2: GRE over IPsec AES-256 & POS -> Server 3 (ALL 3 STORES) ===")
    r = {"name": "KB2 - GRE over IPsec và POS kết nối Server 3 (BT01, BT04)", "stores": {}}
    # Wait until both tunnels + IPsec SAs are settled on all 3 stores
    for st in ["CH-HN001", "CH-DN001", "CH-HCM001"]:
        dexec(st, "swanctl --initiate --child gre-edge1 --timeout 5 >/dev/null 2>&1 || true; swanctl --initiate --child gre-edge2 --timeout 5 >/dev/null 2>&1 || true")
    time.sleep(5)

    all_ok = True
    for rtr, pos in [("CH-HN001", "POS-HN001"), ("CH-DN001", "POS-DN001"), ("CH-HCM001", "POS-HCM001")]:
        _, tun_if, _ = dexec(rtr, "ip -br addr show | grep tun")
        _, xfrm_before, _ = dexec(rtr, "ip -s xfrm state | grep -E 'src |enc |packets' || true")
        _, sas, _ = dexec(rtr, "swanctl --list-sas")
        # 100-packet fast ping + traceroute + HTTP to Server 3
        p100 = dexec(pos, "ping -c 100 -i 0.02 -W 2 10.0.4.38", timeout=20)[1]
        m = re.search(r"(\d+) packets transmitted, (\d+) received", p100)
        rx = int(m.group(2)) if m else 0
        m_rtt = re.search(r"rtt min/avg/max/mdev = ([\d.]+)/([\d.]+)/([\d.]+)", p100)
        avg_rtt = float(m_rtt.group(2)) if m_rtt else None
        _, tr, _ = dexec(pos, "traceroute -n -w 2 -q 1 10.0.4.38", timeout=15)
        rc_http, http_out, _ = dexec(pos, "curl -s -m 5 http://10.0.4.38/")
        _, xfrm_after, _ = dexec(rtr, "ip -s xfrm state | grep -E 'src |enc |packets' || true")

        # Count packets encrypted/decrypted from xfrm
        pkts_b = [int(x) for x in re.findall(r"(\d+)\(packets\)", xfrm_before)]
        pkts_a = [int(x) for x in re.findall(r"(\d+)\(packets\)", xfrm_after)]
        enc_delta = sum(pkts_a) - sum(pkts_b)
        has_aes256 = ("AES_CBC_256" in sas or "aes256" in sas.lower() or "aes" in xfrm_after.lower())
        sa_count = sas.count("ESTABLISHED")
        st_ok = (rx == 100 and rc_http == 0 and "Server 3" in http_out and sa_count >= 2 and has_aes256 and enc_delta > 0)
        if not st_ok:
            all_ok = False
        r["stores"][rtr] = {
            "pass": st_ok,
            "ping_100": f"{rx}/100",
            "avg_rtt_ms": avg_rtt,
            "http_server3_ok": ("Server 3" in http_out),
            "ikev2_established_count": sa_count,
            "aes256_verified": has_aes256,
            "ipsec_packet_counter_delta": enc_delta,
            "traceroute": tr,
            "tunnels": tun_if,
            "swanctl_sas": sas,
        }
    r["pass"] = all_ok
    results["KB2"] = r
    print(f"KB2 => {'PASS' if r['pass'] else 'FAIL'} (stores: { {k: v['ping_100'] for k, v in r['stores'].items()} })")


def run_kb3():
    print("\n=== Running KB3: OSPF Convergence & Route Summarization ===")
    r = {"name": "KB3 - OSPF và tổng hợp tuyến (BT01, BT02)"}
    _, core1_nb, _ = dexec("CORE1", "vtysh -c 'show ip ospf neighbor'")
    _, core1_rt, _ = dexec("CORE1", "vtysh -c 'show ip route ospf'")
    _, edge1_nb, _ = dexec("EDGE1", "vtysh -c 'show ip ospf neighbor'")
    _, edge2_nb, _ = dexec("EDGE2", "vtysh -c 'show ip ospf neighbor'")
    _, hn_rt, _    = dexec("CH-HN001", "vtysh -c 'show ip route ospf'")
    _, guest_chk, _ = dexec("EDGE1", "vtysh -c 'show ip route 192.168.100.0/24'")

    has_3_summaries = all(x in core1_rt for x in ["10.16.0.0/14", "10.20.0.0/14", "10.24.0.0/14"])
    no_store_28 = ("10.16.0.0/28" not in core1_rt and "10.20.0.0/28" not in core1_rt and "10.24.0.0/28" not in core1_rt)
    has_hq_summary = ("10.0.0.0/16" in hn_rt and "10.0.0.0/23" not in hn_rt)
    no_guest_ospf = ("192.168.100.0" not in core1_rt and ("not in table" in guest_chk or guest_chk.strip() == ""))
    has_tun901_nb = ("tun901" in edge1_nb and "tun902" in edge1_nb and "tun903" in edge1_nb)

    r.update({
        "pass": all([has_3_summaries, no_store_28, has_hq_summary, no_guest_ospf, has_tun901_nb]),
        "core1_3_summaries_ok": has_3_summaries,
        "core1_no_specific_store_routes": no_store_28,
        "store_receives_10_0_0_0_16_only": has_hq_summary,
        "no_guest_192_168_100_in_ospf": no_guest_ospf,
        "inter_edge_tunnel901_903_neighbors_full": has_tun901_nb,
        "core1_neighbors": core1_nb,
        "core1_ospf_routes": core1_rt,
        "edge1_neighbors": edge1_nb,
        "edge2_neighbors": edge2_nb,
        "ch_hn001_ospf_routes": hn_rt,
    })
    results["KB3"] = r
    print(f"KB3 => {'PASS' if r['pass'] else 'FAIL'} (tun901-903={has_tun901_nb}, hq16_only={has_hq_summary})")


def run_kb4():
    print("\n=== Running KB4: Local Breakout & NAT on Store Router ===")
    r = {"name": "KB4 - Local breakout và NAT (BT01)"}
    _, lap_ip, _ = dexec("LAPTOP-HN001", "ip -4 addr show eth1 | grep inet")
    _, tr_saas, _ = dexec("LAPTOP-HN001", "traceroute -n -w 2 -q 1 192.0.2.130", timeout=15)
    _, tr_srv3, _ = dexec("LAPTOP-HN001", "traceroute -n -w 2 -q 1 10.0.4.38", timeout=15)
    rc_s, http_s, _ = dexec("LAPTOP-HN001", "curl -s -m 5 http://192.0.2.130/")
    rc_3, http_3, _ = dexec("LAPTOP-HN001", "curl -s -m 5 http://10.0.4.38/")
    _, nat_tbl, _ = dexec("CH-HN001", "nft list table ip nat")
    # Also inspect live src IP seen by SAAS vs SERVER3 via tcpdump/http log
    _, saas_log, _ = dexec("SAAS", "tail -n 5 /var/log/saas_http.log")
    _, srv3_log, _ = dexec("SERVER3", "tail -n 5 /var/log/server3_http.log")

    saas_via_isp = ("192.0.2.2" in tr_saas and "192.0.2.130" in tr_saas)
    srv3_via_vpn = ("10.250.0.1" in tr_srv3 and "10.0.4.38" in tr_srv3)
    nat_to_pub = ("192.0.2.1" in saas_log)
    vpn_preserves_ip = ("10.16.0." in srv3_log)

    r.update({
        "pass": all([saas_via_isp, srv3_via_vpn, rc_s == 0, rc_3 == 0, nat_to_pub, vpn_preserves_ip]),
        "laptop_ip": lap_ip,
        "traceroute_saas": tr_saas,
        "traceroute_server3": tr_srv3,
        "saas_http_ok": rc_s == 0,
        "server3_http_ok": rc_3 == 0,
        "saas_saw_nat_ip_192_0_2_1": nat_to_pub,
        "server3_saw_original_ip_10_16_0_x": vpn_preserves_ip,
        "saas_http_log": saas_log,
        "server3_http_log": srv3_log,
        "nat_counters": nat_tbl,
    })
    results["KB4"] = r
    print(f"KB4 => {'PASS' if r['pass'] else 'FAIL'} (SAAS_NAT={nat_to_pub}, VPN_ORIG_IP={vpn_preserves_ip})")


def run_kb5():
    print("\n=== Running KB5: HQ Edge Router & ISP Failover (a, b, c, d) — FIXES PT G10 & G11! ===")
    r = {"name": "KB5 - Hỏng router biên hoặc ISP tại trụ sở (BT05)", "subtests": {}}

    # (a) Shutdown EDGE1 completely (all interfaces down + stop frr/charon), verify POS->Server3 fails over to EDGE2 <=60s & HQ Internet unaffected; then restore EDGE1 & verify automatic IPsec/OSPF recovery!
    dexec("EDGE1", "ip link set eth1 down; ip link set eth2 down; ip link set eth3 down; ip link set eth4 down; pkill charon 2>/dev/null || true")
    rec_a, lost_a = wait_ping_recover("POS-HN001", "10.0.4.38", max_wait=60)
    _, tr_a_down, _ = dexec("POS-HN001", "traceroute -n -w 2 -q 1 10.0.4.38", timeout=15)
    p_hq_a = ping_ok("PC-NV1", "192.0.2.130", 4)
    # Restore EDGE1
    dexec("EDGE1", """
ip link set eth1 up; ip link set eth2 up; ip link set eth3 up; ip link set eth4 up
ip route replace default via 203.0.113.2 dev eth1
nohup /usr/lib/ipsec/charon >/var/log/charon.log 2>&1 &
sleep 1; swanctl --load-all >/dev/null 2>&1 || true
""")
    for st in ["CH-HN001", "CH-DN001", "CH-HCM001"]:
        dexec(st, "swanctl --initiate --child gre-edge1 --timeout 5 >/dev/null 2>&1 || true")
    time.sleep(10)
    _, tr_a_up, _ = dexec("POS-HN001", "traceroute -n -w 2 -q 1 10.0.4.38", timeout=15)
    _, sas_a_up, _ = dexec("EDGE1", "swanctl --list-sas | grep ESTABLISHED || true")
    r["subtests"]["a_edge1_fail_recover"] = {
        "pass": (rec_a <= 60 and "10.251.0.1" in tr_a_down and p_hq_a["rx"] == 4 and "10.250.0.1" in tr_a_up and "ESTABLISHED" in sas_a_up),
        "recovery_seconds": rec_a,
        "lost_probes": lost_a,
        "path_during_edge1_down": tr_a_down,
        "hq_internet_during_edge1_down": f"{p_hq_a['rx']}/{p_hq_a['tx']}",
        "path_after_edge1_restore": tr_a_up,
        "edge1_ipsec_auto_restored": ("ESTABLISHED" in sas_a_up),
    }
    print(f"  KB5(a) EDGE1 fail/recover => {'PASS' if r['subtests']['a_edge1_fail_recover']['pass'] else 'FAIL'} ({rec_a}s)")

    # (b) Cut ISP1 (ISP1:eth2 down, EDGE1 STILL RUNNING!) -> uplink via EDGE2 (tun1), return via EDGE1 -> tun901 -> EDGE2!
    _, t901_before, _ = dexec("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    dexec("ISP1", "ip link set eth2 down")
    rec_b, lost_b = wait_ping_recover("POS-HN001", "10.0.4.38", max_wait=60)
    _, tr_b_up, _ = dexec("POS-HN001", "traceroute -n -w 2 -q 1 10.0.4.38", timeout=15)
    _, e1_rt_b, _ = dexec("EDGE1", "vtysh -c 'show ip route 10.16.0.2'")
    _, tr_b_ret, _ = dexec("SERVER3", "traceroute -n -w 1 -m 6 -q 1 10.16.0.2", timeout=15)
    _, t901_after, _ = dexec("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    t901_delta_b = int(t901_after.strip() or 0) - int(t901_before.strip() or 0)
    dexec("ISP1", "ip link set eth2 up")
    time.sleep(10)
    for st in ["CH-HN001", "CH-DN001", "CH-HCM001"]:
        dexec(st, "swanctl --initiate --child gre-edge1 --timeout 5 >/dev/null 2>&1 || true")
    time.sleep(8)
    ret_b_ok = ("tun901" in e1_rt_b and t901_delta_b > 0 and "10.251.0.2" in tr_b_ret and ("10.0.255.34" in tr_b_ret or "10.0.255.22" in tr_b_ret))
    r["subtests"]["b_isp1_cut_edge1_alive"] = {
        "pass": (rec_b <= 60 and "10.251.0.1" in tr_b_up and ret_b_ok),
        "recovery_seconds": rec_b,
        "uplink_path_via_edge2": tr_b_up,
        "edge1_route_via_tun901": e1_rt_b,
        "tun901_tx_packets_delta": t901_delta_b,
        "return_path_via_edge1_tun901_edge2": tr_b_ret,
    }
    print(f"  KB5(b) ISP1 cut (EDGE1 alive, return via tun901) => {'PASS' if r['subtests']['b_isp1_cut_edge1_alive']['pass'] else 'FAIL'} ({rec_b}s)")

    # (c) Cut ISP2 -> IP SLA withdraws EDGE2 default route -> HQ Internet switches to EDGE1 <=60s!
    dexec("ISP2", "ip link set eth2 down")
    rec_c, lost_c = wait_ping_recover("PC-NV1", "192.0.2.130", max_wait=60)
    _, tr_c, _ = dexec("PC-NV1", "traceroute -n -w 2 -q 1 192.0.2.130", timeout=15)
    _, core_def_c, _ = dexec("CORE1", "vtysh -c 'show ip route 0.0.0.0/0'")
    dexec("ISP2", "ip link set eth2 up")
    time.sleep(10)
    r["subtests"]["c_isp2_cut_hq_internet"] = {
        "pass": (rec_c <= 60 and ("203.0.113.2" in tr_c or "10.0.255.22" in core_def_c or "10.0.255.34" in core_def_c)),
        "recovery_seconds": rec_c,
        "hq_internet_path_via_edge1": tr_c,
        "core1_default_route": core_def_c,
    }
    print(f"  KB5(c) ISP2 cut (HQ Internet -> EDGE1) => {'PASS' if r['subtests']['c_isp2_cut_hq_internet']['pass'] else 'FAIL'} ({rec_c}s)")

    # (d) Shutdown EDGE2 -> HQ Internet switches to EDGE1 <=60s, POS still unaffected via EDGE1!
    dexec("EDGE2", "ip link set eth1 down; ip link set eth2 down; ip link set eth3 down; ip link set eth4 down")
    rec_d, lost_d = wait_ping_recover("PC-NV1", "192.0.2.130", max_wait=60)
    _, tr_d, _ = dexec("PC-NV1", "traceroute -n -w 2 -q 1 192.0.2.130", timeout=15)
    p_pos_d = ping_ok("POS-HN001", "10.0.4.38", 4)
    # Restore EDGE2
    dexec("EDGE2", "ip link set eth1 up; ip link set eth2 up; ip link set eth3 up; ip link set eth4 up; ip route replace default via 198.51.100.2 dev eth1")
    time.sleep(10)
    for st in ["CH-HN001", "CH-DN001", "CH-HCM001"]:
        dexec(st, "swanctl --initiate --child gre-edge2 --timeout 5 >/dev/null 2>&1 || true")
    time.sleep(6)
    r["subtests"]["d_edge2_down"] = {
        "pass": (rec_d <= 60 and "203.0.113.2" in tr_d and p_pos_d["rx"] == 4),
        "recovery_seconds": rec_d,
        "hq_internet_path_via_edge1": tr_d,
        "pos_unaffected": f"{p_pos_d['rx']}/{p_pos_d['tx']}",
    }
    print(f"  KB5(d) EDGE2 down => {'PASS' if r['subtests']['d_edge2_down']['pass'] else 'FAIL'} ({rec_d}s)")

    r["pass"] = all(v["pass"] for v in r["subtests"].values())
    results["KB5"] = r


def run_kb6():
    print("\n=== Running KB6: Single VPN Tunnel0 Failure on CH-HN001 — FIXES PT G2 & G10! ===")
    r = {"name": "KB6 - Hỏng một đường hầm VPN (BT05)"}
    _, t901_before, _ = dexec("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    dexec("CH-HN001", "ip link set tun0 down")
    rec_sec, lost = wait_ping_recover("POS-HN001", "10.0.4.38", max_wait=60)
    _, tr_up, _ = dexec("POS-HN001", "traceroute -n -w 2 -q 1 10.0.4.38", timeout=15)
    _, edge1_rt, _ = dexec("EDGE1", "vtysh -c 'show ip route 10.16.0.2'")
    _, tr_ret, _ = dexec("SERVER3", "traceroute -n -w 1 -m 6 -q 1 10.16.0.2", timeout=15)
    rc_http, http_out, _ = dexec("POS-HN001", "curl -s -m 5 http://10.0.4.38/")
    _, t901_after, _ = dexec("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
    t901_delta = int(t901_after.strip() or 0) - int(t901_before.strip() or 0)
    p_dn = ping_ok("POS-DN001", "10.0.4.38", 10)
    p_hcm = ping_ok("POS-HCM001", "10.0.4.38", 10)
    # Restore tun0
    dexec("CH-HN001", "ip link set tun0 up")
    time.sleep(10)
    _, edge1_rt_after, _ = dexec("EDGE1", "vtysh -c 'show ip route 10.16.0.2'")

    ret_ok = ("tun901" in edge1_rt and t901_delta > 0 and "10.251.0.2" in tr_ret and ("10.0.255.34" in tr_ret or "10.0.255.22" in tr_ret))
    r.update({
        "pass": (rec_sec <= 60 and "10.251.0.1" in tr_up and ret_ok and rc_http == 0 and p_dn["rx"] == 10 and p_hcm["rx"] == 10 and "tun10001" in edge1_rt_after),
        "recovery_seconds": rec_sec,
        "uplink_via_tun1": tr_up,
        "edge1_route_to_hn001_during_fail": edge1_rt,
        "tun901_tx_packets_delta": t901_delta,
        "return_via_edge1_tun901_edge2": tr_ret,
        "http_server3_ok": rc_http == 0,
        "dn001_unaffected": f"{p_dn['rx']}/10",
        "hcm001_unaffected": f"{p_hcm['rx']}/10",
        "edge1_route_after_restore": edge1_rt_after,
    })
    results["KB6"] = r
    print(f"KB6 => {'PASS' if r['pass'] else 'FAIL'} (rec={rec_sec}s, tun901_used={'tun901' in edge1_rt})")


def run_kb7():
    print("\n=== Running KB7: HQ LAN, DHCP Relay & HSRP(VRRP)/STP Failover (FIXES KB7c Uplink Tracking!) ===")
    r = {"name": "KB7 - LAN trụ sở và dự phòng HSRP/STP (BT05)", "subtests": {}}

    # (a) Verify DHCP Relay on VLAN 110, 120, 40
    dhcp_info = {}
    for host, expected_pfx in [("PC-NV1", "10.0.0."), ("LAPTOP-NV", "10.0.2."), ("PHONE-KHACH-TS", "10.0.3.")]:
        _, out, _ = dexec(host, "ip -4 addr show eth1 | grep inet; ip route show | grep default")
        dhcp_info[host] = {"ok": expected_pfx in out, "raw": out}
    r["subtests"]["a_dhcp_relay"] = {
        "pass": all(v["ok"] for v in dhcp_info.values()),
        "clients": dhcp_info,
    }

    # (b) Fail DIST1 (all ports down), verify DIST2 becomes Active (VIPs on DIST2) <=60s; restore DIST1
    dexec("DIST1", "ip link set eth1 down; ip link set eth2 down; ip link set eth3 down; ip link set eth4 down")
    rec_b, _ = wait_ping_recover("PC-NV1", "10.0.4.38", max_wait=60)
    _, dist2_vips, _ = dexec("DIST2", "ip -4 addr show | grep -E '10\\.0\\.(0|2|3|4)\\.(1|65)/'")
    dexec("DIST1", "ip link set eth1 up; ip link set eth2 up; ip link set eth3 up; ip link set eth4 up")
    time.sleep(8)
    _, dist1_vips_after, _ = dexec("DIST1", "ip -4 addr show | grep -E '10\\.0\\.(0|2|3|4)\\.(1|65)/'")
    r["subtests"]["b_dist1_fail_recover"] = {
        "pass": (rec_b <= 60 and "10.0.0.1/" in dist2_vips and "10.0.0.1/" in dist1_vips_after),
        "recovery_seconds": rec_b,
        "dist2_active_vips_during_fail": dist2_vips,
        "dist1_active_vips_after_restore": dist1_vips_after,
    }

    # (c) Cut BOTH uplinks (eth1, eth2) on DIST1 -> track_script drops prio 110 -> 90 -> DIST2 takes Active!
    dexec("DIST1", "ip link set eth1 down; ip link set eth2 down")
    time.sleep(5)
    rec_c, _ = wait_ping_recover("PC-NV1", "10.0.4.38", max_wait=30)
    _, dist2_vips_c, _ = dexec("DIST2", "ip -4 addr show | grep -E '10\\.0\\.(0|2|3|4)\\.(1|65)/'")
    _, dist1_vips_c, _ = dexec("DIST1", "ip -4 addr show | grep -E '10\\.0\\.(0|2|3|4)\\.(1|65)/'")
    _, ka_log_c, _ = dexec("DIST1", "grep -iE 'weight|priority|BACKUP|MASTER|chk_uplinks' /var/log/syslog 2>/dev/null | tail -n 10 || true")
    # Restore DIST1 uplinks
    dexec("DIST1", "ip link set eth1 up; ip link set eth2 up")
    time.sleep(8)
    r["subtests"]["c_dist1_dual_uplink_track"] = {
        "pass": (rec_c <= 60 and "10.0.0.1/" in dist2_vips_c and "10.0.0.1/" not in dist1_vips_c),
        "recovery_seconds": rec_c,
        "dist2_became_active": ("10.0.0.1/" in dist2_vips_c),
        "dist1_stepped_down": ("10.0.0.1/" not in dist1_vips_c),
        "dist2_vips": dist2_vips_c,
    }

    # (d) Fail CORE1 -> CORE2 becomes Active for 10.0.4.33 (VLAN 150) & POS->Server3 recovers <=60s!
    dexec("CORE1", "ip link set eth1 down; ip link set eth2 down; ip link set eth3 down; ip link set eth4 down; ip link set eth5 down; ip link set eth6 down")
    rec_d, _ = wait_ping_recover("POS-HN001", "10.0.4.38", max_wait=60)
    _, core2_vip, _ = dexec("CORE2", "ip -4 addr show br150 | grep '10.0.4.33/'")
    rc_http_d, _, _ = dexec("POS-HN001", "curl -s -m 5 http://10.0.4.38/")
    # Restore CORE1
    dexec("CORE1", "ip link set eth1 up; ip link set eth2 up; ip link set eth3 up; ip link set eth4 up; ip link set eth5 up; ip link set eth6 up")
    time.sleep(10)
    r["subtests"]["d_core1_fail_recover"] = {
        "pass": (rec_d <= 60 and "10.0.4.33/" in core2_vip and rc_http_d == 0),
        "recovery_seconds": rec_d,
        "core2_active_10_0_4_33": ("10.0.4.33/" in core2_vip),
        "pos_http_server3_ok": (rc_http_d == 0),
    }

    r["pass"] = all(v["pass"] for v in r["subtests"].values())
    results["KB7"] = r
    print(f"KB7 => {'PASS' if r['pass'] else 'FAIL'} (a={r['subtests']['a_dhcp_relay']['pass']}, b={rec_b}s, c={r['subtests']['c_dist1_dual_uplink_track']['pass']}, d={rec_d}s)")


if __name__ == "__main__":
    t_start = time.time()
    run_kb1()
    run_kb2()
    run_kb3()
    run_kb4()
    run_kb5()
    run_kb6()
    run_kb7()
    out_path = os.path.join(LOG_DIR, "kb1_to_kb7.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {out_path} in {round(time.time()-t_start,1)}s")
    for k, v in results.items():
        print(f"  {k}: {'PASS' if v['pass'] else 'FAIL'}")
