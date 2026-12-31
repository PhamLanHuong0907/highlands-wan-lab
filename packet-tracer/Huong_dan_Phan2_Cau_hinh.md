# Hướng dẫn Packet Tracer – Phần 2: Cấu hình thiết bị

Dành cho người dựng file Packet Tracer. Phần này cấu hình file `WAN_ChuoiCaPhe.pkt` đã dựng xong ở Phần 1. Căn cứ: C3_C4_QTM.pdf (Mục 3.5–3.11, Phụ lục A). Dùng Cisco Packet Tracer 9.0.1. Thời gian ước tính: 3–4 giờ.

Lệnh của từng thiết bị nằm trong thư mục `PT_Phan2_CauHinh`, mỗi thiết bị một file `.txt`. Mỗi file chia thành các khối **BƯỚC 1 … BƯỚC 7**. Làm lần lượt theo từng bước cho mọi thiết bị, kiểm tra xong mới sang bước sau. Như vậy, khi có lỗi sẽ biết lỗi nằm ở bước nào.

> **Mật khẩu chỉ dùng trong lab**
>
> - enable secret `Lab@Enable1`
> - SSH: `admin` / `Lab@Admin1`
> - SNMP community `LabRO-QTM`
> - Khóa IPsec: `HN001-Lab-Key`, `DN001-Lab-Key`, `HCM001-Lab-Key`
> - Wi-Fi nội bộ trụ sở: `Lab@12345`
>
> Không dùng các mật khẩu này cho thiết bị thật.

> **Lưu ý bàn giao (đã chạy hết Bước 1–7 trên PT 9.0.1)**
>
> 1. **Dán lệnh:** luôn gõ `enable` rồi gõ tay `configure terminal`, thấy `(config)#` mới dán. Dán ở dấu nhắc `>` hoặc `#` thì mọi dòng đều lỗi.
> 2. **Gặp lệnh lạ thì kiểm tra bằng `?` trước.** File đã được sửa theo đúng danh sách lệnh PT có, nhưng PT hỗ trợ ít lệnh hơn IOS thật, nhất là trên interface Tunnel (chỉ có `ip address`, `tunnel`, `shutdown`).
> 3. **EDGE1 không có `default-information originate`.** Thêm vào thì trụ sở chia tải qua 2 EDGE, NAT ra 2 IP và web bị *Server Reset Connection*. Chỉ bật tay khi chạy KB5(c)/(d).
> 4. **EtherChannel Po1 (CORE1–CORE2)** có thể kẹt ở `(SD)`: `write memory` cả hai CORE rồi tắt/bật lại.
> 5. **Router cửa hàng không dùng `passive-interface default`**, vì PT không cho bỏ passive trên Tunnel. Thêm VLAN mới thì thêm `passive-interface` cho subinterface đó.
> 6. **Bảo mật Bước 7 khác thiết kế:** không có ZBF. Cửa hàng dùng ACL theo VLAN (`…-IN` / `…-OUT`), EDGE dùng CBAC (`ip inspect`) + ACL `INTERNET-VAO`. Khi mất kết nối, xem `show access-lists`.
> 7. **Bình thường, không phải lỗi:** chấm cam trên đường lên DIST2 của ACC1/ACC2 (STP chặn); `#recv errors` vài chục trong `show crypto ipsec sa`; các hop `*` khi `tracert` qua tunnel; EDGE chỉ có 5 neighbor OSPF (Tunnel901–903 không lên).
> 8. **Danh sách giới hạn đầy đủ** ở Mục 5 và Mục 6; tóm tắt theo mã G1–G8 ở Phần 3, Mục 2.

## 1. Cách dán lệnh

1. Mở file `.txt` của thiết bị bằng Notepad hoặc VS Code.
2. Bôi đen **một khối BƯỚC**, bắt đầu từ dòng `!====` trên tiêu đề đến dòng `write memory` cuối khối. Bấm Ctrl+C.
3. Trong Packet Tracer, bấm vào thiết bị → tab **CLI**. Bấm Enter cho tới khi thấy dấu nhắc (`Switch>`, `Router>` hoặc `Router#`).
   - Nếu thiết bị hỏi `Would you like to enter the initial configuration dialog? [yes/no]`, gõ `no` rồi Enter.
4. Bấm chuột phải vào cửa sổ CLI → **Paste**, hoặc bấm Ctrl+V.
5. Chờ lệnh chạy hết. Kéo lên đọc lại: dòng nào có `% Invalid input` hoặc `% Incomplete command` là dòng bị lỗi. Ghi lại dòng đó, rồi xem Mục 6.
6. Các khối từ BƯỚC 2 trở đi bắt đầu bằng `configure terminal`, nên phải ở chế độ `#` trước khi dán. Nếu đang ở `>`, gõ `enable` rồi nhập mật khẩu `Lab@Enable1`.
7. Làm xong mỗi bước, bấm **Ctrl+S** để lưu file `.pkt`.

> Dòng bắt đầu bằng `!` là chú thích, thiết bị bỏ qua. Chú thích viết không dấu để CLI không bị lỗi font.

## 2. Bước 0: bật license bảo mật cho 5 router

IPsec và zone-based firewall cần gói `securityk9`. Làm trên **EDGE1, EDGE2, CH-HN001, CH-DN001, CH-HCM001**. Gõ tay từng lệnh, không dán, vì giữa chừng thiết bị sẽ hỏi lại.

| Router | Lệnh license |
|---|---|
| EDGE1, EDGE2 (2911) | `license boot module c2900 technology-package securityk9` |
| 3 router cửa hàng (1941) | `license boot module c1900 technology-package securityk9` |

1. `enable` → `configure terminal`.
2. Gõ lệnh license trong bảng. Khi thiết bị hỏi `ACCEPT? [yes/no]`, gõ `yes`.
3. `end` → `write memory` → `reload`. Khi thiết bị hỏi xác nhận, bấm Enter.
4. Sau khi khởi động lại, gõ `show version`. Dòng `securityk9` phải có trạng thái `Permanent` hoặc `EvalRightToUse`.

## 3. Thứ tự các bước

Mỗi dòng trong bảng là một bước. Dán khối BƯỚC tương ứng vào tất cả thiết bị ở cột 3, rồi chạy phần kiểm tra ở cột 4.

| Bước | Nội dung | Thiết bị (file) | Kiểm tra |
|---|---|---|---|
| 1 | Quản trị cơ bản: tên, mật khẩu, SSH, NTP, syslog, SNMP | Mọi thiết bị trong file 01–09 và 11–16 (trừ INTERNET) | Dấu nhắc đổi sang tên thiết bị |
| 2 | Chuyển mạch: VLAN, trunk, EtherChannel, STP, cổng access | CORE1, CORE2, DIST1, DIST2, ACC1, ACC2, SRV-SW, SW-HN001, SW-DN001, SW-HCM001 | Mục 3.1 |
| 3 | Định tuyến trụ sở: cổng L3, SVI, HSRP, DHCP relay, OSPF area 0 | CORE1, CORE2, DIST1, DIST2, EDGE1, EDGE2. Sau đó cấu hình máy trạm trụ sở theo Mục 4.1 | Mục 3.2 |
| 4 | Internet, NAT, LAN cửa hàng: cổng WAN, tuyến tĩnh, DHCP cửa hàng | INTERNET, EDGE1, EDGE2, 3 router cửa hàng (router cửa hàng có **hai** khối BƯỚC 4, dán cả hai). Sau đó cấu hình máy trạm cửa hàng theo Mục 4.2 | Mục 3.3 |
| 5 | Đường hầm GRE, OSPF area 1–3, tổng hợp tuyến | EDGE1, EDGE2, 3 router cửa hàng | Mục 3.4 |
| 6 | Mã hóa IPsec cho gói GRE | EDGE1, EDGE2, 3 router cửa hàng | Mục 3.5 |
| 7 | Bảo mật: ACL ở DIST; CBAC + ACL chiều vào ở EDGE; ACL theo VLAN ở router cửa hàng (thay zone-based firewall, xem Mục 6) | DIST1, DIST2, EDGE1, EDGE2, 3 router cửa hàng | Mục 3.6 |

Thứ tự nên làm trong một bước: trụ sở trước (CORE → DIST → ACC → SRV-SW → EDGE), rồi INTERNET, rồi cửa hàng.

### 3.1. Kiểm tra Bước 2

| Lệnh | Thiết bị | Kết quả đúng |
|---|---|---|
| `show etherchannel summary` | CORE1, DIST1 | Po1 (trên CORE) và Po2 (trên DIST) có cờ `SU`, hai cổng thành viên có cờ `P` |
| `show interfaces trunk` | DIST1, ACC1, SW-HN001 | Đúng danh sách VLAN được phép, native VLAN 999 (Bảng A.1) |
| `show spanning-tree vlan 110` | ACC1 | Root là DIST1. Uplink tới DIST2 ở trạng thái `BLK` |
| `show vlan brief` | SW-HN001 | Có 7 VLAN; các cổng Fa0/1–13 nằm đúng VLAN |

### 3.2. Kiểm tra Bước 3

| Lệnh hoặc thao tác | Thiết bị | Kết quả đúng |
|---|---|---|
| `show standby brief` | DIST1 | 5 nhóm ở trạng thái `Active` |
| `show standby brief` | CORE1 | Nhóm 150 ở trạng thái `Active` |
| `show ip ospf neighbor` | CORE1 | 5 neighbor `FULL`: CORE2, DIST1, DIST2, EDGE1, EDGE2 |
| `show ip route ospf` | DIST1 | Có các mạng 10.0.4.32/28, 10.0.254.x |
| PC-NV1 → Desktop → IP Configuration → DHCP | PC-NV1 | Nhận IP 10.0.0.11 trở đi, gateway 10.0.0.1 |
| PC-NV1 ping 10.0.4.38 | PC-NV1 | Thành công |

### 3.3. Kiểm tra Bước 4

| Lệnh hoặc thao tác | Kết quả đúng |
|---|---|
| EDGE1: `ping 203.0.113.2`; CH-HN001: `ping 192.0.2.2` | Thành công |
| LAPTOP-HN001 nhận DHCP | IP 10.16.0.50, gateway 10.16.0.49 |
| LAPTOP-HN001 → Web Browser → `http://192.0.2.130` | Mở được trang của SAAS |
| CH-HN001: `show ip nat translations` | Có dòng 192.0.2.1 ↔ 10.16.0.50 |
| PC-NV1 → Web Browser → `http://192.0.2.130` | Mở được (qua EDGE2, NAT ra 198.51.100.1) |
| CORE1: `show ip route 0.0.0.0` | Tuyến mặc định O*E2 **chỉ qua 10.0.255.30** (EDGE2). Nếu thấy thêm 10.0.255.22 thì EDGE1 đang có `default-information originate`: gỡ đi (Mục 5) |

### 3.4. Kiểm tra Bước 5

| Lệnh hoặc thao tác | Kết quả đúng |
|---|---|
| EDGE1: `show ip ospf neighbor` | 5 neighbor: 2 ở trụ sở (CORE1, CORE2), 3 qua tunnel cửa hàng. Tunnel901–903 không lên do giới hạn PT (Mục 6) |
| EDGE2: `show ip ospf neighbor` | **Không** có dòng 1.1.1.6 (chính EDGE2). Nếu có: `tunnel destination` của Tunnel901–903 đang trỏ về chính EDGE2. Đích phải bắt chéo: EDGE1 trỏ 10.0.254.12/.22/.32 (Loopback EDGE2), EDGE2 trỏ 10.0.254.11/.21/.31 (Loopback EDGE1). Sửa xong thì `shutdown` / `no shutdown` Tunnel901–903 |
| CH-HN001: `show ip ospf neighbor` | 2 neighbor `FULL` qua Tunnel0 và Tunnel1 |
| CH-HN001: `show ip route ospf` | Có `O IA 10.0.0.0/16` qua Tunnel0 **và** Tunnel1 (cost bằng nhau do giới hạn PT, Mục 5). **Không** có 192.168.100.0/24 |
| CORE1: `show ip route ospf` | Có 3 tuyến /14: 10.16.0.0, 10.20.0.0, 10.24.0.0 |
| POS-HN001 ping 10.0.4.38 | Thành công |

### 3.5. Kiểm tra Bước 6

1. Từ POS-HN001 ping 10.0.4.38 vài lần để IPsec tự thiết lập. Vài gói đầu có thể mất.
2. CH-HN001: `show crypto isakmp sa` → 2 dòng (tới 203.0.113.1 và 198.51.100.1), trạng thái `QM_IDLE`.
3. CH-HN001: `show crypto ipsec sa` → `#pkts encaps` và `#pkts decaps` tăng sau mỗi lần ping.
4. Làm lại với POS-DN001 và POS-HCM001.

### 3.6. Kiểm tra Bước 7

Kiểm tra nhanh vài luồng. Phần 3 sẽ chạy đủ 23 luồng của KB8.

| Thao tác | Kết quả đúng |
|---|---|
| POS-HN001 ping 10.0.4.38 | Thành công (luật kiểm thử ICMP) |
| POS-HN001 → Web Browser → `http://10.0.4.38` | Thành công |
| PHONE1-HN001 (Wi-Fi khách) → Web Browser → `http://192.0.2.130` | Thành công |
| PHONE1-HN001 ping 10.16.0.2 (POS) | Thất bại |
| POS-HN001 ping 10.20.0.2 (POS DN001) | Thất bại |
| CH-HN001: `show access-lists` | Số `matches` tăng ở các dòng của luồng vừa thử |
| PC-NV1 → Web Browser → `http://192.0.2.130` | Thành công (CBAC mở chiều về) |
| EDGE2: `show ip inspect sessions` | Thấy phiên của PC-NV1 tới 192.0.2.130 |
| PC-IT → Desktop → SSH tới 10.16.0.73, user `admin` | Đăng nhập được |
| SAAS → Web Browser → `http://203.0.113.1` | Thất bại (ACL INTERNET-VAO chặn), nhưng POS vẫn vào được 10.0.4.38 |

## 4. Cấu hình máy trạm và máy chủ (giao diện)

Bấm vào thiết bị → **Desktop → IP Configuration** để đặt IP. Máy chủ bật dịch vụ ở tab **Services**. Điện thoại và laptop Wi-Fi cấu hình ở tab **Config → Wireless0**.

### 4.1. Trụ sở (làm sau Bước 3)

| Thiết bị | IP / mask | Gateway | DNS | Ghi chú |
|---|---|---|---|---|
| Server 1 | 10.0.4.36 / 255.255.255.240 | 10.0.4.33 | 10.0.4.36 | Services: DHCP, DNS, NTP (bảng dưới) |
| Server 2 | 10.0.4.37 / 255.255.255.240 | 10.0.4.33 | 10.0.4.36 | Services: FTP On |
| Server 3 | 10.0.4.38 / 255.255.255.240 | 10.0.4.33 | 10.0.4.36 | Services: HTTP On |
| Server 4 | 10.0.4.39 / 255.255.255.240 | 10.0.4.33 | 10.0.4.36 | Services: SYSLOG On |
| Server 5 | 10.0.4.40 / 255.255.255.240 | 10.0.4.33 | 10.0.4.36 | Sao lưu, không cần dịch vụ |
| PC-NV1, PC-NV2 | DHCP | – | – | Nhận 10.0.0.x |
| PC-IT | 10.0.4.100 / 255.255.255.192 | 10.0.4.65 | 10.0.4.36 | Máy quản trị |
| CAM-TS1 | 10.0.4.4 / 255.255.255.224 | 10.0.4.1 | – | Camera |
| NVR-TS | 10.0.4.14 / 255.255.255.224 | 10.0.4.1 | – | Đầu ghi hình |
| AP-NOIBO | – | – | – | Config → Port 1: SSID `NOIBO-TS`, WPA2-PSK, key `Lab@12345` |
| AP-KHACH | – | – | – | Config → Port 1: SSID `KHACH-TS`, Authentication: Disabled |
| LAPTOP-NV | DHCP | – | – | Wireless0: SSID `NOIBO-TS`, WPA2-PSK, key `Lab@12345`. Nhận 10.0.2.x |
| PHONE-KHACH-TS | DHCP | – | – | Wireless0: SSID `KHACH-TS`. Nhận 10.0.3.x |
| SAAS | 192.0.2.130 / 255.255.255.192 | 192.0.2.129 | 192.0.2.130 | Services: HTTP On; DNS On, thêm bản ghi `saas.com` → 192.0.2.130 |

**Server 1 → Services → DHCP.** Chọn **On**, rồi thêm 4 pool. Với mỗi pool: điền thông tin → **Add**. Giữ nguyên `serverPool` có sẵn.

| Pool Name | Default Gateway | DNS Server | Start IP | Subnet Mask | Max Users |
|---|---|---|---|---|---|
| VLAN110 | 10.0.0.1 | 10.0.4.36 | 10.0.0.11 | 255.255.254.0 | 500 |
| VLAN120 | 10.0.2.1 | 10.0.4.36 | 10.0.2.11 | 255.255.255.0 | 244 |
| VLAN40-TS | 10.0.3.1 | 192.0.2.130 | 10.0.3.11 | 255.255.255.0 | 244 |
| VLAN99-AP | 10.0.4.65 | 10.0.4.36 | 10.0.4.80 | 255.255.255.192 | 20 |

**Server 1 → Services → NTP:** chọn **On**. **DNS:** chọn **On**, thêm bản ghi `server3.chuoicaphe.lab` → 10.0.4.38.

> VLAN 40 khách dùng SAAS (192.0.2.130) làm "DNS công cộng", vì mô hình không có máy chủ DNS Internet thật.

### 4.2. Cửa hàng (làm sau Bước 4)

| Thiết bị | IP / mask | Gateway | Ghi chú |
|---|---|---|---|
| POS-HN001 | 10.16.0.2 / 255.255.255.240 | 10.16.0.1 | Không cần DNS |
| PRINTER-HN001 | 10.16.0.3 / 255.255.255.240 | 10.16.0.1 | Config → FastEthernet0 |
| KDS1-HN001, KDS2-HN001 | 10.16.0.18, 10.16.0.19 / 255.255.255.240 | 10.16.0.17 | |
| EDC-HN001 | 10.16.0.66 / 255.255.255.248 | 10.16.0.65 | |
| LAPTOP-HN001 | DHCP | – | Nhận 10.16.0.50 |
| CAM1-HN001 | 10.16.0.34 / 255.255.255.240 | 10.16.0.33 | |
| NVR-HN001 | 10.16.0.37 / 255.255.255.240 | 10.16.0.33 | |
| AP-HN001 | – | – | Port 1: SSID `KHACH-HN001`, Authentication: Disabled |
| PHONE1-HN001, PHONE2-HN001 | DHCP | – | Wireless0: SSID `KHACH-HN001`. Nhận 192.168.100.10 trở đi |
| POS-DN001 | 10.20.0.2 / 255.255.255.240 | 10.20.0.1 | |
| LAPTOP-DN001 | DHCP | – | Nhận 10.20.0.50 |
| POS-HCM001 | 10.24.0.2 / 255.255.255.240 | 10.24.0.1 | |
| LAPTOP-HCM001 | DHCP | – | Nhận 10.24.0.50 |

## 5. Những điểm cấu hình cần biết khi trình bày

- **Tunnel ở router biên** đặt số theo Mục 3.8.3: Tunnel10001 (HN001), Tunnel20001 (DN001), Tunnel30001 (HCM001). Tunnel901–903 nối EDGE1 với EDGE2.
- **Cost:**
  - Thiết kế: Tunnel0 = 10, Tunnel1 = 100; tuyến tổng hợp trên EDGE1 cost 10, trên EDGE2 cost 100. **PT 9.0.1 không có `ip ospf cost` trên Tunnel và không có `cost` sau `area range`**, nên mọi tunnel đều cost 1000. Kết quả: cửa hàng và trụ sở **chia tải qua cả EDGE1 và EDGE2** thay vì ưu tiên EDGE1. Không có NAT trên đường VPN nên chia tải không làm hỏng kết nối. Khi một tunnel hỏng, lưu lượng vẫn chuyển sang tunnel còn lại (KB5, KB6 vẫn chạy được), chỉ khác là không thấy rõ đường "chính/dự phòng".
  - Interface Tunnel trong PT chỉ có `ip address`, `tunnel …`, `shutdown`. Không có `description`, `ip mtu 1400`, `ip tcp adjust-mss 1360`: MTU/MSS chỉ đo được trên lab GNS3.
  - `passive-interface` không nhận Tunnel, nên router cửa hàng không dùng `passive-interface default` mà khai báo passive cho từng subinterface LAN.
  - Thiết kế dùng `default-information originate` metric 20 (EDGE1) / 10 (EDGE2) để trụ sở ra Internet qua EDGE2, EDGE1 dự phòng. PT không nhận `metric`, `default-metric` hay cost tới router biên. Nếu cả hai EDGE cùng quảng bá, trụ sở **chia tải từng gói** qua hai EDGE; mỗi EDGE NAT ra IP public khác nhau nên kết nối TCP (web) bị *Server Reset Connection* (đã kiểm chứng, ping vẫn được).
  - Cách làm trong PT: **chỉ EDGE2** quảng bá tuyến mặc định. Khi chạy KB5(c)/(d) (hỏng ISP2 hoặc EDGE2), bật tay trên EDGE1: `router ospf 1` → `default-information originate`; chạy xong gỡ bằng `no default-information originate`. Ghi giới hạn: chuyển sang EDGE1 là thủ công, không tự động như Mục 3.7.3.
- **Luật kiểm thử:** các dòng có `remark LUAT KIEM THU` mở ICMP để chạy kịch bản. Thiết kế thật không có các dòng này (ghi chú trong v5).
- **Không cấu hình IP SLA.** Sự cố ISP được tạo bằng cách tắt cổng trên router INTERNET, đúng cách mô phỏng ghi ở Mục 3.7.6.
- **QoS** (KB12) và **giới hạn Wi-Fi khách 10 Mbps** (KB13) sẽ cấu hình ở Phần 3, khi chạy các kịch bản đó.

## 6. Xử lý lỗi thường gặp

| Dòng bị lỗi | Cách xử lý |
|---|---|
| `switchport trunk encapsulation dot1q` trên CORE (3650) | Bỏ qua. 3650 chỉ hỗ trợ dot1q nên không cần lệnh này |
| `no ip http secure-server`, `logging host …` | Nếu báo lỗi, thử `logging 10.0.4.39`. Lệnh http có thể bỏ qua |
| `snmp-server community LabRO-QTM RO 20` (switch) | PT không cho gắn ACL vào community trên switch. Dùng `snmp-server community LabRO-QTM RO` và ghi giới hạn (Mục 3.11). File switch đã sửa sẵn; router vẫn thử với ACL 20 |
| `crypto key generate rsa general-keys modulus 1024` | Gõ tay `crypto key generate rsa`, rồi nhập `1024` khi được hỏi |
| `track …` (DIST1) | Đã xác nhận: PT không có lệnh `track` trên 3560. File DIST1 đã sửa: mỗi VLAN dùng `standby X track GigabitEthernet0/1` và `standby X track GigabitEthernet0/2` (PT không nhận số giảm, mặc định giảm 10). Mất cả hai uplink thì priority còn 90, đủ cho KB7(c). Ghi giới hạn: mất **một** uplink thì priority còn 100, bằng DIST2, nên DIST2 (IP cao hơn) cũng thành active |
| `preempt delay minimum 60` | Đã xác nhận PT không nhận (HSRP báo `Preemption disabled`). File đã sửa sang `standby X preempt`. Ghi giới hạn: không có độ trễ 60 giây khi lấy lại vai trò active (Mục 3.9) |
| `default-information originate metric …` (EDGE) | Đã xác nhận PT không nhận `metric`; `default-metric 20` và cost trên cổng CORE cũng không có tác dụng. Hai EDGE cùng quảng bá thì web bị *Server Reset Connection*. File đã sửa: chỉ EDGE2 có `default-information originate`; EDGE1 bật tay khi chạy KB5(c)/(d) (Mục 5) |
| Lệnh trong `interface Tunnel…` (`description`, `ip mtu`, `ip tcp adjust-mss`, `ip ospf cost`) | Đã xác nhận bằng `?`: PT không có. File đã bỏ. Ghi giới hạn (Mục 5) |
| `no passive-interface Tunnel0` | Đã xác nhận: `passive-interface` không nhận Tunnel. Tunnel bị passive nếu dùng `passive-interface default`, nên **không có neighbor**. File cửa hàng đã sửa: passive từng subinterface LAN |
| Tunnel901–903 (EDGE1–EDGE2) không có neighbor | Đã xác nhận: tunnel `up/up` nhưng `0 packets output`, ping đầu kia không được, cả khi dùng Loopback lẫn cổng vật lý làm nguồn. Giữ cấu hình theo thiết kế, ghi giới hạn. KB5/KB6 không bị ảnh hưởng: EDGE mất tunnel tới cửa hàng thì ngừng quảng bá tuyến tổng hợp, trụ sở tự chuyển sang EDGE còn lại |
| `area X range … cost …` | Đã xác nhận: chỉ nhận `<cr>`. File đã bỏ `cost` (Mục 3.7.4) |
| `ip prefix-list …`, `distribute-list …` | Đã xác nhận: PT không có. File đã bỏ bộ lọc CHAN-MAC-DINH (Mục 3.7.6) |
| Lệnh `crypto …` hoặc `zone …` không có | Chưa làm Bước 0 (license securityk9) |
| `zone-member security …` | Đã xác nhận bằng `?`: PT 9.0.1 không có trên 1941 và 2911 (cả cổng vật lý lẫn subinterface). File đã đổi: cửa hàng dùng ACL theo VLAN (`ip access-group … in/out`, `established`); EDGE dùng CBAC (`ip inspect`) + ACL INTERNET-VAO. Bỏ Bước 7b. Ghi giới hạn: ACL ở cửa hàng không theo dõi trạng thái như ZBF |
| `ip access-group` trên Tunnel (CHAN-LIEN-CUA-HANG) | Đã xác nhận: Tunnel không có lệnh này. Bỏ trên EDGE; ACL theo VLAN ở cửa hàng đã chặn đi tới cửa hàng khác |
| OSPF không lên qua tunnel | Kiểm tra `show interfaces tunnel 0` ở trạng thái `up/up`, và router cửa hàng ping được IP public của EDGE |
| Mất kết nối sau Bước 7 | Cửa hàng: `show access-lists` xem dòng nào không tăng `matches`. EDGE: gỡ tạm `no ip access-group INTERNET-VAO in` trên Gi0/0 để khoanh vùng |

Khi xong cả 7 bước, lưu file và tạo bản sao `WAN_ChuoiCaPhe_P2.pkt`. Báo lại để nhận **Phần 3: chạy KB1–KB13 và điền bảng v5**.
