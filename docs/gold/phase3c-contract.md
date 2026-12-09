# Phase 3C — DQ observations, dq_exploratory_0.1.0

Unpublished batch mart, không phải realtime monitor hoặc chứng chỉ toàn pipeline đạt DQ. Không có ngày sinh đầy đủ/hospital/location giả. Data year và measurement time là hai trục khác nhau.

## Evidence và scope Silver

Đã đọc `docs/silver/contract.md` §5.5 và `transform/dbt/models/silver/dq_metrics.sql`:
- Grain thực: run × stage × subject table × source system/file kind × data year × variable × metric × rule. Truy vấn toàn 2.030 rows không thấy duplicate grain.
- **2.010 production observations**, sáu run: 2021 ba run (335 rows/run), 2022–2024 một run/năm; thêm **20 simulation observations** của `sim_nchs_2021` (precision/recall, không phải population DQ).
- Pipeline timestamps thật thuộc 07/12/2026; row contract versions 0.1.3/0.1.4. Không sửa version hoặc chọn MAX timestamp như chứng nhận dữ liệu hiện tại.
- Snapshot đã review: **7233051387058410841**. DQ row không có snapshot IDs của birth/maternal tại thời điểm đo, nên không gán lịch sử này vào Foundation publication hiện tại.

**Curated subset 372 observations**: `nchs_natality`, `after_cleaning`, birth `row_count`; và năm state rates (`unknown`, `not_reported`, `not_applicable`, `imputed`, `invalid`) của sáu subjects: GA weeks, BW grams, infant sex, plurality, mother age, education. Birth/maternal table mapping giữ đúng SQL nguồn. Mỗi run/file có 31 observations. Denominator status rate = toàn bộ subject records của file/năm/run; không phải count(value), known-outcome hoặc eligible denominator. Đã kiểm sai số công thức tối đa **5,55e-17**, không đổi giá trị nhập.

Giữ **mọi run** của subset, native measured_at/status/rule/version/numerator/denominator/value/threshold. Không SUM giữa runs. Exclude 1.638 production metrics ngoài subset và 20 simulation rows, có báo coverage; không coi chúng là zero/pass.

Loại khỏi Phase 3C: naive before-cleaning (sentinels/mẫu số khác), means (đơn vị khác), smoking/unmarried/education prevalence dùng COUNT(value) có rủi ro status mismatch, quarantine counts (violation rows không đồng nghĩa birth records), simulation precision/recall. Silver không có valid/not_in_layout rates trong model này; không suy ra valid bằng 100 trừ năm state rates.

## Gold analytical completeness

Nguồn: pinned validated Foundation, không rebuild. Một whole-foundation scope (US + territories) và đúng ba exploratory cohorts Phase 3A. Không cộng giữa các scope chồng lấn.

| metric_id family | Numerator | Denominator | Unit |
|---|---|---|---|
| `gold.row_count` | Birth records | NULL | records |
| `gold.known_pct.<field>` | Field khác NULL: GA weeks, BW grams, is_preterm, is_lbw | Scope births | percent |
| `gold.missing_pct.<field>` | Field NULL | Scope births | percent |
| `gold.status_pct.<variable>.<state>` | Một trong đủ bảy states cho GA/BW/sex/plurality/mother age/education | Scope births | percent |
| `gold.education_eligible_pct`, `gold.education_ineligible_pct` | Flag eligibility TRUE/FALSE | Scope births | percent |
| `gold.education_retained_ineligible_pct` | Ineligible nhưng education value còn tồn tại | Scope births | percent |
| `gold.any_quality_flag_pct` | Có ít nhất một quality flag | Scope births | percent |
| `gold.quality_flag_pct.<flag>` | Record chứa flag, mỗi record chỉ một lần dù array lặp flag | Scope births | percent |

Flag catalog = hợp các flag thực quan sát ở snapshot qua bốn năm (sorted, lưu trong evidence); có zero cells cho scope/năm không có flag đó. Flags là multi-label: không cộng các flag rates thành một missingness rate. Flag một biến không làm biến giá trị đó tự xuất hiện trong Foundation (ví dụ race/LMP).

Source-imputation quan sát qua từng variable/status hoặc flag; không đồng nhất hai loại phép đo, không tự impute. Gold không thay giá trị/status. Scope rỗng: count=0; phần trăm denominator=0 → NULL, status=`no_data`; numerator=0/denominator dương → 0, status=`info`. Không tạo ngưỡng cảnh báo mới.

## Output schema/grain và lineage

`mart_data_quality` trong namespace `gold_test_*` mới. Schema chính xác: `transform/dbt/models/gold/marts/dq_schema.yml`.

PK logic: publication × metric_id × year × source_layer × scope_kind/id × run_id × stage × rule_id (NULL rule được kiểm theo GROUP BY). Các fields còn lại xác định metric/lineage:
- `metric_contract_version`, `metric_family` (`analytical_completeness`/`upstream_pipeline`), `variable`, `category`, `subject_table`, `source_system`.
- `numerator BIGINT`, `denominator BIGINT NULL`, `metric_value DOUBLE NULL`, `unit`, `denominator_basis`, `status`, `upstream_threshold NULL`.
- `scope_kind`: `whole_foundation`, `exploratory_cohort`, `whole_source_file`. `cohort_id` chỉ có cho exploratory Gold; Silver `scope_id=file:us/file:territories`.
- `source_relation`, `source_snapshot_id` trỏ đúng input đã tiêu thụ. Gold có `foundation_publication_id`/`foundation_contract_version`; Silver để hai fields đó NULL và giữ `upstream_contract_version` nguồn. Không giả quan hệ Silver run ↔ Foundation snapshot.
- Gold run_id = ID run mart, measured_at = thời điểm bắt đầu run thực; Silver giữ nguyên run_id/measured_at. `time_basis` phân biệt `gold_run_start`/`upstream_measurement`. Không phải event date, freshness SLA hoặc streaming latency.

Numerator/denominator/value Silver được copy, không recompute/round; test công thức với epsilon 1e-9 do số thực. Gold phần trăm dùng DOUBLE n×100/NULLIF(d,0). Gold status chỉ info/no_data; Silver native pass/warn/fail/info được bảo toàn, không nâng thành phê duyệt release.

## So sánh và serving

Chỉ roll-up numerator/denominator khi cùng metric contract/definition và populations rời nhau (ví dụ các năm cùng Gold scope). Không AVG percentages; không SUM states giữa variables, flags, overlapping cohorts hoặc pipeline runs. Gold known-value percentage không phải Silver unknown-only percentage. Muốn so Gold US với Silver file US phải xác minh matching dataset/run lineage riêng, hiện chưa có mapping nên marts giữ riêng, không tự tính delta.

Suppression threshold/state NULL, safe public serving FALSE và policy OPEN_M4_M6 như Phase 3A/B. Cohort approval OPEN_M4 cho exploratory scopes, NOT_APPLICABLE cho whole-source scopes (không có nghĩa đã được public approval).

OPEN/giới hạn: run-to-input snapshots upstream, đầy đủ gate coverage, SLA/freshness/alert thresholds, dashboard suppression và retention evidence. Không dùng 372 observations để tuyên bố mọi G00–G13 đã đạt. Phase 3D có thể làm dashboard nội bộ theo family/scope/run, chưa phục vụ công khai.
