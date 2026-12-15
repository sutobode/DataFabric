# Phase 3F - Infant sex/plurality handoff M4/M6

## Candidate và contract

`gold_test_infant_2021_2024_01.mart_infant_factor_outcome`, snapshot `3583986306410369391`, 96 rows, contract `infant_descriptive_0.1.0`. Candidate đọc Foundation fact snapshot `804635036927490179`; chưa publish, suppression chưa áp dụng và `is_safe_for_public_serving=FALSE`.

Grain: `(publication_id, data_year, cohort_id, factor_name, stratum_key)`. `factor_name` là `infant_sex` (`sex`) hoặc `plurality` (`dplural`). `factor_value` giữ mã nguồn; `factor_status` giữ riêng `valid`/`imputed` và hỗ trợ đầy đủ missing states chuẩn. Eligibility = status `valid`/`imputed` và value khác NULL.

Measures: `n_births`, `n_preterm`, `n_known_ga`, `n_missing_ga`, `n_lbw`, `n_known_bw`, `n_missing_bw`, factor eligibility/status counts, `ptb_pct`, `lbw_pct`. Rates dùng observed denominator, không dùng births khi outcome missing và không AVG khi roll-up.

## SQL mẫu

```sql
SELECT data_year, factor_value, factor_status,
    n_births, n_preterm, n_known_ga, ptb_pct,
    n_lbw, n_known_bw, lbw_pct
FROM lakehouse.gold_test_infant_2021_2024_01.mart_infant_factor_outcome
WHERE cohort_id = 'us_all_exploratory_v1'
  AND factor_name = 'infant_sex'
ORDER BY data_year, factor_status, factor_value;
```

## Dashboard và giới hạn

- M6: clustered bars/lines PTB-LBW theo sex; plurality nên dùng US-all hoặc resident. Không dùng singleton cohort để kể câu chuyện plurality vì cohort này đã lọc `is_singleton`.
- Luôn hiển thị/tách `imputed`; không cộng ba cohort chồng lấn, không cộng hai factors.
- M4 cần chốt cohort chính thức, label mã nguồn và cách trình bày imputation. M6 cần suppression/complementary suppression trước public serving.
- Đây là liên hệ mô tả thô, không causal/predictive; plurality không phải unique pregnancy count.

Kiểm chứng: 39/39 dbt tests; exact source reconciliation 2021-2024; totals so với mart Phase 3A có 0 mismatch; overwrite bị từ chối; 8 release snapshots không đổi. Evidence: `C:\Users\Asus\AppData\Local\Temp\opencode\gold_infant_2021_2024_01\inputs.json`.
