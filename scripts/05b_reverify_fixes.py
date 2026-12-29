#!/usr/bin/env python3
"""Re-verify KB5(b), KB6, KB10, KB11 after root-cause fixes, then run fixed KB12, KB13, and OSPF 850->1007 Scale."""
import json
import os
import subprocess
import sys

sys.path.insert(0, "/mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/scripts")
import importlib.util

LOG_DIR = "/mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/logs"


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# Clean old lo routes from earlier scale attempt
for rtr in ["CH-HN001", "CH-DN001", "CH-HCM001"]:
    subprocess.run(["docker", "exec", f"clab-highlands-wan-{rtr}", "bash", "-c",
                    "ip addr flush dev lo; ip addr add 127.0.0.1/8 dev lo; ip link del dummy_scale 2>/dev/null || true"],
                   capture_output=True)

# 1. Re-verify KB5(b) & KB6 and update kb1_to_kb7.json
print("=== [RE-VERIFY 1/3] Re-running fixed KB5(b) & KB6 ===")
m1 = load_mod("kb17", "/mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/scripts/03_run_kb1_to_kb7.py")
p1 = os.path.join(LOG_DIR, "kb1_to_kb7.json")
d1 = json.load(open(p1, encoding="utf-8"))

# Run KB5(b) directly using updated helper
_, t901_b, _ = m1.dexec("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
m1.dexec("ISP1", "ip link set eth2 down")
rec_b, _ = m1.wait_ping_recover("POS-HN001", "10.0.4.38", max_wait=60)
_, tr_b_up, _ = m1.dexec("POS-HN001", "traceroute -n -w 2 -q 1 10.0.4.38", timeout=15)
_, e1_rt_b, _ = m1.dexec("EDGE1", "vtysh -c 'show ip route 10.16.0.2'")
_, tr_b_ret, _ = m1.dexec("SERVER3", "traceroute -n -w 1 -m 6 -q 1 10.16.0.2", timeout=15)
_, t901_a, _ = m1.dexec("EDGE1", "cat /sys/class/net/tun901/statistics/tx_packets")
t901_delta_b = int(t901_a.strip() or 0) - int(t901_b.strip() or 0)
m1.dexec("ISP1", "ip link set eth2 up")
import time
time.sleep(10)
for st in ["CH-HN001", "CH-DN001", "CH-HCM001", "CH-HN300"]:
    m1.dexec(st, "swanctl --initiate --child gre-edge1 --timeout 5 >/dev/null 2>&1 || true")
time.sleep(8)
ret_b_ok = ("tun901" in e1_rt_b and t901_delta_b > 0 and "10.251.0.2" in tr_b_ret and ("10.0.255.34" in tr_b_ret or "10.0.255.22" in tr_b_ret))
d1["KB5"]["subtests"]["b_isp1_cut_edge1_alive"] = {
    "pass": (rec_b <= 60 and "10.251.0.1" in tr_b_up and ret_b_ok),
    "recovery_seconds": rec_b,
    "uplink_path_via_edge2": tr_b_up,
    "edge1_route_via_tun901": e1_rt_b,
    "tun901_tx_packets_delta": t901_delta_b,
    "return_path_via_edge1_tun901_edge2": tr_b_ret,
}
d1["KB5"]["pass"] = all(v["pass"] for v in d1["KB5"]["subtests"].values())
print(f"  KB5(b) => {'PASS' if d1['KB5']['subtests']['b_isp1_cut_edge1_alive']['pass'] else 'FAIL'} (rec={rec_b}s, tun901_tx=+{t901_delta_b} pkts)")

m1.run_kb6()
d1["KB6"] = m1.results["KB6"]
json.dump(d1, open(p1, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(f"  Updated {p1}: KB5={'PASS' if d1['KB5']['pass'] else 'FAIL'}, KB6={'PASS' if d1['KB6']['pass'] else 'FAIL'}")

# 2. Re-verify KB10 & KB11 and update kb8_to_kb11.json
print("\n=== [RE-VERIFY 2/3] Re-running fixed KB10 & KB11 ===")
m2 = load_mod("kb811", "/mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/scripts/04_run_kb8_to_kb11.py")
p2 = os.path.join(LOG_DIR, "kb8_to_kb11.json")
d2 = json.load(open(p2, encoding="utf-8"))
m2.run_kb10()
m2.run_kb11()
d2["KB10"] = m2.results["KB10"]
d2["KB11"] = m2.results["KB11"]
json.dump(d2, open(p2, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(f"  Updated {p2}: KB10={'PASS' if d2['KB10']['pass'] else 'FAIL'}, KB11={'PASS' if d2['KB11']['pass'] else 'FAIL'}")

# 3. Run fixed KB12, KB13 (Before & After Fix), and OSPF Scale 850 -> 1,007!
print("\n=== [RE-VERIFY 3/3] Running fixed KB12, KB13, and OSPF Scale 850->1007 ===")
res = subprocess.run(["python3", "-u", "/mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/scripts/05_run_kb12_kb13_and_scale.py"])
sys.exit(res.returncode)
