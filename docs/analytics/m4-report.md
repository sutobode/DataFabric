# Báo cáo Member 4 — EDA (phân tích khám phá dữ liệu), KPI (chỉ số đo lường chính), xu hướng sinh non / nhẹ cân và yếu tố mẹ

Người thực hiện: Nguyễn Nam Hoàng (M4, Member 4 — Business Analytics & EDA). Ngày: 10/12/2026.

**Dữ liệu:**
- Gold release `gold_release_2021_2024_r1`, tức bản phát hành dữ liệu tầng Gold (tầng đã tổng hợp sẵn cho phân tích) do M3 (Member 3, phụ trách Gold) chuẩn bị.
- Gồm 4 aggregate mart (bảng tổng hợp sẵn), năm 2021–2024.
- Năm 2025 là locked test (dữ liệu giữ riêng để M5 đánh giá mô hình) nên không dùng.

**Tái lập và tài liệu liên quan:** notebook `notebooks/analytics/m4_gold_eda.ipynb`. Các quyết định nghiệp vụ D-01..D-11: [`m4-decisions.md`](m4-decisions.md). Bản ghi phê duyệt: [`m4-business-approval.md`](m4-business-approval.md).

> Mọi số liệu dưới đây là **mô tả, chưa hiệu chỉnh** (chưa loại ảnh hưởng của các yếu tố khác). Chênh lệch giữa các nhóm là *liên quan*, không phải *nhân quả*. Kiểm định và mô hình hiệu chỉnh thuộc phần của M5 (Member 5, thống kê và mô hình). Số liệu chỉ dùng nội bộ, vì release chưa được publish (`is_safe_for_public_serving = FALSE`).

## 1. Mục tiêu và phạm vi

Báo cáo chỉ gồm các use case (UC: câu hỏi nghiệp vụ cho một nhóm người dùng, gọi là persona) trả lời được bằng dữ liệu Gold.

| Use case | Persona | Câu hỏi nghiệp vụ | Quyết định được hỗ trợ |
|---|---|---|---|
| UC1 | Program Manager (quản lý chương trình) | Tỷ lệ sinh non (PTB, preterm birth: sinh khi tuổi thai < 37 tuần) và nhẹ cân (LBW, low birth weight: cân nặng lúc sinh < 2.500 g) ở mức nào, có đổi theo năm, theo tháng không? | Có cần tăng ưu tiên chương trình; so sánh kỳ báo cáo đúng cách |
| UC2 | Public Health Analyst (chuyên viên y tế công cộng) | Nhóm tuổi mẹ, học vấn nào có PTB/LBW cao hơn? Cao hơn bao nhiêu? Gánh nặng (số ca) ở đâu? | Chọn nhóm ưu tiên giám sát và tiếp cận |
| UC3 | Data Quality Analyst (chuyên viên chất lượng dữ liệu) | Dữ liệu thiếu và imputed (giá trị do nguồn tự điền khi phiếu khai sinh thiếu) ở đâu? Có làm lệch so sánh không? | Biến nào dùng được; cần cảnh báo gì khi hiển thị |
| UC4 | Program Manager / M6 (Member 6, dashboard) | Được hiển thị gì, chi tiết tới mức nào? | Quy tắc hiển thị và suppression (che các ô có số ca quá nhỏ) |

Gold hiện chỉ có hai yếu tố mẹ là **tuổi** và **học vấn**. Các yếu tố khác (hút thuốc, bệnh lý, khám thai, BMI tức chỉ số khối cơ thể…) nằm ngoài phạm vi báo cáo này.

**Ranh giới với người khác:** M4 chỉ đọc 4 aggregate mart. M4 không đọc `stat_birth_analysis` (bảng dữ liệu từng ca sinh dành riêng cho M5), không kiểm định, không dựng mô hình (việc của M5), không dựng dashboard (việc của M6).

## 2. Cách làm (Implementation)
- **KPI engine** (bộ code tính KPI) `transform/analytics/m4_gold.py`:
  - Đọc gói dữ liệu export và kiểm tra theo manifest (file mô tả gói): mã băm sha256 (để biết file không bị sửa), số dòng và tên cột.
  - Gộp nhóm bằng roll-up hợp lệ: cộng tử số, cộng mẫu số rồi chia lại; không lấy trung bình các tỷ lệ.
  - Thống kê mô tả:
    - CI 95% (khoảng tin cậy 95%, khoảng giá trị hợp lý của tỷ lệ) theo phương pháp Wilson.
    - RR (risk ratio, tỷ số nguy cơ = tỷ lệ của nhóm / tỷ lệ của nhóm tham chiếu).
    - RD (risk difference, hiệu số nguy cơ = tỷ lệ nhóm − tỷ lệ tham chiếu, tính bằng điểm %).
    - Số ca vượt: số ca PTB/LBW vượt so với khi nhóm có tỷ lệ bằng nhóm tham chiếu.
  - Quy tắc suppression cho M6: che ô có dưới 10 ca, và che bổ sung một ô khác khi cần để không suy ngược được ô đã che từ tổng.
- **Định nghĩa KPI:** [`m4-kpi-catalog.csv`](m4-kpi-catalog.csv).
  - Tử số là số ca có sự kiện, ví dụ số ca sinh non.
  - Mẫu số là số ca **biết** outcome (kết cục): `n_known_ga` (số ca biết tuổi thai) cho PTB, `n_known_bw` (số ca biết cân nặng) cho LBW.
- **Cohort** (tập ca sinh dùng làm mẫu):
  - KPI chính dùng `us_all`: mọi ca sinh tại Mỹ, khớp số "United States" mà CDC (Trung tâm Kiểm soát Dịch bệnh Mỹ) công bố.
  - So sánh nhóm dùng `us_singleton`: chỉ ca sinh đơn (một con), vì sinh đôi, sinh ba có PTB rất cao và sẽ làm nhiễu so sánh.
  - Nhóm tham chiếu (nhóm làm mốc so sánh) được chọn **trước** khi xem số: tuổi 25–29, học vấn "Cử nhân trở lên".
- **Tiêu chí "chênh lệch đáng chú ý"** (quyết định D-09) gồm cả ba điều kiện:
  - RD ≥ 1 điểm % (điểm phần trăm: hiệu giữa hai tỷ lệ, ví dụ 9% − 8% = 1 điểm %).
  - RR ≥ 1,25, tức cao hơn ít nhất 25%.
  - Cùng hướng và CI không chứa 0 ở cả 4 năm.

  Với hàng triệu ca, CI luôn rất hẹp nên hầu như chênh lệch nào cũng "có ý nghĩa thống kê". Vì vậy M4 dựa vào **độ lớn** và **tính lặp lại qua các năm**.

## 3. Kiểm chứng (Verification): 84/84 kiểm tra PASS

| Nhóm kiểm tra | Số | Nội dung |
|---|---:|---|
| Input | 15 | File đúng mã băm sha256, số dòng và cột như manifest; đủ năm 2021–2024; dữ liệu chưa được duyệt công bố |
| Phạm vi phê duyệt | 13 | Snapshot (phiên bản cố định của bảng), publication (lô dữ liệu M3 phát hành), contract (định nghĩa cột và quy tắc) đúng release đã duyệt |
| Contract | 32 | 0 ≤ tử số ≤ mẫu số ≤ số ca; số ca thiếu + số ca biết = tổng; tỷ lệ lưu sẵn = tỷ lệ tính lại; tổng các nhóm / tháng / yếu tố = tổng chung |
| Đối chiếu | 23 | PTB/LBW lệch ≤ 0,02 điểm % so với số CDC/NCHS (Trung tâm Thống kê Y tế Quốc gia Mỹ) công bố; số ca = control count (tổng số ca NCHS công bố trong User Guide); khớp ví dụ 12,47% / 8,69% trong `gold-handoff.md`; mart DQ (data quality, chất lượng dữ liệu) khớp mart KPI |
| Unit test | 1 (10 test) | Kiểm thử code trên dữ liệu mẫu tự dựng: bất biến, roll-up, Wilson CI, RR/RD, suppression, đọc dữ liệu, phạm vi |

## 4. Kết quả chính (Evidence & Highlight)

### 4.1 Xu hướng (UC1)

| KPI (US) | 2021 | 2022 | 2023 | 2024 | 2021→2024 |
|---|---:|---:|---:|---:|---|
| PTB (sinh non) | 10,48% | 10,38% | 10,40% | 10,40% | −0,08 điểm % (CI −0,13 đến −0,04): giảm nhẹ, dưới ngưỡng thực tế |
| LBW (nhẹ cân) | 8,52% | 8,60% | 8,58% | 8,52% | không đổi (CI chứa 0) |
| PTB, chỉ sinh đơn | 8,75% | 8,66% | 8,70% | 8,75% | không đổi |

- Ca đa thai (sinh đôi trở lên) chỉ là 3,1% số ca sinh nhưng chiếm **18,5% số ca sinh non** (2024).
- **Theo tháng sinh** (gộp 2021–2024; mỗi tháng so với phần còn lại của năm):
  - PTB cao hơn ở tháng 12 (10,70%, lặp lại đủ 4/4 năm) và tháng 1, 6 (3/4 năm).
  - PTB thấp hơn ở tháng 9 (10,04%, 4/4 năm) và tháng 8 (3/4 năm).
  - Biên độ chỉ 0,72 điểm %.

### 4.2 Tuổi mẹ (UC2, sinh đơn 2024, tham chiếu 25–29 tuổi)

| Nhóm tuổi | PTB | RR (lần) | LBW | RR (lần) | % số ca PTB |
|---|---:|---:|---:|---:|---:|
| <20 | 9,79% | 1,22 | 9,95% | 1,56 | 4,3% |
| 20–24 | 8,40% | 1,04 | 7,63% | 1,19 | 16,3% |
| 25–29 | 8,04% | 1,00 | 6,38% | 1,00 | 25,1% |
| 30–34 | 8,34% | 1,04 | 6,38% | 1,00 | 29,1% |
| 35–39 | 9,78% | 1,22 | 7,22% | 1,13 | 19,1% |
| 40+ | **12,62%** | **1,57** | 9,29% | 1,46 | 6,0% |

*RR (lần) = tỷ lệ của nhóm chia tỷ lệ của nhóm 25–29; RR 1,57 nghĩa là cao gấp 1,57 lần. "% số ca PTB" = phần của nhóm trong tổng số ca sinh non.*

- PTB và LBW theo tuổi có **dạng chữ J**: thấp nhất quanh 25–32 tuổi, tăng nhanh sau 35.
- Mẹ dưới 20 tuổi chênh rõ hơn ở **LBW** (cao gấp 1,56 lần) so với PTB (1,22 lần).
- **Tỷ lệ cao khác với nhiều ca:** tỷ lệ PTB cao nhất ở mẹ từ 40 tuổi, nhưng **nhiều ca sinh non nhất** lại ở nhóm 30–34 (29%), vì nhóm này đông nhất.

### 4.3 Học vấn mẹ (UC2, sinh đơn 2024, tham chiếu "Cử nhân trở lên")

| Nhóm học vấn | PTB | RR (lần) | LBW | RR (lần) |
|---|---:|---:|---:|---:|
| Dưới THPT (trung học phổ thông) | 10,20% | 1,46 | 8,67% | 1,64 |
| THPT / GED (bằng tương đương THPT ở Mỹ) | 9,85% | 1,41 | 8,34% | 1,57 |
| CĐ/ĐH (cao đẳng / đại học) chưa có bằng, hoặc bằng associate (cao đẳng 2 năm) | 9,38% | 1,34 | 7,17% | 1,35 |
| Cử nhân trở lên | 6,98% | 1,00 | 5,30% | 1,00 |

- Học vấn càng thấp, PTB và LBW càng cao, lặp lại cả 4 năm. Mẹ dưới THPT có khoảng **12.700 ca sinh non vượt** so với khi có tỷ lệ bằng nhóm cử nhân (2024).
- **Không đơn điệu ở mức mã chi tiết:** mã 1 (lớp 8 trở xuống) có PTB 8,79%, thấp hơn mã 2 (lớp 9–12, chưa tốt nghiệp) 10,81%, lặp lại 4/4 năm. Có thể do thành phần dân số khác nhau giữa hai nhóm. Gold chưa có biến để kiểm tra, nên chuyển câu hỏi này cho M5.

### 4.4 Chất lượng dữ liệu (UC3)
- **Học vấn `unknown`** (phiếu có mục nhưng không rõ) chiếm 1,89% số ca (2024) và tăng mỗi năm.
  - Nhóm này có PTB **12,58%**, so với 10,37% ở ca có học vấn (RR 1,21).
  - Đây là dấu hiệu MNAR (missing not at random, thiếu không ngẫu nhiên): bỏ nhóm thiếu sẽ làm lệch so sánh.
- **Học vấn `not_reported`** (nơi khai không thu thập mục này) chỉ có ở ca mà mẹ không phải cư dân Mỹ; cohort cư dân có 0 ca. Đây là đặc điểm thu thập dữ liệu, không phải lỗi.
- **Tuổi mẹ imputed** (do NCHS tự điền): 2.314 ca trong 2021–2024.
  - Thiếu tuổi thai 29,1% (so với 0,09% ở ca có tuổi gốc); PTB 21,7%.
  - Ảnh hưởng tới KPI tổng không quá 0,016 điểm %.
- **Năm 2024:**
  - Tỷ lệ thiếu tuổi thai: 0,085% → 0,127% (tăng 49% tương đối).
  - Plurality (số con trong một lần sinh) imputed: 0,007% → 0,047%.
  - Bản ghi có quality flag (cờ đánh dấu vấn đề chất lượng): 8,3% → 10,0%, chủ yếu do chủng tộc mẹ bị imputed (biến này chưa có trên Gold).

### 4.5 Hiển thị và che ô nhỏ (UC4)
- **Ô nhỏ (dưới 10 ca):** chỉ xuất hiện ở bảng theo từng tuổi (160 ô). Bảng 6 nhóm tuổi, bảng học vấn và bảng theo tháng không có ô nhỏ.
- Vì vậy bản công khai dùng 6 nhóm tuổi và học vấn 4 nhóm / 8 mã; bảng từng tuổi chỉ dùng nội bộ (quyết định D-06, D-08).
- Structural zero (ô có 0 ca vì về cấu trúc không thể có, ví dụ `not_reported` trong cohort cư dân) hiển thị "0 ca", không che.

## 5. Insight → hành động

| # | Insight | Hành động đề xuất | Lưu ý |
|---|---|---|---|
| 1 | Tỷ lệ sinh non và nhẹ cân đi ngang 2021–2024 | Theo dõi hằng năm; phân bổ nguồn lực theo nhóm thay vì theo biến động năm | Chỉ có 4 năm dữ liệu |
| 2 | Đa thai chiếm 18,5% số ca sinh non | Báo cáo PTB kèm số của sinh đơn; so sánh nhóm trên cohort sinh đơn | — |
| 3 | PTB theo mùa: tháng 12–1 cao, tháng 8–9 thấp | Khi so sánh kỳ báo cáo, so với cùng tháng năm trước, không so với tháng liền kề | Biên độ < 1 điểm %; không suy ra nguyên nhân |
| 4 | Mẹ từ 40 tuổi có PTB cao gấp 1,57 lần; mẹ dưới 20 có LBW cao gấp 1,56 lần | Đưa hai nhóm tuổi này vào danh sách giám sát | Chưa hiệu chỉnh yếu tố khác |
| 5 | Nhiều ca sinh non nhất ở mẹ 30–34 tuổi | Kế hoạch cần xét cả tỷ lệ (nhóm nguy cơ) lẫn số ca (gánh nặng) | — |
| 6 | Học vấn thấp gắn với PTB/LBW cao (gấp 1,46 / 1,64 lần) | Dùng học vấn làm chỉ báo kinh tế–xã hội trong giám sát; M5 kiểm tra sau hiệu chỉnh | Học vấn đại diện cho nhiều yếu tố, không phải nguyên nhân trực tiếp |
| 7 | Ca không rõ học vấn có PTB cao hơn | Hiển thị khối "Thiếu thông tin" riêng; không bỏ ca thiếu khi so sánh; báo M5 | Thiếu không ngẫu nhiên |
| 8 | Ca có tuổi mẹ imputed thường thiếu tuổi thai | Báo M2 (Member 2, phụ trách Silver) xem cách NCHS tự điền; báo M5 trước khi dùng tuổi làm biến | Nhóm nhỏ |
| 9 | Thiếu tuổi thai và plurality imputed tăng năm 2024 | Đưa lên trang chất lượng dữ liệu của dashboard; hỏi M2 nguyên nhân | Tỷ lệ tuyệt đối nhỏ |

## 6. Bàn giao
- **M6:**
  - Dataset theo use case: các file `uc*.csv` trong `backups/m4-analytics/outputs/`, có tử số, mẫu số, CI và cờ `proposed_suppression` (ô đề xuất che).
  - [`m4-display-spec-m6.json`](m4-display-spec-m6.json): nhãn, làm tròn, cohort mặc định, các quy tắc không được cộng chéo, chú thích, quy tắc che ô nhỏ.
  - M6 hiện thực trên dashboard.
- **M5:**
  - Các điểm cần kiểm tra sau hiệu chỉnh: học vấn không đơn điệu, nhóm thiếu không ngẫu nhiên, tuổi imputed.
  - M4 không làm preprocessing (tiền xử lý dữ liệu) cho mô hình.
