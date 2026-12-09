# Phase 3D — Statistical analysis product: handoff Member 5

Contract **`birth_analysis_0.1.0`**, unpublished. Dataset hỗ trợ mô tả/association; **không ML-ready, không phê duyệt clinical prediction hoặc causal interpretation**. Kết quả thực nghiệm thu và snapshot output được ghi tại `phase3d-results.md` sau chạy.

## 1. Product và grain

Đích: `lakehouse.gold_test_stat_2021_2024_01.stat_birth_analysis`.

Một dòng = một birth record trong Foundation publication. Natural source key `(foundation_publication_id, data_year, record_key)`; khóa trong candidate `(publication_id, data_year, record_key)`. Không mother/patient ID, không giả định độc lập giữa records, đa thai hoặc các năm. Không dùng hashes để tái định danh/liên kết nguồn cá thể.

Chọn materialized projection thay view: chưa có cam kết retention snapshots đủ cho vòng đời phân tích M5. View pin version vẫn phụ thuộc metadata/data files nguồn. Product giữ độc lập các giá trị cần phân tích; snapshot IDs và evidence vẫn cần lưu để truy vết. Không copy mọi cột Foundation, không join dữ liệu mới hoặc lọc cohort/exposure/outcome khi tạo bảng.

## 2. Schema và dictionary

Schema/types/nullability: `transform/dbt/models/gold/marts/stat_schema.yml`. **24 fields nguồn**, 9 metadata/readiness fields và 3 eligibility/label-observed flags; tổng **36 columns**.

| Vai trò | Fields | Mapping / chính sách |
|---|---|---|
| Identity/time | `record_key VARCHAR`, `data_year INTEGER` | Copy; year là năm birth record, không phải thời điểm prediction/feature capture |
| Outcomes | `is_preterm`, `is_lbw` BOOLEAN nullable | Copy flags: PTB theo obstetric estimate <37 tuần; LBW <2500g. NULL không phải negative |
| Outcome ascertainment | `gestational_age_status`, `birth_weight_status`, `ga_method`, `bw_method` VARCHAR | Copy; **không là predictor mặc định** |
| Label masks | `is_preterm_observed`, `is_lbw_observed` BOOLEAN | Outcome tương ứng IS NOT NULL; không loại row |
| Exposure tuổi | `mother_age_years INTEGER nullable`, `mother_age_status VARCHAR` | Copy mã tuổi tại birth record. 12=≤12; 50=≥50; không mean-impute hoặc age bins mới |
| Age eligibility | `is_mother_age_eligible BOOLEAN` | status valid/imputed và value khác NULL; eligibility mô tả, không approval prediction |
| Exposure học vấn | `mother_education VARCHAR nullable`, `mother_education_status VARCHAR`, `is_education_eligible BOOLEAN` | Copy cả ba; retained code với not_reported vẫn ineligible |
| Cohort metadata | `in_us_total`, `in_cohort_occurrence`, `in_cohort_resident`, `is_singleton` BOOLEAN; `plurality_status VARCHAR` | Copy; singleton có thể NULL. Không nhân rows theo ba cohorts. FALSE resident có thể gồm unknown theo producer, không tự suy ra raw residence code |
| Source quality/provenance | `quality_flags ARRAY(VARCHAR)`, `source_system`, `source_file_kind`, `_source_version`, `silver_contract_version`, `source_row_hash` VARCHAR | Copy. Source hash/duplicate flags không chứng minh cùng người; không tự deduplicate |
| Product lineage | `publication_id`, `analysis_contract_version`, `foundation_publication_id` VARCHAR; `foundation_snapshot_id BIGINT`; `input_kind VARCHAR` | Ghi rõ producer/target riêng và snapshot fact chính xác |
| Readiness | `prediction_ready BOOLEAN=FALSE`, `prediction_timing_status='UNVERIFIED_OPEN_M5'`, `split_policy_status='OPEN_M5'`, `is_safe_for_public_serving=FALSE` | Không có train/test assignment hoặc serving activation |

Không mang GA weeks/BW grams, BW/GA categories, VLBW/ELBW flags (determinants/proxies của outcomes), infant-sex features, month/education dimension keys hay mọi technical timestamps/file URLs sang product. Tra cứu provenance sâu ở pinned Foundation bằng year/key khi cần. Không có smoking/diabetes/hypertension/prior PTB; cần Foundation version mới nếu M5 yêu cầu.

## 3. Missingness và exposure eligibility

- Giữ toàn bộ records, kể cả thiếu một/hai outcomes và exposures ineligible. Mỗi outcome có mask riêng; không tự complete-case drop, điền 0 hoặc tạo nhãn âm tính.
- Giữ bảy source status states. Source-imputed là quyết định của NCHS, không phải Gold/M5 fitting preprocessing.
- `mother_education IS NOT NULL` không đủ để gọi là eligible: còn retained codes thuộc not_reported. Chọn missingness policy phải nhìn status/flag, báo số loại và estimand.
- Không gộp unknown với not_reported/not_applicable/invalid. Source row hashes có thể lặp; preserve từng record key. M5 quyết định phương pháp xử lý fingerprint duplicates trước đánh giá, không mặc định đó là cùng birth/person.

## 4. Descriptive readiness khác prediction readiness

Hai descriptive exposures hiện có chỉ là **age và education**. `DESCRIPTIVE_EXPOSURES`/`OUTCOMES` trong `transform/jobs/stat_contract.py` giúp tách roles, **không phải allowlist predictor đã duyệt**. Không dùng `X = dataframe.drop(target)` vì sẽ lẫn outcome còn lại, label masks, outcome status/method và metadata.

Các vấn đề M5 phải chốt trước prediction:
1. Prediction index time/horizon, outcome definition và population/estimand.
2. Tuổi tại birth record có thể khác tuổi lúc index time; học vấn ghi trên birth certificate chưa có bằng chứng được biết trước prediction time.
3. Source-imputation có thể được thực hiện sau birth và dùng thông tin chưa có tại index time; eligibility descriptive không xác nhận an toàn prediction.
4. GA/BW ở delivery là determinants của PTB/LBW nên không xuất thành features. Labels, observed masks, ascertainment statuses/methods, quality flags và source identifiers cũng có thể leak outcome/processing information: chỉ audit/selection theo protocol đã duyệt.
5. Fit imputation/encoding/scaling/feature selection chỉ trên training partition; không fit trên tất cả năm. Không thực hiện các bước đó trong product này.
6. Không có patient/mother identifiers, nên year split không chứng minh patient-level independence hoặc kiểm soát gia đình/đa thai/confounding.

**Snapshot pinning là reproducibility của tính toán, không phải point-in-time feature availability.** Chưa có feature timestamps, source release availability theo lịch sử hoặc prediction index dates để chứng minh backtest clinical đúng thời gian.

## 5. Đề xuất temporal partitions — OPEN M5

Ví dụ **chưa phê duyệt**: development 2021–2022, validation 2023, temporal evaluation 2024. Rolling-origin cũng có thể được M5 chọn. Không có cột split trong product, không thực hiện random split tự động.

2024 đã xuất hiện trong EDA/marts: **không gọi là untouched/blind locked test**. 2025 không có trong product; nếu cần locked test phải có protocol/contract và nguồn riêng đã được duyệt, không nạp thêm ở pha này.

Helper chỉ kiểm cấu trúc đề xuất ba partitions nonempty, năm được hỗ trợ, disjoint và chronological; không gán/approve policy:

```python
from transform.jobs.stat_contract import validate_temporal_plan

validate_temporal_plan([2021, 2022], [2023], [2024])
```

M5 cần freeze proposal, dataset publication/snapshot, cohort, outcome/missingness policy và preprocessing trước modelling. Dùng year conditions ở cả hai phía khi JOIN; giữ composite key đầy đủ. Khác năm không có nghĩa khác patient; data_year cũng không thay feature/event timestamp.

## 6. SQL access (read-only)

Kiểm coverage mà không loại missingness:

```sql
SELECT data_year, COUNT(*) AS n_records,
    COUNT(is_preterm) AS n_ptb_known, COUNT(is_lbw) AS n_lbw_known,
    COUNT_IF(is_mother_age_eligible) AS n_age_eligible,
    COUNT_IF(is_education_eligible) AS n_education_eligible
FROM lakehouse.gold_test_stat_2021_2024_01.stat_birth_analysis
WHERE publication_id = 'gold_test_stat_2021_2024_01'
GROUP BY data_year ORDER BY data_year;
```

Trích một lát cắt exploratory, **không đồng nghĩa training set đã duyệt**; giữ masks/statuses:

```sql
SELECT foundation_publication_id, data_year, record_key,
    mother_age_years, mother_age_status, is_mother_age_eligible,
    mother_education, mother_education_status, is_education_eligible,
    is_preterm, is_preterm_observed, is_lbw, is_lbw_observed
FROM lakehouse.gold_test_stat_2021_2024_01.stat_birth_analysis
WHERE publication_id = 'gold_test_stat_2021_2024_01'
    AND data_year IN (2021, 2022) AND in_us_total;
```

Không query tất cả năm rồi vô tình fit/split lại trong notebook. Cohort US ở ví dụ là provisional Phase 3A, M4/M5 phải duyệt cho nghiên cứu. SQL này không bỏ ineligible exposures hoặc missing outcomes; việc lọc downstream phải explicit và được ghi nhận.
