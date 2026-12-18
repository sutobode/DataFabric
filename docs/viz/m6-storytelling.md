# M6 — Storytelling: từ một con số đến một em bé

**Hướng kể:** đi từ **hậu quả** ngược về **nguyên nhân** rồi tới **hành động**: trẻ sinh non không qua được năm đầu
→ những em bé này đến từ đâu → nhóm nào đáng lo hơn → thấy sớm được không → số liệu đáng tin đến đâu → làm gì.
Script nói đầy đủ (lời + thao tác) ở `m6-presentation-script.md`; tài liệu này là khung lập luận và bằng chứng.

Kịch bản demo và bảo vệ cho dashboard trên **Gold R2** (`gold_release_030_r2`, chưa publish, chỉ dùng nội
bộ). Mọi con số trong tài liệu này đọc từ bảng serving `gold_viz_2021_2024_r2` (đã qua kiểm tra S-01…S-21,
xem `m6-report.md`) và khớp báo cáo M4 (`docs/analytics/m4-report.md`).

Cơ sở lý thuyết (bài giảng trong `data_pdf/`):

| Bài | Áp dụng trong dashboard |
|---|---|
| 8 Graphical Perception, 11 Principles of figure design | Vị trí/độ dài đọc chính xác hơn góc/diện tích/màu → đường, chấm, cột. **Proportional ink**: cột luôn bắt đầu từ 0; RR là tỷ số nên vẽ bằng **chấm trên thang log** (so với 1, không phải 0). Mã hoá dư (redundant coding): giá trị hiện cả trên hình lẫn trong bảng chi tiết |
| 7 Visual encoding | Một màu = một đại lượng xuyên suốt (xanh PTB, cam LBW, xanh lục VLBW, đỏ ELBW/Việt Nam); màu chỉ để phân loại, không để biểu diễn số |
| 12 / 17 Storytelling with Data | 3 trụ cột: **dữ liệu** (đã kiểm), **hình ảnh** (chọn biểu đồ theo thông điệp), **lời kể** (câu hỏi → insight → khuyến nghị). Hiểu bối cảnh (ai, cần gì), bỏ nhiễu, hướng sự chú ý, tiêu đề nêu kết luận |
| 6 Introduction, 14 Graphs | Khám phá (explore) và truyền đạt (explain) là hai việc khác nhau: bộ lọc + bảng chi tiết cho khám phá; tiêu đề + khối insight cho truyền đạt |

## 1. Bối cảnh (context) — nói trong 30 giây

- **Ai xem:** quản lý chương trình sức khỏe bà mẹ trẻ em (người nghe chính), chuyên viên y tế công cộng, chuyên
  viên chất lượng dữ liệu.
- **Quyết định cần họ đồng ý:** *đầu tư vào nhận diện nhóm nguy cơ và chuẩn bị chăm sóc sơ sinh; chưa đầu tư vào
  công cụ dự báo từng thai phụ, vì dữ liệu hiện có chưa cho phép.*
- **Ba điều mang về:** (1) sinh non gắn với tử vong sơ sinh cao gấp 16 lần, phần lớn trong tuần đầu; (2) nguy cơ
  tập trung ở các nhóm xác định được; (3) với dữ liệu hiện có chỉ hành động được ở mức nhóm, chưa dự báo được từng ca.
- **Dữ liệu:** CDC/NCHS Natality 2021–2024 (~14,7 triệu ca sinh tại Mỹ), NCHS Linked (tử vong sơ sinh),
  WHO/UNICEF/World Bank (chỉ số quốc gia), PhysioNet TPEHG (tín hiệu EHG). Lakehouse mã nguồn mở,
  Bronze → Silver → Gold R2 → serving → Superset.
- **Điều kiện:** số liệu **mô tả**, chưa hiệu chỉnh, **không nhân quả**; chỉ nội bộ.

## 2. Cung kịch bản (9 phút): hậu quả → nguồn gốc → nhóm nguy cơ → thấy sớm → tin cậy → hành động

Mỗi chặng: một câu hỏi, một biểu đồ làm bằng chứng, một câu chuyển sang chặng sau.

| Phút | Dashboard | Câu hỏi | Bằng chứng (nói đúng số) | Câu chuyển / hành động |
|---|---|---|---|---|
| 0:00 | — (màn hình trống) | Mở bằng một con số | Trong 1.000 trẻ sinh non năm 2024, khoảng **34** không qua được năm đầu; đủ tháng là **2** | "Những em bé này đến từ đâu?" |
| 0:40 | 3 · Tử vong sơ sinh | **Hậu quả:** sinh non nặng đến mức nào? | 5,52‰ chung; sinh non **34,48‰** vs đủ tháng **2,10‰** (**gấp 16,4**); nhẹ cân **gấp 21**; **52%** ca tử vong trong tuần đầu | Hậu quả không đồng đều; vậy sinh non phổ biến cỡ nào? |
| 2:00 | 1 · Tổng quan | **Nguồn gốc:** sinh non nhiều không, có đổi không? | PTB 10,48% → 10,40%, LBW 8,52%: **đi ngang** (< 0,1 điểm %); VLBW 1,38% → 1,33%. Đa thai ~3% ca sinh nhưng **18,5% ca sinh non** | "Trong 10 ca đó, nhóm nào đáng lo hơn?" |
| 3:00 | 2 · Yếu tố | **Nhóm nguy cơ:** ai có khả năng cao hơn? | RR sinh đơn 2024: sản giật **4,34**, tiền sử sinh non **3,37**, tiểu đường trước thai kỳ **3,07**, không khám thai **2,61**; trong mọi nhóm tuổi hút thuốc/tiền sử sinh non/tiểu đường đều đi kèm PTB cao hơn | Mô tả, không nhân quả |
| 4:00 | 6 · Mô hình thống kê | Tuổi mẹ và đa thai thì sao? | **Chữ U** theo tuổi: 12,49% (15), 9,80% (30), 17,78% (45). Đa thai sinh non **62,29%** vs sinh đơn **8,75%**; hướng của tuổi đổi dấu (OR 1,028 / 0,989) | "Biết các nhóm rồi, thấy sớm từng thai phụ được không?" |
| 5:15 | 6 · Mô hình thống kê | **Thấy sớm được không?** | Chỉ tuổi + học vấn: **ROC-AUC 0,559** (tuyến tính), 0,561 (bậc hai); 0,5 là tung đồng xu. Dữ liệu cấp bản ghi chỉ có tuổi, học vấn, đơn/đa thai | Chưa dự báo được; dùng để mô tả liên hệ |
| 6:15 | 5 · Chất lượng | **Tin được không?** | Hai nhánh tính độc lập (mart M4 vs microdata M5) khớp **±0,01 điểm %**; khớp CDC ±0,02. Thiếu tuổi thai 0,085% → 0,127%; ca "không rõ" có PTB khác; TPEHG **3/300** | Số đủ để định hướng nhóm, chưa đủ để dự báo/công bố |
| 7:15 | slide | **Làm gì?** | Tầng 1 phòng tránh theo từng nhóm nguy cơ; tầng 2 giảm thiểu hậu quả (chuyển tuyến, corticosteroid trước sinh, magnesi sulfat, da kề da) nhắm vào 52% tử vong tuần đầu | Xem mục 4 |
| phụ lục | 4 · Quốc tế | So với thế giới? | WHO 2020: PTB Mỹ 9,98% (19/103), Việt Nam 8,59% (33/103), toàn cầu 9,93%; UNICEF LBW Mỹ 8,26%, Việt Nam 6,31%; WB tử vong < 1 tuổi Mỹ 5,5, Việt Nam 12,0, thế giới 27,7 | Chỉ làm **bối cảnh**: ước tính mô hình, không so trực tiếp với NCHS |

> Số liệu tuần đầu 52% và "gấp 16 / 21 lần" là kết quả mô tả của giai đoạn 2023–2024; chỉ có hai năm nên
> **không nói xu hướng**. "Một em bé" chỉ là cách nói về nhóm 1.000 trẻ: không dựng nhân vật hay ca cụ thể.

### 2b. Vai trò của kết quả M5 trong mạch kể (dashboard 6)

M5 chạy hồi quy logistic trên 14,68 triệu bản ghi (gói `gold_release_030_r2_statistics`) với **hai biến**: tuổi
mẹ và học vấn. Nó phục vụ ba chặng của mạch kể:

| Chặng | Kết quả M5 | Vì sao quan trọng với câu chuyện |
|---|---|---|
| Nhóm nguy cơ | Tuổi mẹ theo **chữ U**; đa thai 62,29% vs 8,75%; học vấn giữ hướng (OR cử nhân 0,597 / 0,818) | Nhóm nguy cơ gồm cả mẹ rất trẻ lẫn mẹ lớn tuổi; củng cố "báo cáo kèm sinh đơn" |
| Thấy sớm được không | ROC-AUC 0,559 / 0,561 trên 2024 | Là **điểm chốt** của bài: hành động ở mức nhóm, chưa dự báo từng ca |
| Tin được không | Tỷ lệ theo năm của M5 khớp KPI M4 ±0,01 điểm % (S-17) | Bằng chứng độc lập cho độ tin cậy |

Hút thuốc, tiểu đường, tiền sử sinh non **không** có trong dữ liệu cấp bản ghi: chỉ có ở dashboard 2 (RR tổng hợp),
nên chưa dựng được hồi quy đa biến cho các yếu tố đó. Đây cũng là lý do của đề xuất thu thêm yếu tố ở mức bản ghi.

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

Quay lại con số mở đầu: **34 trên 1.000**.

**Ba việc nên làm**
1. **Lập danh sách ưu tiên theo dõi theo nhóm nguy cơ** (sản giật, tiền sử sinh non, tiểu đường trước thai kỳ, không
   khám thai, hút thuốc, mẹ rất trẻ hoặc lớn tuổi, đa thai) và **bảo đảm chuyển tuyến, chăm sóc sơ sinh** cho ca nguy
   cơ cao, vì 52% tử vong dồn vào tuần đầu.
2. **Chưa đầu tư vào công cụ dự báo từng thai phụ**; trước hết thu thêm các yếu tố nguy cơ ở mức bản ghi (hiện chỉ có
   tuổi, học vấn, đơn/đa thai). Báo cáo PTB **kèm sinh đơn**, thêm **VLBW** vào KPI phụ.
3. Đưa **chất lượng dữ liệu** (thiếu tuổi thai tăng 2024, khối "không rõ") lên cùng trang với KPI.

**Ba giới hạn phải nói**
1. Mô tả, chưa hiệu chỉnh, không nhân quả. Biện pháp phòng tránh và giảm thiểu lấy từ khuyến cáo y khoa **bên ngoài
   dữ liệu** (WHO, ACOG, USPSTF), dữ liệu không đo hiệu quả can thiệp; cần trích nguồn và nhờ người có chuyên môn y rà lại.
2. Chỉ 4 năm (2021–2024); tử vong sơ sinh chỉ 2 năm (tỷ suất giai đoạn); chỉ số quốc tế là ước tính mô hình.
3. Chưa publish: duyệt M3/M2, suppression `<10` và quyền truy cập còn mở (`is_safe_for_public_serving = FALSE`).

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
| Sao không đưa hút thuốc, tiểu đường vào mô hình? | Dữ liệu cấp bản ghi của gói M5 chỉ có tuổi, học vấn, đơn/đa thai. Các yếu tố kia chỉ có ở bảng tổng hợp của M4 (RR), nên không dựng được hồi quy đa biến |
| AUC 0,56 có dùng sàng lọc được không? | Không. 0,5 là tung đồng xu; `prediction_ready = FALSE`, chưa có thời điểm dự báo, không có holdout mù (2024 đã dùng cho EDA) |
| Vì sao tuổi đổi dấu giữa sinh đơn và đa thai? | Chưa kết luận nguyên nhân; có thể do cơ cấu đa thai theo tuổi (hỗ trợ sinh sản). Số liệu mô tả, không có biến để kiểm |
| "34 trên 1.000" là tỷ suất gì? | Tỷ suất tử vong sơ sinh theo **giai đoạn** 2024 của trẻ sinh non, ước tính có trọng số RECWT (tử vong trong năm ÷ ca sinh sống cùng năm), không phải theo đoàn hệ sinh |
| Dữ liệu có chứng minh biện pháp phòng tránh hiệu quả không? | Không. Dữ liệu chỉ cho biết nhóm nào nguy cơ cao; biện pháp lấy từ khuyến cáo y khoa và cần bác sĩ chỉ định |
