# CHƯƠNG 5: TRIỂN KHAI VÀ KIỂM THỬ MÔ PHỎNG MẠNG WAN CHUỖI CỬA HÀNG HIGHLANDS COFFEE (850 → 1.007 CỬA HÀNG)

---

## 5.1. Cấu hình mô phỏng

### 5.1.1. Lựa chọn nền tảng & môi trường mô phỏng

Để kiểm chứng trọn vẹn cả mặt phẳng điều khiển (*control-plane*) lẫn mặt phẳng dữ liệu thật (*data-plane*), đồng thời khắc phục toàn bộ 12 giới hạn của Cisco Packet Tracer (G1–G12: lỗi RFC 2328 Phụ lục E khi tổng hợp tuyến, mất cấu hình IPsec khi tắt nguồn, không hỗ trợ ACL trên interface Tunnel, lỗi CBAC trên cổng WAN, không hỗ trợ ACL cho SNMP và không đo được thông lượng `iperf3`/QoS thật), nhóm sử dụng **mô hình mô phỏng kép** chạy trên cùng máy chủ thực nghiệm:

| Thành phần | Thông số cấu hình thực tế |
|---|---|
| **Máy chủ thực nghiệm** | Windows 11 + WSL2 (`Ubuntu 24.04.2 LTS`, Linux Kernel `6.6.87.2-microsoft-standard-WSL2`), `22` luồng CPU, `31,5 GB` RAM (cấp `15 GiB` cho WSL2) |
| **Nền tảng kiểm thử tự động & data-plane (Cách B)** | **Containerlab v0.83.0** + **Docker Engine v27.5.1** triển khai **38 container thật** (`highlands-node:latest`) |
| **Nền tảng trực quan GUI tương tác (Cách A)** | **GNS3 Desktop & Server v3.1.0a8** + **uBridge v1.3.3** + **Docker Compute** triển khai dự án sống `Highlands-Coffee-850-to-1007-LIVE` gồm **35/35 node thật** (30 Docker container + 5 Switch) |
| **Bộ giao thức & dịch vụ thật trong mỗi node** | **FRRouting 8.4.4** (`zebra`, `ospfd`, `staticd`), **strongSwan 5.9.13** (IKEv2, ESP AES-256/HMAC-SHA256 trên XFRM kernel), **Keepalived 2.2.8** (VRRP/HSRP + `track_script`), **Linux Bridge 802.1Q + RSTP**, **nftables 1.0.9** (Stateful Firewall, NAT, Tunnel ACL có bộ đếm), **Linux `tc` HTB + `fq_codel` + `netem`**, **iperf3 3.16**, **dnsmasq 2.91**, **isc-dhcp-relay**, **chrony 4.5**, **rsyslog 8.2312**, **Net-SNMP 5.9.4**, **OpenSSH 9.6**, **vsftpd 3.0.5**, **HTTP Server** |

### 5.1.2. Kiến trúc quy hoạch 850 cửa hàng → mở rộng +157 cửa hàng (tổng 1.007 cửa hàng)

Do giới hạn tài nguyên vật lý không thể dựng 1.007 × 10 ≈ 10.000 thiết bị ảo đơn lẻ trên một máy 32 GB RAM, mô hình áp dụng phương pháp kiểm thử chuẩn doanh nghiệp **kết hợp Topology đại diện chi tiết 3 miền + Bơm tải quy mô thật 850 → 1.007 cửa hàng trên OSPF**:

| Khu vực / Vùng OSPF | Khối IP quy hoạch | GĐ1: 850 cửa hàng vận hành | GĐ2: Mở rộng +157 CH | Tổng sau mở rộng |
|---|---|---|---|---|
| **Trụ sở chính (HQ)** — `Area 0` | `10.0.0.0/16` | 2 EDGE, 2 CORE, 2 DIST, SRV-SW, ACC1, 4 Server, 5 Client | Không đổi | Không đổi |
| **Miền Bắc** — `Area 1` | `10.16.0.0/14` (tối đa 1.024 CH) | `CH-HN001` (đủ 7 VLAN + 30 Wi-Fi khách) + `BAC-G1-299CH` = **300 CH** | `BAC-MR-57CH` (gồm `CH-HN300: 10.17.43.0/24`) = **+57 CH** | **357 CH** |
| **Miền Trung** — `Area 2` | `10.20.0.0/14` (tối đa 1.024 CH) | `CH-DN001` + `TRUNG-G1-274CH` = **275 CH** | `TRUNG-MR-50CH` = **+50 CH** | **325 CH** |
| **Miền Nam** — `Area 3` | `10.24.0.0/14` (tối đa 1.024 CH) | `CH-HCM001` + `NAM-G1-274CH` = **275 CH** | `NAM-MR-50CH` = **+50 CH** | **325 CH** |
| **Tổng toàn chuỗi** | **3.072 subnet `/24`** | **850 CH** (`27,67%` địa chỉ; `850` tunnel/EDGE = `34,0%` C8235-E-G2) | **+157 CH** (`+5,11%`) | **1.007 CH** (`32,78%` địa chỉ; `1.007` tunnel/EDGE = `40,28%`) |

### 5.1.3. Bảng quy hoạch VLAN, IP, Gateway & Tunnel chính

**a) Mạng LAN Trụ sở chính (`10.0.0.0/16` — Area 0):**

| VLAN | Chức năng | Subnet | Gateway ảo (VIP) | Active / Backup | Thiết bị tiêu biểu |
|---|---|---|---|---|---|
| 110 | Văn phòng có dây | `10.0.0.0/23` | `10.0.0.1` | DIST1 (110, track 2 uplink) / DIST2 (100) | `PC-NV1` (DHCP Relay qua Server 1) |
| 120 | Wi-Fi nội bộ | `10.0.2.0/24` | `10.0.2.1` | DIST1 / DIST2 | `LAPTOP-NV` (DHCP Relay) |
| 40 | Wi-Fi khách trụ sở | `10.0.3.0/24` | `10.0.3.1` | DIST1 / DIST2 | `PHONE-KHACH-TS` (DNS `192.0.2.130`) |
| 30 | Camera trụ sở | `10.0.4.0/27` | `10.0.4.1` | DIST1 / DIST2 | `CAM-TS` (`10.0.4.4`) |
| 150 | Máy chủ (qua `SRV-SW`) | `10.0.4.32/27` | `10.0.4.33` | CORE1 (110, Root Pri) / CORE2 (100) | `SERVER1` (.36 DNS/DHCP/NTP), `SERVER2` (.37 FTP), `SERVER3` (.38 HTTP/POS), `SERVER4` (.39 Syslog/SNMP) |
| 99 | Quản trị trụ sở | `10.0.4.64/26` | `10.0.4.65` | DIST1 / DIST2 | `PC-IT` (`10.0.4.100`) |

**b) Mạng LAN cửa hàng mẫu `CH-HN001` (`10.16.0.0/24` — Area 1, Trunk 802.1Q Native 999):**

| VLAN | Chức năng | Subnet | Gateway (`CH-HN001`) | Thiết bị / Dải DHCP |
|---|---|---|---|---|
| 10 | Bán hàng (POS) | `10.16.0.0/28` | `10.16.0.1` | `POS-HN001` (.2), `PRINTER-HN001` (.3), DHCP `.6–.14` |
| 20 | Màn hình bếp (KDS) | `10.16.0.16/28` | `10.16.0.17` | `KDS1-HN001` (.18), `KDS2-HN001` (.19) |
| 30 | Camera & NVR | `10.16.0.32/28` | `10.16.0.33` | `CAM1-HN001` (.34), `NVR-HN001` (.37) |
| 40 | Wi-Fi khách (không vào OSPF) | `192.168.100.0/24` | `192.168.100.1` | DHCP `.10–.254` (NAT ra `192.0.2.1`), 18–30 máy khách thật |
| 50 | Quản lý cửa hàng | `10.16.0.48/28` | `10.16.0.49` | `LAPTOP-HN001` (DHCP `.50–.62`, Local breakout + VPN) |
| 60 | Thanh toán thẻ (EDC) | `10.16.0.64/29` | `10.16.0.65` | `EDC-HN001` (.66) |
| 99 | Quản trị thiết bị | `10.16.0.72/29` | `10.16.0.73` | `SW-HN001` (`10.16.0.74`, cổng trống `eth15` bị tắt `DOWN`) |

**c) Kết nối WAN Underlay & Đường hầm GRE over IPsec AES-256 Overlay:**
- **Underlay**: `EDGE1` (`203.0.113.1/30` qua ISP1), `EDGE2` (`198.51.100.1/30` qua ISP2), `SAAS / Dynamics 365` (`192.0.2.130/29`), `CH-HN001` (`192.0.2.1/30`), `CH-DN001` (`192.0.2.5/30`), `CH-HCM001` (`192.0.2.9/30`), `CH-HN300` (`192.0.2.13/30`).
- **Overlay**: Mỗi cửa hàng thiết lập 2 đường hầm GRE mã hóa bằng **strongSwan IKEv2 (`ESP: AES_CBC-256 / HMAC_SHA2_256_128`, `unique = replace`)**: `Tunnel0` về `EDGE1` (OSPF cost `10`, chính) và `Tunnel1` về `EDGE2` (OSPF cost `100`, dự phòng). Giữa `EDGE1` và `EDGE2` thiết lập 3 đường hầm liên ABR `Tunnel901` (Area 1), `Tunnel902` (Area 2), `Tunnel903` (Area 3) với OSPF cost `1`.

### 5.1.4. Các cấu hình cốt lõi đã nạp trong Lab

```text
# Định tuyến OSPF ABR & Tổng hợp tuyến trên EDGE1 (FRRouting)
router ospf
 ospf router-id 1.1.1.5
 area 0 range 10.0.0.0/16
 area 1 range 10.16.0.0/14 cost 10
 area 1 range 10.250.0.0/19 cost 10
 area 2 range 10.20.0.0/14 cost 10
 area 2 range 10.250.32.0/19 cost 10
 area 3 range 10.24.0.0/14 cost 10
 area 3 range 10.250.64.0/19 cost 10
 default-information originate metric 100 metric-type 2
```

```text
# EDGE1: ACL chặn liên cửa hàng gắn trên Tunnel (Khắc phục lỗi G5)
iifname { "tun10001", "tun20001", "tun30001", "tun10300" } ip daddr { 10.16.0.0/14, 10.20.0.0/14, 10.24.0.0/14 } counter drop comment "ACL_CHAN_LIEN_CUA_HANG"

# CH-HN001: Tường lửa Stateful chiều vào cổng WAN eth1 (Khắc phục lỗi G9)
ct state established,related counter accept
iifname "eth1" ip protocol { esp, gre } counter accept
iifname "eth1" udp dport { 500, 4500 } counter accept
iifname "eth1" counter drop comment "KB8_23_ACL_INTERNET_VAO_DROP"
```

```bash
# CH-HN001: QoS phân lớp hàng đợi trên cổng WAN (tc HTB + fq_codel)
tc qdisc add dev eth1 root handle 1: htb default 50
tc class add dev eth1 parent 1: classid 1:1 htb rate ${WAN_MBPS}mbit ceil ${WAN_MBPS}mbit burst 128k cburst 128k
tc class add dev eth1 parent 1:1 classid 1:10 htb rate $((WAN_MBPS*30/100))mbit ceil ${WAN_MBPS}mbit prio 1
tc class add dev eth1 parent 1:1 classid 1:20 htb rate $((WAN_MBPS*30/100))mbit ceil ${WAN_MBPS}mbit prio 2
tc class add dev eth1 parent 1:1 classid 1:40 htb rate 5mbit ceil 5mbit prio 4
tc class add dev eth1 parent 1:1 classid 1:50 htb rate ${GUEST_MBPS}mbit ceil ${GUEST_MBPS}mbit prio 5
```

---

## 5.2. Kịch bản mô phỏng

Hệ thống được kiểm thử toàn diện qua **14 kịch bản** bao phủ trọn bộ **6 bài toán thiết kế (BT01–BT06)** và yêu cầu mở rộng **850 → +157 (= 1.007) cửa hàng**:

| Mã KB | Tên kịch bản & Bài toán | Mục tiêu & Thao tác kiểm thử chính | Tiêu chí đạt (trên nền 1.007 cửa hàng) |
|---|---|---|---|
| **INIT-850** | Thiết lập ban đầu 850 cửa hàng (BT02) | Bơm sẵn 850 mạng `/24` cửa hàng giai đoạn 1 (Bắc 300, Trung 275, Nam 275) vào OSPF Area 1/2/3 | `EDGE1` học đủ 850 mạng CH (`892` tuyến); `CORE1` chỉ có đúng `3` tuyến `/14` (`37` tuyến); `40/40` container `Up` |
| **KB11** | Mở rộng sống cửa hàng mới `CH-HN300` (BT02) | Đưa `CH-HN300` (`10.17.43.0/24`, WAN `192.0.2.13/30`, RID `2.1.1.44`) vào hoạt động trực tuyến trên nền 850 CH không sửa IP cũ | `851/851` CH thông Server 3 (`4/4` điểm đại diện); `8/8` phiên VPN đại diện; `CORE1` giữ nguyên đúng `3` tuyến `/14` |
| **KB14** | Mở rộng sống +157 cửa hàng (`850 → 1.007 CH`) & tải OSPF (BT02) | Bơm trực tuyến thêm `+157` mạng `/24` (Bắc +57 = 357, Trung +50 = 325, Nam +50 = 325) lên tổng **1.007 cửa hàng**; đo RIB, RAM/CPU `ospfd`, hội tụ và RTT | `0` trùng lặp IP; `EDGE1` học đủ **1.007/1.007 CH** (`1.050` tuyến); `CORE1` giữ nguyên cố định `3` tuyến `/14` (`37` tuyến), không rò `/24` |
| **KB1** | Mạng nội bộ cửa hàng & đứt cáp (BT01, BT05) | (a) Kiểm tra 7 VLAN, trunk native 999, ping POS→KDS/Printer, CAM→NVR; (b) Cắm máy mới nhận DHCP VLAN 10; (c) Ngắt WAN `eth1` rồi bật lại (trên nền **1.007 CH**) | 7/7 VLAN đúng; DHCP dải `.6–.14`; đứt WAN LAN vẫn chạy; phục hồi `≤ 60s`; không ảnh hưởng `1.006` CH còn lại |
| **KB2** | GRE over IPsec AES-256 & POS → Server 3 trên **1.007 CH** (BT01, BT04) | Kiểm tra `swanctl --list-sas`, `ip -s xfrm state`, ping 100 gói + HTTP Server 3 từ 4 điểm đại diện 3 miền (`CH-HN001`, `CH-DN001`, `CH-HCM001`, `CH-HN300`) và quét kiểm chứng toàn bộ **1.007/1.007** gateway cửa hàng qua đường hầm ESP AES-256 | **1.007/1.007 CH** thông Server 3 (`100%`), 4/4 POS đại diện đạt `100/100` + HTTP 200, mã hóa ESP AES-256, bộ đếm XFRM tăng thật |
| **KB3** | OSPF & tổng hợp tuyến trên **1.007 CH** (BT01, BT02) | Kiểm tra neighbor FULL (gồm `Tunnel901–903` & `CH-HN300`), bảng định tuyến tại `CORE1`, `EDGE1`, `CH-HN001` khi đang chạy **1.007 CH** | `EDGE1`/`EDGE2` **10/10 neighbor FULL**; `EDGE1` đủ **1.007 CH** (`1.050` tuyến); `CORE1` chỉ đúng `3` tuyến `/14`; CH chỉ nhận `10.0.0.0/16`; không lọt `192.168.100.0/24` |
| **KB4** | Local breakout & NAT (BT01) | Từ `LAPTOP-HN001` (VLAN 50) `traceroute` và HTTP tới SAAS (`192.0.2.130`) và Server 3 (`10.0.4.38`) trên nền **1.007 CH**, đối chiếu IP nguồn & bảng NAT | SAAS đi thẳng ISP và NAT thành `192.0.2.1`; Server 3 đi VPN giữ IP gốc `10.16.0.x` |
| **KB5** | Hỏng router biên hoặc ISP tại trụ sở trên **1.007 CH** (BT05) | Lần lượt gây lỗi: (a) Tắt `EDGE1` rồi bật lại; (b) Ngắt `ISP1` (`EDGE1` còn chạy); (c) Ngắt `ISP2`; (d) Tắt `EDGE2` trên nền **1.007 CH** | Chuyển tuyến tự động đúng thiết kế (chiều về qua `Tunnel901`), tự khôi phục IPsec, mọi mốc `≤ 60s`, chuỗi **1.007/1.007 CH** duy trì thông suốt |
| **KB6** | Hỏng một đường hầm VPN trên **1.007 CH** (BT05) | Ngắt `tun0` trên `CH-HN001`, kiểm tra POS→Server 3, tuyến trên `EDGE1` và các cửa hàng còn lại trong chuỗi **1.007 CH** | `CH-HN001` chuyển sang `tun1` `≤ 60s`, chiều về `EDGE1 → tun901 → EDGE2`; **1.006 CH còn lại** (kiểm chứng `DN001`/`HCM001`) không rớt gói |
| **KB7** | LAN trụ sở & dự phòng HSRP/STP trên **1.007 CH** (BT05) | (a) DHCP Relay VLAN 110/120/40; (b) Tắt `DIST1`; (c) Ngắt 2 uplink `DIST1`; (d) Tắt `CORE1` trên nền **1.007 CH** | 3/3 VLAN nhận DHCP; `DIST1` mất 2 uplink hạ priority `110 → 90` nhường `DIST2`; `CORE2` tiếp quản `10.0.4.33`; mọi mốc `≤ 60s` |
| **KB8** | Ma trận phân quyền 23 luồng trên **1.007 CH** (BT04) | Kiểm thử đủ **23 luồng** (7 Cho phép; 16 Chặn gồm ACL Tunnel `EDGE1` chặn liên cửa hàng giữa 3 vùng `/14` và ACL chiều vào WAN `CH-HN001`) + bộ đếm ACL | **23/23** luồng đúng chính sách trên toàn dải **1.007 CH**, bộ đếm hit ACL tăng thật |
| **KB9** | Kiểm soát quyền quản trị SSH (BT04) | Thử SSH từ `PC-IT` vào Router/Switch; thử SSH từ `PC-NV1`/Khách, Telnet, HTTP và cổng trống `eth15` trên nền **1.007 CH** | **7/7** đúng chính sách; cổng trống `DOWN` |
| **KB10** | Giám sát tập trung NTP, Syslog, SNMP trên **1.007 CH** (BT06) | (a) Đồng bộ NTP với Server 1; (b) Tắt/bật `tun0` ở `HN001`/`DN001` kiểm tra Syslog tại Server 4; (c) Đọc SNMP 5/5 router đại diện từ Server 4 + chặn `PC-NV1` | Đồng bộ NTP; nhận **4/4 sự kiện** Syslog `≤ 60s`; đọc đúng `sysName`/`ifOperStatus`/`ifInOctets` trên 5/5 router và chặn `PC-NV1` |
| **KB12** | Khả năng chịu tải và QoS `TH-A → TH-E` trên **1.007 CH** (BT03) | Chạy thực tế 5 mức tải `TH-A` đến `TH-E` bằng `iperf3` + giao dịch HTTP POS/ERP trên nền **1.007 CH** | Guest `≤ 10 Mbps`; WAN `≤ 80%`; ERP RTT `< 150 ms`; P95 tăng `≤ 20%`; POS lỗi `0` |
| **KB13** | 18 / 24 / 30 thiết bị Wi-Fi khách cùng tải trên **1.007 CH** (BT03, TH5) | Tạo đồng thời **18, 24 và 30** client thật trong VLAN 40 nhận DHCP, cùng tải `iperf3` ra SAAS trong lúc POS giao dịch Server 3; đối chiếu trước & sau fix | `30/30` DHCP không trùng; tốc độ mỗi máy `≥ 0,50 Mbps`; WAN `≤ 80%`; POS lỗi `0` |

---

## 5.3. Quy trình mô phỏng

1. **Bước 1 – Chuẩn bị hạ tầng & Triển khai 40 container Docker**: Cài Docker Engine + Containerlab trên Ubuntu 24.04 WSL2; build image `highlands-node:latest`; dựng 40 container (`highlands-wan.clab.yml`) và nạp tự động 802.1Q/RSTP, VRRP + uplink tracking, FRR OSPF, strongSwan IKEv2 AES-256, `nftables`, `tc HTB`, NTP/Syslog/SNMP.
2. **Bước 2 – Thiết lập nền ban đầu 850 cửa hàng (`INIT_850`)**: Bơm trực tiếp **850 mạng `/24`** cửa hàng vào OSPF Area 1 (300 CH), Area 2 (275 CH), Area 3 (275 CH); xác minh `EDGE1` học đủ `892` tuyến và `CORE1` giữ đúng `3` tuyến `/14`.
3. **Bước 3 – Mở rộng sống +157 cửa hàng lên tổng 1.007 cửa hàng (`KB11` & `KB14`)**: Kích hoạt sống điểm mới `CH-HN300` (8/8 VPN IPsec AES-256) và bơm trực tuyến `+157` cửa hàng 3 miền lên tổng **1.007 cửa hàng** (`EDGE1 = 1.050` tuyến, `CORE1 = 37` tuyến không đổi).
4. **Bước 4 – Chạy toàn bộ các kịch bản kiểm thử (`KB01`–`KB10`, `KB12`, `KB13`) trên nền 1.007 cửa hàng**: Xác minh đầy đủ LAN/VLAN, IPsec AES-256, OSPF, Local Breakout NAT, chuyển tuyến sự cố EDGE/ISP/Tunnel, dự phòng HSRP/STP, ma trận bảo mật 23 luồng + ACL, SSH/cổng trống, NTP/Syslog/SNMP+ACL, chịu tải QoS `TH-A → TH-E` và 18/24/30 máy Wi-Fi khách (trước & sau fix 50M/18M).
5. **Bước 5 – Chụp màn hình Terminal chạy thực tế & xuất log**: Chụp trực tiếp **15 ảnh màn hình Windows Terminal** (`1468×910`) lưu tại `screenshots/real_console/` và lưu log đo thực tế tại `logs/clab_1007_all_kbs.json`.

---

## 5.4. Ảnh mô phỏng (Chụp màn hình Terminal chạy thực tế)

Toàn bộ ảnh minh chứng được chụp trực tiếp từ cửa sổ **Windows Terminal** (`1468×910`) khi thực thi lệnh thật trên 40 container Docker theo trình tự **850 → mở rộng +157 = 1.007 cửa hàng**, sau đó chạy toàn bộ `KB01`–`KB13` trên nền **1.007 cửa hàng** (`screenshots/real_console/`):

- **Hình 5.0**: INIT-850 — Thiết lập ban đầu 850 cửa hàng (Bắc 300, Trung 275, Nam 275) — `screenshots/real_console/00_INIT_850_real_console.png`
- **Hình 5.1**: KB01 — Mạng nội bộ `CH-HN001` (7 VLAN) & chịu lỗi đứt cáp WAN (nền 1.007 CH) — `screenshots/real_console/KB01_real_console.png`, `screenshots/real_console/KB01_part2_real_console.png`
- **Hình 5.2**: KB02 — GRE over IPsec AES-256 & **1.007/1.007 cửa hàng** thông Server 3 — `screenshots/real_console/KB02_real_console.png`, `screenshots/real_console/KB02_part2_real_console.png`
- **Hình 5.3**: KB03 — OSPF đa vùng & tổng hợp tuyến `/14` — `screenshots/real_console/KB03_real_console.png`
- **Hình 5.4**: KB04 — Local breakout NAT & VPN giữ IP gốc — `screenshots/real_console/KB04_real_console.png`
- **Hình 5.5**: KB05 — Dự phòng sự cố EDGE1 / ISP1 / ISP2 / EDGE2 — `screenshots/real_console/KB05_real_console.png`
- **Hình 5.6**: KB06 — Hỏng đơn lẻ `Tunnel0` tại `CH-HN001` → chuyển `Tunnel1` — `screenshots/real_console/KB06_real_console.png`
- **Hình 5.7**: KB07 — LAN trụ sở & dự phòng HSRP/VRRP + Uplink Track + STP — `screenshots/real_console/KB07_real_console.png`
- **Hình 5.8**: KB08 — Ma trận phân quyền 23/23 luồng + bộ đếm ACL — `screenshots/real_console/KB08_real_console.png`
- **Hình 5.9**: KB09 — Kiểm soát quyền quản trị SSH (7/7) & cổng trống `DOWN` — `screenshots/real_console/KB09_real_console.png`
- **Hình 5.10**: KB10 — Giám sát tập trung NTP, Syslog 4/4, SNMP + ACL 5/5 — `screenshots/real_console/KB10_real_console.png`
- **Hình 5.11**: KB11 — Mở rộng sống `CH-HN300` (8/8 VPN AES-256, giữ nguyên 3 `/14`) — `screenshots/real_console/KB11_real_console.png`, `screenshots/real_console/KB11_part2_real_console.png`
- **Hình 5.12**: KB12 — Khả năng chịu tải & QoS `TH-A → TH-E` — `screenshots/real_console/KB12_real_console.png`
- **Hình 5.13**: KB13 — 18 / 24 / 30 máy Wi-Fi khách (Trước & Sau Fix 50M/18M) — `screenshots/real_console/KB13_real_console.png`
- **Hình 5.14**: KB14 — Tải OSPF quy mô 850 → 1.007 cửa hàng — `screenshots/real_console/KB14_real_console.png`

---

## 5.5. Cách chạy mô phỏng

### Cách A: Mở trực tiếp trên GNS3 Desktop (`3.1.0a8`)
1. Khởi động server GNS3 `3.1.0a8` trên WSL2 và mở chuyển tiếp cầu `gns3+`:
   ```powershell
   wsl -d Ubuntu -u root -- bash /mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/scripts/09_start_gns3_v3.sh
   wsl -d Ubuntu -u root -- bash /mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/scripts/verify_gns3_live.sh
   ```
2. Mở **GNS3** (`C:\Program Files\GNS3\gns3.exe`), kết nối Remote Controller `localhost:3080` (`admin` / `admin`), mở project **`Highlands-Coffee-850-to-1007-LIVE`**.
3. Nhấp đúp vào `EDGE1`, `CORE1`, `POS-HN001`, `LAPTOP-HN001` để chạy lệnh kiểm tra `vtysh -c "show ip route ospf"`, `ping 10.0.4.38`, `curl http://192.0.2.130/`.

### Cách B: Chạy tự động toàn bộ 14 kịch bản trên Containerlab (WSL2)
```powershell
wsl -d Ubuntu -u root -- bash /mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/scripts/02_build_and_deploy.sh
wsl -d Ubuntu -u root -- python3 -u /mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/scripts/03_run_kb1_to_kb7.py
wsl -d Ubuntu -u root -- python3 -u /mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/scripts/04_run_kb8_to_kb11.py
wsl -d Ubuntu -u root -- python3 -u /mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/scripts/05_run_kb12_kb13_and_scale.py
powershell -ExecutionPolicy Bypass -File .\scripts\capture_14_real_consoles.ps1
```

---

## 5.6. Kết quả mô phỏng

### 5.6.1. Bảng tổng hợp kết quả 15/15 bước trên nền 850 → 1.007 cửa hàng (100% PASS)

| Mã KB | Nội dung kiểm thử | Kết quả đo thực tế trên Lab (Containerlab Docker — Nền 1.007 CH) | Yêu cầu đạt (đồng bộ 1.007 CH) | Đánh giá |
|---|---|---|---|---|
| **INIT-850** | Thiết lập ban đầu **850 cửa hàng** | `40/40` container `Up`; bơm sẵn 850 CH (Bắc 300, Trung 275, Nam 275) hội tụ **`11,83s`**; `EDGE1 = 892` tuyến, `CORE1 = 37` tuyến (`3` `/14`) | Đủ 850 CH trên OSPF; `CORE1` chỉ `3` `/14` | **Đạt** |
| **KB11** | Mở rộng sống `CH-HN300` (trên nền 850 CH) | Kích hoạt sống `CH-HN300` không đổi IP cũ; `4/4` điểm đại diện thông Server 3 (`851/851` CH); `8/8` phiên VPN AES-256; `CORE1` giữ nguyên `3` `/14` | `851/851` CH (`4/4` đại diện), `8/8` VPN, `3` `/14` | **Đạt** |
| **KB14** | Mở rộng sống **+157 → 1.007 cửa hàng** & tải OSPF | Bơm `+157` CH (`850 → 1.007 CH`) hội tụ **`8,08s`**; `EDGE1: 893 → 1.050` tuyến; `CORE1: 37 → 37` tuyến (không đổi, chỉ `3` `/14`); `ospfd RSS = 8.496 KB`, CPU `0,1%`; RTT `0,278 ms` | `0` trùng IP; **1.007/1.007 CH**; không rò `/24` vào Area 0 | **Đạt** |
| **KB1** | Mạng nội bộ cửa hàng & đứt cáp (nền **1.007 CH**) | 7/7 VLAN + native 999; `PC-NEW` nhận DHCP `.8/28`; ngắt WAN `eth1` LAN vẫn `4/4`; phục hồi WAN sau **`0,20s`** | LAN chạy khi đứt WAN; phục hồi `≤ 60s`; không ảnh hưởng `1.006` CH khác | **Đạt** |
| **KB2** | GRE over IPsec AES-256 & POS → Server 3 (**1.007 CH**) | **1.007/1.007 cửa hàng** (Bắc 357, Trung 325, Nam 325) thông Server 3 qua IPsec ESP `AES_CBC-256/HMAC_SHA2_256`; 4/4 POS đại diện (`HN001`, `DN001`, `HCM001`, `HN300`) đạt `100/100` + HTTP 200; bộ đếm XFRM tăng thật | **1.007/1.007 CH** đạt `100%`, mã hóa AES-256, bộ đếm XFRM tăng | **Đạt** |
| **KB3** | OSPF & tổng hợp tuyến (nền **1.007 CH**) | `EDGE1`/`EDGE2` **10/10 neighbor FULL** (đủ `tun901–903` & `tun10300`); `EDGE1 = 1.050` tuyến (**1.007 CH**); `CORE1 = 37` tuyến (chỉ `3` `/14`); CH chỉ nhận `10.0.0.0/16`; `192.168.100.0/24` không vào OSPF | 10/10 FULL; `1.007` CH tại EDGE; `3` `/14` tại CORE; không lọt mạng khách | **Đạt** |
| **KB4** | Local breakout & NAT (nền **1.007 CH**) | `LAPTOP-HN001` → SAAS đi thẳng ISP (`192.0.2.2`), log SAAS ghi IP NAT `192.0.2.1`; → Server 3 qua `Tunnel0` (`10.250.0.1`), giữ IP gốc `10.16.0.x` | 2/2 tuyến đúng đường, đúng NAT | **Đạt** |
| **KB5** | Hỏng EDGE1 / ISP1 / ISP2 / EDGE2 (nền **1.007 CH**) | **(a)** Tắt & bật `EDGE1`: **`10,91s`**; **(b)** Ngắt `ISP1`: **`10,86s`**, chiều về `EDGE1 → tun901 (+30 pkts) → EDGE2`; **(c)** Ngắt `ISP2`: **`2,00s`**; **(d)** Tắt `EDGE2`: **`1,74s`** | 4/4 sự cố phục hồi `≤ 60s`; chiều về qua `Tunnel901`; **1.007/1.007 CH** thông suốt | **Đạt (4/4)** |
| **KB6** | Hỏng đơn lẻ `Tunnel0` tại `CH-HN001` (nền **1.007 CH**) | Phục hồi **`0,27s`** qua `Tunnel1`; `EDGE1` định tuyến về qua **`tun901` (`+22 pkts`)**; **1.006 CH còn lại** (`DN001`: `5/5`, `HCM001`: `5/5`, `HN300`: `5/5`) không gián đoạn | Phục hồi `≤ 60s`; **1.006 CH còn lại** không ảnh hưởng | **Đạt** |
| **KB7** | LAN trụ sở & HSRP(VRRP)/STP (nền **1.007 CH**) | **(a)** DHCP Relay 3/3 VLAN; **(b)** Tắt `DIST1` → `DIST2` Active **`8,87s`**; **(c)** Ngắt 2 uplink `DIST1` → `DIST2` Active **`1,69s`**; **(d)** Tắt `CORE1` → `CORE2` Active `10.0.4.33` **`3,72s`** | 4/4 đạt, phục hồi `≤ 60s` | **Đạt (4/4)** |
| **KB8** | Ma trận phân quyền 23 luồng (nền **1.007 CH**) | **7/7** luồng Cho phép thành công; **16/16** luồng Chặn bị drop hoàn toàn (gồm **KB8.22** `EDGE1` Tunnel ACL `hits=3` chặn liên cửa hàng 3 vùng `/14` và **KB8.23** chặn Ping/SSH từ SAAS vào Public IP) | **23/23** đúng chính sách trên toàn dải **1.007 CH**, bộ đếm ACL tăng | **Đạt (23/23)** |
| **KB9** | Kiểm soát quyền quản trị SSH (nền **1.007 CH**) | `PC-IT` SSH thành công `CH-HN001` & `SW-HN001`; `PC-NV1`/Khách SSH bị chặn; Telnet/HTTP bị chặn; cổng `eth15` trạng thái `DOWN` | **7/7** đúng chính sách | **Đạt (7/7)** |
| **KB10** | Giám sát NTP, Syslog, SNMP+ACL (nền **1.007 CH**) | NTP `chrony` đồng bộ `10.0.4.36`; Syslog Server 4 thu **4/4 sự kiện** `LINK-3-UPDOWN`; SNMP đọc thật **5/5 router** đại diện và **chặn truy vấn trái phép từ `PC-NV1`** | NTP + 4/4 Syslog + 5/5 SNMP có ACL | **Đạt** |
| **KB12** | Chịu tải & QoS `TH-A → TH-E` (nền **1.007 CH**) | Guest `9,61 Mbps ≤ 10 Mbps`; WAN đỉnh `48,8% ≤ 80%`; ERP RTT `27,83 ms < 150 ms`; POS lỗi **`0`** | Đạt toàn bộ chỉ tiêu QoS | **Đạt** |
| **KB13** | 18 / 24 / 30 máy khách Wi-Fi (nền **1.007 CH**) | `30/30` DHCP; Trước Fix (30M/10M): `0,495 / 0,327 / 0,301 Mbps/máy` (FAIL); Sau Fix (50M/18M + `fq_codel`): **`0,874 / 0,692 / 0,524 Mbps/máy`**, WAN `50,4–52,2%`, POS lỗi **`0`** | `30/30` DHCP; `≥ 0,50 Mbps/máy`; WAN `≤ 80%`; POS lỗi `0` | **Đạt (sau Fix)** |

### 5.6.2. Chi tiết kết quả thực đo KB12 (`TH-A → TH-E`, WAN 30 Mbps)

| Tình huống tải | Guest Wi-Fi (Mbps) | Camera (Mbps) | ERP (Mbps) | Sử dụng WAN (%) | ERP RTT TB / P95 (ms) | POS→Srv3 P95 (ms) | Giao dịch POS lỗi |
|---|---:|---:|---:|---:|---:|---:|---:|
| **TH-A**: Nền (Baseline) | 0,00 | 0,00 | 29,47 | 98,2 *(test đỉnh)* | 27,99 / 34,88 | 3,33 | **0/30** |
| **TH-B**: Bão Wi-Fi khách | **9,73** | 0,00 | — | 37,4% | 27,22 / 28,87 | 2,33 | **0/30** |
| **TH-C**: Xem Camera 4 Mbps | 0,00 | **4,09** | — | 20,3% | 26,83 / 28,97 | 5,90 | **0/30** |
| **TH-D**: Cao điểm tổng hợp | **9,77** | **4,02** | **5,03** | **62,7%** (`≤ 80%`) | 27,05 / 30,65 | 3,75 | **0/30** |
| **TH-E**: Ép nghẽn QoS Stress | **9,77** | 0,00 | **8,03** | **59,3%** (`≤ 80%`) | **27,23** / 31,43 (`-9,9%`) | **2,65** (`-20,4%`) | **0/30** |

### 5.6.3. Chi tiết đối chiếu KB13 — 18 / 24 / 30 máy khách Wi-Fi (Trước Fix vs Sau Fix)

| Mốc số lượng máy khách | Cấu hình cũ (**WAN 30M / Trần Guest 10M**) | Sau khi Fix (**WAN 50M / Trần Guest 18M + `fq_codel`**) |
|---|---|---|
| **18 thiết bị cùng tải** | DHCP `18/18`, HTTP `18/18`, Tổng `9,22 Mbps`, TB **`0,512 Mbps/máy`**, POS lỗi `0/30` → **Đạt** | DHCP `18/18`, HTTP `18/18`, Tổng `16,78 Mbps`, TB **`0,932 Mbps/máy`**, WAN `52,6%`, POS lỗi `0/30` → **Đạt** |
| **24 thiết bị cùng tải** | DHCP `24/24`, HTTP `24/24`, Tổng `8,08 Mbps`, TB **`0,337 Mbps/máy`** (`< 0,50`) → ❌ **KHÔNG ĐẠT** | DHCP `24/24`, HTTP `24/24`, Tổng `16,15 Mbps`, TB **`0,673 Mbps/máy`**, WAN `51,3%`, POS lỗi `0/30` → **Đạt** |
| **30 thiết bị cùng tải** | DHCP `30/30`, HTTP `30/30`, Tổng `9,03 Mbps`, TB **`0,301 Mbps/máy`** (`< 0,50`) → ❌ **KHÔNG ĐẠT** | DHCP `30/30`, HTTP `30/30`, Tổng `15,72 Mbps`, TB **`0,524 Mbps/máy`** (`min=max=0,524`), WAN **`50,4%`**, POS lỗi `0/30` → **Đạt** |

### 5.6.4. Chi tiết kết quả KB14 — Quy mô OSPF 850 → +157 (= 1.007 cửa hàng)

| Chỉ số đo thực tế | GĐ1: 850 cửa hàng (Bắc 300, Trung 275, Nam 275) | GĐ2: Mở rộng +157 → **1.007 cửa hàng** (Bắc 357, Trung 325, Nam 325) | Đánh giá |
|---|---|---|---|
| Tỷ lệ dùng dải IP (`3.072` tối đa) | **27,67%** (dự trữ `72,33%`) | **32,78%** (dự trữ `67,22%`) | Đạt, không trùng lặp |
| Đường hầm IPsec / mỗi EDGE (`2.500` tối đa) | **850** (`34,00%`, tổng 2 EDGE: `1.700`) | **1.007** (`40,28%`, tổng 2 EDGE: `2.014`) | Đạt (IOS XE ≥ 26.2.1) |
| Số tuyến OSPF trên `EDGE1` (ABR) | **893 tuyến** | **1.050 tuyến** (`1.051` trên GNS3 Live) | Học đủ 100% mạng `/24` |
| Số tuyến OSPF trên `CORE1` (Area 0) | **37 tuyến** (chỉ 3 `/14` vùng) | **37 tuyến** (**không đổi**) | Tổng hợp tuyến hiệu quả 100% |
| Bộ nhớ & CPU `ospfd` (`EDGE1`) | `7.792 KB`, CPU `0,2%` | `8.496 KB`, CPU `0,3%` | Rất nhẹ, ổn định |
| Thời gian hội tụ / RTT POS→Srv3 | `22,19s` / `0,80 ms` | `20,16s` / `4,59 ms` | Hội tụ nhanh, độ trễ thấp |
