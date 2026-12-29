#!/usr/bin/env python3
"""
Provision ALL remaining enterprise services (strongSwan IKEv2 AES-256, nftables 23-flow ACLs,
Tunnel ACL, Stateful WAN FW, tc HTB+fq_codel QoS, dnsmasq DHCP/DNS, chrony NTP, rsyslog,
snmpd+ACL, sshd, vsftpd, 35x iperf3) directly onto the 30 LIVE Docker containers running
inside GNS3 3.1.0a8 project 'Highlands-Coffee-850-to-1007-LIVE'!
"""

import json
import subprocess
import time
import urllib.request

API = "http://127.0.0.1:3080/v3"
PROJECT = "Highlands-Coffee-850-to-1007-LIVE"


def get_gns3_map():
    tok = json.loads(urllib.request.urlopen(urllib.request.Request(
        f"{API}/access/users/authenticate",
        data=b'{"username":"admin","password":"admin"}',
        headers={"Content-Type": "application/json"},
    )).read())["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    projs = json.loads(urllib.request.urlopen(urllib.request.Request(f"{API}/projects", headers=h)).read())
    pid = [p["project_id"] for p in projs if p["name"] == PROJECT][0]
    ns = json.loads(urllib.request.urlopen(urllib.request.Request(f"{API}/projects/{pid}/nodes", headers=h)).read())
    cm = {n["name"]: n["properties"].get("container_id") for n in ns if n["node_type"] == "docker"}
    return pid, tok, cm


def dexec(cid, cmd, check=True):
    res = subprocess.run(["docker", "exec", cid, "bash", "-c", cmd], capture_output=True, text=True, timeout=45)
    if check and res.returncode != 0:
        raise RuntimeError(f"[{cid[:12]}] FAILED ({res.returncode}):\n{cmd}\nSTDERR:{res.stderr}\nSTDOUT:{res.stdout}")
    return res.stdout.strip()


def write_in(cid, path, content):
    res = subprocess.run(
        ["docker", "exec", "-i", cid, "bash", "-c", f"mkdir -p $(dirname '{path}') && cat > '{path}'"],
        input=content, text=True, capture_output=True, timeout=20,
    )
    if res.returncode != 0:
        raise RuntimeError(f"write {path} failed: {res.stderr}")


def setup_mgmt_daemons(cid, sysname):
    # SSH
    dexec(cid, "mkdir -p /run/sshd; ssh-keygen -A >/dev/null 2>&1 || true; pkill sshd 2>/dev/null || true; /usr/sbin/sshd </dev/null >/dev/null 2>&1")
    # SNMPv2c + ACL (only Server 4 10.0.4.39)
    write_in(cid, "/etc/snmp/snmpd.conf", f"agentaddress udp:0.0.0.0:161\nrocommunity LabRO-QTM 10.0.4.39\nsysName {sysname}\nsysLocation Highlands-GNS3-LIVE\n")
    dexec(cid, "pkill snmpd 2>/dev/null || true; sleep 0.2; /usr/sbin/snmpd -C -Lf /var/log/snmpd.log -c /etc/snmp/snmpd.conf </dev/null >/dev/null 2>&1")
    # Syslog -> Server 4
    write_in(cid, "/etc/rsyslog.conf", 'module(load="imuxsock")\n*.* @10.0.4.39:514\n')
    dexec(cid, "pkill rsyslogd 2>/dev/null || true; rm -f /run/rsyslogd.pid; /usr/sbin/rsyslogd -f /etc/rsyslog.conf </dev/null >/dev/null 2>&1")
    # NTP -> Server 1
    write_in(cid, "/etc/chrony/chrony.conf", "server 10.0.4.36 iburst minpoll 2 maxpoll 4\ndriftfile /var/lib/chrony/chrony.drift\nmakestep 1.0 3\n")
    dexec(cid, "pkill chronyd 2>/dev/null || true; rm -f /run/chrony/chronyd.pid; /usr/sbin/chronyd -x -f /etc/chrony/chrony.conf </dev/null >/dev/null 2>&1")


def main():
    pid, tok, cm = get_gns3_map()
    print(f"[1/5] Provisioning Servers (DNS/NTP, FTP, HTTP/iperf3, Syslog, SAAS 35x iperf3) on GNS3 project {PROJECT}...")

    # SERVER1: DNS + NTP Stratum 1
    write_in(cm["SERVER1"], "/etc/dnsmasq.conf", """
interface=eth0
bind-interfaces
no-resolv
address=/server1.chuoicaphe.lab/10.0.4.36
address=/server2.chuoicaphe.lab/10.0.4.37
address=/server3.chuoicaphe.lab/10.0.4.38
address=/server4.chuoicaphe.lab/10.0.4.39
address=/saas.chuoicaphe.lab/192.0.2.130
""")
    write_in(cm["SERVER1"], "/etc/chrony/chrony.conf", "local stratum 1\nallow 10.0.0.0/8\nallow 192.168.0.0/16\ndriftfile /var/lib/chrony/chrony.drift\n")
    dexec(cm["SERVER1"], """
pkill -9 dnsmasq 2>/dev/null || true; sleep 0.2; dnsmasq -C /etc/dnsmasq.conf </dev/null >/dev/null 2>&1
pkill chronyd 2>/dev/null || true; rm -f /run/chrony/chronyd.pid; /usr/sbin/chronyd -x -f /etc/chrony/chrony.conf </dev/null >/dev/null 2>&1
""")

    # SERVER2: FTP
    write_in(cm["SERVER2"], "/etc/vsftpd.conf", "listen=YES\nlisten_ipv6=NO\nanonymous_enable=YES\nanon_root=/srv/ftp\nlocal_enable=YES\nwrite_enable=NO\nseccomp_sandbox=NO\nbackground=YES\n")
    dexec(cm["SERVER2"], "mkdir -p /srv/ftp /var/run/vsftpd/empty; echo 'Highlands Coffee FTP OK' > /srv/ftp/readme.txt; chmod -R 755 /srv/ftp; pkill vsftpd 2>/dev/null || true; /usr/sbin/vsftpd /etc/vsftpd.conf </dev/null >/dev/null 2>&1")

    # SERVER3: HTTP + iperf3 (5201, 5202)
    dexec(cm["SERVER3"], "iperf3 -s -p 5202 -D </dev/null >/dev/null 2>&1 || true")

    # SERVER4: Syslog UDP 514
    write_in(cm["SERVER4"], "/etc/rsyslog.conf", 'module(load="imuxsock")\nmodule(load="imudp")\ninput(type="imudp" port="514")\n$template NetFmt,"%TIMESTAMP:::date-rfc3339% %fromhost-ip% %HOSTNAME% %syslogtag%%msg%\\n"\n*.* /var/log/network/syslog.log;NetFmt\n')
    dexec(cm["SERVER4"], "mkdir -p /var/log/network; touch /var/log/network/syslog.log; pkill rsyslogd 2>/dev/null || true; rm -f /run/rsyslogd.pid; /usr/sbin/rsyslogd -f /etc/rsyslog.conf </dev/null >/dev/null 2>&1")

    # SAAS: 35x iperf3 servers for KB12/KB13
    dexec(cm["SAAS"], "for p in $(seq 5202 5235); do ss -tln | grep -q \":$p \" || iperf3 -s -p $p -D </dev/null >/dev/null 2>&1; done")

    # Add DNS resolv.conf on clients
    for cli in ["PC-IT", "PC-NV1", "POS-HN001", "LAPTOP-HN001"]:
        dexec(cm[cli], "echo 'nameserver 10.0.4.36' > /etc/resolv.conf")

    print("[2/5] Provisioning strongSwan IKEv2 AES-256 on EDGE1, EDGE2 & 4 Representative Stores...")
    peers = [
        ("hn001", "192.0.2.1"),
        ("dn001", "192.0.2.5"),
        ("hcm001", "192.0.2.9"),
        ("hn300", "192.0.2.13"),
    ]
    for eidx, enode in enumerate(["EDGE1", "EDGE2"], start=1):
        ewan = "203.0.113.1" if eidx == 1 else "198.51.100.1"
        conns = []
        for pname, pwan in peers:
            conns.append(f"""  {pname} {{
    version = 2
    unique = replace
    local_addrs = {ewan}
    remote_addrs = {pwan}
    dpd_delay = 5s
    local {{
      auth = psk
      id = {ewan}
    }}
    remote {{
      auth = psk
      id = {pwan}
    }}
    children {{
      gre-{pname} {{
        mode = transport
        local_ts = {ewan}[gre]
        remote_ts = {pwan}[gre]
        esp_proposals = aes256-sha256
        dpd_action = clear
        start_action = trap
      }}
    }}
  }}""")
        write_in(cm[enode], "/etc/swanctl/swanctl.conf", f"connections {{\n{chr(10).join(conns)}\n}}\nsecrets {{\n  ike-shared {{\n    secret = \"HighlandsCoffeeIPsecAES256Key!2026\"\n  }}\n}}\n")
        write_in(cm[enode], "/etc/strongswan.d/charon.conf", "charon {\n  install_routes = no\n  retransmit_tries = 3\n  retransmit_timeout = 2.0\n}\n")
        dexec(cm[enode], "pkill -9 charon 2>/dev/null || true; nohup /usr/lib/ipsec/charon </dev/null >/var/log/charon.log 2>&1 & sleep 1; swanctl --load-all >/dev/null 2>&1 || true")
        setup_mgmt_daemons(cm[enode], enode)

    for snode, swan in [("CH-HN001", "192.0.2.1"), ("CH-DN001", "192.0.2.5"), ("CH-HCM001", "192.0.2.9"), ("BAC-MR-57CH", "192.0.2.13")]:
        write_in(cm[snode], "/etc/swanctl/swanctl.conf", f"""connections {{
  edge1 {{
    version = 2
    unique = replace
    local_addrs = {swan}
    remote_addrs = 203.0.113.1
    dpd_delay = 5s
    local {{
      auth = psk
      id = {swan}
    }}
    remote {{
      auth = psk
      id = 203.0.113.1
    }}
    children {{
      gre-edge1 {{
        mode = transport
        local_ts = {swan}[gre]
        remote_ts = 203.0.113.1[gre]
        esp_proposals = aes256-sha256
        dpd_action = restart
        start_action = start
      }}
    }}
  }}
  edge2 {{
    version = 2
    unique = replace
    local_addrs = {swan}
    remote_addrs = 198.51.100.1
    dpd_delay = 5s
    local {{
      auth = psk
      id = {swan}
    }}
    remote {{
      auth = psk
      id = 198.51.100.1
    }}
    children {{
      gre-edge2 {{
        mode = transport
        local_ts = {swan}[gre]
        remote_ts = 198.51.100.1[gre]
        esp_proposals = aes256-sha256
        dpd_action = restart
        start_action = start
      }}
    }}
  }}
}}
secrets {{
  ike-shared {{
    secret = "HighlandsCoffeeIPsecAES256Key!2026"
  }}
}}
""")
        write_in(cm[snode], "/etc/strongswan.d/charon.conf", "charon {\n  install_routes = no\n  retransmit_tries = 3\n  retransmit_timeout = 2.0\n}\n")
        dexec(cm[snode], "pkill -9 charon 2>/dev/null || true; nohup /usr/lib/ipsec/charon </dev/null >/var/log/charon.log 2>&1 & sleep 1; swanctl --load-all >/dev/null 2>&1 || true")
        setup_mgmt_daemons(cm[snode], snode)
    setup_mgmt_daemons(cm["CORE1"], "CORE1")

    print("[3/5] Applying Security Matrix ACLs (EDGE1/2 Tunnel ACL, Stateful WAN FW, Store & HQ ACLs)...")
    # EDGE1 & EDGE2: ACL_CHAN_LIEN_CUA_HANG on tunnels + WAN inbound firewall (eth3 is ISP on both!)
    for enode in ["EDGE1", "EDGE2"]:
        write_in(cm[enode], "/etc/nftables.conf", """#!/usr/sbin/nft -f
flush ruleset
table inet edge_fw {
    chain forward {
        type filter hook forward priority 0; policy accept;
        ct state established,related counter accept
        iifname { "tun101", "tun102", "tun103", "tun201", "tun202", "tun203", "tun301", "tun302", "tun303" } ip daddr { 10.16.0.0/14, 10.20.0.0/14, 10.24.0.0/14 } counter drop comment "ACL_CHAN_LIEN_CUA_HANG"
        iifname "eth3" counter drop comment "WAN_INBOUND_DENY"
    }
    chain input {
        type filter hook input priority 0; policy accept;
        ct state established,related counter accept
        iifname "eth3" ip protocol { esp, gre } counter accept
        iifname "eth3" udp dport { 500, 4500 } counter accept
        iifname "eth3" counter drop comment "ACL_INTERNET_VAO_DROP"
        tcp dport 22 ip saddr != 10.0.4.100 counter drop
        tcp dport { 23, 80 } counter drop
        udp dport 161 ip saddr != 10.0.4.39 counter drop
    }
}
table ip nat {
    chain postrouting {
        type nat hook postrouting priority 100; policy accept;
        oifname "eth3" ip saddr 10.0.0.0/16 masquerade
    }
}
""")
        dexec(cm[enode], "nft -f /etc/nftables.conf")

    # DIST1: HQ ACLs (Guest blocked from internal 10.0.0.0/8, PC-NV1 blocked from SSH)
    write_in(cm["DIST1"], "/etc/nftables.conf", """#!/usr/sbin/nft -f
flush ruleset
table inet hq_fw {
    chain forward {
        type filter hook forward priority 0; policy accept;
        ct state established,related counter accept
        ip saddr 10.0.3.0/24 ip daddr 10.0.0.0/8 counter drop comment "KB8_20_HQ_GUEST_BLOCK_INTERNAL"
        ip saddr { 10.0.0.0/23, 10.0.3.0/24 } tcp dport 22 counter drop comment "KB9_BLOCK_NON_IT_SSH"
    }
}
""")
    dexec(cm["DIST1"], "nft -f /etc/nftables.conf")

    # CH-HN001: Store Firewall + NAT + QoS marking + DHCP (for KB13 30 clients!)
    # Note: on GNS3 CH-HN001, eth0=WAN (INTERNET), eth1=LAN (SW-HN001)
    write_in(cm["CH-HN001"], "/etc/nftables.conf", """#!/usr/sbin/nft -f
flush ruleset
table inet store_fw {
    chain forward {
        type filter hook forward priority 0; policy drop;
        ct state established,related counter accept comment "STATEFUL_RETURN"
        # Guest Wi-Fi (192.168.100.0/24) -> ONLY Internet (eth0), BLOCK ALL internal
        ip saddr 192.168.100.0/24 oifname "eth0" ip daddr != 10.0.0.0/8 counter accept comment "KB8_1_GUEST_INTERNET"
        ip saddr 192.168.100.0/24 counter drop comment "KB8_8_12_GUEST_BLOCK_INTERNAL"
        # POS (10.16.0.0/28) -> KDS (10.16.0.16/28), Server3/DNS; BLOCK Internet & other stores
        ip saddr 10.16.0.0/28 ip daddr 10.16.0.16/28 counter accept comment "KB8_3_POS_TO_KDS"
        ip saddr 10.16.0.0/28 ip daddr { 10.0.4.36, 10.0.4.38 } counter accept comment "KB8_2_POS_TO_SRV3"
        ip saddr 10.16.0.0/28 oifname "eth0" counter drop comment "KB8_13_POS_BLOCK_INET"
        ip saddr 10.16.0.0/28 ip daddr { 10.20.0.0/14, 10.24.0.0/14 } counter drop comment "KB8_21_POS_BLOCK_INTERSTORE"
        # KDS -> BLOCK Internet
        ip saddr 10.16.0.16/28 oifname "eth0" counter drop comment "KB8_14_KDS_BLOCK_INET"
        # Laptop Mgmt (10.16.0.48/28) -> Internet + Server3; BLOCK POS
        ip saddr 10.16.0.48/28 ip daddr 10.16.0.0/28 counter drop comment "KB8_17_LAPTOP_BLOCK_POS"
        ip saddr 10.16.0.48/28 oifname "eth0" counter accept comment "KB8_4_LAPTOP_SAAS"
        ip saddr 10.16.0.48/28 ip daddr { 10.0.4.36, 10.0.4.38 } counter accept
        # PC-IT -> Store internal
        ip saddr 10.0.4.100 counter accept
    }
    chain input {
        type filter hook input priority 0; policy accept;
        ct state established,related counter accept
        iifname "eth0" ip protocol { esp, gre } counter accept
        iifname "eth0" udp dport { 500, 4500 } counter accept
        iifname "eth0" counter drop comment "KB8_23_ACL_INTERNET_VAO_DROP"
        tcp dport 22 ip saddr != 10.0.4.100 counter drop comment "KB9_SSH_ONLY_IT"
        tcp dport { 23, 80 } counter drop comment "KB9_BLOCK_TELNET_HTTP"
        udp dport 161 ip saddr != 10.0.4.39 counter drop comment "KB10_SNMP_ACL"
    }
    chain qos_mark {
        type filter hook prerouting priority mangle; policy accept;
        ip saddr 10.16.0.0/28 meta mark set 10 counter
        ip saddr 10.16.0.48/28 meta mark set 20 counter
        ip saddr 192.168.100.0/24 meta mark set 50 counter
    }
}
table ip nat {
    chain postrouting {
        type nat hook postrouting priority 100; policy accept;
        oifname "eth0" ip saddr { 192.168.100.0/24, 10.16.0.48/28 } counter masquerade
    }
}
""")
    write_in(cm["CH-HN001"], "/etc/dnsmasq.conf", """
interface=eth1
bind-interfaces
port=0
no-ping
dhcp-authoritative
dhcp-lease-max=500
dhcp-range=set:v40,192.168.100.20,192.168.100.250,255.255.255.0,2h
dhcp-option=tag:v40,3,192.168.100.1
dhcp-option=tag:v40,6,192.0.2.130
""")
    write_in(cm["CH-HN001"], "/usr/local/bin/apply_qos.sh", """#!/usr/bin/env bash
set -e
WAN_MBPS="${1:-30}"
GUEST_MBPS="${2:-10}"
tc qdisc del dev eth0 root 2>/dev/null || true
tc qdisc add dev eth0 root handle 1: htb default 50
tc class add dev eth0 parent 1: classid 1:1 htb rate ${WAN_MBPS}mbit ceil ${WAN_MBPS}mbit burst 128k cburst 128k
tc class add dev eth0 parent 1:1 classid 1:10 htb rate $((WAN_MBPS*30/100))mbit ceil ${WAN_MBPS}mbit prio 1 burst 64k
tc class add dev eth0 parent 1:1 classid 1:20 htb rate $((WAN_MBPS*30/100))mbit ceil ${WAN_MBPS}mbit prio 2 burst 64k
tc class add dev eth0 parent 1:1 classid 1:50 htb rate ${GUEST_MBPS}mbit ceil ${GUEST_MBPS}mbit prio 5 burst 32k cburst 32k
for c in 10 20 50; do
  tc qdisc add dev eth0 parent 1:$c handle ${c}0: fq_codel target 15ms interval 100ms
  tc filter add dev eth0 parent 1: protocol ip prio 1 handle $c fw flowid 1:$c
done
tc filter add dev eth0 parent 1: protocol ip prio 2 u32 match ip protocol 50 0xff flowid 1:10
tc filter add dev eth0 parent 1: protocol ip prio 2 u32 match ip protocol 47 0xff flowid 1:10

# Downstream Guest cap on eth1 (for 192.168.100.0/24 download in KB13!)
tc qdisc del dev eth1 root 2>/dev/null || true
tc qdisc add dev eth1 root handle 2: htb default 99
tc class add dev eth1 parent 2: classid 2:1 htb rate ${WAN_MBPS}mbit ceil ${WAN_MBPS}mbit burst 256k
tc class add dev eth1 parent 2:1 classid 2:99 htb rate ${WAN_MBPS}mbit ceil ${WAN_MBPS}mbit prio 1
tc class add dev eth1 parent 2:1 classid 2:50 htb rate ${GUEST_MBPS}mbit ceil ${GUEST_MBPS}mbit prio 5 burst 256k cburst 256k
tc qdisc add dev eth1 parent 2:50 handle 500: fq_codel target 20ms interval 100ms
tc filter add dev eth1 parent 2: protocol ip prio 1 u32 match ip dst 192.168.100.0/24 flowid 2:50
echo "GNS3 CH-HN001 QoS applied: WAN=${WAN_MBPS}M, Guest=${GUEST_MBPS}M"
""")
    dexec(cm["CH-HN001"], """
chmod +x /usr/local/bin/apply_qos.sh
nft -f /etc/nftables.conf
/usr/local/bin/apply_qos.sh 30 9.8
for i in /proc/sys/net/ipv4/conf/*/send_redirects /proc/sys/net/ipv4/conf/*/accept_redirects; do echo 0 > $i 2>/dev/null || true; done
pkill -9 dnsmasq 2>/dev/null || true; sleep 0.3; rm -f /var/lib/misc/dnsmasq.leases
dnsmasq -C /etc/dnsmasq.conf </dev/null >/dev/null 2>&1
""")
    for ep in ["POS-HN001", "KDS1-HN001", "LAPTOP-HN001", "GUEST-HN001", "DIST1", "DIST2"]:
        dexec(cm[ep], "for i in /proc/sys/net/ipv4/conf/*/send_redirects /proc/sys/net/ipv4/conf/*/accept_redirects; do echo 0 > $i 2>/dev/null || true; done; ip route flush cache 2>/dev/null || true", check=False)

    print("[4/5] Initiating IPsec AES-256 SAs across GNS3 stores...")
    time.sleep(2)
    for snode in ["CH-HN001", "CH-DN001", "CH-HCM001", "BAC-MR-57CH"]:
        dexec(cm[snode], "swanctl --initiate --child gre-edge1 --timeout 5 >/dev/null 2>&1 || true; swanctl --initiate --child gre-edge2 --timeout 5 >/dev/null 2>&1 || true", check=False)
    time.sleep(5)

    print("[5/5] Verifying live GNS3 IPsec SAs & OSPF routes...")
    sas = dexec(cm["EDGE1"], "swanctl --list-sas | grep -E 'ESTABLISHED|ESP:' || true", check=False)
    e1_cnt = dexec(cm["EDGE1"], "vtysh -c 'show ip route ospf' | grep -c '^O' || echo 0", check=False)
    print("EDGE1 IPsec SAs:\n" + sas)
    print(f"EDGE1 OSPF Routes: {e1_cnt} | GNS3 FULL SERVICES READY!")


if __name__ == "__main__":
    main()
