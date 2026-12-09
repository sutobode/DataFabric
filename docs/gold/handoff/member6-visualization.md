# Member 6 — Visualization trên Gold

## Products nên dùng

Ưu tiên các aggregate candidates; không truy vấn statistical product cấp birth record để dựng dashboard.

| Mục đích | Catalog / schema / table | Dimensions và KPI có thật |
|---|---|---|
| PTB/LBW theo năm, tổng hoặc education strata | `lakehouse.gold_test_marts_2021_2024_01.mart_ptb_lbw_rate` | `data_year`, `cohort_id`, `stratum_type`, `stratum_key`, `education_code`, `education_status`, eligibility; `n_births`, outcome numerators/known/missing counts, `ptb_pct`, `lbw_pct` |
| Xu hướng theo tháng | `lakehouse.gold_test_marts_2021_2024_01.mart_birth_trend` | `data_year`, `birth_month`, cohort; births, outcome counts/rates, `is_structural_zero` |
| Mô tả theo tuổi/học vấn | `lakehouse.gold_test_maternal_2021_2024_01.mart_maternal_risk` | factor (`mother_age_years`/`mother_education`), value/status/eligibility, năm/cohort; births, eligible/ineligible/imputed counts và PTB/LBW measures |
| Chất lượng và lịch sử pipeline | `lakehouse.gold_test_dq_2021_2024_01.mart_data_quality` | family/layer/metric, year/scope/cohort, run/stage, `measured_at`/`time_basis`; numerator, denominator, value, unit, status |

Coverage là 2021–2024. Kết quả kỹ thuật và grain: [Phase 3A](../phase3a-results.md), [Phase 3B](../phase3b-results.md), [Phase 3C](../phase3c-results.md). Quy ước tiêu dùng hiện có: [Member 6 consumer guide](../member6-consumer-guide.md).

## Use cases và filters

- Bảng/line chart PTB và LBW theo `data_year`, luôn hiển thị numerator, denominator và missing counts cùng rate.
- Monthly trend theo `data_year` + `birth_month`; không coi tháng là một ngày đầy đủ hay dữ liệu realtime.
- So sánh strata mô tả theo `factor_name`, `factor_status`, `factor_value` và `is_factor_eligible`; chưa có nhóm tuổi tự định nghĩa.
- Trang nội bộ về DQ có thể lọc `metric_family`, `source_layer`, `metric_id`, `data_year`, `scope_kind`, `scope_id`, `cohort_id`, `run_id` và `stage`. Hiển thị `unit`, `denominator_basis`, `time_basis`; `measured_at` là thời điểm đo, không phải thời điểm sinh.
- Cohort IDs hiện có: `us_all_exploratory_v1`, `us_resident_exploratory_v1`, `us_singleton_exploratory_v1`. Đây là cohorts exploratory, **OPEN M4** và chồng lấn; dashboard không được mặc định cộng hoặc gọi chúng là phân nhóm loại trừ nhau.

## Ví dụ Trino chỉ đọc

Yearly cohort tổng hợp:

```sql
SELECT data_year, n_births,
       n_preterm, n_known_ga, n_missing_ga, ptb_pct,
       n_lbw, n_known_bw, n_missing_bw, lbw_pct,
       cohort_approval_status, suppression_policy_status,
       suppression_threshold, is_suppressed, is_safe_for_public_serving
FROM lakehouse.gold_test_marts_2021_2024_01.mart_ptb_lbw_rate
WHERE publication_id = 'gold_test_marts_2021_2024_01'
  AND cohort_id = 'us_all_exploratory_v1'
  AND stratum_type = 'all'
ORDER BY data_year;
```

DQ observations cho một metric family/layer, giữ riêng từng run:

```sql
SELECT data_year, metric_id, scope_kind, scope_id, run_id, stage,
       measured_at, time_basis, numerator, denominator, metric_value,
       unit, denominator_basis, status, is_safe_for_public_serving
FROM lakehouse.gold_test_dq_2021_2024_01.mart_data_quality
WHERE publication_id = 'gold_test_dq_2021_2024_01'
  AND metric_family = 'upstream_pipeline'
  AND source_layer = 'silver'
ORDER BY data_year, measured_at, metric_id, scope_id, run_id;
```

## Privacy và public-serving

- Mọi candidate hiện `is_safe_for_public_serving=FALSE`; suppression threshold/state NULL, policy **OPEN M4/M6**. Không biến NULL thành “không bị suppress”, không tự áp dụng threshold rồi đưa dashboard ra công khai.
- Quy định dữ liệu hiện có yêu cầu ẩn ô đếm nhỏ hơn 10 khi công bố NCHS; xem [compliance](../../compliance.md). Candidate chưa áp dụng ngưỡng này, và complementary suppression/structural-zero policy vẫn cần M4/M6 duyệt. Không public trước khi policy được triển khai và kiểm chứng.
- Hiển thị candidate chỉ trong môi trường nội bộ được cấp quyền. Trước public-serving phải có approval cho cohort/KPI và chính sách suppression, complementary suppression, structural-zero, cùng publication/permissions riêng.
- Không truy cập hoặc dùng `stat_birth_analysis` làm nguồn dashboard. Không đưa dữ liệu cá thể, record keys, hashes hay microdata vào biểu đồ, log, file tải xuống hoặc Git. Không giả định NCHS aggregate đã an toàn chỉ vì là mart; áp dụng điều khoản nguồn và suppression được duyệt.
- `is_structural_zero` chỉ mô tả cell không có births, không phải suppression/privacy flag. Cell có births nhưng outcome missing cũng khác structural zero.
- Không cộng các cohort chồng lấn, total với strata, flags với nhau, DQ runs hoặc percentages. Với roll-up hợp lệ, cộng numerator/denominator rồi tính lại rate; không lấy trung bình rates.
- Chỉ dùng DQ observations được chọn lọc như lịch sử batch. Không gắn nhãn realtime monitor, không diễn giải absent metrics là pass, và không coi status `pass` đơn lẻ là chứng nhận toàn pipeline.

Các ứng dụng biểu đồ/dashboard hiện chưa được triển khai hoặc phê duyệt trong handoff này. Trước khi phục vụ người dùng, M6 cần thống nhất với M4 về cohort, nhãn, mẫu số, làm tròn và suppression; candidate technical validation tự nó không cấp quyền publish.
