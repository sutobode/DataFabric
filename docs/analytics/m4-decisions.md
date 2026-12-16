# M4 — Quyết định cho các điểm OPEN trên Gold Release R2

Gói `gold_release_030_r2` (manifest sha256 `c8fbd99263c8f9f4…`), release `gold_release_030_r2`. Người chốt: Nguyễn Nam Hoàng — Member 4 (Business Analytics & EDA) (được nhóm ủy quyền), ngày 2026-12-16. Trạng thái: **APPROVED (M4, 2026-12-16)**. Sinh tự động bởi `notebooks/analytics/m4_gold_eda.ipynb`.

## D-01 — Cohort và estimand
- **Căn cứ:** member4-eda #1; contracts G03
- **Quyết định:** KPI chính: us_all_exploratory_v1 (khớp số CDC "United States"). So sánh nhóm: us_singleton_exploratory_v1; riêng plurality dùng us_all. Cư dân Mỹ chỉ để kiểm độ nhạy. Không cộng cohort, không cộng lãnh thổ.
- **Bằng chứng:** V-01 khớp CDC ±0.02 cả 4 năm; PTB 2024: resident lệch 0.006 điểm %; đa thai chiếm 18.5% ca PTB.
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-02 — Source-imputed và quality flag
- **Căn cứ:** member4-eda #2
- **Quyết định:** Giữ ca imputed và ca có flag trong KPI (imputed vẫn eligible); báo cáo tỷ lệ imputed ở phần chất lượng dữ liệu. Không dedup exact_duplicate_row. LBW trong Gold gồm cả cân nặng imputed theo nguồn: chấp nhận, ghi chú.
- **Bằng chứng:** Tuổi mẹ imputed ≤ 0.019% số ca/năm; ảnh hưởng không đáng kể tới KPI tổng.
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-03 — Nhóm thiếu thông tin
- **Căn cứ:** member4-eda #2; 3E, 3G, 3H
- **Quyết định:** unknown / not_reported / not_applicable hiển thị thành khối "Thiếu thông tin", không xếp hạng, không tính RR so với nhóm có dữ liệu như một exposure, không gộp vào "Không".
- **Bằng chứng:** Mục 8: nhiều nhóm thiếu có PTB khác rõ nhóm có dữ liệu (MNAR).
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-04 — Làm tròn, hiển thị
- **Căn cứ:** member4-eda #2
- **Quyết định:** Tỷ lệ % 2 chữ số; tỷ suất ‰ 2 chữ số; RR 2; RD 1 (điểm %); số ca nguyên. Luôn kèm tử số, mẫu số (n_known_*) và số thiếu.
- **Bằng chứng:** ref__kpi_reference công bố 2 chữ số.
- **Trạng thái:** APPROVED (M4, 2026-12-16); M6 hiện thực

## D-05 — Mẫu số và roll-up
- **Căn cứ:** member4-eda #2
- **Quyết định:** Mẫu số = ca biết outcome (n_known_ga, n_known_bw). Roll-up = SUM tử / SUM mẫu. Không AVG(rate); không cộng total với strata, yếu tố với nhau, LBW với VLBW/ELBW.
- **Bằng chứng:** 102 kiểm tra contract PASS.
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-06 — Nhóm tuổi mẹ
- **Căn cứ:** phase3b; 3H
- **Quyết định:** 6 nhóm <20 (gồm mã ≤12), 20–24, 25–29 (tham chiếu), 30–34, 35–39, 40+ (gồm mã ≥50); trùng age group6 của cross-tab. Bảng từng tuổi chỉ dùng nội bộ.
- **Bằng chứng:** Ô < 10: từng ô nguồn 188; nhóm hiển thị 0.
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-07 — Học vấn
- **Căn cứ:** phase3a
- **Quyết định:** 4 nhóm: Dưới THPT (1–2), THPT/GED (3), CĐ/ĐH chưa bằng/associate (4–5), Cử nhân trở lên (6–8, tham chiếu).
- **Bằng chứng:** Giữ nguyên như R1.
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-08 — Che ô nhỏ (cùng M6)
- **Căn cứ:** G05; member6-visualization
- **Quyết định:** Ngưỡng 10 trên births, mỗi sự kiện và phần bù (PTB, LBW, VLBW, ELBW; số tử vong). Che bổ sung trong từng tập ô cộng ra tổng. Structural zero hiển thị "0 ca". Không hiển thị file restricted trực tiếp; public chỉ dùng nhóm hiển thị. M6 hiện thực và kiểm differencing.
- **Bằng chứng:** PTB/LBW theo năm × học vấn (mart_ptb_lbw_rate): 0+0; Theo tháng (mart_birth_trend): 0+0; LBW/VLBW/ELBW năm và tháng: 0+0; Yếu tố mẹ/trẻ — ô nguồn (4 mart): 188+28; Yếu tố mẹ/trẻ — nhóm hiển thị (D-06/07/12/13): 0+0; Cross-tab tuổi × yếu tố (ô nguồn): 409+0; Tử vong sơ sinh — profile (ô nguồn): 156+6
- **Trạng thái:** APPROVED (M4, 2026-12-16); M6 hiện thực

## D-09 — Tiêu chí đáng chú ý
- **Căn cứ:** phân công M4
- **Quyết định:** Nhóm: |RD| ≥ 1.0 điểm % và RR ≥ 1.25 (hoặc ≤ 0.80), cùng hướng, CI không chứa 0 cả 4 năm. Xu hướng: CI không chứa 0 và (|Δ| ≥ 0.1 điểm % hoặc ≥ 2% tương đối).
- **Bằng chứng:** n hàng triệu nên CI luôn hẹp; dựa vào độ lớn và tính lặp lại.
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-10 — Dung sai đối chiếu
- **Căn cứ:** G03
- **Quyết định:** PTB/LBW cohort chính ±0.02 điểm % so với ref__kpi_reference; số ca = control count NCHS.
- **Bằng chứng:** V-01, V-02 PASS.
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-11 — VLBW, ELBW
- **Căn cứ:** 3I
- **Quyết định:** KPI phụ của UC1 trên us_all; trình bày lồng trong LBW (ELBW ⊂ VLBW ⊂ LBW), không cộng; cùng mẫu số n_known_bw.
- **Bằng chứng:** CT-11 PASS.
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-12 — Yếu tố mở rộng (3E) và nhóm hiển thị
- **Căn cứ:** 3E; member4-eda #2
- **Quyết định:** Dùng: hút thuốc, tiền sử sinh non, tiểu đường/tăng huyết áp trước và trong thai kỳ, sản giật, từng mổ lấy thai, điều trị vô sinh, WIC, hôn nhân, nguồn chi trả (tham chiếu bảo hiểm tư), chủng tộc/gốc Hispanic (tham chiếu Da trắng không Hispanic; chỉ để mô tả bất bình đẳng), khám thai theo quý (tham chiếu quý 1). Không dùng prenatal_visits, race6/hispanic riêng, age_group9, fertility_drugs/ART.
- **Bằng chứng:** Mục 5. Khám thai quý 3 bị thiên lệch thời điểm (ca sinh sớm không kịp khám muộn).
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-13 — BMI và tăng cân thai kỳ
- **Căn cứ:** 3G; member4-eda #3
- **Quyết định:** Dùng đúng recode nguồn BMI_R (6 mức, tham chiếu "Bình thường 18,5–24,9") và WTGAIN_REC (5 mức, tham chiếu "21–30 lb" là mức phổ biến nhất, không phải mức khuyến nghị). WTGAIN_REC là tăng cân tuyệt đối, không phải đạt/không đạt khuyến nghị; tăng cân phụ thuộc thời gian mang thai nên liên hệ với PTB bị nhiễu ngược.
- **Bằng chứng:** Nhãn lấy từ category_label_vi của mart.
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-14 — Phương pháp tử vong sơ sinh
- **Căn cứ:** member4-eda #5; 6E
- **Quyết định:** Duyệt tỷ suất giai đoạn: Σ RECWT tử vong trong năm / số ca sinh sống cùng năm × 1.000, phạm vi xảy ra tại Mỹ cho cả tử và mẫu (US_PERIOD + us_all). Duyệt infant_total và 3 thành phần tuổi tử vong làm KPI; tỷ suất theo PTB/LBW chỉ để mô tả. Số quan sát chỉ để chẩn đoán. Không phân tích nguyên nhân (UCODR130 chưa có nhãn). Lãnh thổ chỉ báo số ca.
- **Bằng chứng:** 2024: 5.519‰ vs chỉ cư dân 5.525‰; 2023: 5.600‰ vs chỉ cư dân 5.607‰
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-15 — So sánh chuỗi quốc gia
- **Căn cứ:** member4-eda #4; 6D
- **Quyết định:** Mỗi chuỗi giữ nguồn/mã/năm; không coi WHO, UNICEF, WDI tương đương; WHO–UNICEF LBW chỉ so có điều kiện; không suy đơn vị WDI (dùng tên chỉ số); không cộng/trung bình giữa nước; không so trực tiếp với số NCHS.
- **Bằng chứng:** V-11: tái lập overlap WHO–UNICEF (3297 cặp, MAE 0.0255 điểm %).
- **Trạng thái:** APPROVED (M4, 2026-12-16)

## D-16 — TPEHG
- **Căn cứ:** member4-eda; 6F
- **Quyết định:** Ngoài phạm vi KPI. Chỉ nêu độ phủ (3/300 recording, 0,9923% điểm mẫu); không diễn giải như kết quả mô hình hay độ phủ toàn cohort.
- **Bằng chứng:** V-12 PASS.
- **Trạng thái:** APPROVED (M4, 2026-12-16)
