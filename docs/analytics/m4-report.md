# Báo cáo Member 4 — EDA (phân tích khám phá dữ liệu), KPI (chỉ số đo lường chính), xu hướng sinh non / nhẹ cân và yếu tố mẹ — Gold Release R2

Người thực hiện: Nguyễn Nam Hoàng (M4, Member 4 — Business Analytics & EDA). Ngày: 16/12/2026.

**Dữ liệu:**
- Gói bàn giao nội bộ `gold_release_030_r2_handoff_02` của release `gold_release_030_r2`. Đây là bản phát hành dữ liệu tầng Gold (tầng đã tổng hợp sẵn cho phân tích), trạng thái chưa publish.
- Gồm 26 file CSV tổng hợp thuộc 4 domain: Natality (ca sinh, 2021–2024), Infant Mortality (tử vong sơ sinh, 2023–2024), Country Health (chỉ số quốc gia của WHO, UNICEF, World Bank) và TPEHG (tín hiệu điện tử cung).
- Năm 2025 là locked test (dữ liệu giữ riêng để M5 đánh giá mô hình) nên không dùng.

**Tái lập và tài liệu liên quan:** notebook `notebooks/analytics/m4_gold_eda.ipynb` (đã chạy, có output). Quyết định D-01..D-16: [`m4-decisions.md`](m4-decisions.md). Phê duyệt: [`m4-business-approval.md`](m4-business-approval.md).

> Mọi số liệu là **mô tả, chưa hiệu chỉnh** (chưa loại ảnh hưởng của yếu tố khác). Chênh lệch giữa các nhóm là *liên quan*, không phải *nhân quả*. Kiểm định và mô hình là phần của M5 (Member 5). Số liệu chỉ dùng nội bộ: release chưa publish, chưa được phép công khai.

## 1. Mục tiêu và phạm vi

| Use case | Persona | Câu hỏi nghiệp vụ | Quyết định được hỗ trợ |
|---|---|---|---|
| UC1 | Program Manager (quản lý chương trình) | Tỷ lệ sinh non (PTB, preterm birth: sinh khi tuổi thai < 37 tuần), nhẹ cân (LBW, low birth weight: < 2.500 g), rất nhẹ cân (VLBW: < 1.500 g), cực nhẹ cân (ELBW: < 1.000 g) ở mức nào, đổi theo năm, theo tháng ra sao? | Mức ưu tiên chương trình; so sánh kỳ báo cáo đúng cách |
| UC2 | Public Health Analyst (chuyên viên y tế công cộng) | Nhóm mẹ/trẻ nào có PTB/LBW cao hơn? Cao hơn bao nhiêu? Gánh nặng (số ca) ở đâu? | Chọn nhóm ưu tiên giám sát |
| UC3 | Program Manager / Public Health Analyst | Tử vong sơ sinh ở mức nào, tập trung ở tuổi tử vong nào, ở trẻ sinh non/nhẹ cân ra sao? | Theo dõi kết cục sau sinh |
| UC4 | Public Health Analyst | Mỹ và Việt Nam đứng ở đâu so với thế giới theo số liệu của WHO, UNICEF, World Bank? | Bối cảnh khi trình bày KPI |
| UC5 | Data Quality Analyst (chuyên viên chất lượng dữ liệu) | Dữ liệu thiếu và imputed (giá trị do nguồn tự điền khi phiếu thiếu thông tin) ở đâu? Có làm lệch so sánh không? TPEHG phủ đến đâu? | Biến nào dùng được; cảnh báo khi hiển thị |
| UC6 | Program Manager / M6 (Member 6, dashboard) | Được hiển thị gì, chi tiết tới mức nào? | Quy tắc hiển thị và suppression (che ô có số ca quá nhỏ) |

**Ranh giới:** M4 chỉ đọc các file tổng hợp trong gói. M4 không đọc `stat_birth_analysis` (dữ liệu từng ca sinh dành cho M5), không kiểm định, không dựng mô hình (M5), không dựng dashboard (M6).

## 2. Cách làm (Implementation)
- **Code tính KPI** `transform/analytics/m4_gold.py`:
  - Kiểm gói trước khi dùng: mã băm sha256 (để biết file không bị sửa) của mọi file theo `SHA256SUMS`; số dòng, tên cột theo `manifest.json` và `column-dictionary.json`; gói đúng phạm vi đã phê duyệt.
  - Gộp nhóm bằng roll-up hợp lệ: cộng tử số, cộng mẫu số rồi chia lại; không lấy trung bình các tỷ lệ.
  - Thống kê mô tả:
    - CI 95% (khoảng tin cậy 95%: khoảng giá trị hợp lý của tỷ lệ) theo phương pháp Wilson.
    - RR (risk ratio, tỷ số nguy cơ = tỷ lệ của nhóm / tỷ lệ của nhóm tham chiếu; RR 1,57 nghĩa là cao gấp 1,57 lần).
    - RD (risk difference, hiệu số nguy cơ = tỷ lệ nhóm − tỷ lệ tham chiếu, tính bằng điểm % — điểm phần trăm, ví dụ 9% − 8% = 1 điểm %).
    - Số ca vượt: số ca PTB/LBW vượt so với khi nhóm có tỷ lệ bằng nhóm tham chiếu.
  - Quy tắc che ô nhỏ cho M6.
- **Định nghĩa KPI** ([`m4-kpi-catalog.csv`](m4-kpi-catalog.csv)): tử số là số ca có sự kiện; mẫu số là số ca **biết** kết cục — `n_known_ga` (biết tuổi thai) cho PTB, `n_known_bw` (biết cân nặng) cho LBW/VLBW/ELBW.
- **Cohort** (tập ca sinh dùng làm mẫu):
  - KPI chính dùng `us_all`: mọi ca sinh tại Mỹ, khớp số "United States" mà CDC (Trung tâm Kiểm soát Dịch bệnh Mỹ) công bố.
  - So sánh nhóm dùng `us_singleton` (chỉ sinh đơn), vì sinh đôi, sinh ba có PTB rất cao sẽ làm nhiễu so sánh. Riêng yếu tố số con trong lần sinh dùng `us_all`.
  - Nhóm tham chiếu (nhóm làm mốc so sánh) chọn **trước** khi xem số.
- **Nhóm hiển thị:** tuổi mẹ 6 nhóm; học vấn 4 nhóm; thời điểm bắt đầu khám thai theo quý thai kỳ; BMI (chỉ số khối cơ thể trước mang thai) và tăng cân thai kỳ dùng đúng nhóm mã nguồn của NCHS (Trung tâm Thống kê Y tế Quốc gia Mỹ): `BMI_R` 6 mức, `WTGAIN_REC` 5 mức.
- **Tiêu chí "chênh lệch đáng chú ý"** (D-09): RD ≥ 1 điểm %, RR ≥ 1,25 (cao hơn ít nhất 25%), cùng hướng và CI không chứa 0 ở cả 4 năm. Với hàng triệu ca, CI luôn rất hẹp, nên M4 dựa vào **độ lớn** và **tính lặp lại qua các năm**.

## 3. Kiểm chứng (Verification): 169/169 kiểm tra PASS

| Nhóm kiểm tra | Số | Nội dung |
|---|---:|---|
| Input | 33 | 29 file khớp sha256; từng file đúng số dòng, cột, kiểu theo manifest và column dictionary; tổng 331.723 dòng; cờ publication/public serving/upload đều FALSE; đủ năm 2021–2024 |
| Phạm vi phê duyệt | 5 | Gói, release và hai manifest đúng mã băm đã duyệt |
| Contract | 102 | 0 ≤ tử số ≤ mẫu số ≤ số ca; số ca thiếu + số ca biết = tổng; tỷ lệ lưu sẵn = tỷ lệ tính lại; tháng cộng ra năm; các nhóm của từng yếu tố (24 yếu tố) và từng cặp cross-tab cộng ra tổng cohort; ELBW ⊂ VLBW ⊂ LBW |
| Đối chiếu | 17 | PTB/LBW lệch ≤ 0,02 điểm % so với số CDC/NCHS công bố; số ca = control count (tổng số ca NCHS công bố); khớp ví dụ 12,47% / 8,69% của `gold-handoff.md`; mart DQ (data quality) khớp mart KPI |
| Tử vong sơ sinh | 8 | Tỷ suất = tử số / mẫu số × 1.000; mẫu số = số ca sinh US cùng năm; các thành phần cộng ra tổng; mart xu hướng khớp mart tỷ suất |
| Quốc gia, TPEHG | 3 | Số quan sát của mart xu hướng = mart độ phủ; tái lập đúng 3.297 cặp nước-năm và chênh lệch trung bình 0,0255 điểm % giữa WHO và UNICEF về LBW; TPEHG 3/300 |
| Unit test | 1 (9 test) | Kiểm thử code trên dữ liệu mẫu tự dựng |

## 4. Kết quả chính (Evidence & Highlight)

### 4.1 Xu hướng (UC1, cohort us_all)

| KPI | 2021 | 2022 | 2023 | 2024 | 2021→2024 |
|---|---:|---:|---:|---:|---|
| PTB | 10,48% | 10,38% | 10,40% | 10,40% | −0,08 điểm % (−0,8% tương đối): giảm nhẹ, dưới ngưỡng thực tế |
| LBW | 8,52% | 8,60% | 8,58% | 8,52% | không đổi |
| VLBW | 1,38% | 1,36% | 1,36% | 1,33% | **giảm 4,0% tương đối** (CI −0,07 đến −0,04 điểm %) |
| ELBW | 0,63% | 0,63% | 0,63% | 0,62% | giảm 2,5% tương đối |
| PTB, chỉ sinh đơn | 8,75% | 8,66% | 8,70% | 8,75% | không đổi |

- VLBW và ELBW là tập con của LBW, không cộng với nhau.
- Ca đa thai chỉ khoảng 3% số ca sinh nhưng chiếm **18,5% số ca sinh non** (2024).
- **Theo tháng sinh** (gộp 4 năm; mỗi tháng so với phần còn lại của năm): PTB cao hơn ở tháng 12 (lặp lại 4/4 năm), tháng 1 và 6 (3/4 năm); thấp hơn ở tháng 9 (4/4 năm) và tháng 8 (3/4 năm). Biên độ chỉ 0,72 điểm %.

### 4.2 Yếu tố mẹ và trẻ (UC2, sinh đơn 2024)

*RR = tỷ lệ của nhóm chia tỷ lệ của nhóm tham chiếu. Tất cả các nhóm dưới đây lặp lại cùng hướng ở cả 4 năm.*

| Yếu tố | Nhóm (so với tham chiếu) | PTB | RR PTB | LBW | RR LBW |
|---|---|---:|---:|---:|---:|
| Sản giật (co giật do tăng huyết áp thai kỳ) | Có (so với Không) | 37,7% | 4,34 | 28,5% | 4,10 |
| Tiền sử sinh non | Có | 27,0% | 3,37 | 17,3% | 2,63 |
| Tiểu đường trước thai kỳ | Có | 26,1% | 3,07 | 12,1% | 1,75 |
| Thời điểm bắt đầu khám thai | Không khám (so với quý 1) | 22,0% | 2,61 | 16,4% | 2,53 |
| Tăng huyết áp trước thai kỳ | Có | 20,6% | 2,47 | 16,3% | 2,45 |
| Tăng huyết áp thai kỳ | Có | 17,7% | 2,29 | 14,0% | 2,27 |
| Hút thuốc khi mang thai | Có | 15,1% | 1,76 | 15,1% | 2,22 |
| BMI trước mang thai | Béo phì độ III ≥ 40 (so với bình thường 18,5–24,9) | 12,9% | 1,73 | 8,1% | 1,19 |
| BMI trước mang thai | Thiếu cân < 18,5 | 10,5% | 1,41 | 12,6% | 1,85 |
| Chủng tộc / gốc Hispanic | Da đen không Hispanic (so với Da trắng không Hispanic) | 12,6% | 1,62 | 12,7% | 2,33 |
| Tuổi mẹ | 40+ (so với 25–29) | 12,6% | 1,57 | 9,3% | 1,46 |
| Tuổi mẹ | Dưới 20 | 9,8% | 1,22 | 10,0% | 1,56 |
| Học vấn mẹ | Dưới THPT (trung học phổ thông; so với cử nhân trở lên) | 10,2% | 1,46 | 8,7% | 1,64 |
| Tình trạng hôn nhân | Chưa kết hôn (so với đã kết hôn) | 10,6% | 1,37 | 9,3% | 1,65 |
| Nguồn chi trả | Medicaid (bảo hiểm y tế công cho người thu nhập thấp; so với bảo hiểm tư) | 10,0% | 1,26 | 8,5% | 1,42 |

Mức chung để so: PTB sinh đơn 8,75%, LBW sinh đơn 6,99%.

- **Nhiều ca nhất khác với tỷ lệ cao nhất:** tỷ lệ PTB cao nhất ở mẹ từ 40 tuổi, nhưng nhiều ca nhất ở mẹ 30–34 tuổi (29% số ca).
- **Hút thuốc theo từng nhóm tuổi** (cross-tab: bảng chéo hai yếu tố, gộp 4 năm): hút thuốc gắn với PTB cao hơn ở mọi nhóm tuổi (RR 1,18–2,04), nên chênh lệch không chỉ do tuổi. Tiền sử sinh non và tiểu đường trước thai kỳ cũng vậy (RR 2,4–3,7).
- **Cần đọc thận trọng:**
  - **Tăng cân thai kỳ** (`WTGAIN_REC` là mức tăng tuyệt đối, không phải đạt/không đạt khuyến nghị): tăng dưới 11 pound đi kèm PTB 13,9% so với 8,3% ở nhóm 21–30 pound. Thai sinh sớm có ít thời gian tăng cân, nên liên hệ này bị nhiễu ngược; không dùng để kết luận.
  - **Khám thai quý 3** có PTB thấp hơn quý 1 (RR 0,84) vì ca sinh rất sớm không kịp "khám muộn" (thiên lệch thời điểm), không có nghĩa khám muộn là tốt.
  - **Đa thai** (sinh đôi PTB 61%, sinh ba trở lên 98%) được trình bày riêng, không đưa vào so sánh yếu tố mẹ.

### 4.3 Tử vong sơ sinh (UC3, Mỹ)
**Phương pháp đã chốt (D-14):** tỷ suất giai đoạn (period) = số tử vong trong năm, ước tính có trọng số RECWT (trọng số NCHS bù cho các ca tử vong chưa nối được với giấy khai sinh), chia số ca sinh sống cùng năm × 1.000, tính bằng ‰ (phần nghìn). Tử số và mẫu số cùng phạm vi "xảy ra tại Mỹ" (gồm cả mẹ không cư trú tại Mỹ).

| Chỉ số | 2023 | 2024 |
|---|---:|---:|
| Tử vong sơ sinh (dưới 1 tuổi) | 5,60‰ | 5,52‰ |
| — sơ sinh sớm (< 7 ngày) | 2,84‰ | 2,87‰ |
| — sơ sinh muộn (7–27 ngày) | 0,80‰ | 0,79‰ |
| — sau sơ sinh (28–364 ngày) | 1,96‰ | 1,86‰ |
| Ở trẻ sinh non | 34,7‰ | 34,5‰ |
| Ở trẻ đủ tháng | 2,16‰ | 2,10‰ |
| Ở trẻ nhẹ cân | 42,5‰ | 42,5‰ |

- Khoảng **52% ca tử vong sơ sinh xảy ra trong tuần đầu** sau sinh.
- Tỷ suất tử vong ở trẻ sinh non **gấp khoảng 16 lần** trẻ đủ tháng; ở trẻ nhẹ cân gấp khoảng 21 lần trẻ không nhẹ cân.
- Nếu chỉ tính mẹ cư trú tại Mỹ, tỷ suất chỉ lệch 0,005–0,006‰, nên chọn phạm vi nào cũng không đổi kết luận.
- Không phân tích nguyên nhân tử vong (mã `UCODR130` chưa có nhãn). Lãnh thổ (Puerto Rico, Guam…) chỉ báo số ca: 170 (2023), 162 (2024).

### 4.4 Bối cảnh quốc tế (UC4)
Số liệu của các tổ chức quốc tế là **ước tính mô hình**, khác nguồn, năm và phương pháp với số NCHS ở trên nên không so trực tiếp.

| Chỉ số (nguồn, năm mới nhất) | Mỹ | Việt Nam | Thế giới |
|---|---:|---:|---:|
| Tỷ lệ sinh non, % (WHO, 2020) | 9,98 | 8,59 | 9,93 |
| Tỷ lệ nhẹ cân, % (UNICEF, 2020) | 8,26 | 6,31 | 14,79 |
| Tử vong trẻ dưới 1 tuổi, /1.000 ca sinh sống (World Bank, 2024) | 5,5 | 12,0 | 27,7 |
| Tử vong sơ sinh dưới 28 ngày, /1.000 ca sinh sống (World Bank, 2024) | 3,7 | 8,8 | 17,2 |

- Theo WHO 2020, Mỹ ở phân vị 83 về PTB trong 103 nước có dữ liệu (cao hơn khoảng 82% số nước); Việt Nam ở phân vị 69.
- WHO và UNICEF cùng công bố LBW theo bộ ước tính chung, chênh lệch trung bình chỉ 0,025 điểm % (do làm tròn), nên dùng một nguồn (UNICEF) là đủ.
- Toàn bộ chuỗi World Bank không có đơn vị trong dữ liệu; đơn vị trong bảng lấy theo tên chỉ số của nguồn.

### 4.5 Chất lượng dữ liệu (UC5)
- **Năm 2024 có các thay đổi cần theo dõi:**
  - Thiếu tuổi thai: 0,085% → 0,127% (tăng 49% tương đối).
  - Plurality (số con trong một lần sinh) imputed: 0,007% → 0,047%.
  - Bản ghi có quality flag (cờ đánh dấu vấn đề chất lượng): 8,3% (2021) → 10,0% (2024), chủ yếu do chủng tộc mẹ bị imputed (7,0% → 8,4%).
  - Học vấn không dùng được: 1,7% → 2,2%.
- **Thiếu không ngẫu nhiên (MNAR — missing not at random):** ca thiếu thông tin có PTB khác rõ ca có thông tin, nên bỏ ca thiếu sẽ làm lệch so sánh.
  - Thiếu thời điểm khám thai: PTB 17,1% so với 10,3%.
  - Thiếu nhóm bệnh lý (cùng 7.301 ca thiếu cả khối mục bệnh lý trên phiếu): 17,0% so với 10,4%.
  - Thiếu BMI (2,4% số ca), tăng cân (3,0%), hút thuốc (0,5%): PTB khoảng 15%.
  - Nhóm `not_reported` chung của các yếu tố (9.434 ca, chủ yếu mẹ không cư trú tại Mỹ): PTB 7,9%.
  - Hôn nhân `not_reported` (nơi khai không thu thập, 11% số ca) lại có PTB thấp hơn (9,0%).
- **TPEHG:** chỉ 3/300 recording có tín hiệu (0,99% điểm mẫu), nên không dùng cho KPI.

### 4.6 Hiển thị và che ô nhỏ (UC6)
- **Ô có số đếm 1–9 chỉ có ở mức chi tiết nguồn:**
  - Ô nguồn của các mart yếu tố: 188 ô, thêm 28 ô che bổ sung (che thêm để không suy ngược được từ tổng).
  - Cross-tab: 409 ô.
  - Profile tử vong: 156 ô, thêm 6 ô che bổ sung.
- **Ở các nhóm hiển thị M4 đã chốt** (6 nhóm tuổi, 4 nhóm học vấn, nhóm theo quý, nhóm BMI/tăng cân…) và các bảng theo năm/tháng: **0 ô cần che**.
- Structural zero (ô 0 ca vì về cấu trúc không thể có) hiển thị "0 ca", không che.

## 5. Insight → hành động

| # | Insight | Hành động đề xuất | Lưu ý |
|---|---|---|---|
| 1 | PTB, LBW đi ngang; VLBW giảm 4% (2021→2024) | Theo dõi hằng năm; thêm VLBW vào KPI phụ | Chỉ 4 năm |
| 2 | Đa thai chiếm 18,5% ca sinh non | Báo cáo PTB kèm số của sinh đơn | Hai cohort chồng lấn, không cộng |
| 3 | PTB theo mùa: tháng 12–1 cao, tháng 8–9 thấp | So kỳ báo cáo với cùng tháng năm trước | Biên độ < 1 điểm % |
| 4 | Sản giật, tiền sử sinh non, tiểu đường và tăng huyết áp trước thai kỳ gắn với PTB cao gấp 2,5–4,3 lần | Ưu tiên giám sát thai phụ có bệnh lý và tiền sử sinh non | Chưa hiệu chỉnh |
| 5 | Không khám thai gắn với PTB cao gấp 2,6 lần | Theo dõi tỷ lệ không khám thai như chỉ số tiếp cận dịch vụ | Biến khám thai bị thiên lệch thời điểm |
| 6 | Hút thuốc gắn với PTB, LBW cao hơn ở mọi nhóm tuổi | Giữ hút thuốc thai kỳ trong chỉ số giám sát | Phân tầng một biến |
| 7 | Chênh lệch theo chủng tộc, học vấn, hôn nhân, Medicaid lặp lại 4/4 năm | Theo dõi bất bình đẳng giữa các nhóm | Biến đại diện cho nhiều yếu tố xã hội, không phải nguyên nhân |
| 8 | Nhiều ca sinh non nhất ở mẹ 30–34 tuổi | Kế hoạch xét cả tỷ lệ lẫn số ca | — |
| 9 | Tử vong ở trẻ sinh non gấp 16 lần; 52% tử vong trong tuần đầu | Nối KPI sinh non/nhẹ cân với kết cục tử vong trên dashboard | Chỉ 2023–2024 |
| 10 | Ca thiếu thông tin có PTB cao hơn | Hiển thị khối "Thiếu thông tin" riêng; báo M5 | Thiếu không ngẫu nhiên |
| 11 | Thiếu tuổi thai, plurality imputed tăng năm 2024 | Đưa lên trang chất lượng dữ liệu của dashboard | Tỷ lệ tuyệt đối nhỏ |

## 6. Bàn giao
- **M6:**
  - Dataset theo use case: các file `uc*.csv` trong `backups/m4-analytics/outputs/`, có tử số, mẫu số, CI và cờ che ô nhỏ.
  - [`m4-display-spec-m6.json`](m4-display-spec-m6.json): nhãn, nhóm tham chiếu, làm tròn, cohort mặc định, các quy tắc không cộng chéo, đơn vị ‰ cho tử vong, quy tắc che ô nhỏ.
  - M6 hiện thực trên serving dataset và dashboard.
- **M5:** các điểm cần kiểm tra sau hiệu chỉnh: các yếu tố ở bảng 4.2, liên hệ tăng cân – PTB (nhiễu ngược), nhóm thiếu không ngẫu nhiên. M4 không làm preprocessing (tiền xử lý dữ liệu) cho mô hình.
