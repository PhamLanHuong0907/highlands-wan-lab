# Mô phỏng bằng Cisco Packet Tracer 9.0.1

Mô hình thu gọn của thiết kế: trụ sở (2 EDGE, 2 CORE, 2 DIST, switch truy cập, 4 máy chủ) và 4 cửa hàng (`CH-HN001`, `CH-DN001`, `CH-HCM001`, `CH-HN300`), nối qua GRE over IPsec AES-256 và OSPF đa vùng. Phần đo tải và quy mô 850 → 1.007 cửa hàng nằm ở phần Docker (xem [README chính](../README.md)).

![Sơ đồ Packet Tracer](images/mo_hinh_pt.png)

## 1. Nội dung thư mục

| File / thư mục | Nội dung |
|---|---|
| `WAN_ChuoiCaPhe_p3_scenarios.pkt` | **Bản nên dùng.** 51 thiết bị, 55 liên kết, đủ cấu hình KB1–KB11 và 8 kịch bản PDU có sẵn |
| `WAN_ChuoiCaPhe_p3.pkt` | Bản trước đó: 51 thiết bị, có `CH-HN300`, chưa có kịch bản PDU |
| `WAN_ChuoiCaPhe_p2.pkt` | Mốc xong Phần 2: 48 thiết bị, 3 cửa hàng, chưa có `CH-HN300`. **Còn lỗi:** trên EDGE2, đích của Tunnel901–903 là chính EDGE2 (`10.0.254.12/.22/.32`), phải sửa thành `10.0.254.11/.21/.31` |
| `Kich_ban_Mo_phong_Packet_Tracer-v5.docx` | Kịch bản, tiêu chí và kết quả KB1–KB13 |
| `Huong_dan_Phan1_Dung_topology.md` | Dựng topology từ đầu |
| `Huong_dan_Phan2_Cau_hinh.md` | Cấu hình từng thiết bị |
| `Huong_dan_Phan3_Chay_kich_ban.md` | Chạy KB1–KB13 và các giới hạn của Packet Tracer (G1–G12) |
| `PT_Phan1_dung_topology.js` | Script tự dựng topology (chạy trong Script Engine của Packet Tracer) |
| `PT_Phan2_CauHinh/` | Lệnh cấu hình của 16 thiết bị |
| `PT_Phan3_CauHinh/` | Lệnh bổ sung theo kịch bản (bảng dưới) |

| File trong `PT_Phan3_CauHinh/` | Khi nào dùng |
|---|---|
| `KB11_1` … `KB11_5` | Thêm cửa hàng `CH-HN300`. File `.pkt` đã có sẵn |
| `KB12_NapLai_EDGE1/2.txt` | Nạp lại IPsec khi EDGE mất cấu hình sau khi tắt nguồn (G11) |
| `KB12_QoS_CH-HN001.txt` | QoS cho KB12. **Phải dán vào, file `.pkt` chưa có** |
| `P0_KB8-23_*.txt`, `KB11_6_*.txt` | **Không áp dụng.** Khi dán, máy POS mất kết nối về trụ sở (G9). Giữ lại để tham khảo |
| `PT_Scenario_Description.txt` | Mô tả 8 kịch bản PDU trong file `.pkt` |

## 2. Chạy nhanh

1. Mở `WAN_ChuoiCaPhe_p3_scenarios.pkt` bằng Packet Tracer 9.0.1.
2. Chờ OSPF và VPN hội tụ (bấm **Fast Forward Time** vài lần).
3. Trên `POS-HN001`, mở Command Prompt, chạy `ping 10.0.4.38`. Vài gói đầu có thể mất do ARP và IPsec đang thiết lập.
4. Nếu vẫn mất hết gói: dán `KB12_NapLai_EDGE1.txt` vào EDGE1 và `KB12_NapLai_EDGE2.txt` vào EDGE2. Sau đó, trên cổng `Gi0/0` của 4 router cửa hàng, chạy `no crypto map` rồi `crypto map VPN-MAP`.
5. Chọn kịch bản ở góc dưới bên phải và bấm **Fire**, hoặc làm theo `Huong_dan_Phan3_Chay_kich_ban.md`.

## 3. Trạng thái của KB12 và KB13

Cả ba file `.pkt` đều được lưu trước khi chạy KB12 và KB13, nên chưa có hai phần này:

- **KB12:** dán `KB12_QoS_CH-HN001.txt` vào `CH-HN001`, rồi kiểm tra bằng `show policy-map interface`.
- **KB13:** sao chép `PHONE1-HN001` cho đủ 18 máy (Phần 3, mục KB13). Nếu trùng IP, chạy `ipconfig /release` trên các máy, rồi `ipconfig /renew` lần lượt từng máy.

Packet Tracer chỉ chạy mức 18 thiết bị. Mức 24 và 30 thiết bị, cùng toàn bộ số liệu tốc độ, được đo ở phần Docker.

## 4. Tài khoản lab

Mật khẩu và khóa trong thư mục này (`Lab@Admin1`, `Lab@Enable1`, `*-Lab-Key`, `LabRO-QTM`) chỉ dùng cho mô phỏng. Không dùng lại cho thiết bị thật. Nếu chuyển repo sang công khai, các giá trị này cũng sẽ công khai.
