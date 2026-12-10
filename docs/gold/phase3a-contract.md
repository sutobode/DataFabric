# Phase 3A — Core analytical marts, exploratory_0.1.0

**Exploratory, unpublished; M4/M6 chưa duyệt business/public-serving policy.** Contract này thay thế đề xuất mart ở `contracts.md` §4 cho Phase 3A, không thay contract Foundation.

## Inputs và lineage

Chỉ SELECT ba bảng trong Foundation candidate đã validated: `fact_birth_outcome`, `dim_birth_month`, `dim_mother_education`. Runner yêu cầu evidence `candidate_validated_not_published`, đúng publication ID, snapshot IDs và required fields/types. Đọc `FOR VERSION AS OF` với IDs đã xác minh, kiểm lại IDs/schema sau chạy. Không đọc Bronze/Silver và không gọi Foundation build.

Outputs trong namespace `gold_test_*` mới, publication_id mới; `foundation_publication_id` riêng giữ liên kết nguồn. Cả ba source snapshot IDs được ghi vào mỗi mart row và evidence. Các queries build/reconciliation chỉ đọc một năm mỗi lượt; không JOIN fact với fact hay full-data dimension join.

## Cohort tường minh (đều OPEN M4)

| cohort_id | Điều kiện trên fact, chỉ TRUE được giữ |
|---|---|
| `us_all_exploratory_v1` | `in_us_total` |
| `us_resident_exploratory_v1` | `in_us_total AND in_cohort_resident` |
| `us_singleton_exploratory_v1` | `in_us_total AND is_singleton` |

Các cohort chồng lấn: **không cộng giữa cohort**. Không thêm occurrence/residence filters ngầm, không gọi số US thử nghiệm là số chính thức đã phê duyệt. Không loại source-imputed hoặc quality flags nếu chưa có policy được duyệt.

## Models, grain và fields

- `mart_ptb_lbw_rate`: publication × năm × cohort × `stratum_type` (`all`/`education`) × `stratum_key`. Total dùng `ALL`. Eligible education dùng `eligible:<status>:<code>`; ineligible dùng `status:<status>`, **gộp bỏ retained raw code**. Source fact vẫn nguyên vẹn.
- `mart_birth_trend`: publication × năm × cohort × `birth_month_key`. `birth_month` lấy từ pinned month dimension; không giả ngày sinh.
- Năm trong phạm vi: 2021–2024. Spine lấy members từng năm từ Foundation dimensions, cross với ba cohorts, để hiện structural-zero cells (không có births trong cohort/category hoặc tháng). Không tự tạo code hoặc tháng ngoài dimensions.

Schema chính xác, types và nullable tại `transform/dbt/models/gold/marts/schema.yml`:

| Nhóm | Fields/semantics |
|---|---|
| Metadata chung | `publication_id`, `foundation_publication_id`, `foundation_fact_snapshot_id`, `foundation_month_snapshot_id`, `foundation_education_snapshot_id`, `foundation_input_kind`, `kpi_contract_version`, `data_year`, `cohort_id` |
| Rate mart | `stratum_type`, `stratum_key`, `education_code`, `education_status`, `is_education_eligible`; ba fields education NULL ở total; code NULL ở ineligible |
| Trend mart | `birth_month_key`, `birth_month` |
| Outcome counts (BIGINT NN) | `n_births`, `n_preterm`, `n_known_ga`, `n_missing_ga`, `n_lbw`, `n_known_bw`, `n_missing_bw` |
| Education counts (BIGINT NN) | `n_education_eligible`, `n_education_ineligible`, `n_education_imputed`, `n_retained_ineligible_code` |
| Rates | `ptb_pct`, `lbw_pct`: DOUBLE nullable |
| Chính sách | `is_structural_zero` BOOLEAN NN; `cohort_approval_status='OPEN_M4'`; `suppression_policy_status='OPEN_M4_M6'`; `suppression_threshold` INTEGER NULL; `is_suppressed` BOOLEAN NULL; `is_safe_for_public_serving=FALSE` |

## KPI và missingness

- PTB numerator = `COUNT_IF(is_preterm)`, denominator = `COUNT(is_preterm)`; LBW tương tự `is_lbw`. Không tái tính outcome từ GA/BW.
- Missing outcome = `COUNT(*) - COUNT(outcome)`, không gọi tất cả NULL là `unknown`.
- Rate = `CAST(n_event AS DOUBLE) * 100 / NULLIF(n_known,0)`. Denominator 0 → NULL; numerator 0/denominator dương → **0**, không NULL. Không round khi lưu.
- `is_structural_zero = (n_births=0)`; phân biệt với cell có births nhưng toàn outcome missing, hoặc có outcome known nhưng không có event.
- Eligibility dùng nguyên `fact.is_education_eligible`. Eligible counts/education strata không bao gồm `not_reported` dù retained code khác NULL. Imputed vẫn phân biệt với valid. Không impute/làm sạch lại.
- Rate ở missing/ineligible education group mô tả **outcome của nhóm thiếu thông tin exposure**, không phải mức học vấn. Đây là thay đổi tường minh so với DRAFT cũ vốn đề xuất NULL rate cho toàn bộ ineligible group. M4 phải duyệt cách diễn giải trước khi công bố.
- Roll-up bằng **SUM numerator / SUM denominator**, không AVG(rate). Monthly totals và education strata phải cộng khớp yearly total ở cùng cohort. Không cộng total với strata.

## Suppression và serving

Không đọc hoặc áp dụng `small_cell_threshold` hiện có, không mặc định ngưỡng 10. `is_suppressed=NULL` nghĩa là chưa đánh giá policy, **không phải FALSE**. Tất cả rows không đủ điều kiện public serving. Có thể dùng candidate nội bộ để kiểm chứng, không tạo serving views, publication pointer hoặc dashboard công khai.

## Gates và OPEN

PK/not-null/types, count/rate invariants, exact aggregate reconciliation trực tiếp với pinned fact theo từng năm/cohort; exact spine coverage theo dimensions; roll-ups; publication/input snapshots; hand-calculated fixtures gồm zero/missing/eligibility/territory/resident/singleton.

OPEN M4: cohort chính thức, source-imputation/quality flag filters, diễn giải missing-exposure rates và precision hiển thị. OPEN M4/M6: threshold, structural zero, complementary suppression, safe serving. Evidence kỹ thuật đạt không đóng các quyết định này hoặc tự publish.
