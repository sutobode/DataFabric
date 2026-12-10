# Member 4 — EDA trên Gold

## Nên bắt đầu từ đâu

Ưu tiên các mart tổng hợp; không cần đọc product birth-record của M5 để làm EDA cơ bản.

| Câu hỏi | Bảng | Grain và chiều có sẵn |
|---|---|---|
| PTB/LBW theo năm | `lakehouse.gold_test_marts_2021_2024_01.mart_ptb_lbw_rate` | `data_year`, `cohort_id`, `stratum_type`, `stratum_key`; education fields khi là education stratum |
| Xu hướng theo tháng | `lakehouse.gold_test_marts_2021_2024_01.mart_birth_trend` | `data_year`, `birth_month_key`, `birth_month`, `cohort_id` |
| Mô tả theo yếu tố mẹ | `lakehouse.gold_test_maternal_2021_2024_01.mart_maternal_risk` | `data_year`, `cohort_id`, `factor_name`, `stratum_type`, `stratum_key`, `factor_value`, `factor_status`, `is_factor_eligible` |
| Completeness / lịch sử DQ | `lakehouse.gold_test_dq_2021_2024_01.mart_data_quality` | `metric_family`, `source_layer`, `metric_id`, `data_year`, `scope_kind`, `scope_id`, `cohort_id`, `run_id`, `stage`, `measured_at` |

Coverage của cả bốn products là 2021–2024. Các cohorts `us_all_exploratory_v1`, `us_resident_exploratory_v1`, `us_singleton_exploratory_v1` là lựa chọn exploratory, **OPEN M4**, chồng lấn nhau; không xem là định nghĩa cohort chính thức. Marts PTB/LBW có counts cho births, outcome-known/missing, numerators và rates (`n_births`, `n_preterm`, `n_known_ga`, `n_missing_ga`, `n_lbw`, `n_known_bw`, `n_missing_bw`, `ptb_pct`, `lbw_pct`). Maternal mart chỉ có tuổi mẹ theo mã nguồn và học vấn; không có smoking, diabetes, hypertension hay prior PTB.

## Ví dụ Trino chỉ đọc

Tổng theo năm cho một cohort exploratory; rates đã được tính theo denominator outcome-known trong contract:

```sql
SELECT data_year, n_births,
       n_preterm, n_known_ga, n_missing_ga, ptb_pct,
       n_lbw, n_known_bw, n_missing_bw, lbw_pct
FROM lakehouse.gold_test_marts_2021_2024_01.mart_ptb_lbw_rate
WHERE publication_id = 'gold_test_marts_2021_2024_01'
  AND cohort_id = 'us_all_exploratory_v1'
  AND stratum_type = 'all'
ORDER BY data_year;
```

Xu hướng tháng:

```sql
SELECT data_year, birth_month, n_births,
       n_preterm, n_known_ga, ptb_pct,
       n_lbw, n_known_bw, lbw_pct, is_structural_zero
FROM lakehouse.gold_test_marts_2021_2024_01.mart_birth_trend
WHERE publication_id = 'gold_test_marts_2021_2024_01'
  AND cohort_id = 'us_all_exploratory_v1'
ORDER BY data_year, birth_month;
```

Quan sát nhóm học vấn mà không gộp nhóm không đủ điều kiện thành trình độ học vấn:

```sql
SELECT data_year, factor_value, factor_status, is_factor_eligible,
       n_births, n_factor_eligible, n_factor_ineligible,
       n_preterm, n_known_ga, ptb_pct, n_lbw, n_known_bw, lbw_pct
FROM lakehouse.gold_test_maternal_2021_2024_01.mart_maternal_risk
WHERE publication_id = 'gold_test_maternal_2021_2024_01'
  AND cohort_id = 'us_all_exploratory_v1'
  AND factor_name = 'mother_education'
  AND stratum_type = 'factor_value'
ORDER BY data_year, factor_status, factor_value;
```

## Cách đọc và các bẫy

- Dùng `n_known_ga` / `n_known_bw` làm denominator tương ứng; `n_births` không phải denominator mặc định. Missing outcome không phải outcome âm tính. Rate denominator bằng 0 là NULL; numerator 0 với denominator dương là rate 0.
- Roll-up bằng **SUM numerator / SUM denominator**, rồi tính lại rate; không `AVG(ptb_pct)`/`AVG(lbw_pct)`. Không cộng annual total với education strata, factors lặp lại cùng total, hoặc các cohort chồng lấn.
- `is_structural_zero` biểu thị không có births trong cell do spine/cohort; không đồng nghĩa suppression, không có outcome-known, hay privacy-safe.
- Education/age ineligible groups vẫn được giữ; rate trong nhóm đó mô tả nhóm thiếu thông tin exposure, không phải một nhóm học vấn/tuổi có ý nghĩa chuyên môn. Source-imputed được giữ riêng, không tự đổi thành valid.
- Tuổi 12 là `≤12`, 50 là `≥50` theo contract; không tự tạo nhóm tuổi hoặc nhãn nguy cơ. Không diễn giải maternal associations là causal.
- DQ mart phân biệt Gold completeness với Silver run history. Không cộng qua runs, flags, variables hoặc scopes chồng lấn; `data_year` không phải `measured_at`. Không coi absent metric, status `info` hay selected Silver `pass` là chứng nhận toàn pipeline.

## M4 cần chốt trước khi diễn giải như chỉ số chính thức

1. Cohort nào là cohort phân tích chính thức; có dùng resident/singleton không và có thêm filter nào không.
2. Có loại source-imputed/quality flags không; nếu có, định nghĩa và ảnh hưởng denominator ra sao.
3. Cách ghi nhãn/diễn giải nhóm age/education ineligible và precision/rounding khi trình bày.
4. Estimand, denominator và quy tắc roll-up cho từng KPI; không đổi công thức trong dashboard/EDA mà không ghi rõ.
5. Phối hợp M6/M4 để quyết định suppression, complementary suppression và xử lý structural-zero trước mọi public serving.

Hiện các lựa chọn trên còn **OPEN**. Đây là candidate exploratory đã technical-validated, chưa published hoặc business-approved.
