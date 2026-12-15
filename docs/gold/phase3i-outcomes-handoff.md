# Phase 3I - Extended outcomes handoff M4/M6

## Candidate

`gold_test_outcomes_2021_2024_01.mart_birth_weight_outcome`, snapshot `3458737697412989114`, 156 rows. Candidate chưa publish và không public-serving.

```sql
SELECT data_year, cohort_id,
    n_births, n_known_bw, n_missing_bw,
    n_lbw, lbw_pct, n_vlbw, vlbw_pct, n_elbw, elbw_pct
FROM lakehouse.gold_test_outcomes_2021_2024_01.mart_birth_weight_outcome
WHERE period_type = 'annual'
ORDER BY data_year, cohort_id;
```

Monthly dùng `period_type='monthly'`, `birth_month_key`, `birth_month`. Khi roll-up, dùng `SUM(n_event) / SUM(n_known_bw)`; không lấy trung bình rate. Không cộng các cohort chồng lấn.

## M4 cần phê duyệt

- Cohort headline và sensitivity theo D-01; chưa tự động coi US-all là KPI được duyệt cho extension này.
- Nhãn, thứ tự và precision cho VLBW/ELBW; cách trình bày nested outcomes để tránh cộng LBW + VLBW + ELBW.
- Cách diễn giải xu hướng. Đây là tỷ lệ mô tả trên live births có cân nặng quan sát được, không causal hoặc clinical recommendation.

## M6 bắt buộc

- Serving table phải áp D-08 cho births, LBW/non-LBW, VLBW/non-VLBW, ELBW/non-ELBW và complementary suppression.
- Hiện không có raw annual/monthly cell 1-9, nhưng phải chạy lại suppression sau mọi filter/scope hoặc consolidated export.
- Luôn hiện numerator và `n_known_bw`; không thay denominator bằng `n_births`.
- Không expose mart trực tiếp: `suppression_threshold`/`is_suppressed` còn NULL và safe serving FALSE.

Kiểm chứng: exact source reconciliation, nested counts, monthly-to-annual roll-up, 25/25 dbt tests, KPI mismatch 0, overwrite refusal và 8 release heads không đổi. Evidence ở `gold_phase3i_2021_2024_validation_03`.
