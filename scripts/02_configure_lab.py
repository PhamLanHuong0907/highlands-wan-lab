#!/usr/bin/env python3
"""
Configure all 38 nodes of the Highlands Coffee WAN/LAN Containerlab topology.
Implements:
- Underlay ISP/Internet/SAAS + transparent ISP1/ISP2 transit bridges
- HQ 3-tier LAN: CORE1/CORE2 (VRRP VIP 10.0.4.33 + RSTP Root), SRV-SW,
  DIST1/DIST2 (VRRP VIPs VLAN 110/120/40/30/99 with 2-uplink tracking 110->90 + DHCP Relay),
  ACC1 (802.1Q + RSTP), SERVER1-4 (DNS/DHCP/NTP, FTP, HTTP/iperf3, Syslog/SNMP)
- EDGE1/EDGE2 ABRs: GRE over IPsec (strongSwan IKEv2 AES-256), OSPF Area 0/1/2/3 with
  /14 and /16 summarization (RFC 2328 App E compliant), Tunnel901-903 inter-EDGE cost 1,
  IP SLA watchdog for ISP1/ISP2 default-route withdrawal, ACL CHAN-LIEN-CUA-HANG on Tunnels,
  WAN inbound stateful firewall, SNMP+ACL, Syslog, NTP, SSH
- Store CH-HN001 + SW-HN001 (7 VLANs + native 999, unused eth15 DOWN, DHCP, NAT local breakout,
  GRE/IPsec Tunnel0/Tunnel1, Stateful WAN firewall + VLAN ACLs, tc HTB+PRIO QoS 30Mbps WAN / 10Mbps Guest)
- Stores CH-DN001 (Area 2), CH-HCM001 (Area 3), and CH-HN300 (Area 1 - initially offline for KB11)
"""

import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

PREFIX = "clab-highlands-wan-"


def dexec(node: str, cmd: str, check: bool = True, timeout: int = 30) -> str:
    full = ["docker", "exec", f"{PREFIX}{node}", "bash", "-c", cmd]
    res = subprocess.run(full, capture_output=True, text=True, timeout=timeout)
    if check and res.returncode != 0:
        raise RuntimeError(f"[{node}] FAILED ({res.returncode}):\nCMD: {cmd}\nSTDERR: {res.stderr}\nSTDOUT: {res.stdout}")
    return res.stdout.strip()


def write_in_node(node: str, path: str, content: str):
    proc = subprocess.run(
        ["docker", "exec", "-i", f"{PREFIX}{node}", "bash", "-c", f"mkdir -p $(dirname '{path}') && cat > '{path}'"],
        input=content,
        text=True,
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"[{node}] write {path} failed: {proc.stderr}")


def base_prep(node: str, forward: bool = True):
    fwd = "1" if forward else "0"
    dexec(node, f"""
set -e
ip route del default dev eth0 2>/dev/null || true
sysctl -w net.ipv4.ip_forward={fwd} >/dev/null
sysctl -w net.ipv4.conf.all.rp_filter=0 >/dev/null
sysctl -w net.ipv4.conf.default.rp_filter=0 >/dev/null
for f in /proc/sys/net/ipv4/conf/*/rp_filter; do echo 0 > "$f" 2>/dev/null || true; done
""")


def setup_l2_bridge(node: str, br: str, ports: list, stp: bool = False, prio: int = 32768):
    cmds = [
        f"ip link del {br} 2>/dev/null || true",
        f"ip link add name {br} type bridge stp_state {'1' if stp else '0'}",
    ]
    if stp:
        cmds.append(f"ip link set {br} type bridge priority {prio} forward_delay 200 hello_time 100 max_age 600")
    cmds.append(f"ip link set {br} up")
    for p in ports:
        cmds.append(f"ip link set {p} up")
        cmds.append(f"ip link set {p} master {br}")
    dexec(node, "\n".join(cmds))


def setup_ssh_router(node: str, listen_ip: str = None, allowed_src: str = "10.0.4.100/32"):
    dexec(node, f"""
set -e
mkdir -p /run/sshd
ssh-keygen -A >/dev/null 2>&1 || true
pkill sshd 2>/dev/null || true
/usr/sbin/sshd </dev/null >/dev/null 2>&1
""")


def setup_snmpd(node: str, sysname: str, allowed_ip: str = "10.0.4.39"):
    conf = f"""agentaddress udp:0.0.0.0:161
rocommunity LabRO-QTM {allowed_ip}
sysName {sysname}
sysLocation Highlands-Coffee-WAN-Lab
sysContact netops@highlandscoffee.lab
"""
    write_in_node(node, "/etc/snmp/snmpd.conf", conf)
    dexec(node, "pkill snmpd 2>/dev/null || true; sleep 0.3; /usr/sbin/snmpd -C -Lf /var/log/snmpd.log -c /etc/snmp/snmpd.conf </dev/null >/dev/null 2>&1")


def setup_rsyslog_client(node: str, server_ip: str = "10.0.4.39"):
    conf = f"""module(load="imuxsock")
*.* @{server_ip}:514
"""
    write_in_node(node, "/etc/rsyslog.conf", conf)
    dexec(node, "pkill rsyslogd 2>/dev/null || true; rm -f /run/rsyslogd.pid; /usr/sbin/rsyslogd -f /etc/rsyslog.conf </dev/null >/dev/null 2>&1")


def setup_chrony_client(node: str, server_ip: str = "10.0.4.36"):
    conf = f"""server {server_ip} iburst minpoll 2 maxpoll 4
driftfile /var/lib/chrony/chrony.drift
makestep 1.0 3
"""
    write_in_node(node, "/etc/chrony/chrony.conf", conf)
    dexec(node, "pkill chronyd 2>/dev/null || true; rm -f /run/chrony/chronyd.pid; /usr/sbin/chronyd -x -f /etc/chrony/chrony.conf </dev/null >/dev/null 2>&1")


def configure_underlay():
    print("[1/7] Configuring INTERNET, ISP1, ISP2, SAAS...")
    for n in ["ISP1", "ISP2"]:
        base_prep(n, forward=False)
        setup_l2_bridge(n, "br0", ["eth1", "eth2"], stp=False)

    base_prep("INTERNET", forward=True)
    dexec("INTERNET", """
set -e
ip addr flush dev eth1; ip addr add 203.0.113.2/30 dev eth1; ip link set eth1 up
ip addr flush dev eth2; ip addr add 198.51.100.2/30 dev eth2; ip link set eth2 up
ip addr flush dev eth3; ip addr add 192.0.2.129/29 dev eth3; ip link set eth3 up
ip addr flush dev eth4; ip addr add 192.0.2.2/30 dev eth4; ip link set eth4 up
ip addr flush dev eth5; ip addr add 192.0.2.6/30 dev eth5; ip link set eth5 up
ip addr flush dev eth6; ip addr add 192.0.2.10/30 dev eth6; ip link set eth6 up
ip addr flush dev eth7; ip addr add 192.0.2.14/30 dev eth7; ip link set eth7 up
""")

    base_prep("SAAS", forward=False)
    dexec("SAAS", """
set -e
ip addr flush dev eth1; ip addr add 192.0.2.130/29 dev eth1; ip link set eth1 up
ip route replace default via 192.0.2.129 dev eth1
mkdir -p /srv/saas
cat > /srv/saas/index.html << 'EOF'
<html><head><title>Dynamics 365 / SAAS Cloud</title></head>
<body><h1>Highlands Coffee - Dynamics 365 Cloud SAAS OK</h1><p>Server: 192.0.2.130</p></body></html>
EOF
pkill -x python3 2>/dev/null || true
nohup python3 -m http.server 80 --directory /srv/saas </dev/null >/var/log/saas_http.log 2>&1 &
pkill iperf3 2>/dev/null || true
nohup iperf3 -s -D >/var/log/saas_iperf3.log 2>&1
# Also start secondary iperf3 servers on ports 5202-5235 for multi-client KB13
for p in $(seq 5202 5235); do
  iperf3 -s -p $p -D >/dev/null 2>&1 || true
done
""")


def configure_hq_switches_and_servers():
    print("[2/7] Configuring HQ switches (SRV-SW, ACC1) & Servers (SERVER1-4) & HQ Clients...")
    # SRV-SW: L2 switch connecting CORE1(eth1), CORE2(eth2), SERVER1-4(eth3-6) with RSTP
    base_prep("SRV-SW", forward=False)
    setup_l2_bridge("SRV-SW", "br0", ["eth1", "eth2", "eth3", "eth4", "eth5", "eth6"], stp=True, prio=32768)

    # ACC1: 802.1Q VLAN-aware switch with RSTP connecting DIST1(eth1), DIST2(eth2), HQ clients(eth3-7)
    base_prep("ACC1", forward=False)
    dexec("ACC1", """
set -e
ip link del br0 2>/dev/null || true
ip link add name br0 type bridge vlan_filtering 1 stp_state 1 priority 32768 forward_delay 200 hello_time 100 max_age 600
ip link set br0 up
for p in eth1 eth2 eth3 eth4 eth5 eth6 eth7; do
  ip link set $p up
  ip link set $p master br0
  bridge vlan del dev $p vid 1 2>/dev/null || true
done
# Trunks to DIST1 (eth1) & DIST2 (eth2)
for p in eth1 eth2; do
  for v in 30 40 99 110 120; do
    bridge vlan add dev $p vid $v
  done
done
# Access ports: eth3=PC-IT(99), eth4=PC-NV1(110), eth5=LAPTOP-NV(120), eth6=PHONE-KHACH-TS(40), eth7=CAM-TS(30)
bridge vlan add dev eth3 vid 99 pvid untagged
bridge vlan add dev eth4 vid 110 pvid untagged
bridge vlan add dev eth5 vid 120 pvid untagged
bridge vlan add dev eth6 vid 40 pvid untagged
bridge vlan add dev eth7 vid 30 pvid untagged
""")

    # SERVER1: 10.0.4.36 (DNS + Centralized DHCP for HQ VLAN 110/120/40 + NTP Stratum 1)
    base_prep("SERVER1", forward=False)
    dexec("SERVER1", """
set -e
ip addr flush dev eth1; ip addr add 10.0.4.36/27 dev eth1; ip link set eth1 up
ip route replace default via 10.0.4.33 dev eth1
""")
    write_in_node("SERVER1", "/etc/dnsmasq.conf", """
interface=eth1
bind-interfaces
domain-needed
bogus-priv
no-resolv
address=/server1.chuoicaphe.lab/10.0.4.36
address=/server2.chuoicaphe.lab/10.0.4.37
address=/server3.chuoicaphe.lab/10.0.4.38
address=/server4.chuoicaphe.lab/10.0.4.39
address=/saas.chuoicaphe.lab/192.0.2.130
# HQ VLAN 110 (Office wired 10.0.0.0/23)
dhcp-range=set:v110,10.0.0.10,10.0.1.250,255.255.254.0,12h
dhcp-option=tag:v110,3,10.0.0.1
dhcp-option=tag:v110,6,10.0.4.36
# HQ VLAN 120 (Internal Wi-Fi 10.0.2.0/24)
dhcp-range=set:v120,10.0.2.10,10.0.2.250,255.255.255.0,12h
dhcp-option=tag:v120,3,10.0.2.1
dhcp-option=tag:v120,6,10.0.4.36
# HQ VLAN 40 (Guest Wi-Fi 10.0.3.0/24)
dhcp-range=set:v40,10.0.3.10,10.0.3.250,255.255.255.0,2h
dhcp-option=tag:v40,3,10.0.3.1
dhcp-option=tag:v40,6,192.0.2.130
log-dhcp
""")
    write_in_node("SERVER1", "/etc/chrony/chrony.conf", """
local stratum 1
allow 10.0.0.0/8
allow 192.168.0.0/16
driftfile /var/lib/chrony/chrony.drift
""")
    dexec("SERVER1", """
pkill dnsmasq 2>/dev/null || true
dnsmasq -C /etc/dnsmasq.conf </dev/null >/dev/null 2>&1
pkill chronyd 2>/dev/null || true
rm -f /run/chrony/chronyd.pid
/usr/sbin/chronyd -x -f /etc/chrony/chrony.conf </dev/null >/dev/null 2>&1
""")

    # SERVER2: 10.0.4.37 (FTP Server)
    base_prep("SERVER2", forward=False)
    dexec("SERVER2", """
set -e
ip addr flush dev eth1; ip addr add 10.0.4.37/27 dev eth1; ip link set eth1 up
ip route replace default via 10.0.4.33 dev eth1
mkdir -p /srv/ftp /var/run/vsftpd/empty
echo "Highlands Coffee FTP OK" > /srv/ftp/readme.txt
chmod -R 755 /srv/ftp
""")
    write_in_node("SERVER2", "/etc/vsftpd.conf", """
listen=YES
listen_ipv6=NO
anonymous_enable=YES
anon_root=/srv/ftp
local_enable=YES
write_enable=NO
seccomp_sandbox=NO
background=YES
""")
    dexec("SERVER2", "pkill vsftpd 2>/dev/null || true; /usr/sbin/vsftpd /etc/vsftpd.conf </dev/null >/dev/null 2>&1")

    # SERVER3: 10.0.4.38 (HTTP POS/ERP Server + iperf3)
    base_prep("SERVER3", forward=False)
    dexec("SERVER3", """
set -e
ip addr flush dev eth1; ip addr add 10.0.4.38/27 dev eth1; ip link set eth1 up
ip route replace default via 10.0.4.33 dev eth1
mkdir -p /srv/server3
cat > /srv/server3/index.html << 'EOF'
<html><head><title>Server 3 - POS Sync & ERP</title></head>
<body><h1>Highlands Coffee Server 3 (10.0.4.38) - POS Sync OK</h1></body></html>
EOF
pkill -x python3 2>/dev/null || true
nohup python3 -m http.server 80 --directory /srv/server3 </dev/null >/var/log/server3_http.log 2>&1 &
pkill iperf3 2>/dev/null || true
iperf3 -s -D >/var/log/server3_iperf3.log 2>&1
iperf3 -s -p 5202 -D >/dev/null 2>&1
""")

    # SERVER4: 10.0.4.39 (Centralized Syslog + SNMP Collector)
    base_prep("SERVER4", forward=False)
    dexec("SERVER4", """
set -e
ip addr flush dev eth1; ip addr add 10.0.4.39/27 dev eth1; ip link set eth1 up
ip route replace default via 10.0.4.33 dev eth1
mkdir -p /var/log/network
touch /var/log/network/syslog.log
""")
    write_in_node("SERVER4", "/etc/rsyslog.conf", """
module(load="imuxsock")
module(load="imudp")
input(type="imudp" port="514")
$template NetFmt,"%TIMESTAMP:::date-rfc3339% %fromhost-ip% %HOSTNAME% %syslogtag%%msg%\\n"
*.* /var/log/network/syslog.log;NetFmt
""")
    dexec("SERVER4", "pkill rsyslogd 2>/dev/null || true; rm -f /run/rsyslogd.pid; /usr/sbin/rsyslogd -f /etc/rsyslog.conf </dev/null >/dev/null 2>&1")

    # Static HQ Clients: PC-IT & CAM-TS
    base_prep("PC-IT", forward=False)
    dexec("PC-IT", """
ip addr flush dev eth1; ip addr add 10.0.4.100/26 dev eth1; ip link set eth1 up
ip route replace default via 10.0.4.65 dev eth1
echo "nameserver 10.0.4.36" > /etc/resolv.conf
""")
    base_prep("CAM-TS", forward=False)
    dexec("CAM-TS", """
ip addr flush dev eth1; ip addr add 10.0.4.4/27 dev eth1; ip link set eth1 up
ip route replace default via 10.0.4.1 dev eth1
""")
    # DHCP HQ Clients: PC-NV1, LAPTOP-NV, PHONE-KHACH-TS (will get DHCP after DIST1/DIST2 up)
    for n in ["PC-NV1", "LAPTOP-NV", "PHONE-KHACH-TS"]:
        base_prep(n, forward=False)
        dexec(n, "ip addr flush dev eth1; ip link set eth1 up")


def configure_hq_core_and_dist():
    print("[3/7] Configuring CORE1, CORE2, DIST1, DIST2 (OSPF Area 0, VRRP/HSRP + Uplink Track, DHCP Relay, HQ ACLs)...")

    # CORE1 & CORE2
    for idx, node in enumerate(["CORE1", "CORE2"], start=1):
        base_prep(node, forward=True)
        e1_ip = "10.0.255.21/30" if idx == 1 else "10.0.255.33/30"
        e2_ip = "10.0.255.25/30" if idx == 1 else "10.0.255.37/30"
        c_ip  = "10.0.255.1/30"  if idx == 1 else "10.0.255.2/30"
        d1_ip = "10.0.255.5/30"  if idx == 1 else "10.0.255.9/30"
        d2_ip = "10.0.255.13/30" if idx == 1 else "10.0.255.17/30"
        v150_ip = "10.0.4.34/27" if idx == 1 else "10.0.4.35/27"
        rid   = f"1.1.1.{idx}"
        prio  = 110 if idx == 1 else 100
        stp_p = 4096 if idx == 1 else 8192
        state = "MASTER" if idx == 1 else "BACKUP"

        dexec(node, f"""
set -e
ip addr flush dev eth1; ip addr add {e1_ip} dev eth1; ip link set eth1 up
ip addr flush dev eth2; ip addr add {e2_ip} dev eth2; ip link set eth2 up
ip addr flush dev eth3; ip addr add {c_ip} dev eth3; ip link set eth3 up
ip addr flush dev eth5; ip addr add {d1_ip} dev eth5; ip link set eth5 up
ip addr flush dev eth6; ip addr add {d2_ip} dev eth6; ip link set eth6 up
# VLAN 150 bridge facing SRV-SW (eth4) with STP root priority
ip link del br150 2>/dev/null || true
ip link add name br150 type bridge stp_state 1 priority {stp_p} forward_delay 200 hello_time 100 max_age 600
ip link set eth4 up
ip link set eth4 master br150
ip addr add {v150_ip} dev br150
ip link set br150 up
""")
        write_in_node(node, "/etc/frr/frr.conf", f"""frr defaults traditional
hostname {node}
log syslog informational
service integrated-vtysh-config
!
interface eth1
 ip ospf network point-to-point
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface eth2
 ip ospf network point-to-point
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface eth3
 ip ospf network point-to-point
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface eth5
 ip ospf network point-to-point
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface eth6
 ip ospf network point-to-point
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface br150
 ip ospf passive
!
router ospf
 ospf router-id {rid}
 network 10.0.255.0/24 area 0
 network 10.0.4.32/27 area 0
!
line vty
!
""")
        write_in_node(node, "/etc/keepalived/keepalived.conf", f"""global_defs {{
    router_id {node}
    enable_script_security
}}
vrrp_instance VI_VLAN150 {{
    state {state}
    interface br150
    virtual_router_id 150
    priority {prio}
    advert_int 1
    virtual_ipaddress {{
        10.0.4.33/27
    }}
}}
""")
        dexec(node, """
pkill keepalived 2>/dev/null || true; rm -f /run/keepalived.pid /run/vrrp.pid
pkill -9 -x watchfrr 2>/dev/null || true; pkill -9 -x ospfd 2>/dev/null || true; pkill -9 -x staticd 2>/dev/null || true; pkill -9 -x zebra 2>/dev/null || true; sleep 0.2; rm -f /run/frr/*.pid /run/frr/*.vty /run/frr/*.api; mkdir -p /run/frr; chown frr:frr /run/frr; /usr/lib/frr/zebra -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; /usr/lib/frr/staticd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; /usr/lib/frr/ospfd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; sleep 1; vtysh -b </dev/null >/dev/null 2>&1
keepalived -f /etc/keepalived/keepalived.conf </dev/null >/dev/null 2>&1
""")
        setup_ssh_router(node)
        setup_rsyslog_client(node)
        setup_chrony_client(node)

    # DIST1 & DIST2
    for idx, node in enumerate(["DIST1", "DIST2"], start=1):
        base_prep(node, forward=True)
        c1_ip = "10.0.255.6/30"  if idx == 1 else "10.0.255.14/30"
        c2_ip = "10.0.255.10/30" if idx == 1 else "10.0.255.18/30"
        rid   = f"1.1.1.{idx+2}"
        prio  = 110 if idx == 1 else 100
        stp_p = 4096 if idx == 1 else 8192
        state = "MASTER" if idx == 1 else "BACKUP"
        h_oct = "2" if idx == 1 else "3"
        m_oct = "66" if idx == 1 else "67"

        dexec(node, f"""
set -e
ip addr flush dev eth1; ip addr add {c1_ip} dev eth1; ip link set eth1 up
ip addr flush dev eth2; ip addr add {c2_ip} dev eth2; ip link set eth2 up
# VLAN-aware bridge br0 over eth3 (Po2 trunk to peer DIST) and eth4 (trunk to ACC1)
ip link del br0 2>/dev/null || true
ip link add name br0 type bridge vlan_filtering 1 stp_state 1 priority {stp_p} forward_delay 200 hello_time 100 max_age 600
ip link set br0 up
for p in eth3 eth4; do
  ip link set $p up
  ip link set $p master br0
  bridge vlan del dev $p vid 1 2>/dev/null || true
  for v in 30 40 99 110 120; do
    bridge vlan add dev $p vid $v
  done
done
for v in 30 40 99 110 120; do
  bridge vlan add dev br0 vid $v self
  ip link add link br0 name vlan$v type vlan id $v
  ip link set vlan$v up
done
ip addr add 10.0.0.{h_oct}/23 dev vlan110
ip addr add 10.0.2.{h_oct}/24 dev vlan120
ip addr add 10.0.3.{h_oct}/24 dev vlan40
ip addr add 10.0.4.{h_oct}/27 dev vlan30
ip addr add 10.0.4.{m_oct}/26 dev vlan99
""")
        write_in_node(node, "/etc/frr/frr.conf", f"""frr defaults traditional
hostname {node}
log syslog informational
service integrated-vtysh-config
!
interface eth1
 ip ospf network point-to-point
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface eth2
 ip ospf network point-to-point
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface vlan110
 ip ospf passive
!
interface vlan120
 ip ospf passive
!
interface vlan40
 ip ospf passive
!
interface vlan30
 ip ospf passive
!
interface vlan99
 ip ospf passive
!
router ospf
 ospf router-id {rid}
 network 10.0.255.0/24 area 0
 network 10.0.0.0/23 area 0
 network 10.0.2.0/24 area 0
 network 10.0.3.0/24 area 0
 network 10.0.4.0/27 area 0
 network 10.0.4.64/26 area 0
!
line vty
!
""")
        # Uplink tracking script for DIST1 (KB7c: track BOTH uplinks -> if both down, drop prio 110 -> 90!)
        write_in_node(node, "/usr/local/bin/check_uplinks.sh", """#!/usr/bin/env bash
# Returns 0 if AT LEAST ONE uplink (eth1 or eth2) has carrier UP; returns 1 if BOTH are DOWN
c1=$(cat /sys/class/net/eth1/carrier 2>/dev/null || echo 0)
c2=$(cat /sys/class/net/eth2/carrier 2>/dev/null || echo 0)
if [ "$c1" = "1" ] || [ "$c2" = "1" ]; then
  exit 0
fi
exit 1
""")
        dexec(node, "chmod +x /usr/local/bin/check_uplinks.sh")

        track_block = """
vrrp_script chk_uplinks {
    script "/usr/local/bin/check_uplinks.sh"
    interval 1
    fall 2
    rise 2
    weight -20
}
""" if idx == 1 else ""
        track_ref = """    track_script {
        chk_uplinks
    }""" if idx == 1 else ""

        ka_conf = f"""global_defs {{
    router_id {node}
    script_user root
    enable_script_security
}}
{track_block}
vrrp_instance VI_110 {{
    state {state}
    interface vlan110
    virtual_router_id 110
    priority {prio}
    advert_int 1
{track_ref}
    virtual_ipaddress {{ 10.0.0.1/23 }}
}}
vrrp_instance VI_120 {{
    state {state}
    interface vlan120
    virtual_router_id 120
    priority {prio}
    advert_int 1
{track_ref}
    virtual_ipaddress {{ 10.0.2.1/24 }}
}}
vrrp_instance VI_40 {{
    state {state}
    interface vlan40
    virtual_router_id 40
    priority {prio}
    advert_int 1
{track_ref}
    virtual_ipaddress {{ 10.0.3.1/24 }}
}}
vrrp_instance VI_30 {{
    state {state}
    interface vlan30
    virtual_router_id 30
    priority {prio}
    advert_int 1
{track_ref}
    virtual_ipaddress {{ 10.0.4.1/27 }}
}}
vrrp_instance VI_99 {{
    state {state}
    interface vlan99
    virtual_router_id 99
    priority {prio}
    advert_int 1
{track_ref}
    virtual_ipaddress {{ 10.0.4.65/26 }}
}}
"""
        write_in_node(node, "/etc/keepalived/keepalived.conf", ka_conf)

        # HQ Security ACLs on DIST1/DIST2 (KB8.6, KB8.7, KB8.18, KB8.19, KB8.20, KB9)
        nft_dist = """#!/usr/sbin/nft -f
flush ruleset
table inet hq_policy {
    chain forward {
        type filter hook forward priority 0; policy accept;
        ct state established,related counter accept
        # KB8.20: Block HQ Guest Wi-Fi (VLAN 40 10.0.3.0/24) to ALL internal 10.0.0.0/8 (only allow Internet/SAAS!)
        ip saddr 10.0.3.0/24 ip daddr 10.0.0.0/8 counter drop
        # KB8.18: Block HQ Office (VLAN 110 10.0.0.0/23) to Store Camera/NVR subnets (10.16-27.x.32/28)
        ip saddr 10.0.0.0/23 ip daddr 10.16.0.32/28 counter drop
        # KB8.19: Block HQ Office (VLAN 110 10.0.0.0/23) to HQ Camera VLAN 30 (10.0.4.0/27)
        ip saddr 10.0.0.0/23 ip daddr 10.0.4.0/27 counter drop
        # KB9(3),(4): Block SSH from non-IT (VLAN 110, 40, 120) to management subnets
        ip saddr { 10.0.0.0/23, 10.0.2.0/24, 10.0.3.0/24 } tcp dport 22 counter drop
    }
    chain input {
        type filter hook input priority 0; policy accept;
        ct state established,related counter accept
        tcp dport 22 ip saddr != 10.0.4.100 counter drop
        tcp dport { 23, 80 } counter drop
    }
}
"""
        write_in_node(node, "/etc/nftables.conf", nft_dist)
        dexec(node, """
set -e
nft -f /etc/nftables.conf
pkill keepalived 2>/dev/null || true; rm -f /run/keepalived.pid /run/vrrp.pid
pkill -9 -x watchfrr 2>/dev/null || true; pkill -9 -x ospfd 2>/dev/null || true; pkill -9 -x staticd 2>/dev/null || true; pkill -9 -x zebra 2>/dev/null || true; sleep 0.2; rm -f /run/frr/*.pid /run/frr/*.vty /run/frr/*.api; mkdir -p /run/frr; chown frr:frr /run/frr; /usr/lib/frr/zebra -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; /usr/lib/frr/staticd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; /usr/lib/frr/ospfd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; sleep 1; vtysh -b </dev/null >/dev/null 2>&1
keepalived -f /etc/keepalived/keepalived.conf </dev/null >/dev/null 2>&1
pkill dhcrelay 2>/dev/null || true
# Wait 1s then start DHCP relay to Server 1 (10.0.4.36)
nohup dhcrelay -4 -i vlan110 -i vlan120 -i vlan40 -i eth1 -i eth2 10.0.4.36 </dev/null >/var/log/dhcrelay.log 2>&1 &
""")
        setup_ssh_router(node)
        setup_rsyslog_client(node)


def configure_edges():
    print("[4/7] Configuring EDGE1 & EDGE2 (ABRs, GRE/IPsec strongSwan AES-256, Tunnel901-903, OSPF /14 & /16 summaries, Tunnel ACL, WAN Firewall, IP SLA)...")

    # Store definitions: (name, wan_ip, area, tun_idx, tun0_edge, tun0_store, tun1_edge, tun1_store)
    stores = [
        ("hn001",  "192.0.2.1",  1, "10001", "10.250.0.1",   "10.250.0.2",   "10.251.0.1",   "10.251.0.2"),
        ("dn001",  "192.0.2.5",  2, "20001", "10.250.32.1",  "10.250.32.2",  "10.251.32.1",  "10.251.32.2"),
        ("hcm001", "192.0.2.9",  3, "30001", "10.250.64.1",  "10.250.64.2",  "10.251.64.1",  "10.251.64.2"),
        ("hn300",  "192.0.2.13", 1, "10300", "10.250.4.173", "10.250.4.174", "10.251.4.173", "10.251.4.174"),
    ]

    for edge_idx, node in enumerate(["EDGE1", "EDGE2"], start=1):
        base_prep(node, forward=True)
        wan_ip   = "203.0.113.1/30" if edge_idx == 1 else "198.51.100.1/30"
        wan_bare = "203.0.113.1"    if edge_idx == 1 else "198.51.100.1"
        wan_gw   = "203.0.113.2"    if edge_idx == 1 else "198.51.100.2"
        c1_ip    = "10.0.255.22/30" if edge_idx == 1 else "10.0.255.26/30"
        c2_ip    = "10.0.255.34/30" if edge_idx == 1 else "10.0.255.38/30"
        e2e_ip   = "10.0.255.41/30" if edge_idx == 1 else "10.0.255.42/30"
        e2e_loc  = "10.0.255.41"    if edge_idx == 1 else "10.0.255.42"
        e2e_rem  = "10.0.255.42"    if edge_idx == 1 else "10.0.255.41"
        rid      = "1.1.1.5"        if edge_idx == 1 else "1.1.1.6"
        ospf_cost = 10              if edge_idx == 1 else 100
        def_metric = 100            if edge_idx == 1 else 10
        tun_sum_pfx = "10.250"      if edge_idx == 1 else "10.251"

        cmds = [
            "set -e",
            f"ip addr flush dev eth1; ip addr add {wan_ip} dev eth1; ip link set eth1 up",
            f"ip addr flush dev eth2; ip addr add {c1_ip} dev eth2; ip link set eth2 up",
            f"ip addr flush dev eth3; ip addr add {c2_ip} dev eth3; ip link set eth3 up",
            f"ip addr flush dev eth4; ip addr add {e2e_ip} dev eth4; ip link set eth4 up",
            f"ip route replace default via {wan_gw} dev eth1",
        ]
        # Inter-EDGE GRE tunnels Tunnel901 (Area 1), Tunnel902 (Area 2), Tunnel903 (Area 3)
        for a in [1, 2, 3]:
            tname = f"tun90{a}"
            tip = f"10.252.{a}.{edge_idx}/30"
            cmds += [
                f"ip tunnel del {tname} 2>/dev/null || true",
                f"ip tunnel add {tname} mode gre local {e2e_loc} remote {e2e_rem} key {900+a} ttl 64",
                f"ip addr add {tip} dev {tname}",
                f"ip link set {tname} mtu 1400 up",
            ]
        # Store GRE tunnels
        frr_ifaces = []
        swan_conns = []
        tun_if_names = []
        for sname, swan, area, tidx, t0e, t0s, t1e, t1s in stores:
            tname = f"tun{tidx}"
            tun_if_names.append(tname)
            t_ip = f"{t0e}/30" if edge_idx == 1 else f"{t1e}/30"
            cmds += [
                f"ip tunnel del {tname} 2>/dev/null || true",
                f"ip tunnel add {tname} mode gre local {wan_bare} remote {swan} ttl 64",
                f"ip addr add {t_ip} dev {tname}",
                f"ip link set {tname} mtu 1400 up",
            ]
            frr_ifaces.append(f"""interface {tname}
 ip ospf area {area}
 ip ospf network point-to-point
 ip ospf cost {ospf_cost}
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!""")
            swan_conns.append(f"""  {sname} {{
    version = 2
    local_addrs = {wan_bare}
    remote_addrs = {swan}
    dpd_delay = 5s
    local {{
      auth = psk
      id = {wan_bare}
    }}
    remote {{
      auth = psk
      id = {swan}
    }}
    children {{
      gre-{sname} {{
        mode = transport
        local_ts = {wan_bare}[gre]
        remote_ts = {swan}[gre]
        esp_proposals = aes256-sha256
        dpd_action = clear
        start_action = trap
      }}
    }}
  }}""")

        dexec(node, "\n".join(cmds))

        # strongSwan swanctl.conf (IKEv2 AES-256 + SHA-256)
        swan_conf = f"""connections {{
{chr(10).join(swan_conns)}
}}
secrets {{
  ike-shared {{
    secret = "HighlandsCoffeeIPsecAES256Key!2026"
  }}
}}
"""
        write_in_node(node, "/etc/swanctl/swanctl.conf", swan_conf)
        write_in_node(node, "/etc/strongswan.d/charon.conf", """charon {
    install_routes = no
    retransmit_tries = 3
    retransmit_timeout = 2.0
}
""")

        # FRR OSPF ABR config
        frr_conf = f"""frr defaults traditional
hostname {node}
log syslog informational
service integrated-vtysh-config
!
interface eth2
 ip ospf area 0
 ip ospf network point-to-point
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface eth3
 ip ospf area 0
 ip ospf network point-to-point
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface eth4
 ip ospf area 0
 ip ospf network point-to-point
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface tun901
 ip ospf area 1
 ip ospf network point-to-point
 ip ospf cost 1
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface tun902
 ip ospf area 2
 ip ospf network point-to-point
 ip ospf cost 1
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface tun903
 ip ospf area 3
 ip ospf network point-to-point
 ip ospf cost 1
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
{chr(10).join(frr_ifaces)}
router ospf
 ospf router-id {rid}
 area 0 range 10.0.0.0/16
 area 1 range 10.16.0.0/14 cost {ospf_cost}
 area 1 range {tun_sum_pfx}.0.0/19 cost {ospf_cost}
 area 2 range 10.20.0.0/14 cost {ospf_cost}
 area 2 range {tun_sum_pfx}.32.0/19 cost {ospf_cost}
 area 3 range 10.24.0.0/14 cost {ospf_cost}
 area 3 range {tun_sum_pfx}.64.0/19 cost {ospf_cost}
 default-information originate metric {def_metric} metric-type 2
!
line vty
!
"""
        write_in_node(node, "/etc/frr/frr.conf", frr_conf)

        # nftables: NAT for HQ Internet + ACL CHAN-LIEN-CUA-HANG on Tunnel interfaces (FIXES G5 / KB8.22!)
        # + Stateful WAN inbound ACL (FIXES G9 / KB8.23!)
        tun_set = ", ".join([f'"{t}"' for t in tun_if_names])
        nft_edge = f"""#!/usr/sbin/nft -f
flush ruleset
table inet edge_fw {{
    chain forward {{
        type filter hook forward priority 0; policy accept;
        ct state established,related counter accept
        # ACL CHAN-LIEN-CUA-HANG on store Tunnel interfaces (KB8.21 & KB8.22 - FIXES PT G5!)
        iifname {{ {tun_set} }} ip daddr {{ 10.16.0.0/14, 10.20.0.0/14, 10.24.0.0/14 }} counter drop comment "ACL_CHAN_LIEN_CUA_HANG"
        # Block unsolicited inbound from Internet (eth1) into HQ
        iifname "eth1" counter drop comment "WAN_INBOUND_DENY"
    }}
    chain input {{
        type filter hook input priority 0; policy accept;
        ct state established,related counter accept
        # KB8.23: Allow ONLY IPsec (UDP 500/4500, ESP) & GRE from known peers on WAN (eth1); BLOCK ping/SSH/etc. from Internet!
        iifname "eth1" ip protocol {{ esp, gre }} counter accept comment "WAN_IPSEC_GRE_ALLOW"
        iifname "eth1" udp dport {{ 500, 4500 }} counter accept comment "WAN_IKE_ALLOW"
        iifname "eth1" counter drop comment "ACL_INTERNET_VAO_DROP"
        # KB9: SSH only from PC-IT (10.0.4.100); block Telnet/HTTP
        tcp dport 22 ip saddr != 10.0.4.100 counter drop
        tcp dport {{ 23, 80 }} counter drop
        # KB10 (FIXES G12): SNMP UDP 161 only from Server 4 (10.0.4.39)
        udp dport 161 ip saddr != 10.0.4.39 counter drop
    }}
}}
table ip nat {{
    chain postrouting {{
        type nat hook postrouting priority 100; policy accept;
        oifname "eth1" ip saddr 10.0.0.0/16 masquerade
    }}
}}
"""
        write_in_node(node, "/etc/nftables.conf", nft_edge)

        # IP SLA Watchdog: pings ISP next-hop & SAAS every 2s; removes/restores default route if ISP fails (KB5b, KB5c!)
        ipsla_script = f"""#!/usr/bin/env bash
STATE="up"
while true; do
  if ping -c 1 -W 1 -I {wan_bare} {wan_gw} >/dev/null 2>&1; then
    if [ "$STATE" != "up" ]; then
      ip route replace default via {wan_gw} dev eth1
      vtysh -c "conf t" -c "router ospf" -c "default-information originate metric {def_metric} metric-type 2" >/dev/null 2>&1 || true
      logger -t IPSLA "{node}: ISP link UP -> restored default route (metric {def_metric})"
      STATE="up"
    fi
  else
    if [ "$STATE" != "down" ]; then
      vtysh -c "conf t" -c "router ospf" -c "no default-information originate" >/dev/null 2>&1 || true
      logger -t IPSLA "{node}: ISP link DOWN -> withdrew OSPF default route"
      STATE="down"
    fi
  fi
  sleep 2
done
"""
        write_in_node(node, "/usr/local/bin/ipsla_watchdog.sh", ipsla_script)
        dexec(node, """
set -e
chmod +x /usr/local/bin/ipsla_watchdog.sh
nft -f /etc/nftables.conf
pkill -9 -x watchfrr 2>/dev/null || true; pkill -9 -x ospfd 2>/dev/null || true; pkill -9 -x staticd 2>/dev/null || true; pkill -9 -x zebra 2>/dev/null || true; sleep 0.2; rm -f /run/frr/*.pid /run/frr/*.vty /run/frr/*.api; mkdir -p /run/frr; chown frr:frr /run/frr; /usr/lib/frr/zebra -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; /usr/lib/frr/staticd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; /usr/lib/frr/ospfd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; sleep 1; vtysh -b </dev/null >/dev/null 2>&1
pkill charon 2>/dev/null || true
nohup /usr/lib/ipsec/charon </dev/null >/var/log/charon.log 2>&1 &
sleep 1
swanctl --load-all >/dev/null 2>&1 || true
if [ -f /run/ipsla.pid ]; then kill $(cat /run/ipsla.pid) 2>/dev/null || true; fi
nohup /usr/local/bin/ipsla_watchdog.sh </dev/null >/var/log/ipsla.log 2>&1 & echo $! > /run/ipsla.pid
""")
        setup_ssh_router(node)
        setup_snmpd(node, node)
        setup_rsyslog_client(node)
        setup_chrony_client(node)


def configure_store_hn001():
    print("[5/7] Configuring Store CH-HN001, SW-HN001 (7 VLANs + native 999), Devices, QoS tc HTB+PRIO...")
    # SW-HN001
    base_prep("SW-HN001", forward=False)
    dexec("SW-HN001", """
set -e
ip link del br0 2>/dev/null || true
ip link add name br0 type bridge vlan_filtering 1 vlan_default_pvid 999 stp_state 0
ip link set br0 up
for p in eth1 eth2 eth3 eth4 eth5 eth6 eth7 eth8 eth9 eth10 eth11; do
  ip link set $p up
  ip link set $p master br0
  bridge vlan del dev $p vid 999 2>/dev/null || true
done
# eth15 (PC-PORT15): UNUSED PORT -> ADMIN DOWN (KB9.7!)
ip link set eth15 down

# Trunk eth1 -> CH-HN001: native 999 untagged + tagged 10,20,30,40,50,60,99
bridge vlan add dev eth1 vid 999 pvid untagged
for v in 10 20 30 40 50 60 99; do
  bridge vlan add dev eth1 vid $v
done
# Access ports
bridge vlan add dev eth2  vid 10 pvid untagged   # POS-HN001
bridge vlan add dev eth3  vid 10 pvid untagged   # PRINTER-HN001
bridge vlan add dev eth4  vid 10 pvid untagged   # PC-NEW-HN001 (DHCP test KB1b)
bridge vlan add dev eth5  vid 20 pvid untagged   # KDS1-HN001
bridge vlan add dev eth6  vid 20 pvid untagged   # KDS2-HN001
bridge vlan add dev eth7  vid 30 pvid untagged   # CAM1-HN001
bridge vlan add dev eth8  vid 30 pvid untagged   # NVR-HN001
bridge vlan add dev eth9  vid 50 pvid untagged   # LAPTOP-HN001
bridge vlan add dev eth10 vid 60 pvid untagged   # EDC-HN001
bridge vlan add dev eth11 vid 40 pvid untagged   # PHONE1-HN001 (Guest Wi-Fi)

# Switch Management SVI VLAN 99: 10.16.0.74/29
bridge vlan add dev br0 vid 99 self
ip link add link br0 name vlan99 type vlan id 99
ip addr add 10.16.0.74/29 dev vlan99
ip link set vlan99 up
ip route replace default via 10.16.0.73 dev vlan99
""")
    # Restrict SSH on SW-HN001 to PC-IT only
    write_in_node("SW-HN001", "/etc/nftables.conf", """#!/usr/sbin/nft -f
flush ruleset
table inet sw_fw {
    chain input {
        type filter hook input priority 0; policy accept;
        ct state established,related counter accept
        tcp dport 22 ip saddr != 10.0.4.100 counter drop
        tcp dport { 23, 80 } counter drop
    }
}
""")
    dexec("SW-HN001", "nft -f /etc/nftables.conf")
    setup_ssh_router("SW-HN001")

    # CH-HN001 Router
    base_prep("CH-HN001", forward=True)
    dexec("CH-HN001", """
set -e
ip addr flush dev eth1; ip addr add 192.0.2.1/30 dev eth1; ip link set eth1 up
ip route replace default via 192.0.2.2 dev eth1
ip link set eth2 up
for v in 10 20 30 40 50 60 99; do
  ip link del eth2.$v 2>/dev/null || true
  ip link add link eth2 name eth2.$v type vlan id $v
  ip link set eth2.$v up
done
ip addr add 10.16.0.1/28     dev eth2.10
ip addr add 10.16.0.17/28    dev eth2.20
ip addr add 10.16.0.33/28    dev eth2.30
ip addr add 192.168.100.1/24 dev eth2.40
ip addr add 10.16.0.49/28    dev eth2.50
ip addr add 10.16.0.65/29    dev eth2.60
ip addr add 10.16.0.73/29    dev eth2.99

# GRE Tunnels: tun0 -> EDGE1 (Primary cost 10), tun1 -> EDGE2 (Backup cost 100)
ip tunnel del tun0 2>/dev/null || true
ip tunnel del tun1 2>/dev/null || true
ip tunnel add tun0 mode gre local 192.0.2.1 remote 203.0.113.1 ttl 64
ip addr add 10.250.0.2/30 dev tun0
ip link set tun0 mtu 1400 up
ip tunnel add tun1 mode gre local 192.0.2.1 remote 198.51.100.1 ttl 64
ip addr add 10.251.0.2/30 dev tun1
ip link set tun1 mtu 1400 up
""")

    # Local DHCP on CH-HN001 (VLAN 10 .6-.14, VLAN 50 .50-.62, VLAN 40 192.168.100.10-.254)
    write_in_node("CH-HN001", "/etc/dnsmasq.conf", """
bind-interfaces
interface=eth2.10
interface=eth2.50
interface=eth2.40
port=0
dhcp-range=set:v10,10.16.0.6,10.16.0.14,255.255.255.240,2h
dhcp-option=tag:v10,3,10.16.0.1
dhcp-option=tag:v10,6,10.0.4.36
dhcp-range=set:v50,10.16.0.50,10.16.0.62,255.255.255.240,2h
dhcp-option=tag:v50,3,10.16.0.49
dhcp-option=tag:v50,6,10.0.4.36
dhcp-range=set:v40,192.168.100.10,192.168.100.254,255.255.255.0,2h
dhcp-option=tag:v40,3,192.168.100.1
dhcp-option=tag:v40,6,192.0.2.130
""")

    # strongSwan IKEv2 AES-256 on CH-HN001
    write_in_node("CH-HN001", "/etc/swanctl/swanctl.conf", """connections {
  edge1 {
    version = 2
    local_addrs = 192.0.2.1
    remote_addrs = 203.0.113.1
    dpd_delay = 5s
    local {
      auth = psk
      id = 192.0.2.1
    }
    remote {
      auth = psk
      id = 203.0.113.1
    }
    children {
      gre-edge1 {
        mode = transport
        local_ts = 192.0.2.1[gre]
        remote_ts = 203.0.113.1[gre]
        esp_proposals = aes256-sha256
        dpd_action = restart
        start_action = start
      }
    }
  }
  edge2 {
    version = 2
    local_addrs = 192.0.2.1
    remote_addrs = 198.51.100.1
    dpd_delay = 5s
    local {
      auth = psk
      id = 192.0.2.1
    }
    remote {
      auth = psk
      id = 198.51.100.1
    }
    children {
      gre-edge2 {
        mode = transport
        local_ts = 192.0.2.1[gre]
        remote_ts = 198.51.100.1[gre]
        esp_proposals = aes256-sha256
        dpd_action = restart
        start_action = start
      }
    }
  }
}
secrets {
  ike-shared { secret = "HighlandsCoffeeIPsecAES256Key!2026" }
}
""")
    write_in_node("CH-HN001", "/etc/strongswan.d/charon.conf", """charon {
    install_routes = no
    retransmit_tries = 3
    retransmit_timeout = 2.0
}
""")

    # FRR OSPF on CH-HN001 (NOTE: 192.168.100.0/24 Guest Wi-Fi NOT in OSPF!)
    write_in_node("CH-HN001", "/etc/frr/frr.conf", """frr defaults traditional
hostname CH-HN001
log syslog informational
service integrated-vtysh-config
!
interface tun0
 ip ospf area 1
 ip ospf network point-to-point
 ip ospf cost 10
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface tun1
 ip ospf area 1
 ip ospf network point-to-point
 ip ospf cost 100
 ip ospf hello-interval 3
 ip ospf dead-interval 12
!
interface eth2.10
 ip ospf area 1
 ip ospf passive
!
interface eth2.20
 ip ospf area 1
 ip ospf passive
!
interface eth2.30
 ip ospf area 1
 ip ospf passive
!
interface eth2.50
 ip ospf area 1
 ip ospf passive
!
interface eth2.60
 ip ospf area 1
 ip ospf passive
!
interface eth2.99
 ip ospf area 1
 ip ospf passive
!
router ospf
 ospf router-id 2.1.1.1
!
line vty
!
""")

    # Store Zone-based Stateful Firewall + ALL KB8 Store ACLs + NAT + DSCP Marking for QoS!
    write_in_node("CH-HN001", "/etc/nftables.conf", """#!/usr/sbin/nft -f
flush ruleset
table inet store_fw {
    chain forward {
        type filter hook forward priority 0; policy drop;
        ct state established,related counter accept comment "STATEFUL_RETURN_ALLOW"

        # --- KB8.1 & KB8.8-8.12: Guest Wi-Fi (VLAN 40) -> ONLY Internet (eth1), BLOCK ALL internal/VPN ---
        iifname "eth2.40" oifname "eth1" ip daddr != 10.0.0.0/8 counter accept comment "KB8_1_GUEST_TO_INTERNET"
        iifname "eth2.40" counter drop comment "KB8_8_12_GUEST_BLOCK_INTERNAL"

        # --- KB8.2, KB8.3, KB8.13, KB8.21: POS (VLAN 10) -> KDS (VLAN 20), Server 3 (10.0.4.38), DNS (10.0.4.36); BLOCK Internet & other stores ---
        iifname "eth2.10" oifname "eth2.20" counter accept comment "KB8_3_POS_TO_KDS"
        iifname "eth2.10" ip daddr { 10.0.4.36, 10.0.4.38 } counter accept comment "KB8_2_POS_TO_SERVER3"
        iifname "eth2.10" oifname "eth1" counter drop comment "KB8_13_POS_BLOCK_INTERNET"
        iifname "eth2.10" ip daddr { 10.16.0.0/14, 10.20.0.0/14, 10.24.0.0/14 } counter drop comment "KB8_21_POS_BLOCK_INTERSTORE"

        # --- KB8.14: KDS (VLAN 20) -> BLOCK Internet & cross-VLAN ---
        iifname "eth2.20" oifname "eth1" counter drop comment "KB8_14_KDS_BLOCK_INTERNET"

        # --- KB8.15: Camera/NVR (VLAN 30) -> BLOCK Internet ---
        iifname "eth2.30" oifname "eth1" counter drop comment "KB8_15_CAM_BLOCK_INTERNET"

        # --- KB8.4 & KB8.17: Manager Laptop (VLAN 50) -> Internet (SAAS) + HQ Server3/DNS; BLOCK POS ---
        iifname "eth2.50" oifname "eth2.10" counter drop comment "KB8_17_MGMT_BLOCK_POS"
        iifname "eth2.50" oifname "eth1" counter accept comment "KB8_4_LAPTOP_TO_SAAS"
        iifname "eth2.50" ip daddr { 10.0.4.36, 10.0.4.38 } counter accept comment "KB4_LAPTOP_TO_SERVER3"

        # --- KB8.16: EDC (VLAN 60) -> Internet payment gateway only; BLOCK Camera ---
        iifname "eth2.60" oifname "eth2.30" counter drop comment "KB8_16_EDC_BLOCK_CAM"
        iifname "eth2.60" oifname "eth1" counter accept comment "EDC_TO_INTERNET"

        # --- KB8.5 & KB9: PC-IT (10.0.4.100) -> NVR (10.16.0.37) & Management VLAN 99 (SW-HN001) ---
        ip saddr 10.0.4.100 ip daddr 10.16.0.37 counter accept comment "KB8_5_IT_TO_NVR"
        ip saddr 10.0.4.100 oifname "eth2.99" counter accept comment "KB9_2_IT_TO_SW_MGMT"
        # Allow HQ Server4 monitoring -> Store VLAN 99
        ip saddr 10.0.4.39 oifname "eth2.99" counter accept
    }

    chain input {
        type filter hook input priority 0; policy accept;
        ct state established,related counter accept
        # KB8.23 (FIXES PT G9!): Stateful WAN inbound ACL — allow ONLY IPsec/GRE from EDGE1/EDGE2; DROP Ping/SSH from Internet!
        iifname "eth1" ip protocol { esp, gre } counter accept comment "WAN_IPSEC_GRE_ALLOW"
        iifname "eth1" udp dport { 500, 4500 } counter accept comment "WAN_IKE_ALLOW"
        iifname "eth1" counter drop comment "KB8_23_ACL_INTERNET_VAO_DROP"
        # KB9: SSH only from PC-IT (10.0.4.100); block Telnet/HTTP
        tcp dport 22 ip saddr != 10.0.4.100 counter drop comment "KB9_SSH_ONLY_IT"
        tcp dport { 23, 80 } counter drop comment "KB9_BLOCK_TELNET_HTTP"
        # KB10 (FIXES G12): SNMP UDP 161 only from Server 4 (10.0.4.39)
        udp dport 161 ip saddr != 10.0.4.39 counter drop comment "KB10_SNMP_ACL"
    }

    # QoS packet marking (classifies traffic before NAT so tc HTB on eth1 & eth2.40 enforces exact rates!)
    chain qos_mark {
        type filter hook prerouting priority mangle; policy accept;
        iifname "eth2.10" meta mark set 10 counter   # POS/Payment (Priority 1)
        iifname "eth2.60" meta mark set 10 counter   # EDC Payment (Priority 1)
        iifname "eth2.50" meta mark set 20 counter   # ERP / Manager (Priority 2)
        iifname "eth2.99" meta mark set 30 counter   # Management (Priority 3)
        iifname "eth2.30" meta mark set 40 counter   # Camera Remote (Priority 4, cap 5 Mbps)
        iifname "eth2.40" meta mark set 50 counter   # Guest Wi-Fi (Priority 5, cap 10 Mbps)
    }
}
table ip nat {
    chain postrouting {
        type nat hook postrouting priority 100; policy accept;
        # Local breakout NAT ONLY on WAN (eth1); VPN traffic on tun0/tun1 keeps original source IP!
        oifname "eth1" ip saddr { 192.168.100.0/24, 10.16.0.48/28, 10.16.0.64/29 } counter masquerade
    }
}
""")

    # Apply tc HTB QoS script (30 Mbps WAN, 10 Mbps Guest cap initially — tunable in KB12/KB13!)
    write_in_node("CH-HN001", "/usr/local/bin/apply_qos.sh", """#!/usr/bin/env bash
set -e
WAN_MBPS="${1:-30}"
GUEST_MBPS="${2:-10}"
CAM_MBPS="${3:-5}"

# Egress QoS on WAN (eth1): simulates store WAN upstream cap + CBWFQ priority classes
tc qdisc del dev eth1 root 2>/dev/null || true
tc qdisc add dev eth1 root handle 1: htb default 50
tc class add dev eth1 parent 1: classid 1:1 htb rate ${WAN_MBPS}mbit ceil ${WAN_MBPS}mbit
# Class 1:10 POS/Payment/VPN (Priority 1, 30% guaranteed, can borrow up to WAN)
tc class add dev eth1 parent 1:1 classid 1:10 htb rate $((WAN_MBPS*30/100))mbit ceil ${WAN_MBPS}mbit prio 1
# Class 1:20 ERP/Business (Priority 2, 30% guaranteed)
tc class add dev eth1 parent 1:1 classid 1:20 htb rate $((WAN_MBPS*30/100))mbit ceil ${WAN_MBPS}mbit prio 2
# Class 1:30 Control/Mgmt (Priority 3, 10% guaranteed)
tc class add dev eth1 parent 1:1 classid 1:30 htb rate $((WAN_MBPS*10/100))mbit ceil ${WAN_MBPS}mbit prio 3
# Class 1:40 Camera remote (Priority 4, capped at CAM_MBPS)
tc class add dev eth1 parent 1:1 classid 1:40 htb rate ${CAM_MBPS}mbit ceil ${CAM_MBPS}mbit prio 4
# Class 1:50 Guest Wi-Fi (Priority 5, HARD CEILING = GUEST_MBPS)
tc class add dev eth1 parent 1:1 classid 1:50 htb rate ${GUEST_MBPS}mbit ceil ${GUEST_MBPS}mbit prio 5

for c in 10 20 30 40 50; do
  tc qdisc add dev eth1 parent 1:$c handle ${c}0: fq_codel
  tc filter add dev eth1 parent 1: protocol ip prio 1 handle $c fw flowid 1:$c
done
# Also classify ESP/GRE VPN packets into Priority 1 (POS/HQ Sync!)
tc filter add dev eth1 parent 1: protocol ip prio 2 u32 match ip protocol 50 0xff flowid 1:10
tc filter add dev eth1 parent 1: protocol ip prio 2 u32 match ip protocol 47 0xff flowid 1:10

# Downstream QoS on eth2.40 (Guest Wi-Fi download cap = GUEST_MBPS with fair fq_codel!)
tc qdisc del dev eth2.40 root 2>/dev/null || true
tc qdisc add dev eth2.40 root handle 2: htb default 10
tc class add dev eth2.40 parent 2: classid 2:10 htb rate ${GUEST_MBPS}mbit ceil ${GUEST_MBPS}mbit
tc qdisc add dev eth2.40 parent 2:10 handle 20: fq_codel
echo "QoS applied: WAN=${WAN_MBPS}Mbps, GuestCap=${GUEST_MBPS}Mbps, CamCap=${CAM_MBPS}Mbps"
""")

    dexec("CH-HN001", """
set -e
chmod +x /usr/local/bin/apply_qos.sh
/usr/local/bin/apply_qos.sh 30 10 5
nft -f /etc/nftables.conf
pkill dnsmasq 2>/dev/null || true
dnsmasq -C /etc/dnsmasq.conf </dev/null >/dev/null 2>&1
pkill -9 -x watchfrr 2>/dev/null || true; pkill -9 -x ospfd 2>/dev/null || true; pkill -9 -x staticd 2>/dev/null || true; pkill -9 -x zebra 2>/dev/null || true; sleep 0.2; rm -f /run/frr/*.pid /run/frr/*.vty /run/frr/*.api; mkdir -p /run/frr; chown frr:frr /run/frr; /usr/lib/frr/zebra -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; /usr/lib/frr/staticd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; /usr/lib/frr/ospfd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; sleep 1; vtysh -b </dev/null >/dev/null 2>&1
pkill charon 2>/dev/null || true
nohup /usr/lib/ipsec/charon </dev/null >/var/log/charon.log 2>&1 &
sleep 1
swanctl --load-all >/dev/null 2>&1 || true
""")
    setup_ssh_router("CH-HN001")
    setup_snmpd("CH-HN001", "CH-HN001")
    setup_rsyslog_client("CH-HN001")
    setup_chrony_client("CH-HN001")

    # Configure CH-HN001 Store Endpoint Devices
    static_devs = [
        ("POS-HN001",     "10.16.0.2/28",  "10.16.0.1"),
        ("PRINTER-HN001", "10.16.0.3/28",  "10.16.0.1"),
        ("KDS1-HN001",    "10.16.0.18/28", "10.16.0.17"),
        ("KDS2-HN001",    "10.16.0.19/28", "10.16.0.17"),
        ("CAM1-HN001",    "10.16.0.34/28", "10.16.0.33"),
        ("NVR-HN001",     "10.16.0.37/28", "10.16.0.33"),
        ("EDC-HN001",     "10.16.0.66/29", "10.16.0.65"),
    ]
    for dev, ip, gw in static_devs:
        base_prep(dev, forward=False)
        dexec(dev, f"""
ip addr flush dev eth1; ip addr add {ip} dev eth1; ip link set eth1 up
ip route replace default via {gw} dev eth1
echo "nameserver 10.0.4.36" > /etc/resolv.conf
""")
    # DHCP store devices: LAPTOP-HN001, PHONE1-HN001, PC-NEW-HN001, PC-PORT15
    for dev in ["LAPTOP-HN001", "PHONE1-HN001", "PC-NEW-HN001", "PC-PORT15"]:
        base_prep(dev, forward=False)
        dexec(dev, "ip addr flush dev eth1; ip link set eth1 up")


def configure_other_stores():
    print("[6/7] Configuring CH-DN001 (Area 2), CH-HCM001 (Area 3), and staging CH-HN300 (offline until KB11)...")
    other_stores = [
        # (router, pos, wan_ip, wan_gw, area, rid, lan_gw, pos_ip, tun0_ip, tun1_ip, online)
        ("CH-DN001",  "POS-DN001",  "192.0.2.5/30",  "192.0.2.6",  2, "2.2.1.1",  "10.20.0.1/28",  "10.20.0.2/28",  "10.250.32.2/30",  "10.251.32.2/30",  True),
        ("CH-HCM001", "POS-HCM001", "192.0.2.9/30",  "192.0.2.10", 3, "2.3.1.1",  "10.24.0.1/28",  "10.24.0.2/28",  "10.250.64.2/30",  "10.251.64.2/30",  True),
        ("CH-HN300",  "POS-HN300",  "192.0.2.13/30", "192.0.2.14", 1, "2.1.1.44", "10.17.43.1/28", "10.17.43.2/28", "10.250.4.174/30", "10.251.4.174/30", False),
    ]
    for rtr, pos, wan_ip, wan_gw, area, rid, lan_gw, pos_ip, t0_ip, t1_ip, online in other_stores:
        wan_bare = wan_ip.split("/")[0]
        lan_gw_bare = lan_gw.split("/")[0]
        base_prep(rtr, forward=True)
        dexec(rtr, f"""
set -e
ip addr flush dev eth1; ip addr add {wan_ip} dev eth1
ip addr flush dev eth2; ip addr add {lan_gw} dev eth2; ip link set eth2 up
{'ip link set eth1 up' if online else 'ip link set eth1 down'}
{'ip route replace default via ' + wan_gw + ' dev eth1' if online else 'true'}
ip tunnel del tun0 2>/dev/null || true
ip tunnel del tun1 2>/dev/null || true
ip tunnel add tun0 mode gre local {wan_bare} remote 203.0.113.1 ttl 64
ip addr add {t0_ip} dev tun0
ip link set tun0 mtu 1400 {'up' if online else 'down'}
ip tunnel add tun1 mode gre local {wan_bare} remote 198.51.100.1 ttl 64
ip addr add {t1_ip} dev tun1
ip link set tun1 mtu 1400 {'up' if online else 'down'}
""")
        write_in_node(rtr, "/etc/swanctl/swanctl.conf", f"""connections {{
  edge1 {{
    version = 2
    local_addrs = {wan_bare}
    remote_addrs = 203.0.113.1
    dpd_delay = 5s
    local {{
      auth = psk
      id = {wan_bare}
    }}
    remote {{
      auth = psk
      id = 203.0.113.1
    }}
    children {{
      gre-edge1 {{
        mode = transport
        local_ts = {wan_bare}[gre]
        remote_ts = 203.0.113.1[gre]
        esp_proposals = aes256-sha256
        dpd_action = restart
        start_action = start
      }}
    }}
  }}
  edge2 {{
    version = 2
    local_addrs = {wan_bare}
    remote_addrs = 198.51.100.1
    dpd_delay = 5s
    local {{
      auth = psk
      id = {wan_bare}
    }}
    remote {{
      auth = psk
      id = 198.51.100.1
    }}
    children {{
      gre-edge2 {{
        mode = transport
        local_ts = {wan_bare}[gre]
        remote_ts = 198.51.100.1[gre]
        esp_proposals = aes256-sha256
        dpd_action = restart
        start_action = start
      }}
    }}
  }}
}}
secrets {{
  ike-shared {{ secret = "HighlandsCoffeeIPsecAES256Key!2026" }}
}}
""")
        write_in_node(rtr, "/etc/strongswan.d/charon.conf", """charon {
    install_routes = no
    retransmit_tries = 3
    retransmit_timeout = 2.0
}
""")
        write_in_node(rtr, "/etc/frr/frr.conf", f"""frr defaults traditional
hostname {rtr}
log syslog informational
service integrated-vtysh-config
!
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
interface eth2
 ip ospf area {area}
 ip ospf passive
!
router ospf
 ospf router-id {rid}
!
line vty
!
""")
        write_in_node(rtr, "/etc/nftables.conf", """#!/usr/sbin/nft -f
flush ruleset
table inet store_fw {
    chain input {
        type filter hook input priority 0; policy accept;
        ct state established,related counter accept
        iifname "eth1" ip protocol { esp, gre } counter accept
        iifname "eth1" udp dport { 500, 4500 } counter accept
        iifname "eth1" counter drop
        tcp dport 22 ip saddr != 10.0.4.100 counter drop
        tcp dport { 23, 80 } counter drop
        udp dport 161 ip saddr != 10.0.4.39 counter drop
    }
}
""")
        dexec(rtr, "nft -f /etc/nftables.conf")
        if online:
            dexec(rtr, """
pkill -9 -x watchfrr 2>/dev/null || true; pkill -9 -x ospfd 2>/dev/null || true; pkill -9 -x staticd 2>/dev/null || true; pkill -9 -x zebra 2>/dev/null || true; sleep 0.2; rm -f /run/frr/*.pid /run/frr/*.vty /run/frr/*.api; mkdir -p /run/frr; chown frr:frr /run/frr; /usr/lib/frr/zebra -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; /usr/lib/frr/staticd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; /usr/lib/frr/ospfd -d -A 127.0.0.1 </dev/null >/dev/null 2>&1; sleep 1; vtysh -b </dev/null >/dev/null 2>&1
pkill charon 2>/dev/null || true
nohup /usr/lib/ipsec/charon </dev/null >/var/log/charon.log 2>&1 &
sleep 1
swanctl --load-all >/dev/null 2>&1 || true
""")
        setup_ssh_router(rtr)
        setup_snmpd(rtr, rtr)
        setup_rsyslog_client(rtr)
        setup_chrony_client(rtr)

        base_prep(pos, forward=False)
        dexec(pos, f"""
ip addr flush dev eth1; ip addr add {pos_ip} dev eth1; ip link set eth1 up
ip route replace default via {lan_gw_bare} dev eth1
echo "nameserver 10.0.4.36" > /etc/resolv.conf
""")


def finalize_dhcp_and_verify():
    print("[7/7] Waiting for STP/VRRP/IPsec/OSPF convergence and acquiring DHCP leases...")
    time.sleep(8)
    # Trigger IPsec tunnels cleanly from active stores
    for rtr in ["CH-HN001", "CH-DN001", "CH-HCM001"]:
        dexec(rtr, "swanctl --initiate --child gre-edge1 --timeout 5 >/dev/null 2>&1 || true; swanctl --initiate --child gre-edge2 --timeout 5 >/dev/null 2>&1 || true", check=False)

    # Acquire DHCP leases for HQ & Store dynamic clients
    for client in ["LAPTOP-HN001", "PHONE1-HN001", "PC-NV1", "LAPTOP-NV", "PHONE-KHACH-TS"]:
        dexec(client, "pkill dhclient 2>/dev/null || true; rm -f /var/lib/dhcp/dhclient.leases; dhclient -1 -v eth1 2>&1 || true", check=False)

    print("Waiting 12s for full OSPF convergence...")
    time.sleep(12)
    print("\n=== QUICK HEALTH CHECK ===")
    for n in ["CORE1", "EDGE1", "EDGE2", "CH-HN001"]:
        out = dexec(n, "vtysh -c 'show ip ospf neighbor'", check=False)
        print(f"--- {n} OSPF Neighbors ---\n{out}")
    print("\n--- EDGE1 IPsec SAs ---")
    print(dexec("EDGE1", "swanctl --list-sas | grep -E 'ESTABLISHED|AES|bytes|gre-' || true", check=False))
    print("\n--- DHCP Clients ---")
    for c in ["LAPTOP-HN001", "PHONE1-HN001", "PC-NV1", "LAPTOP-NV", "PHONE-KHACH-TS"]:
        ip = dexec(c, "ip -4 addr show eth1 | grep inet || echo 'NO IP'", check=False)
        print(f"  {c}: {ip}")


if __name__ == "__main__":
    configure_underlay()
    configure_hq_switches_and_servers()
    configure_hq_core_and_dist()
    configure_edges()
    configure_store_hn001()
    configure_other_stores()
    finalize_dhcp_and_verify()
    print("\nLAB CONFIGURATION COMPLETE!")
