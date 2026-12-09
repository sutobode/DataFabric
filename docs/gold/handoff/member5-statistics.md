# Member 5 — Statistical analysis product

## Vị trí và schema

Candidate: **`lakehouse.gold_test_stat_2021_2024_01.stat_birth_analysis`**  
Publication ID: `gold_test_stat_2021_2024_01` · contract: `birth_analysis_0.1.0`  
Coverage: 2021–2024, **14.681.046 birth records**, 36 columns. Grain là một birth record × năm × `record_key`, không phải một người mẹ/người bệnh duy nhất.

Schema đầy đủ, types, nullability và tests: [stat_schema.yml](../../../transform/dbt/models/gold/marts/stat_schema.yml). Cột gồm outcome flags (`is_preterm`, `is_lbw`) và observed masks; outcome ascertainment (`gestational_age_status`, `birth_weight_status`, `ga_method`, `bw_method`); exposures mô tả (`mother_age_years`, status/eligibility; education, status/eligibility); cohort flags, quality/provenance, lineage và readiness flags. Không có feature timestamps hoặc train/test assignment.

Kết quả validation/lineage: [Phase 3D results](../phase3d-results.md); handoff kỹ thuật chi tiết: [Phase 3D Member 5 handoff](../phase3d-member5-handoff.md).

> **NOT prediction/ML-ready.** Candidate được validated về kỹ thuật nhưng chưa published; `prediction_ready=FALSE`, `prediction_timing_status='UNVERIFIED_OPEN_M5'`, `split_policy_status='OPEN_M5'`. Đây không phải feature set được phê duyệt cho clinical prediction.

## Ví dụ Trino chỉ đọc

Coverage và missing outcomes theo năm, không loại records:

```sql
SELECT data_year, COUNT(*) AS n_records,
       COUNT(is_preterm) AS n_ptb_observed,
       COUNT_IF(is_preterm IS NULL) AS n_ptb_missing,
       COUNT(is_lbw) AS n_lbw_observed,
       COUNT_IF(is_lbw IS NULL) AS n_lbw_missing,
       COUNT_IF(is_mother_age_eligible) AS n_age_eligible,
       COUNT_IF(is_education_eligible) AS n_education_eligible
FROM lakehouse.gold_test_stat_2021_2024_01.stat_birth_analysis
WHERE publication_id = 'gold_test_stat_2021_2024_01'
GROUP BY data_year
ORDER BY data_year;
```

Kiểm tra phân bố status/eligibility trước khi quyết định estimand:

```sql
SELECT data_year, mother_education_status, is_education_eligible,
       COUNT(*) AS n_records,
       COUNT(is_preterm) AS n_ptb_observed,
       COUNT(is_lbw) AS n_lbw_observed
FROM lakehouse.gold_test_stat_2021_2024_01.stat_birth_analysis
WHERE publication_id = 'gold_test_stat_2021_2024_01'
GROUP BY data_year, mother_education_status, is_education_eligible
ORDER BY data_year, mother_education_status, is_education_eligible;
```

Các ví dụ chỉ tổng hợp; nếu cần đọc dòng-level trong môi trường được phép, giới hạn truy vấn theo `data_year` và cột cần thiết. Không xuất/chia sẻ microdata qua Git hoặc kênh công khai.

## Cảnh báo trước phân tích

- **Outcomes thiếu:** PTB/LBW NULL không phải negative. Hai observed masks độc lập; không complete-case drop, điền 0 hoặc đổi NULL thành outcome âm tính nếu chưa định nghĩa và ghi nhận policy.
- **Eligibility:** `mother_education IS NOT NULL` không có nghĩa eligible; retained codes có thể thuộc `not_reported`. Giữ status và eligibility khi mô tả missingness. Source-imputed là trạng thái nguồn, không phải preprocessing đã được M5 phê duyệt.
- **Chọn predictors:** product không phải allowlist feature. Không dùng `SELECT *`/`dataframe.drop(target)` để tạo X. Tránh leakage từ outcome còn lại, label masks, GA/BW/method/status/flags và bất kỳ trường nào chỉ biết sau outcome. Product không xác nhận tuổi/học vấn được biết tại prediction index time.
- **Thời gian:** `data_year` là năm birth record, không phải feature capture time. Snapshot pinning bảo đảm tái lập, không chứng minh point-in-time availability. Không có feature timestamp, prediction index date hoặc horizon đã được xác nhận.
- **Temporal split:** split policy còn **OPEN M5**. Ví dụ trong handoff hiện hữu (development 2021–2022, validation 2023, evaluation 2024) chỉ là proposal; 2024 đã được EDA sử dụng và không phải blind holdout. Không có train/test labels trong bảng.
- **Đơn vị quan sát:** birth records không đồng nghĩa mothers độc lập; không có mother/patient ID. Không suy diễn independence, không liên kết để tái định danh.
- **Chưa có các yếu tố** smoking, diabetes, hypertension/eclampsia, prior PTB, BMI hoặc prenatal care trong candidate này.

Trước modelling, M5 cần chốt prediction index/horizon, population/estimand, cohort, outcome/missingness policy, feature availability, temporal partitions và preprocessing chỉ fit trên training partition. Tham khảo [handoff chi tiết](../phase3d-member5-handoff.md) và [kết quả validation](../phase3d-results.md).
