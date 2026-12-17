# M6 — Storytelling: từ câu hỏi đến insight và khuyến nghị

Kịch bản demo và bảo vệ cho dashboard trên **Gold R2** (`gold_release_030_r2`, chưa publish, chỉ dùng nội
bộ). Mọi con số trong tài liệu này đọc từ bảng serving `gold_viz_2021_2024_r2` (đã qua kiểm tra S-01…S-15,
xem `m6-report.md`) và khớp báo cáo M4 (`docs/analytics/m4-report.md`).

Cơ sở lý thuyết (bài giảng trong `data_pdf/`):

| Bài | Áp dụng trong dashboard |
|---|---|
| 8 Graphical Perception, 11 Principles of figure design | Vị trí/độ dài đọc chính xác hơn góc/diện tích/màu → đường, chấm, cột. **Proportional ink**: cột luôn bắt đầu từ 0; RR là tỷ số nên vẽ bằng **chấm trên thang log** (so với 1, không phải 0). Mã hoá dư (redundant coding): giá trị hiện cả trên hình lẫn trong bảng chi tiết |
| 7 Visual encoding | Một màu = một đại lượng xuyên suốt (xanh PTB, cam LBW, xanh lục VLBW, đỏ ELBW/Việt Nam); màu chỉ để phân loại, không để biểu diễn số |
| 12 / 17 Storytelling with Data | 3 trụ cột: **dữ liệu** (đã kiểm), **hình ảnh** (chọn biểu đồ theo thông điệp), **lời kể** (câu hỏi → insight → khuyến nghị). Hiểu bối cảnh (ai, cần gì), bỏ nhiễu, hướng sự chú ý, tiêu đề nêu kết luận |
| 6 Introduction, 14 Graphs | Khám phá (explore) và truyền đạt (explain) là hai việc khác nhau: bộ lọc + bảng chi tiết cho khám phá; tiêu đề + khối insight cho truyền đạt |

## 1. Bối cảnh (context) — nói trong 30 giây

- **Ai xem:** quản lý chương trình sức khỏe bà mẹ trẻ em, chuyên viên y tế công cộng, chuyên viên chất
  lượng dữ liệu. **Họ cần quyết định gì:** ưu tiên giám sát nhóm nào, theo dõi KPI nào, tin số liệu nào.
- **Dữ liệu:** CDC/NCHS Natality 2021–2024 (~14,7 triệu ca sinh tại Mỹ), NCHS Linked (tử vong sơ sinh),
  WHO/UNICEF/World Bank (chỉ số quốc gia), PhysioNet TPEHG (tín hiệu EHG). Lakehouse mã nguồn mở,
  Bronze → Silver → Gold R2 → serving → Superset.
- **Điều kiện:** số liệu **mô tả**, chưa hiệu chỉnh, **không nhân quả**; chỉ nội bộ.

## 2. Cung kịch bản (7 phút)

Mỗi chặng: một câu hỏi, một biểu đồ làm bằng chứng, một hành động.

| Phút | Dashboard | Câu hỏi của người dùng | Bằng chứng (nói đúng số) | Khuyến nghị |
|---|---|---|---|---|
| 0:00 | 0 · Bắt đầu | "Tôi nên mở trang nào?" | Bảng persona → câu hỏi → dashboard; quy tắc hiển thị | Chọn đúng trang theo vai trò |
| 0:30 | 1 · Tổng quan | "PTB/LBW đang ở mức nào, có đổi không?" | PTB 10,48% → 10,40%, LBW 8,52% → 8,52%: đi ngang (thay đổi < 0,1 điểm %). **VLBW giảm 1,38% → 1,33% (khoảng −4%)** | Theo dõi hằng năm; thêm VLBW vào KPI phụ |
| 1:30 | 1 · Tổng quan | "Có gì ẩn trong con số trung bình?" | Đa thai chỉ ~3% số ca sinh nhưng **18,5% ca sinh non**; bỏ đa thai PTB còn 8,75%. PTB theo mùa: cao tháng 12 (10,70%), thấp tháng 9 (10,04%), biên độ < 1 điểm % | Báo cáo kèm sinh đơn; so cùng tháng năm trước |
| 2:30 | 2 · Yếu tố | "Nhóm nào nguy cơ cao hơn?" | Top: sản giật **RR 4,34**, tiền sử sinh non **3,37**, tiểu đường trước thai kỳ **3,07**, không khám thai **2,61** (sinh đơn, 2024) | Ưu tiên giám sát thai phụ có bệnh lý, tiền sử sinh non |
| 3:15 | 2 · Yếu tố (đổi bộ lọc sang "Hút thuốc") | "Có phải chỉ do tuổi mẹ?" | Biểu đồ chéo: trong **mọi nhóm tuổi**, hút thuốc/tiền sử sinh non/tiểu đường đều đi kèm PTB cao hơn | Giữ các yếu tố này trong giám sát |
| 4:00 | 2 · Yếu tố (hai biểu đồ đầu) | "Gánh nặng ở đâu?" | **Tỷ lệ cao ≠ nhiều ca**: tỷ lệ PTB cao nhất ở mẹ ≥ 40 tuổi nhưng nhiều ca nhất ở 30–34 tuổi (29% số ca) | Xét cả tỷ lệ lẫn số ca vượt khi lập kế hoạch |
| 4:30 | 3 · Tử vong sơ sinh | "Hậu quả sau sinh?" | 5,52‰ (2024); **52% ca tử vong trong tuần đầu**; sinh non **gấp 16,4 lần** đủ tháng (34,48‰ vs 2,10‰); nhẹ cân **gấp 21 lần** | Nối KPI sinh non/nhẹ cân với tử vong |
| 5:15 | 4 · Quốc tế | "So với thế giới?" | WHO 2020: PTB Mỹ 9,98% (hạng 19/103), Việt Nam 8,59% (33/103), toàn cầu 9,93%. UNICEF 2020: LBW Mỹ 8,26%, Việt Nam 6,31%, toàn cầu 14,79%. World Bank 2024: tử vong < 1 tuổi Mỹ 5,5, Việt Nam 12,0, thế giới 27,7 (/1.000) | Dùng làm **bối cảnh**, không so trực tiếp với NCHS (ước tính mô hình, khác nguồn/năm) |
| 6:00 | 5 · Chất lượng | "Tin được số liệu đến đâu?" | Thiếu tuổi thai 0,085% (2021) → 0,127% (2024). Ca "không rõ" có PTB khác ca có dữ liệu (thiếu không ngẫu nhiên). TPEHG: **3/300** bản ghi (0,99% điểm mẫu) | Không bỏ ca thiếu; báo M2/M5; không dùng TPEHG cho KPI |
| 6:40 | — | Kết | 3 việc nên làm + 3 giới hạn | Xem mục 4 |

> Số liệu tuần đầu 52% và "gấp 16 / 21 lần" là kết quả mô tả của giai đoạn 2023–2024; chỉ có hai năm nên
> **không nói xu hướng**.

## 3. Kỹ thuật kể chuyện đã dùng

1. **Tiêu đề nêu kết luận**, không nêu tên biểu đồ ("VLBW giảm khoảng 4%…", không phải "VLBW theo năm").
2. **Một thông điệp mỗi biểu đồ**; màu nhấn dùng một lần (Việt Nam màu đỏ, Mỹ màu xanh, toàn cầu xám).
3. **Bỏ nhiễu:** không viền 3D, không biểu đồ tròn, không lưới dày; trục y của đường thể hiện đúng
   khoảng dữ liệu, cột luôn từ 0.
4. **Mã hoá dư:** số hiện ở nhãn, tooltip và bảng chi tiết cuối trang (đọc chính xác khi cần).
5. **Khối "Insight → Khuyến nghị"** cuối mỗi trang, sinh từ chính các bảng serving nên không lệch với
   biểu đồ.
6. **Trung thực về giới hạn:** ba trạng thái khác nhau cho "không có số" (`< 10` bị che, `0 ca`
   structural zero, trống = không có mẫu số); khối "Thiếu thông tin" không xếp hạng; nhãn "ước tính
   mô hình" và "không so trực tiếp" ở trang quốc tế; "giai đoạn, không phải đoàn hệ" ở trang tử vong.

## 4. Kết luận để nói cuối buổi

**Ba việc nên làm**
1. Theo dõi KPI hằng năm nhưng phân bổ nguồn lực theo **nhóm nguy cơ** (sản giật, tiền sử sinh non, tiểu
   đường, không khám thai, hút thuốc), vì PTB/LBW toàn quốc đi ngang.
2. Báo cáo PTB **kèm sinh đơn** và thêm **VLBW** vào KPI phụ.
3. Đưa **chất lượng dữ liệu** (thiếu tuổi thai tăng 2024, khối "không rõ") lên cùng trang với KPI.

**Ba giới hạn phải nói**
1. Mô tả, chưa hiệu chỉnh, không nhân quả (M5 kiểm định).
2. Chỉ 4 năm (2021–2024); tử vong sơ sinh chỉ 2 năm; chỉ số quốc tế là ước tính mô hình.
3. Chưa publish: duyệt M3/M2, suppression `<10` và quyền truy cập còn mở (`is_safe_for_public_serving =
   FALSE`).

## 5. Câu hỏi dự kiến

| Câu hỏi | Trả lời |
|---|---|
| Vì sao RR là chấm trên thang log mà không phải cột? | RR là tỷ số, đọc so với 1 chứ không phải 0. Cột RR bắt đầu từ 0 làm "ink" không tỷ lệ với đại lượng (bài 11). Thang log đặt RR 0,5 và 2 đối xứng quanh 1 |
| Vì sao không lấy trung bình các tỷ lệ? | Trung bình tỷ lệ cho mỗi nhóm trọng số như nhau dù cỡ mẫu khác nhau. Mọi roll-up là Σ tử số ÷ Σ mẫu số |
| Việt Nam thấp hơn Mỹ về PTB, kết luận gì? | Không kết luận so sánh trực tiếp: WHO là ước tính mô hình, năm 2020, khác phương pháp với NCHS. Dùng làm bối cảnh |
| WHO và UNICEF đều có LBW, dùng cái nào? | Là hai chuỗi riêng; 3.297 cặp nước–năm trùng, lệch trung bình 0,025 điểm % (làm tròn), nên dùng một chuỗi là đủ; dashboard không gộp |
| Tại sao không có nguyên nhân tử vong? | Mã `UCODR130` chưa có bảng nhãn; không tự gán nhãn |
| Khám thai quý 3 có PTB thấp hơn quý 1, vậy khám muộn tốt? | Không. Thiên lệch thời điểm: ca sinh sớm không kịp "khám muộn" |
| Tăng cân thai kỳ dưới 11 pound đi kèm PTB cao hơn? | Là mức **tuyệt đối**, không phải đạt/không đạt khuyến nghị, và bị nhiễu ngược (sinh sớm có ít thời gian tăng cân) |
| Ô "< 10" là gì? Có khác "0 ca"? | `< 10`: ô bị che vì có 1–9 ca (kể cả che bổ sung để không suy ngược từ tổng). `0 ca`: không có ca nào vì cấu trúc. Khác nhau, ký hiệu khác nhau |
| Có công khai được không? | Chưa. `public_serving_approved = false`; cần duyệt suppression, methodology và quyền truy cập |
| TPEHG dùng để dự đoán PTB được chưa? | Chưa: 3/300 bản ghi có tín hiệu đầy đủ. Đây là độ phủ dữ liệu, không phải kết quả mô hình |
