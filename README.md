# Highlands Coffee WAN/LAN Simulation Lab (850 → 1.007 Cửa Hàng)

Mô hình mô phỏng mạng doanh nghiệp WAN/LAN cho chuỗi cửa hàng **Highlands Coffee** (giai đoạn 1: **850 cửa hàng**, mở rộng giai đoạn 2: **+157 cửa hàng = 1.007 cửa hàng**) triển khai bằng **Docker + Containerlab** (và hỗ trợ **GNS3 v3 Docker Compute**) chạy trên WSL2 Ubuntu.

Toàn bộ giao thức định tuyến, mã hóa đường hầm, dự phòng, tường lửa, QoS và dịch vụ mạng đều chạy trên **container Linux thật** (`highlands-node:latest`), kiểm chứng bằng **14 kịch bản thực nghiệm (KB1–KB14)** và lưu minh chứng bằng **ảnh chụp màn hình terminal chạy thực tế**.

Repo gồm hai phần mô phỏng của cùng một thiết kế:

| Phần | Vị trí | Dùng để |
|---|---|---|
| **Docker + Containerlab / GNS3** | thư mục gốc, `docker/`, `scripts/` | Chạy KB1–KB14, đo tốc độ, độ trễ, thời gian phục hồi và quy mô 1.007 cửa hàng |
| **Cisco Packet Tracer 9.0.1** | [`packet-tracer/`](packet-tracer/README.md) | Kiểm tra cấu hình Cisco IOS với KB1–KB13 trên mô hình thu gọn 4 cửa hàng |

Các mục dưới đây hướng dẫn phần Docker. Phần Cisco có hướng dẫn riêng tại [packet-tracer/README.md](packet-tracer/README.md).

---

## 1. Kiến trúc & Công nghệ sử dụng

| Thành phần | Công nghệ thực tế trong container |
|---|---|
| **Hạ tầng mô phỏng** | Docker Engine + Containerlab (`highlands-wan.clab.yml`, 40 container thật) / GNS3 Server v3.1.0a8 |
| **Định tuyến OSPF đa vùng** | **FRRouting (`zebra`, `ospfd`, `staticd`)** — Area 0 (HQ `10.0.0.0/16`), Area 1 (Bắc `10.16.0.0/14`), Area 2 (Trung `10.20.0.0/14`), Area 3 (Nam `10.24.0.0/14`), tổng hợp tuyến `/14` trên ABR |
| **VPN Overlay** | **strongSwan IKEv2** (GRE over IPsec `ESP AES-256 / HMAC-SHA256`, XFRM kernel) — `Tunnel0` về `EDGE1` (cost 10), `Tunnel1` về `EDGE2` (cost 100), `Tunnel901–903` liên ABR (cost 1) |
| **Dự phòng Gateway & Layer 2** | **Keepalived (VRRP/HSRP + `track_script`)**, **Linux Bridge 802.1Q VLAN Trunk (Native 999) + RSTP** |
| **Bảo mật & NAT** | **nftables** (Stateful Firewall chiều vào WAN, Tunnel ACL chặn liên cửa hàng có bộ đếm, Local Breakout NAT cho Wi-Fi khách & SaaS) |
| **QoS & Đo tải** | **Linux `tc` HTB + `fq_codel` + `netem`**, **iperf3** |
| **Dịch vụ & Giám sát** | **dnsmasq** (DNS/DHCP), **isc-dhcp-relay**, **chrony** (NTP), **rsyslog** (Syslog), **Net-SNMP** (có ACL), **OpenSSH**, **vsftpd**, **HTTP Server** |

---

## 2. Cấu trúc thư mục dự án

```text
highlands-wan-lab/
├── packet-tracer/                          # Mô phỏng Cisco Packet Tracer: file .pkt, cấu hình, hướng dẫn, kết quả
├── docker/
│   ├── Dockerfile                          # Image highlands-node:latest (FRR, strongSwan, Keepalived, nftables, tc, iperf3...)
│   └── entrypoint.sh                       # Khởi động nền container
├── highlands-wan.clab.yml                  # File topology Containerlab (40 container + các link kết nối)
├── Highlands-Coffee-WAN-GNS3.gns3project   # File project GNS3 (tùy chọn mở bằng GNS3 Desktop)
├── scripts/
│   ├── 00_check_env.sh                     # Kiểm tra Docker, WSL2, kernel modules
│   ├── 01_install_clab.sh                  # Cài đặt Containerlab trên Ubuntu WSL2
│   ├── 02_build_and_deploy.sh              # Build image Docker, dựng 40 container và nạp toàn bộ cấu hình mạng
│   ├── 02_configure_lab.py                 # Script cấu hình tự động OSPF, IPsec, VRRP, VLAN, ACL, QoS, dịch vụ
│   ├── 03_run_kb1_to_kb7.py                # Chạy kiểm thử tự động KB1 → KB7
│   ├── 04_run_kb8_to_kb11.py               # Chạy kiểm thử tự động KB8 → KB11
│   ├── 05_run_kb12_kb13_and_scale.py       # Chạy kiểm thử QoS (KB12), 30 Wi-Fi khách (KB13), OSPF Scale 850→1007 (KB14)
│   ├── 05b_reverify_fixes.py               # Kiểm chứng lại sau khi tinh chỉnh QoS WAN 50M / Guest 18M
│   ├── 09_start_gns3_v3.sh                 # Khởi động GNS3 Server v3 trên WSL2 (tùy chọn)
│   ├── 10_build_gns3_live_850_1007.py      # Dựng topology sống trên GNS3 v3
│   ├── 11_provision_gns3_full_services.py  # Nạp đầy đủ dịch vụ vào các container GNS3
│   ├── run_clab_1007_console.py            # Chạy từng kịch bản trên nền 850 -> +157 = 1.007 cửa hàng trực tiếp trên Containerlab Docker
│   ├── run_real_console_kb.py              # Chạy từng kịch bản KB1–KB14 trên GNS3 trực tiếp trên terminal
│   ├── capture_14_real_consoles.ps1        # Mở Windows Terminal thật, chạy đủ 15 bước (INIT_850 -> KB11 -> KB14 -> KB01..KB13) & chụp màn hình
│   ├── verify_gns3_live.sh                 # Kiểm tra nhanh trạng thái GNS3 Live
│   ├── run_single_kb.py                    # Chạy một kịch bản trên GNS3 (giao diện gọi file này)
│   ├── test_all_gns3_kb.py                 # Chạy lần lượt KB1 → KB14 trên GNS3 và in bảng tổng hợp
│   └── clean_guest_ospf.py                 # Chặn mạng Wi-Fi khách 192.168.100.0/24 khỏi OSPF trên GNS3
├── highlands_scenario_runner_gui.py        # Giao diện chạy kịch bản trên Windows (cần GNS3 đang chạy)
├── RUN_SCENARIO_RUNNER.bat                 # Mở giao diện, có cửa sổ lệnh
├── CHAY_KICH_BAN_GNS3.bat                  # Mở giao diện, không có cửa sổ lệnh
├── logs/                                   # Log kết quả đo thực tế (clab_1007_all_kbs.json, real_console_capture.log...)
├── screenshots/
│   └── real_console/                       # 15 ảnh chụp màn hình Windows Terminal chạy thực tế (00_INIT_850 + KB01 → KB14)
├── BAO_CAO_KIEM_THU_MO_PHONG.md            # Báo cáo kiểm thử chi tiết (Chương 5)
└── README.md                               # Tài liệu hướng dẫn cài đặt, chạy và sử dụng
```

---

## 3. Yêu cầu hệ thống

- **Hệ điều hành**: Windows 11 (hoặc Linux Ubuntu 22.04/24.04)
- **WSL2**: Ubuntu 24.04 LTS với Linux Kernel `>= 6.6` (hỗ trợ `ip_gre`, `xfrm_user`, `esp4`, `8021q`, `bridge`, `sch_htb`, `sch_netem`)
- **Tài nguyên khuyến nghị**: CPU `>= 8` luồng, RAM `>= 16 GB` (khuyến nghị cấp `12–15 GB` RAM cho WSL2 trong `%UserProfile%\.wslconfig`)
- **Phần mềm trong WSL2**: Docker Engine (`>= 24.x`), Containerlab (`>= 0.59`), Python 3 (`>= 3.10`)

---

## 4. Hướng dẫn cài đặt & khởi chạy từ đầu

### Bước 1: Clone repository về máy

Mở PowerShell trên Windows (hoặc terminal Ubuntu trong WSL2):

```powershell
git clone https://github.com/PhamLanHuong0907/highlands-wan-lab.git
cd highlands-wan-lab
```

> Lưu ý: Nếu chạy trên Windows, đường dẫn thư mục dự án trong WSL2 sẽ có dạng `/mnt/c/<duong-dan-den-thu-muc>/highlands-wan-lab`. Hãy thay `<LAB_DIR>` trong các lệnh bên dưới bằng đường dẫn thực tế của bạn.

### Bước 2: Kiểm tra môi trường & cài đặt Containerlab (chỉ làm lần đầu)

```powershell
wsl -d Ubuntu -u root -- bash <LAB_DIR>/scripts/00_check_env.sh
wsl -d Ubuntu -u root -- bash <LAB_DIR>/scripts/01_install_clab.sh
```

### Bước 3: Build image Docker, triển khai 40 container & nạp toàn bộ cấu hình mạng

```powershell
wsl -d Ubuntu -u root -- bash <LAB_DIR>/scripts/02_build_and_deploy.sh
```

Script này sẽ tự động thực hiện 4 việc:
1. Khởi động Docker daemon và nạp các kernel module (`ip_gre`, `xfrm_user`, `esp4`, `8021q`, `sch_htb`, `sch_netem`).
2. Build Docker image `highlands-node:latest` từ `docker/Dockerfile`.
3. Triển khai topology 40 container từ `highlands-wan.clab.yml` bằng Containerlab.
4. Chạy `scripts/02_configure_lab.py` để cấu hình toàn bộ IP, VLAN 802.1Q, RSTP, VRRP/HSRP, OSPF đa vùng, IPsec AES-256, `nftables`, QoS `tc HTB`, DNS/DHCP/NTP/Syslog/SNMP/HTTP/FTP/SSH.

### Bước 4: Kiểm tra trạng thái container đang chạy

```powershell
wsl -d Ubuntu -u root -- docker ps --format "table {{.Names}}\t{{.Status}}"
wsl -d Ubuntu -u root -- containerlab inspect -t /root/highlands-wan-lab/highlands-wan.clab.yml
```

Khi thấy đủ **40/40 container** ở trạng thái `Up` / `running`, hệ thống đã sẵn sàng.

---

## 5. Hướng dẫn sử dụng & tương tác trực tiếp bằng Terminal

### 5.1. Truy cập CLI của bất kỳ router, switch, server hay máy trạm nào

Sử dụng `docker exec -it clab-highlands-wan-<TEN_NODE> bash`:

```powershell
# Vào router biên EDGE1 kiểm tra bảng định tuyến OSPF và đường hầm IPsec
wsl -d Ubuntu -u root -- docker exec -it clab-highlands-wan-EDGE1 vtysh -c "show ip ospf neighbor"
wsl -d Ubuntu -u root -- docker exec -it clab-highlands-wan-EDGE1 vtysh -c "show ip route ospf"
wsl -d Ubuntu -u root -- docker exec -it clab-highlands-wan-EDGE1 swanctl --list-sas

# Vào CORE1 kiểm tra tổng hợp tuyến Area 0 (chỉ 3 tuyến /14 cho 3 miền)
wsl -d Ubuntu -u root -- docker exec -it clab-highlands-wan-CORE1 vtysh -c "show ip route ospf"

# Vào máy POS cửa hàng Hà Nội kiểm tra kết nối về Server 3 (POS/ERP HQ)
wsl -d Ubuntu -u root -- docker exec -it clab-highlands-wan-POS-HN001 ping -c 4 10.0.4.38
wsl -d Ubuntu -u root -- docker exec -it clab-highlands-wan-POS-HN001 curl -i http://10.0.4.38/

# Vào router cửa hàng CH-HN001 xem tường lửa nftables và hàng đợi QoS tc
wsl -d Ubuntu -u root -- docker exec -it clab-highlands-wan-CH-HN001 nft list ruleset
wsl -d Ubuntu -u root -- docker exec -it clab-highlands-wan-CH-HN001 tc -s class show dev eth1
```

### 5.2. Chạy tự động toàn bộ 14 kịch bản kiểm thử (KB1 → KB14)

```powershell
# Nhóm 1: LAN/VLAN, GRE/IPsec AES-256, OSPF, Local Breakout NAT, Failover EDGE/ISP/Tunnel, HSRP/STP
wsl -d Ubuntu -u root -- python3 -u <LAB_DIR>/scripts/03_run_kb1_to_kb7.py

# Nhóm 2: Ma trận bảo mật 23 luồng, SSH/Port Security, NTP/Syslog/SNMP+ACL, Mở rộng CH-HN300
wsl -d Ubuntu -u root -- python3 -u <LAB_DIR>/scripts/04_run_kb8_to_kb11.py

# Nhóm 3: Chịu tải & QoS (TH-A -> TH-E), 18/24/30 Wi-Fi khách, Tải OSPF 850 -> +157 (= 1.007 cửa hàng)
wsl -d Ubuntu -u root -- python3 -u <LAB_DIR>/scripts/05_run_kb12_kb13_and_scale.py
```

Kết quả log chi tiết được ghi vào thư mục `logs/`:
- `logs/kb1_to_kb7.json`
- `logs/kb8_to_kb11.json`
- `logs/kb12_kb13_scale.json`

### 5.3. Chạy theo đúng trình tự 850 → mở rộng +157 (= 1.007 cửa hàng) & chụp màn hình Terminal thật

Trình tự chuẩn chạy trực tiếp trên 40 container Docker của Containerlab:
1. **`INIT_850`**: Thiết lập nền ban đầu **850 cửa hàng** (Bắc 300, Trung 275, Nam 275).
2. **`KB11` + `KB14`**: Mở rộng sống `CH-HN300` và `+157` cửa hàng lên tổng **1.007 cửa hàng** (`EDGE1 = 1.050` tuyến OSPF, `CORE1 = 37` tuyến với đúng 3 tuyến `/14`).
3. **`KB01` → `KB10`, `KB12`, `KB13`**: Chạy toàn bộ các kịch bản còn lại trực tiếp trên nền mạng đang vận hành **1.007 cửa hàng**.

Chạy lẻ một kịch bản bất kỳ trên terminal:

```powershell
wsl -d Ubuntu -u root -- python3 -u <LAB_DIR>/scripts/run_clab_1007_console.py INIT_850
wsl -d Ubuntu -u root -- python3 -u <LAB_DIR>/scripts/run_clab_1007_console.py KB11
wsl -d Ubuntu -u root -- python3 -u <LAB_DIR>/scripts/run_clab_1007_console.py KB14
wsl -d Ubuntu -u root -- python3 -u <LAB_DIR>/scripts/run_clab_1007_console.py KB01
```

Hoặc tự động mở cửa sổ **Windows Terminal thật**, deploy 40 container (nếu chưa chạy), thực thi lần lượt cả 15 bước và chụp màn hình lưu vào `screenshots/real_console/`:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\capture_14_real_consoles.ps1
```

### 5.4. Dừng & dọn dẹp lab khi không sử dụng

```powershell
wsl -d Ubuntu -u root -- containerlab destroy -t /root/highlands-wan-lab/highlands-wan.clab.yml --cleanup
```

---

## 6. Tổng hợp 15 bước kiểm thử (Nền 850 → Mở rộng 1.007 CH) & Ảnh chụp Terminal thực tế

Chi tiết đầy đủ các thông số đo và phân tích xem tại [BAO_CAO_KIEM_THU_MO_PHONG.md](./BAO_CAO_KIEM_THU_MO_PHONG.md) và file log [logs/clab_1007_all_kbs.json](./logs/clab_1007_all_kbs.json).

| Thứ tự / Mã | Nội dung kiểm thử | Quy mô nền | Kết quả | Ảnh chụp Terminal thực tế |
|---|---|---|---|---|
| **00 (INIT)** | Thiết lập ban đầu **850 cửa hàng** (Bắc 300, Trung 275, Nam 275) | 850 CH | **PASS** | [00_INIT_850_real_console.png](screenshots/real_console/00_INIT_850_real_console.png) |
| **KB11** | Mở rộng sống cửa hàng mới `CH-HN300` (4/4 CH, 8/8 VPN, 3 `/14`) | 850 → +1 CH | **PASS** | [Phần 1](screenshots/real_console/KB11_real_console.png) · [Phần 2 (cuối)](screenshots/real_console/KB11_part2_real_console.png) |
| **KB14** | Mở rộng sống **+157 cửa hàng** lên tổng **1.007 cửa hàng** (`EDGE1=1.050`, `CORE1=37`) | **850 → 1.007 CH** | **PASS** | [KB14_real_console.png](screenshots/real_console/KB14_real_console.png) |
| **KB01** | Mạng nội bộ `CH-HN001` (7 VLAN, DHCP) & chịu lỗi đứt cáp WAN | **1.007 CH** | **PASS** | [Phần 1](screenshots/real_console/KB01_real_console.png) · [Phần 2 (cuối)](screenshots/real_console/KB01_part2_real_console.png) |
| **KB02** | GRE over IPsec AES-256 & POS → Server 3 (**1.007/1.007 CH** thông Server 3) | **1.007 CH** | **PASS** | [Phần 1](screenshots/real_console/KB02_real_console.png) · [Phần 2 (cuối)](screenshots/real_console/KB02_part2_real_console.png) |
| **KB03** | OSPF đa vùng (10/10 FULL gồm `tun901–903`) & tổng hợp tuyến `/14` | **1.007 CH** | **PASS** | [KB03_real_console.png](screenshots/real_console/KB03_real_console.png) |
| **KB04** | Local breakout NAT (SaaS) & VPN giữ IP gốc (Server 3) | **1.007 CH** | **PASS** | [KB04_real_console.png](screenshots/real_console/KB04_real_console.png) |
| **KB05** | Dự phòng sự cố EDGE1 / ISP1 (`tun901`) / ISP2 / EDGE2 (`≤ 60s`) | **1.007 CH** | **PASS** | [KB05_real_console.png](screenshots/real_console/KB05_real_console.png) |
| **KB06** | Hỏng đơn lẻ `Tunnel0` tại `CH-HN001` → chuyển `Tunnel1` | **1.007 CH** | **PASS** | [KB06_real_console.png](screenshots/real_console/KB06_real_console.png) |
| **KB07** | LAN trụ sở & dự phòng HSRP (VRRP) + Uplink Track + STP | **1.007 CH** | **PASS** | [KB07_real_console.png](screenshots/real_console/KB07_real_console.png) |
| **KB08** | Ma trận phân quyền bảo mật **23/23 luồng** + Tunnel ACL & WAN FW | **1.007 CH** | **PASS** | [KB08_real_console.png](screenshots/real_console/KB08_real_console.png) |
| **KB09** | Kiểm soát quyền quản trị SSH (`PC-IT`), chặn Telnet/HTTP & cổng trống | **1.007 CH** | **PASS** | [KB09_real_console.png](screenshots/real_console/KB09_real_console.png) |
| **KB10** | Giám sát tập trung: NTP, Syslog 4/4 sự kiện, SNMP + ACL 5/5 router | **1.007 CH** | **PASS** | [KB10_real_console.png](screenshots/real_console/KB10_real_console.png) |
| **KB12** | Khả năng chịu tải & QoS `TH-A → TH-E` (`iperf3` + `tc HTB`) | **1.007 CH** | **PASS** | [KB12_real_console.png](screenshots/real_console/KB12_real_console.png) |
| **KB13** | 18 / 24 / 30 máy Wi-Fi khách cùng tải (Trước fix 10M → Sau fix 50M/18M) | **1.007 CH** | **PASS** | [KB13_real_console.png](screenshots/real_console/KB13_real_console.png) |

> **Lưu ý KB12:** tiêu chí "P95 tăng ≤ 20%" chỉ được script kiểm tra ở TH-E. Ở TH-C, P95 của giao dịch POS tăng từ 3,33 ms lên 5,90 ms (+77%), vượt mức 20%, dù giá trị tuyệt đối vẫn thấp và không có giao dịch lỗi (`logs/kb12_kb13_scale.json`).

### Một số ảnh chụp Terminal tiêu biểu

#### KB02 — GRE over IPsec AES-256 & Kiểm chứng 1.007/1.007 cửa hàng thông Server 3
![KB02 Real Console Part 2](screenshots/real_console/KB02_part2_real_console.png)

#### KB08 — Ma trận phân quyền bảo mật 23 luồng & Tunnel ACL
![KB08 Real Console](screenshots/real_console/KB08_real_console.png)

#### KB14 — Tải OSPF quy mô 850 → 1.007 cửa hàng
![KB14 Real Console](screenshots/real_console/KB14_real_console.png)
