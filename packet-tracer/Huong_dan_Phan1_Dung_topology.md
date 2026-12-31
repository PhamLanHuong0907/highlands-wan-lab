# Hướng dẫn Packet Tracer – Phần 1: Dựng thiết bị và nối dây

Dành cho người dựng file Packet Tracer. Căn cứ: C3_C4_QTM.pdf (Phụ lục A, Bảng 3.7–3.12) và kịch bản v5 (13 kịch bản, đã bỏ LTE). Dùng Cisco Packet Tracer 9.0.1. Phần 1 chỉ đặt thiết bị, lắp module và nối dây; chưa cấu hình. Thời gian ước tính: 1,5–2 giờ.

> #### Ba phần của bộ hướng dẫn
>
> - **Phần 1 (tài liệu này):** đặt thiết bị, lắp module, nối dây, đặt tên.
> - **Phần 2:** cấu hình từng thiết bị. Mỗi thiết bị có một file lệnh để dán vào CLI.
> - **Phần 3:** chạy KB1–KB13 và điền bảng v5.

## 1. Chuẩn bị file

1. Mở Packet Tracer 9.0.1 và đăng nhập. Chọn **File → New**.
2. Chọn **File → Save As**, lưu thành `WAN_ChuoiCaPhe.pkt` trong thư mục dự án. Trong lúc làm, bấm **Ctrl+S** thường xuyên.
3. Bật nhãn cổng để dễ kiểm tra: **Options → Preferences → tab Interface**, tick **Always Show Port Labels in Logical Workspace**.
4. Chia vùng làm việc thành 4 khu: **Trụ sở** (bên trái), **EDGE và INTERNET** (giữa trên), **3 cửa hàng** (bên phải), **SAAS** (cạnh INTERNET). Có thể dùng công cụ **Place Note** (phím N) để ghi tên khu.

> Đặt tên thiết bị: bấm vào thiết bị → tab **Config** → ô **Display Name**. Tên phải đúng như các bảng dưới, vì Phần 2 và Phần 3 dùng các tên này.

## 2. Danh sách thiết bị

Để file nhẹ, mô hình đặt số thiết bị đầu cuối ở mức tối thiểu đủ cho các kịch bản. Các thiết bị lặp lại (20 PC, 10 camera ở trụ sở) chỉ đặt đại diện.

### 2.1. Trụ sở

| Tên (Display Name) | Model PT | Tìm ở đâu | Ghi chú |
|---|---|---|---|
| CORE1, CORE2 | 3650-24PS | Network Devices → Switches | Phải lắp module nguồn (Mục 3) |
| DIST1, DIST2 | 3560-24PS | Network Devices → Switches | – |
| ACC1, ACC2 | 2960-24TT | Network Devices → Switches | Đại diện cho ACC1–ACC8 |
| SRV-SW | 2960-24TT | Network Devices → Switches | Switch máy chủ |
| EDGE1, EDGE2 | 2911 | Network Devices → Routers | Dùng 3 cổng Gi0/0–0/2 có sẵn |
| Server 1 … Server 5 | Server-PT | End Devices | 5 máy chủ VLAN 150 |
| PC-NV1, PC-NV2 | PC-PT | End Devices | PC văn phòng, VLAN 110 |
| AP-NOIBO, AP-KHACH | AccessPoint-PT | Network Devices → Wireless Devices | AP đại diện (A.3) |
| LAPTOP-NV | Laptop-PT | End Devices | Thay card mạng sang Wi-Fi (Mục 3) |
| PHONE-KHACH-TS | Smartphone-PT | End Devices | Khách ở trụ sở, Wi-Fi sẵn |
| CAM-TS1 | PC-PT | End Devices | Đóng vai camera trụ sở (VLAN 30) |
| NVR-TS | PC-PT | End Devices | Đầu ghi hình trụ sở |
| PC-IT | PC-PT | End Devices | Máy IT, VLAN 99 |

### 2.2. Internet

| Tên | Model PT | Tìm ở đâu | Ghi chú |
|---|---|---|---|
| INTERNET | Router-PT-Empty | Network Devices → Routers | Lắp 6 module PT-ROUTER-NM-1CGE (Mục 3) |
| SAAS | Server-PT | End Devices | Đóng vai Dynamics 365 và cổng thanh toán |

### 2.3. Cửa hàng CH-HN001 (mẫu đầy đủ)

| Tên | Model PT | Ghi chú |
|---|---|---|
| CH-HN001 | 1941 | Router cửa hàng |
| SW-HN001 | 2960-24TT | Switch cửa hàng |
| POS-HN001 | PC-PT | Máy bán hàng, VLAN 10 |
| PRINTER-HN001 | Printer-PT | Máy in hóa đơn, VLAN 10 |
| KDS1-HN001, KDS2-HN001 | PC-PT | Màn hình bếp, VLAN 20 |
| EDC-HN001 | PC-PT | Thiết bị thanh toán, VLAN 60 |
| LAPTOP-HN001 | Laptop-PT | Laptop quản lý, VLAN 50, dây mạng |
| CAM1-HN001 | PC-PT | Đóng vai camera, VLAN 30 |
| NVR-HN001 | PC-PT | Đầu ghi hình, VLAN 30 |
| AP-HN001 | AccessPoint-PT | AP khách, VLAN 40 |
| PHONE1-HN001, PHONE2-HN001 | Smartphone-PT | Khách Wi-Fi. KB13 sẽ nhân bản thêm |

### 2.4. Cửa hàng CH-DN001 và CH-HCM001 (rút gọn)

| Tên | Model PT | Ghi chú |
|---|---|---|
| CH-DN001, CH-HCM001 | 1941 | Router cửa hàng |
| SW-DN001, SW-HCM001 | 2960-24TT | Switch cửa hàng |
| POS-DN001, POS-HCM001 | PC-PT | Dùng cho KB2, KB6, KB8.21 |
| LAPTOP-DN001, LAPTOP-HCM001 | Laptop-PT | Kiểm tra DHCP và Internet tại chỗ |

> CH-HN300 (KB11) chưa đặt bây giờ; Phần 3 sẽ hướng dẫn khi chạy KB11.

## 3. Lắp module

Thao tác chung: bấm vào thiết bị → tab **Physical** → bấm công tắc nguồn để **tắt** → kéo module từ danh sách bên trái vào khe trống → bật lại nguồn.

| Thiết bị | Module | Ghi chú |
|---|---|---|
| CORE1, CORE2 | AC-POWER-SUPPLY | Lắp vào khe nguồn ở mặt sau. Nếu thiếu, switch không bật được |
| INTERNET | 6 × PT-ROUTER-NM-1CGE, vào khe 0 → 5 | Tạo ra các cổng Gi0/0, Gi1/0, Gi2/0, Gi3/0, Gi4/0, Gi5/0 |
| LAPTOP-NV | Gỡ PT-LAPTOP-NM-1CFE, lắp WPC300N | Để laptop kết nối Wi-Fi tới AP-NOIBO |

> Khi chạy KB11 sẽ lắp thêm module thứ 7 (khe 6, cổng Gi6/0) cho CH-HN300. Không cần module HWIC-2T và NM-1S vì kịch bản LTE đã bỏ.

## 4. Nối dây

Chọn loại cáp ở nhóm **Connections** (biểu tượng tia sét): **Copper Straight-Through** (nét liền) hoặc **Copper Cross-Over** (nét đứt). Bấm vào thiết bị A → chọn đúng cổng → bấm vào thiết bị B → chọn đúng cổng. **Không dùng** kiểu "Automatically Choose Connection Type", vì nó tự chọn cổng và sẽ sai bảng.

### 4.1. Trụ sở và Internet (Bảng A.1)

| # | Thiết bị A | Cổng A | Thiết bị B | Cổng B | Cáp | Dùng cho |
|---|---|---|---|---|---|---|
| 1 | CORE1 | Gi1/0/1, Gi1/0/2 | CORE2 | Gi1/0/1, Gi1/0/2 | Cross ×2 | EtherChannel Po1 |
| 2 | CORE1 | Gi1/0/3 | DIST1 | Gi0/1 | Cross | L3 10.0.255.4/30 |
| 3 | CORE1 | Gi1/0/4 | DIST2 | Gi0/1 | Cross | L3 10.0.255.8/30 |
| 4 | CORE2 | Gi1/0/3 | DIST1 | Gi0/2 | Cross | L3 10.0.255.12/30 |
| 5 | CORE2 | Gi1/0/4 | DIST2 | Gi0/2 | Cross | L3 10.0.255.16/30 |
| 6 | CORE1 | Gi1/0/5 | EDGE1 | Gi0/1 | Straight | L3 10.0.255.20/30 |
| 7 | CORE2 | Gi1/0/5 | EDGE2 | Gi0/1 | Straight | L3 10.0.255.24/30 |
| 8 | CORE1 | Gi1/0/6 | EDGE2 | Gi0/2 | Straight | L3 10.0.255.28/30 |
| 9 | CORE2 | Gi1/0/6 | EDGE1 | Gi0/2 | Straight | L3 10.0.255.32/30 |
| 10 | CORE1 | Gi1/0/7 | SRV-SW | Gi0/1 | Cross | Trunk VLAN 150 |
| 11 | CORE2 | Gi1/0/7 | SRV-SW | Gi0/2 | Cross | Trunk VLAN 150 |
| 12 | DIST1 | Fa0/23, Fa0/24 | DIST2 | Fa0/23, Fa0/24 | Cross ×2 | EtherChannel Po2 |
| 13 | DIST1 | Fa0/1 | ACC1 | Gi0/1 | Cross | Trunk 40, 99, 110, 120 |
| 14 | DIST2 | Fa0/1 | ACC1 | Gi0/2 | Cross | Trunk 40, 99, 110, 120 |
| 15 | DIST1 | Fa0/2 | ACC2 | Gi0/1 | Cross | Trunk 30, 99 |
| 16 | DIST2 | Fa0/2 | ACC2 | Gi0/2 | Cross | Trunk 30, 99 |
| 17 | ACC1 | Fa0/1 | PC-NV1 | FastEthernet0 | Straight | VLAN 110 |
| 18 | ACC1 | Fa0/2 | PC-NV2 | FastEthernet0 | Straight | VLAN 110 |
| 19 | ACC1 | Fa0/21 | AP-NOIBO | Port 0 | Straight | VLAN 120 |
| 20 | ACC1 | Fa0/22 | AP-KHACH | Port 0 | Straight | VLAN 40 |
| 21 | ACC2 | Fa0/1 | CAM-TS1 | FastEthernet0 | Straight | VLAN 30 |
| 22 | ACC2 | Fa0/11 | NVR-TS | FastEthernet0 | Straight | VLAN 30 |
| 23 | ACC2 | Fa0/12 | PC-IT | FastEthernet0 | Straight | VLAN 99 |
| 24 | SRV-SW | Fa0/1 … Fa0/5 | Server 1 … Server 5 | FastEthernet0 | Straight ×5 | VLAN 150 (Fa0/1 → Server 1, …) |
| 25 | EDGE1 | Gi0/0 | INTERNET | Gi0/0 | Cross | 203.0.113.0/30 |
| 26 | EDGE2 | Gi0/0 | INTERNET | Gi1/0 | Cross | 198.51.100.0/30 |
| 27 | CH-HN001 | Gi0/0 | INTERNET | Gi2/0 | Cross | 192.0.2.0/30 |
| 28 | CH-DN001 | Gi0/0 | INTERNET | Gi3/0 | Cross | 192.0.2.4/30 |
| 29 | CH-HCM001 | Gi0/0 | INTERNET | Gi4/0 | Cross | 192.0.2.8/30 |
| 30 | SAAS | FastEthernet0 | INTERNET | Gi5/0 | Cross | 192.0.2.128/26 |

> Quy tắc chọn cáp: hai thiết bị cùng loại (switch–switch, router–router, máy chủ–router) dùng Cross-Over; khác loại (PC–switch, switch–router) dùng Straight-Through. Bảng trên đã theo đúng Bảng A.1.

### 4.2. Cửa hàng CH-HN001 (Bảng A.2)

| # | Thiết bị A | Cổng A | Thiết bị B | Cổng B | Cáp | VLAN |
|---|---|---|---|---|---|---|
| 1 | CH-HN001 | Gi0/1 | SW-HN001 | Gi0/1 | Straight | Trunk 7 VLAN |
| 2 | SW-HN001 | Fa0/1 | POS-HN001 | FastEthernet0 | Straight | 10 |
| 3 | SW-HN001 | Fa0/2 | PRINTER-HN001 | FastEthernet0 | Straight | 10 |
| 4 | SW-HN001 | Fa0/5 | KDS1-HN001 | FastEthernet0 | Straight | 20 |
| 5 | SW-HN001 | Fa0/6 | KDS2-HN001 | FastEthernet0 | Straight | 20 |
| 6 | SW-HN001 | Fa0/7 | EDC-HN001 | FastEthernet0 | Straight | 60 |
| 7 | SW-HN001 | Fa0/8 | LAPTOP-HN001 | FastEthernet0 | Straight | 50 |
| 8 | SW-HN001 | Fa0/9 | CAM1-HN001 | FastEthernet0 | Straight | 30 |
| 9 | SW-HN001 | Fa0/12 | NVR-HN001 | FastEthernet0 | Straight | 30 |
| 10 | SW-HN001 | Fa0/13 | AP-HN001 | Port 0 | Straight | 40 |

> Các cổng Fa0/3, Fa0/4 (LED menu, Order Queue Board) và Fa0/10–11 (camera 2, 3) để trống vì không kịch bản nào dùng tới; Phần 2 vẫn cấu hình VLAN cho các cổng này theo Bảng A.2.

### 4.3. Cửa hàng CH-DN001 và CH-HCM001

| Thiết bị A | Cổng A | Thiết bị B | Cổng B | Cáp | VLAN |
|---|---|---|---|---|---|
| CH-DN001 | Gi0/1 | SW-DN001 | Gi0/1 | Straight | Trunk 7 VLAN |
| SW-DN001 | Fa0/1 | POS-DN001 | FastEthernet0 | Straight | 10 |
| SW-DN001 | Fa0/8 | LAPTOP-DN001 | FastEthernet0 | Straight | 50 |
| CH-HCM001 | Gi0/1 | SW-HCM001 | Gi0/1 | Straight | Trunk 7 VLAN |
| SW-HCM001 | Fa0/1 | POS-HCM001 | FastEthernet0 | Straight | 10 |
| SW-HCM001 | Fa0/8 | LAPTOP-HCM001 | FastEthernet0 | Straight | 50 |

## 5. Kiểm tra trước khi sang Phần 2

- Đủ **36 sợi cáp** ở Mục 4.1 (dòng 1 và 12 mỗi dòng 2 sợi, dòng 24 có 5 sợi), 10 sợi ở Mục 4.2 và 6 sợi ở Mục 4.3. Tổng 52 sợi.
- Rê chuột lên từng sợi cáp: nhãn hai đầu phải đúng cổng như bảng.
- Đèn trên cáp: cổng switch có thể **cam** trong khoảng 30 giây (STP) rồi chuyển **xanh**. Cổng router và cổng L3 vẫn **đỏ** là bình thường, vì chưa cấu hình `no shutdown`.
- Mọi thiết bị đã đặt đúng Display Name.
- Lưu file (**Ctrl+S**) và tạo một bản sao `WAN_ChuoiCaPhe_P1.pkt` để quay lại nếu cần.

Khi xong, báo lại để nhận **Phần 2: cấu hình**.

## 6. Cách nhanh: chạy script tự dựng

File `PT_Phan1_dung_topology.js` (cùng thư mục) tự làm Mục 2–4. Script đặt 46 thiết bị, lắp module và nối 52 sợi cáp. Script **chưa chạy thử** trên Packet Tracer. Nếu có lỗi, làm tay phần bị lỗi theo Mục 2–4.

1. **File → New**, lưu ngay thành `WAN_ChuoiCaPhe.pkt`. File phải **trống**: script chỉ chạy khi chưa có thiết bị nào.
2. Chọn **Extensions → Scripting → Edit File Script Module**.
3. Tab **General**, phần **Security Privileges**: tick tất cả.
4. Tab **Script Engine**: bấm **Add** (hoặc **New**) để tạo file mới, đặt tên `build.js`, rồi dán toàn bộ nội dung `PT_Phan1_dung_topology.js` vào. Nếu tab đã có sẵn file khác, để nguyên các file đó.
5. Chọn file `build.js` và bấm **Run File**. **Không bấm Start**: với file mới, Start báo lỗi `EVENT_MANAGER is not defined` vì file chưa có script mẫu. Chờ khoảng 10 giây.
6. Bấm **Debug** để xem nhật ký. Dòng cuối phải là `HOÀN TẤT, không có lỗi.` Nếu có dòng `LỖI: …`, chụp lại gửi cho người hướng dẫn, hoặc làm tay đúng mục đó.
7. Đóng cửa sổ Scripting. Kiểm tra theo Mục 5, rồi **Ctrl+S**.
8. Sau khi xong, mở lại **Edit File Script Module**, xóa file `build.js` (chỉ file này) và lưu file. Nếu chưa xóa cũng không hỏng file, vì script tự bỏ qua khi file đã có thiết bị.

> Script không đặt chú thích vùng (Place Note). Nếu muốn, đặt tay theo Mục 1 bước 4.
