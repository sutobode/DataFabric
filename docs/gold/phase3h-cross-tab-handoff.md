# Phase 3H - Cross-tab handoff M4/M6

## Candidate sử dụng

`gold_test_crosstab_2021_2024_01.mart_factor_cross_tab`, snapshot `3880686487869438654`, 1.372 rows, contract `cross_tab_descriptive_0.1.0`. Candidate chưa publish, chưa suppression và `is_safe_for_public_serving=FALSE`.

Các cặp có sẵn: age group 6 mức x smoking, prepregnancy diabetes, prior PTB; infant sex x plurality. Đây là joint distribution từ record-level snapshots, không phải tổ hợp marginal marts.

## SQL mẫu

```sql
SELECT data_year, left_value AS age_group, right_value AS smoking,
    left_status, right_status, n_births,
    n_preterm, n_known_ga, ptb_pct,
    n_lbw, n_known_bw, lbw_pct
FROM lakehouse.gold_test_crosstab_2021_2024_01.mart_factor_cross_tab
WHERE cohort_id = 'us_singleton_exploratory_v1'
  AND pair_name = 'mother_age_group6_x_smoked_during_pregnancy'
  AND is_left_eligible
  AND is_right_eligible
ORDER BY data_year, age_group, smoking;
```

Khi roll-up nhiều năm, tính lại rate từ summed counts. Không cộng pair với nhau, không cộng ba cohort chồng lấn và không cộng eligible với missing-status rows nếu estimand chỉ nhắm nhóm quan sát được.

## Việc M4 cần chốt

- Chọn cohort theo D-01. `us_singleton_exploratory_v1` phù hợp so sánh maternal; với plurality nên dùng US-all/resident vì singleton cohort đã lọc plurality.
- Giữ `imputed` tách khỏi `valid` khi báo cáo; hiển thị `unknown` và `not_reported` thành khối thiếu thông tin, không xếp hạng.
- Chọn reference/ordering cho boolean và plurality nếu tính RR/RD. Không diễn giải prior PTB, diabetes hoặc smoking là causal effect từ bảng mô tả này.

## Việc M6 bắt buộc

- Tạo serving table riêng và áp D-08: threshold 10 trên births/PTB/non-PTB/LBW/non-LBW, sau đó complementary suppression trong từng total set.
- 409/1.372 raw rows đã chạm primary suppression; không truy vấn mart này trực tiếp từ dashboard công khai.
- Luôn hiện tử số và observed denominator cạnh rate; rate tổng hợp bằng `SUM(numerator) / SUM(denominator)`.
- Không dùng singleton cohort để kể câu chuyện plurality. Không gộp `unknown`/`not_reported` vào `false`.

Kiểm chứng: exact 64-bucket source reconciliation; 96/96 validation tests; KPI reconciliation 0 mismatch; overwrite refusal cho cả hai bảng; 8 release heads không đổi. Evidence: `C:\Users\Asus\AppData\Local\Temp\opencode\gold_phase3h_2021_2024_validation_01\inputs.json`.
