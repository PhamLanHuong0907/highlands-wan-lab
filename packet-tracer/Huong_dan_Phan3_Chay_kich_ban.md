# Hướng dẫn Packet Tracer – Phần 3: Chạy 13 kịch bản kiểm thử

Tài liệu này dùng cho Cisco Packet Tracer 9.0.1, sau khi đã làm xong Phần 2 (Bước 1–7). Danh sách kịch bản gốc nằm trong `Kich_ban_Mo_phong_Packet_Tracer-v5.docx`. Chạy xong kịch bản nào thì điền kết quả vào cột **"Kết quả mô phỏng"** và **"So sánh"** của v5.

Các file cấu hình bổ sung nằm trong thư mục `PT_Phan3_CauHinh`:

| File | Dùng cho |
|---|---|
| `P0_KB8-23_*.txt` | Mục 1.3: chặn truy cập từ Internet vào router (cần cho KB8.23) |
| `KB11_1…6_*.txt` | KB11: thêm cửa hàng CH-HN300 |

Cách dán lệnh giống Phần 2: gõ `enable`, gõ tay `configure terminal`, thấy dấu nhắc `(config)#` rồi mới dán.

---

## 1. Chuẩn bị (làm một lần)

### 1.1. Lưu bản sạch

1. Chạy `write memory` trên mọi switch và router.
2. Lưu file `.pkt`, rồi **Save As** thêm một bản tên `WAN_ChuoiCaPhe_P2_xong.pkt`. Khi một kịch bản làm hỏng mạng mà không khôi phục được, mở lại bản này.

> **Quan trọng:** tắt nguồn thiết bị trong PT (KB5, KB7) sẽ xóa cấu hình chưa lưu. Luôn chạy `write memory` trước khi tắt.

### 1.2. Bật dịch vụ trên máy chủ

| Máy | Dịch vụ cần bật (tab Services) | Dùng cho |
|---|---|---|
| Server1 (10.0.4.36) | DHCP, DNS, **NTP** | KB7, KB10(a) |
| Server2 (10.0.4.37) | FTP | KB8.6 |
| Server3 (10.0.4.38) | HTTP | KB2, KB5, KB6, KB8 |
| Server4 (10.0.4.39) | **SYSLOG** | KB10(b) |
| SAAS (192.0.2.130) | HTTP, DNS | KB4, KB8 |

### 1.3. Chặn truy cập từ Internet vào router (cho KB8.23)

Ở Phần 2, router cửa hàng chưa có bộ lọc trên cổng WAN Gi0/0, còn EDGE vẫn mở ping từ Internet (luật kiểm thử). Vì vậy KB8.23 (SAAS ping IP public) sẽ không đạt. Làm như sau:

> **Đã bỏ qua mục này (24/12/2026):** sau khi dán P0, POS-HN001 không ping được 10.0.4.38. Giới hạn G9, KB8.23 ghi "Không đạt – G9". Dùng file `WAN_ChuoiCaPhe_p3_scenarios.pkt` (= `_p2` chưa có P0, đã sửa Tunnel901–903 trên EDGE2) cho các KB.

1. **Kiểm tra trước** trên CH-HN001: `configure terminal` → `interface GigabitEthernet0/0` → `ip ?`. Cần thấy dòng `inspect`. Nếu không có, bỏ qua mục này và ghi KB8.23 là giới hạn.
2. Dán `P0_KB8-23_CH-HN001.txt`, `…CH-DN001.txt`, `…CH-HCM001.txt` vào đúng router.
3. Dán `P0_KB8-23_EDGE1.txt` và `P0_KB8-23_EDGE2.txt` vào EDGE1, EDGE2. Hai file này tạo lại ACL INTERNET-VAO: chỉ nhận ICMP trả lời, không nhận ping từ ngoài vào.
4. Kiểm tra lại: POS-HN001 ping 10.0.4.38; PC-NV1 mở `http://192.0.2.130`; LAPTOP-HN001 mở `http://192.0.2.130`. Cả ba phải thành công.

Nếu VPN hỏng sau bước 2 (mất neighbor OSPF), gỡ trên router cửa hàng đó: `interface GigabitEthernet0/0` → `no ip access-group INTERNET-VAO in`, rồi gửi kết quả để xử lý.

### 1.4. Cách đo thời gian phục hồi (KB5, KB6, KB7)

- Trên PC, mở Command Prompt và chạy `ping -t <đích>`. Mỗi gói cách nhau khoảng 1 giây.
- Tạo sự cố. Khi đã có lại `Reply` liên tục, bấm **Ctrl+C**.
- **Thời gian gián đoạn ≈ số gói mất** (`Lost`) × 1 giây. Ghi số này vào v5.
- PT chạy nhanh hoặc chậm hơn thời gian thực tùy máy. Ghi rõ "đo bằng số gói ping mất trong PT".

---

## 2. Các giới hạn của PT ảnh hưởng tới kết quả

Phần 2 đã xác nhận những giới hạn sau. Khi kết quả khác cột "Kết quả yêu cầu" của v5 vì một trong các lý do này, ghi **"Đạt (có giới hạn PT)"** và nêu lý do ở cột So sánh.

| Mã | Giới hạn | Ảnh hưởng tới kịch bản |
|---|---|---|
| G1 | Tunnel không có `ip ospf cost`, `area range` không có `cost` | Không phân biệt đường chính/dự phòng: VPN **chia tải** qua EDGE1 và EDGE2. KB5(a), KB6 |
| G2 | Tunnel901–903 giữa hai EDGE không truyền gói | Chiều về không đi "EDGE1 → Tunnel901 → EDGE2" mà đi thẳng **CORE → EDGE2**. KB5(b), KB6 |
| G3 | `default-information originate` không nhận `metric` | Trụ sở chỉ ra Internet qua EDGE2. Khi EDGE2/ISP2 hỏng phải **bật tay** trên EDGE1. KB5(c), (d) |
| G4 | Không có `zone-member` (ZBF) | Cửa hàng dùng ACL theo VLAN, EDGE dùng CBAC. KB8 kiểm tra bằng `show access-lists` thay cho `show policy-map type inspect` |
| G5 | Tunnel không có `ip access-group` | Không có ACL CHAN-LIEN-CUA-HANG ở EDGE. KB8.22 |
| G6 | Không có `track`, `preempt delay` | HSRP theo dõi từng uplink, lấy lại vai trò ngay không chờ 60 giây. KB7 |
| G7 | Không có `ip mtu`, `adjust-mss` trên Tunnel | Không kiểm tra được MTU/MSS (đo trên Lab) |
| G8 | Không mô phỏng được tốc độ thật | KB12, KB13: chỉ minh họa cấu hình QoS và kết nối; số liệu tốc độ đo trên Lab |
| G9 | Gắn CBAC + ACL INTERNET-VAO lên Gi0/0 (Mục 1.3) làm POS mất kết nối tới trụ sở trong PT | Không áp dụng Mục 1.3. KB8.23 ghi "Không đạt – G9"; kiểm tra trên Lab |
| G10 | Không xử lý trùng Link State ID giữa tuyến tổng hợp và subnet con đầu tiên (RFC 2328 Phụ lục E) | EDGE có thể quảng bá 10.0.0.0/23 thay cho 10.0.0.0/16 (tương tự 10.24.0.0/28 thay /14). Khi EDGE kia hỏng, cửa hàng mất đường về trụ sở. Khắc phục trong PT: trên router cửa hàng thêm `ip route 10.0.0.0 255.255.0.0 <IP Tunnel1 của EDGE2> 200` (HN 10.251.0.1, DN 10.251.32.1, HCM 10.251.64.1). KB5 |
| G11 | Tắt nguồn rồi bật lại EDGE: mất cấu hình IPsec (crypto map) dù đã `write memory` | Sau khi bật lại EDGE phải dán `PT_Phan3_CauHinh/KB12_NapLai_EDGE1.txt` (hoặc `_EDGE2.txt`) rồi gắn lại crypto map trên 3 router cửa hàng. KB5 không thực hiện được trong PT, đo trên Lab |
| G12 | Router và switch không nhận ACL sau community SNMP (`snmp-server community LabRO-QTM RO 20` báo `% Invalid`) | Lệnh SNMP ở Phần 2 không được áp dụng. Khai `snmp-server community LabRO-QTM RO` (không ACL) trên 5 router rồi mới chạy KB10(c) |

---

## 3. Từng kịch bản

### KB1 – Mạng nội bộ cửa hàng, kể cả khi đứt WAN

**(a) VLAN, trunk, gateway, DHCP**

| Thao tác | Kết quả đúng |
|---|---|
| SW-HN001: `show vlan brief` | Có 7 VLAN 10, 20, 30, 40, 50, 60, 99 với đúng cổng |
| SW-HN001: `show interfaces trunk` | Gi0/1 trunk, native 999, allowed 10,20,30,40,50,60,99 |
| CH-HN001: `show ip interface brief` | 7 subinterface Gi0/1.x up/up |
| POS-HN001 ping 10.16.0.18 và 10.16.0.19 (2 KDS) | Thành công |
| POS-HN001 ping 10.16.0.3 (máy in) | Thành công (cùng VLAN, không qua router) |
| CAM1-HN001 ping 10.16.0.37 (NVR) | Thành công (cùng VLAN) |

**(b) Cắm thêm thiết bị DHCP vào VLAN 10**

1. Thêm 1 PC-PT, nối Fa0 vào SW-HN001 **Fa0/4** (VLAN 10).
2. Desktop → IP Configuration → chọn **DHCP**.
3. Kết quả đúng: nhận IP trong dải **10.16.0.6–10.16.0.14**, gateway 10.16.0.1, không trùng .2 (POS) và .3 (máy in).

**(c) Ngắt WAN**

1. CH-HN001: `configure terminal` → `interface GigabitEthernet0/0` → `shutdown`.
2. Lặp lại các ping ở (a). Kết quả đúng: **vẫn thành công**. POS ping 10.0.4.38 thì thất bại (chỉ WAN gián đoạn).
3. Khôi phục: `no shutdown`. Chờ khoảng 40 giây cho VPN và OSPF lên lại.

---

### KB2 – GRE over IPsec, POS kết nối Server 3

**(a)** Trên mỗi router cửa hàng:

| Lệnh | Kết quả đúng |
|---|---|
| `show ip interface brief` | Tunnel0, Tunnel1 up/up |
| `show crypto isakmp sa` | 2 dòng `QM_IDLE` (tới 203.0.113.1 và 198.51.100.1) |
| `show crypto ipsec sa` | `esp-aes 256 esp-sha-hmac`, 2 peer |

**(b)** Từ POS của từng cửa hàng:

1. `ping -n 100 10.0.4.38`. Kết quả đúng: 100/100, hoặc 99/100 nếu gói đầu chờ ARP.
2. `tracert 10.0.4.38`. Kết quả đúng: hop cuối là 10.0.4.38. Các hop `*` ở giữa là do PT không trả lời traceroute qua tunnel.
3. Web Browser → `http://10.0.4.38`. Kết quả đúng: mở được trang.
4. Trước và sau bước 1, chạy `show crypto ipsec sa` trên router cửa hàng. Kết quả đúng: `#pkts encaps` và `#pkts decaps` tăng thêm khoảng 100.

**Bằng chứng cho slide:** chuyển sang chế độ **Simulation**, lọc chỉ ICMP. Theo dõi gói từ POS, mở gói tại CH-HN001 cổng Gi0/0 (Outbound PDU), sẽ thấy phần đầu **ESP**, không còn thấy ICMP.

---

### KB3 – OSPF và tổng hợp tuyến

| Thiết bị | Lệnh | Kết quả đúng |
|---|---|---|
| CORE1 | `show ip route ospf` | Có đúng 3 tuyến LAN cửa hàng: `O IA 10.16.0.0/14`, `10.20.0.0/14`, `10.24.0.0/14`. Không có tuyến /24 nào của cửa hàng |
| CH-HN001 | `show ip route ospf` | Có `O IA 10.0.0.0/16`. Không có từng subnet trụ sở |
| CH-HN001 | `show ip route 192.168.100.0` | Chỉ `connected`. EDGE1 `show ip route 192.168.100.0` → `% Network not in table` |
| EDGE1 | `show ip ospf neighbor` | 5 neighbor FULL (G2: không có neighbor qua Tunnel901–903) |

---

### KB4 – Local breakout và NAT

1. LAPTOP-HN001 (VLAN 50) → Command Prompt:
   - `tracert 192.0.2.130`. Kết quả đúng: 10.16.0.49 → 192.0.2.2 → 192.0.2.130 (đi thẳng Internet).
   - `tracert 10.0.4.38`. Kết quả đúng: 10.16.0.49 → (các hop `*`) → 10.0.4.38 (đi qua VPN).
2. LAPTOP-HN001 → Web Browser → `http://192.0.2.130` và `http://10.0.4.38`. Cả hai mở được.
3. CH-HN001: `show ip nat translations`. Kết quả đúng: có dòng `192.0.2.1:xxxx ↔ 10.16.0.5x:xxxx` tới 192.0.2.130. **Không** có dòng nào tới 10.0.4.38 (đi VPN, giữ nguyên IP gốc).

---

### KB5 – Hỏng router biên hoặc ISP tại trụ sở

**Chuẩn bị:** `write memory` trên EDGE1, EDGE2. Mở 2 cửa sổ:
- POS-HN001: `ping -t 10.0.4.38`
- PC-NV1: `ping -t 192.0.2.130`

Sau mỗi tình huống, thử thêm Web Browser (POS → `http://10.0.4.38`, PC-NV1 → `http://192.0.2.130`).

| TH | Tạo sự cố | Kết quả đúng trong PT | Khôi phục |
|---|---|---|---|
| (a) | Tắt nguồn EDGE1 (Physical → công tắc) | POS mất gói tối đa khoảng 40 giây (thời gian chết OSPF), rồi đi hết qua Tunnel1 → EDGE2. PC-NV1 không gián đoạn (Internet vốn đi EDGE2). Bật lại: VPN chia tải lại qua cả 2 EDGE (G1) | Bật nguồn EDGE1, chờ 1–2 phút |
| (b) | INTERNET: `interface GigabitEthernet0/0` → `shutdown` (ngắt ISP1) | POS gián đoạn ≤ 40 giây, sau đó đi qua EDGE2. Chiều về đi **CORE → EDGE2** trực tiếp (G2). CORE1 `show ip route 10.16.0.0` chỉ còn qua EDGE2. PC-NV1 không gián đoạn | `no shutdown` |
| (c) | INTERNET: `interface GigabitEthernet1/0` → `shutdown` (ngắt ISP2) | PC-NV1 **mất Internet** cho tới khi bật tay trên EDGE1 (G3). POS gián đoạn ≤ 40 giây rồi đi qua EDGE1 | Xem bên dưới |
| (d) | Tắt nguồn EDGE2 | Như (c) | Như (c) |

**Thao tác bật tay ở (c), (d)** (ghi giờ lúc gõ lệnh):
```
EDGE1: configure terminal
       router ospf 1
       default-information originate
       end
```
Kết quả đúng: CORE1 `show ip route 0.0.0.0` → qua 10.0.255.22 (EDGE1); PC-NV1 mở lại được `http://192.0.2.130` (NAT ra 203.0.113.1).

**Khôi phục sau (c), (d):** khôi phục ISP2/EDGE2 trước, rồi trên EDGE1: `router ospf 1` → `no default-information originate` → `end` → `write memory`. Kiểm tra CORE1 `show ip route 0.0.0.0` chỉ còn qua 10.0.255.30.

Ghi vào v5: số gói mất của từng tình huống. (a), (b): đạt nếu ≤ 60 giây. (c), (d): "Không tự động – giới hạn G3; sau khi bật tay, phục hồi trong … giây".

---

### KB6 – Hỏng một đường hầm VPN

1. POS-HN001: `ping -t 10.0.4.38`. POS-DN001 và POS-HCM001: cũng `ping -t 10.0.4.38`.
2. CH-HN001: `configure terminal` → `interface Tunnel0` → `shutdown`.
3. Kết quả đúng:
   - POS-HN001 mất một phần gói tối đa khoảng 40 giây. Gói đi lên dùng Tunnel1 ngay; gói trả về qua EDGE1 bị mất cho tới khi EDGE1 hết thời gian chờ neighbor.
   - EDGE1: `show ip route 10.16.0.2` → qua CORE tới EDGE2 (O IA 10.16.0.0/14 do EDGE2 quảng bá), không qua Tunnel901 (G2).
   - POS-DN001, POS-HCM001: **không mất gói nào**.
4. Khôi phục: `no shutdown` trên Tunnel0.

---

### KB7 – LAN trụ sở, HSRP và STP

**(a) DHCP relay:** đặt PC-NV1 (VLAN 110), LAPTOP-NV (VLAN 120, Wi-Fi `NOIBO-TS`) và PHONE-KHACH-TS (VLAN 40, Wi-Fi `KHACH-TS`) sang DHCP. Máy Wi-Fi phải khai SSID ở Config → Wireless0 trước (Phần 2 Mục 4). PC-NV2 cũng ở VLAN 110, không dùng cho VLAN 120. Kết quả đúng: 10.0.0.x/23, 10.0.2.x/24, 10.0.3.x/24, gateway .1.

**(b) Tắt DIST1:**
1. PC-NV1: `ping -t 10.0.4.38`. DIST2: `show standby brief` (DIST2 đang Standby).
2. DIST1 (3560) không có công tắc nguồn trong PT: giả lập hỏng bằng `shutdown` lần lượt `interface range FastEthernet0/1 - 2`, `interface range FastEthernet0/23 - 24`, `interface range GigabitEthernet0/1 - 2` (mọi cổng đang dùng).
3. Kết quả đúng: DIST2 thành **Active** cho mọi VLAN. Đường lên DIST2 ở ACC1, ACC2 chuyển từ cam sang xanh. PC-NV1 mất vài gói.
4. Khôi phục: `no shutdown` trên cùng 3 nhóm cổng, chờ khoảng 1 phút: DIST1 lấy lại **Active** ngay khi sẵn sàng (G6: không chờ 60 giây).

**(c) Ngắt cả hai uplink của DIST1:** DIST1 → `interface range GigabitEthernet0/1 - 2` → `shutdown`. Kết quả đúng: `show standby brief` trên DIST1: priority **90**, DIST2 Active. Khôi phục bằng `no shutdown`.

**(d) Tắt CORE1:** CORE1 (3650) giả lập hỏng bằng `interface range GigabitEthernet1/0/1 - 7` → `shutdown`. Kết quả đúng: CORE2 `show standby brief` → Active cho 10.0.4.33 (VLAN 150). POS-HN001 vẫn vào được `http://10.0.4.38`. Khôi phục: `no shutdown` trên cùng các cổng.

---

### KB8 – Ma trận phân quyền (23 luồng)

Dùng **ping** cho luồng ICMP và **Web Browser** cho luồng HTTP. Sau mỗi nhóm luồng, chạy `show access-lists` trên router cửa hàng hoặc DIST để xem số `matches` (G4).

| Luồng | Thử từ → tới | Cách thử | Kết quả đúng | ACL quyết định |
|---|---|---|---|---|
| 8.1 | PHONE1-HN001 → SAAS | Web `http://192.0.2.130` | Mở được | KHACH-IN |
| 8.2 | POS-HN001 → Server3 | Web `http://10.0.4.38` | Mở được | BANHANG-IN |
| 8.3 | POS-HN001 → KDS1 | ping 10.16.0.18 | Thành công | BANHANG-IN / KDS-OUT |
| 8.4 | LAPTOP-HN001 → SAAS | Web `http://192.0.2.130` | Mở được | QUANLY-IN |
| 8.5 | PC-IT → NVR-HN001 | ping 10.16.0.37 | Thành công | VLAN99-IN (DIST) / CAMERA-OUT |
| 8.6 | PC-NV1 → Server1, 2, 3 | Web `http://10.0.4.38`; FTP `ftp 10.0.4.37`; `nslookup server3.chuoicaphe.lab` (PC-NV1 dùng DNS 10.0.4.36) | Cả 3 được | VLAN-NV-IN (DIST) |
| 8.7 | PHONE-KHACH-TS → SAAS | Web `http://192.0.2.130` | Mở được | VLAN40-IN (DIST) |
| 8.8 | PHONE1-HN001 → POS | ping 10.16.0.2 | Thất bại | KHACH-IN (deny 10.0.0.0/8) |
| 8.9 | PHONE1-HN001 → KDS | ping 10.16.0.18 | Thất bại | KHACH-IN |
| 8.10 | PHONE1-HN001 → NVR | ping 10.16.0.37 | Thất bại | KHACH-IN |
| 8.11 | PHONE1-HN001 → SW-HN001 | ping 10.16.0.74 | Thất bại | KHACH-IN |
| 8.12 | PHONE1-HN001 → Server3 | Web `http://10.0.4.38` | Thất bại | KHACH-IN |
| 8.13 | POS-HN001 → SAAS | Web `http://192.0.2.130` | Thất bại | BANHANG-IN |
| 8.14 | KDS1-HN001 → SAAS | ping 192.0.2.130 | Thất bại | KDS-IN |
| 8.15 | CAM1-HN001 → SAAS | ping 192.0.2.130 | Thất bại | CAMERA-IN |
| 8.16 | EDC-HN001 → CAM1 | ping 10.16.0.34 | Thất bại | THANHTOAN-IN |
| 8.17 | LAPTOP-HN001 → POS | ping 10.16.0.2 | Thất bại | QUANLY-IN |
| 8.18 | PC-NV1 → NVR-HN001 | ping 10.16.0.37 | Thất bại | VLAN-NV-IN (DIST) |
| 8.19 | PC-NV1 → CAM-TS1 | ping 10.0.4.4 | Thất bại | VLAN-NV-IN (DIST) |
| 8.20 | PHONE-KHACH-TS → Server3 | Web `http://10.0.4.38` | Thất bại | VLAN40-IN (DIST) |
| 8.21 | POS-HN001 → POS-DN001 | ping 10.20.0.2 | Thất bại | BANHANG-IN |
| 8.22 | CH-HN001 → 10.20.0.1 | CLI: `ping 10.20.0.1` | **Thành công** trong PT → ghi "Không đạt – G5" | (không có ACL ở hub) |
| 8.23 | SAAS → 203.0.113.1, 198.51.100.1, 192.0.2.1 | ping; SSH (`ssh -l admin <IP>`) | Thất bại (cần làm Mục 1.3). Mục 1.3 đã bỏ qua → ghi "Không đạt – G9" | INTERNET-VAO |

**Về 8.22:** thiết kế chặn ở EDGE bằng ACL CHAN-LIEN-CUA-HANG trên tunnel, nhưng PT không cho gắn ACL lên Tunnel (G5). Lưu lượng từ **người dùng** cửa hàng này sang cửa hàng khác vẫn bị chặn ở 8.21 (ACL theo VLAN). Chỉ chính router cửa hàng là đi được. Ghi rõ điều này ở cột So sánh.

**Nếu một luồng "Thất bại" lại thành công:** chạy `show access-lists` trên router cửa hàng, gửi kết quả để xử lý.

---

### KB9 – Kiểm soát quyền quản trị

| # | Thao tác | Kết quả đúng |
|---|---|---|
| 1 | PC-IT → Command Prompt → `ssh -l admin 10.16.0.73` (mật khẩu `Lab@Admin1`) | Vào được `CH-HN001>` |
| 2 | PC-IT → `ssh -l admin 10.16.0.74` | Vào được `SW-HN001>` |
| 3 | PC-NV1 → `ssh -l admin 10.16.0.73` và `ssh -l admin 10.0.254.1` | Không vào được (DIST chặn; CORE1 có ACL trên vty) |
| 4 | PHONE1-HN001 hoặc PHONE-KHACH-TS (Wi-Fi khách) → `ssh -l admin 10.16.0.73` | Không vào được. Nếu thiết bị không có SSH, dùng ping và ghi chú |
| 5 | PC-IT → `telnet 10.16.0.73` | Bị từ chối (`transport input ssh`) |
| 6 | PC-IT → Web Browser → `http://10.16.0.73` | Không mở được |
| 7 | Thêm 1 PC, nối vào SW-HN001 **Fa0/15** | Đèn đỏ. `show interfaces status` → Fa0/15 `disabled` |

---

### KB10 – Giám sát tập trung

**(a) NTP:** trên CH-HN001, EDGE1, CORE1: `show ntp associations` và `show clock`. Kết quả đúng: có 10.0.4.36, dấu `*` (đã đồng bộ); giờ giống giờ trên Server1. Có thể phải chờ vài phút.

**(b) Syslog:**
1. Server4 → Services → SYSLOG: bật On, xóa nhật ký cũ.
2. CH-HN001: `interface Tunnel0` → `shutdown`. Chờ khoảng 45 giây → `no shutdown`.
3. Làm lại với CH-DN001.
4. Kết quả đúng: Server4 có 4 sự kiện Tunnel0 down/up (và OSPF đổi trạng thái neighbor), từ đúng router (tên hoặc IP tunnel của cửa hàng). Ghi thời điểm sự kiện so với lúc gõ lệnh.

**(c) SNMP:**
1. Server4 → Desktop → tìm **MIB Browser**. Nếu Server không có, xem ghi chú bên dưới.
2. Advanced: Address = IP Loopback/tunnel của router (ví dụ CH-HN001 10.250.0.2; EDGE1 10.0.254.5), Read Community = `LabRO-QTM`, SNMP v2.
3. GET `.1.3.6.1.2.1.1.5.0` (sysName) và duyệt `ifTable`.
4. Kết quả đúng: 5/5 thiết bị (3 router cửa hàng, EDGE1, EDGE2) trả về tên và danh sách interface.

**Ghi chú:** nếu Server4 không có MIB Browser, tạm thêm trên 5 router `access-list 20 permit host 10.0.4.100`, dùng MIB Browser của PC-IT, chạy xong thì `no access-list 20` rồi tạo lại `access-list 20 permit host 10.0.4.39`. Ghi đây là giới hạn của PT.

---

### KB11 – Mở rộng cửa hàng CH-HN300

**Trước khi mở rộng:** ghi lại kết quả `show ip route ospf` trên CORE1 (3 tuyến /14) và `show crypto isakmp sa` trên EDGE1 (3 phiên).

**Dựng thiết bị:**
1. INTERNET: `write memory` → tắt nguồn → lắp **PT-ROUTER-NM-1CGE** vào **khe 6** → bật nguồn.
2. Thêm router **1941** tên `CH-HN300`, switch **2960-24TT** tên `SW-HN300`, PC tên `POS-HN300`.
3. Nối cáp:
   - CH-HN300 Gi0/0 ↔ INTERNET Gi6/0 (Copper Cross-Over).
   - CH-HN300 Gi0/1 ↔ SW-HN300 Gi0/1 (Copper Straight-Through).
   - POS-HN300 Fa0 ↔ SW-HN300 Fa0/1.
4. CH-HN300: làm Bước 0 (license `securityk9`) như Phần 2.
5. POS-HN300: IP 10.17.43.2 / 255.255.255.240, gateway 10.17.43.1, DNS 10.0.4.36.

**Dán cấu hình** theo thứ tự file:

| File | Thiết bị |
|---|---|
| `KB11_1_INTERNET.txt` | INTERNET |
| `KB11_2_EDGE1.txt` | EDGE1 |
| `KB11_3_EDGE2.txt` | EDGE2 |
| `KB11_4_CH-HN300.txt` | CH-HN300 (dán lần lượt từng khối BUOC) |
| `KB11_5_SW-HN300.txt` | SW-HN300 |
| `KB11_6_CH-HN300_KB8-23.txt` | CH-HN300 (chỉ khi đã làm Mục 1.3) |

**Kết quả đúng:**

| Kiểm tra | Kết quả |
|---|---|
| CH-HN300: `show ip ospf neighbor` | 2 neighbor FULL (1.1.1.5, 1.1.1.6) |
| EDGE1: `show crypto isakmp sa` | 4 phiên → tổng 8 VPN trên 2 EDGE |
| CORE1: `show ip route ospf` | **Vẫn đúng 3 tuyến /14** (10.17.43.0 nằm trong 10.16.0.0/14) |
| POS-HN300 → `http://10.0.4.38` | Mở được. POS của 3 cửa hàng cũ vẫn mở được |
| So sánh cấu hình 3 cửa hàng cũ | Không đổi IP nào; không trùng IP |

---

### KB12 – QoS (minh họa cấu hình)

PT không tạo được tải thật (G8), nên KB12 chỉ minh họa cấu hình QoS theo Bảng 3.24 và kiểm tra bộ đếm. Thông lượng, RTT ERP, P95 đo trên Lab.

**Trước khi viết cấu hình**, chạy các lệnh `?` sau trên CH-HN001 và gửi lại toàn bộ màn hình, để chỉ dùng lệnh PT có:

```
configure terminal
class-map ?
class-map match-any THU
match ?
match ip ?
exit
policy-map THU
class class-default
?
police ?
shape ?
bandwidth ?
set ?
exit
exit
no policy-map THU
no class-map match-any THU
interface GigabitEthernet0/1
service-policy ?
exit
interface GigabitEthernet0/0
service-policy ?
end
```

Dự kiến cách làm (sẽ chốt sau khi có kết quả `?`):
- Đánh dấu DSCP ở chiều vào cổng LAN **Gi0/1** (vì subinterface không có `service-policy`): POS/EDC → AF31, laptop quản lý → AF21, quản trị → CS2.
- Ở chiều ra cổng WAN **Gi0/0**: shaper 30 Mbps, trong đó chia băng thông theo Bảng 3.24.
- Kiểm tra bằng `show policy-map interface GigabitEthernet0/0`: bộ đếm của từng lớp tăng khi POS, laptop truy cập.

---

### KB13 – Wi-Fi khách tại CH-HN001

**Giới hạn 10 Mbps:** cấu hình cùng đợt với KB12 (police 10 Mbps cho 192.168.100.0/24 ở cả hai chiều trên Gi0/1).

**Tạo 18 / 24 / 30 thiết bị khách:**
1. Cấu hình PHONE1-HN001 chuẩn: Config → Wireless0 → SSID `KHACH-HN001`, IP Configuration → DHCP.
2. Chọn PHONE1-HN001 → **Ctrl+C**, rồi **Ctrl+V** nhiều lần (hoặc chọn nhiều máy rồi copy một lần) cho đủ 18 máy. Đặt các máy gần AP-HN001.
3. Thêm đến 24, rồi 30 máy cho các lần thử sau.

| Bước | Thao tác | Kết quả đúng |
|---|---|---|
| (a) | Mở IP Configuration của từng máy (lấy mẫu ít nhất 5 máy) | IP trong 192.168.100.10–.254, không trùng. CH-HN001: `show ip dhcp binding` đủ 18/24/30 dòng |
| (b) | Lấy mẫu vài máy: ping 192.0.2.130 và Web `http://192.0.2.130` | Thành công. CH-HN001: `show ip nat translations` có nhiều dòng 192.0.2.1 ↔ 192.168.100.x |
| (c) | Trong lúc đó, POS-HN001 → Web `http://10.0.4.38` | Thành công |
| (d) | Tốc độ tổng và từng máy | Không đo được trong PT (G8): đo bằng iperf3 trên Lab |

Nếu AP không nhận đủ số máy, ghi lại số máy kết nối được và đưa vào phần giới hạn.

---

## 4. Ghi kết quả vào v5

Với mỗi kịch bản (và mỗi luồng của KB8):
- **Kết quả mô phỏng:** ghi số liệu cụ thể. Ví dụ "100/100 gói; 2 SA QM_IDLE; encaps +100", "mất 23 gói ≈ 23 giây".
- **So sánh:** `Đạt`, `Không đạt`, hoặc `Đạt (giới hạn PT Gx)` kèm một câu giải thích.
- Chụp màn hình các kết quả chính (CLI, Web Browser, Simulation) cho slide. Đặt tên ảnh theo mã kịch bản, ví dụ `KB5c_core1_route.png`.
