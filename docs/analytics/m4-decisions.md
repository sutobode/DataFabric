# M4 — Quyết định cho các điểm OPEN trên Gold

Release `gold_release_2021_2024_r1`; publication `gold_test_marts_2021_2024_01`, `gold_test_maternal_2021_2024_01`, `gold_test_dq_2021_2024_01`. Người chốt: Nguyễn Nam Hoàng — Member 4 (Business Analytics & EDA) (được nhóm ủy quyền), ngày 2026-12-10. Trạng thái: **APPROVED (M4, 2026-12-10)**. Sinh tự động bởi notebook `notebooks/analytics/m4_gold_eda.ipynb`; bằng chứng tính trên đúng snapshot đã duyệt.

## D-01 — Cohort chính thức
- **Căn cứ yêu cầu:** member4-eda.md #1; contracts.md G03
- **Quyết định:** KPI chính (headline): us_all_exploratory_v1 (in_us_total, mọi plurality), khớp số CDC "United States". So sánh nhóm (tuổi, học vấn): us_singleton_exploratory_v1. Resident chỉ dùng làm kiểm tra độ nhạy. Không cộng lãnh thổ, không cộng giữa các cohort.
- **Bằng chứng:** Khớp ref__kpi_reference ±0.02 cả 4 năm: True. PTB 2024: resident lệch 0.006 điểm %; sinh đơn thấp hơn 1.65 điểm %; ca đa thai chiếm 18.5% số ca PTB dù chỉ 3.1% số ca sinh.
- **Chủ sở hữu:** M4
- **Trạng thái:** APPROVED (M4, 2026-12-10)

## D-02 — Source-imputed và quality flags
- **Căn cứ yêu cầu:** member4-eda.md #2
- **Quyết định:** Không loại bản ghi imputed hay có flag khỏi KPI. Imputed vẫn eligible nhưng báo cáo riêng (không đổi thành valid). Không dedup exact_duplicate_row. Flag lmp_gestation_imputed không ảnh hưởng PTB vì PTB dùng tuổi thai OE.
- **Bằng chứng:** Tuổi mẹ imputed: 2,314 ca (2021–2024, US), loại đi làm PTB đổi tối đa 0.016 điểm %. GA/BW không có status imputed. Nhóm tuổi imputed có tỷ lệ thiếu GA cao bất thường (mục 7) → báo M2/M5.
- **Chủ sở hữu:** M4
- **Trạng thái:** APPROVED (M4, 2026-12-10)

## D-03 — Nhãn và diễn giải nhóm ineligible
- **Căn cứ yêu cầu:** member4-eda.md #3; phase3a §KPI
- **Quyết định:** Hiển thị riêng thành khối "Thiếu thông tin": "Không rõ (unknown)", "Không báo cáo (not_reported)". Không xếp hạng, không tính RR so với mức học vấn, không gộp vào nhóm học vấn nào. Có ghi chú: not_reported chỉ xuất hiện ở ca không phải cư dân Mỹ.
- **Bằng chứng:** Mục 9: nhóm unknown có PTB khác rõ nhóm có dữ liệu (thiếu không ngẫu nhiên); not_reported = 0 ca ở cohort resident (structural zero) mọi năm.
- **Chủ sở hữu:** M4
- **Trạng thái:** APPROVED (M4, 2026-12-10)

## D-04 — Độ chính xác, làm tròn
- **Căn cứ yêu cầu:** member4-eda.md #3
- **Quyết định:** Lưu DOUBLE, không làm tròn khi tính. Hiển thị: tỷ lệ 2 chữ số thập phân (%), CI Wilson 95% 2 chữ số, RR 2 chữ số, RD 1 chữ số (điểm %), số ca là số nguyên có dấu phân cách hàng nghìn. Luôn hiện tử số và mẫu số cạnh tỷ lệ.
- **Bằng chứng:** ref__kpi_reference công bố 2 chữ số; dung sai ±0,02 điểm %.
- **Chủ sở hữu:** M4 + M6
- **Trạng thái:** APPROVED (M4, 2026-12-10); M6 hiện thực

## D-05 — Estimand, mẫu số, roll-up
- **Căn cứ yêu cầu:** member4-eda.md #4
- **Quyết định:** Theo kpi_catalog_gold.csv. Mẫu số = ca biết outcome. Roll-up = SUM tử số / SUM mẫu số, không AVG(rate). Không cộng total với strata, không cộng factor với nhau, không cộng cohort.
- **Bằng chứng:** CT-06..CT-11 PASS: strata, tháng, factor cộng khớp total.
- **Chủ sở hữu:** M4
- **Trạng thái:** APPROVED (M4, 2026-12-10)

## D-06 — Nhóm tuổi mẹ
- **Căn cứ yêu cầu:** phase3b OPEN M4 (age groups)
- **Quyết định:** 6 nhóm hiển thị: <20 (gồm mã 12 = ≤12), 20–24, 25–29 (tham chiếu), 30–34, 35–39, 40+ (gồm mã 50 = ≥50). Bảng từng mã tuổi chỉ dùng nội bộ. Đây là nhóm mô tả, không phải nhãn nguy cơ lâm sàng.
- **Bằng chứng:** Từng mã tuổi: 160 ô nhỏ cần che; 6 nhóm: 0.
- **Chủ sở hữu:** M4
- **Trạng thái:** APPROVED (M4, 2026-12-10)

## D-07 — Nhóm học vấn và tham chiếu
- **Căn cứ yêu cầu:** phase3a (giữ mã nguồn)
- **Quyết định:** 4 nhóm: Dưới THPT (1–2), THPT/GED (3), CĐ/ĐH chưa bằng/Associate (4–5), Cử nhân trở lên (6–8, tham chiếu). Bảng 8 mã vẫn công bố được cho phân tích chi tiết.
- **Bằng chứng:** Mục 8: mã 1 có PTB thấp hơn mã 2 và 3 (không đơn điệu), nên cần giữ bảng 8 mã cạnh bảng 4 nhóm.
- **Chủ sở hữu:** M4
- **Trạng thái:** APPROVED (M4, 2026-12-10)

## D-08 — Suppression, structural zero (cùng M6)
- **Căn cứ yêu cầu:** contracts.md G05; member6-visualization.md
- **Quyết định:** Ngưỡng 10. Che toàn bộ count và rate của ô có births/PTB/non-PTB/LBW/non-LBW trong 1..9. Che bổ sung trong mỗi tập ô cộng ra total. Structural zero hiện "0 ca", không che. Public chỉ dùng nhóm tuổi 6 mức và học vấn 4 nhóm/8 mã.
- **Bằng chứng:** suppression_impact.csv: Tháng (mart_birth_trend): 0+0 ô; Học vấn, 8 mã + nhóm thiếu (mart_ptb_lbw_rate): 0+0 ô; Học vấn, 4 nhóm + nhóm thiếu (D-07): 0+0 ô; Tuổi mẹ, từng mã tuổi + imputed riêng (mart_maternal_risk): 160+0 ô; Tuổi mẹ, 6 nhóm (D-06): 0+0 ô
- **Chủ sở hữu:** M4 + M6 (M6 hiện thực)
- **Trạng thái:** APPROVED (M4, 2026-12-10); M6 hiện thực

## D-09 — Tiêu chí "chênh lệch đáng chú ý"
- **Căn cứ yêu cầu:** Phân công M4: độ lớn chênh lệch
- **Quyết định:** Nhóm: |RD| ≥ 1.0 điểm % VÀ RR ≥ 1.25 (hoặc ≤ 0.80) VÀ cùng hướng, CI không chứa 0 ở cả 4 năm. Xu hướng: CI không chứa 0 VÀ (|Δ| ≥ 0.1 điểm % HOẶC ≥ 2% tương đối).
- **Bằng chứng:** n hàng triệu → CI rất hẹp; dùng độ lớn và tính nhất quán thay cho "có ý nghĩa".
- **Chủ sở hữu:** M4
- **Trạng thái:** APPROVED (M4, 2026-12-10)

## D-10 — Dung sai đối chiếu với số công bố (G03)
- **Căn cứ yêu cầu:** contracts.md G03; ref__kpi_reference
- **Quyết định:** PTB/LBW của cohort chính phải nằm trong ±0.02 điểm % so với ref__kpi_reference; số ca phải bằng control count của NCHS.
- **Bằng chứng:** V-01: 10.4848/10.48, 10.3786/10.38, 10.4008/10.4, 10.4001/10.4, 8.5194/8.52, 8.6008/8.6, 8.5169/8.52, 8.5768/8.58; V-02 (control count): 4/4 PASS.
- **Chủ sở hữu:** M4
- **Trạng thái:** APPROVED (M4, 2026-12-10)

## D-11 — Yếu tố mẹ chưa có trên Gold
- **Căn cứ yêu cầu:** phase3b-contract.md §1, §5; phân công M4 (yếu tố mẹ)
- **Quyết định:** M4 chỉ phân tích các yếu tố mẹ có trên Gold (tuổi, học vấn). Hút thuốc, bệnh lý, tiền sử sinh non, BMI, khám thai, nguồn chi trả, chủng tộc không được báo cáo hay đưa vào KPI cho tới khi Gold có các biến này.
- **Bằng chứng:** mart_maternal_risk chỉ có mother_age_years và mother_education.
- **Chủ sở hữu:** M4
- **Trạng thái:** APPROVED (M4, 2026-12-10)
