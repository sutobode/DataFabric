# Phase 3E - Handoff M4/M6

## Dùng gì

Đọc `gold_test_phase3e_2021_2024_02.mart_extended_factor_outcome`. Luôn lọc `cohort_id`, `factor_name`, `factor_status`/`is_factor_eligible`; dùng `n_known_ga` và `n_known_bw` làm denominator, không dùng `n_births` và không AVG rate khi roll-up. Các factors là phân tầng đơn biến, không phải biến dự báo hoặc hiệu ứng đã điều chỉnh.

Ưu tiên dashboard thực dụng: smoking, prior PTB, diabetes, hypertension/eclampsia, prenatal-care start, race/ethnicity, payer/WIC và fertility treatment. `prenatal_visits` có cardinality cao nên chỉ dùng khi M4 chốt presentation; fertility drugs/ART phải hiển thị `not_applicable` riêng.

## Quyết định còn OPEN

- **M4:** factor nào vào KPI chính; cohort chính thức; có cho phép source categories hay grouping nào; cách diễn giải imputed/ineligible; prenatal visits; race/ethnicity và payer/WIC theo bối cảnh bất bình đẳng, không gán nguyên nhân.
- **M6:** label/value dictionary, sort order, filter/status disclosure, suppression và complementary suppression. Candidate hiện không suppression và không safe public serving; không nối vào serving code hiện tại.
- **M5:** không cấp prediction-ready. Prior PTB, prenatal care, gestational conditions và fertility fields cần index-time/leakage review trước mọi model.

Không cộng giữa factors/cohorts, không tạo cross-tabs tùy ý và không hiển thị nhóm missing như một exposure lâm sàng. BMI và birth-history chỉ được bổ sung sau khi có contract status/grouping được duyệt.
