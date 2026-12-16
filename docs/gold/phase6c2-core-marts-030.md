# Phase 6C.2 - Core Natality Gold Marts trên Silver 0.3.0

**Trạng thái:** `candidate_validated_not_published`, 15/12/2026.

## Candidates

| Product | Namespace | Rows | Snapshot |
|---|---|---:|---:|
| `mart_ptb_lbw_rate` | `gold_test_marts_2021_2024_030_02` | 132 | 6650065257414936580 |
| `mart_birth_trend` | cùng namespace | 144 | 7096396949359525120 |
| `mart_maternal_risk` | `gold_test_maternal_2021_2024_030_01` | 792 | 2690479012092841956 |
| `mart_data_quality` | `gold_test_dq_2021_2024_030_01` | 1.612 | 1244924754921289275 |
| `stat_birth_analysis` | `gold_test_stat_2021_2024_030_01` | 14.681.046 | 6944030615284677996 |

Tất cả profile dùng `silver_030`, Foundation
`gold_test_history_2021_2024_030_01` và dbt `--threads 1`. Direct DQ pin
`5515455704722143908`; maternal dùng maternal snapshot đã ghim trong Foundation
`4795441758377343740`.

## Validation

- Core: exact KPI/trend reconciliation, dimensions, roll-up và 56/56 schema tests
  pass.
- Maternal: exact 792-row factor reconciliation, eligibility/missingness pass.
- DQ: exact Gold/Silver passthrough and scope reconciliation pass.
- Statistical: 64 bounded year/prefix batches, exact keys/values/status/lineage,
  row counts và guards `prediction_ready=false`,
  `is_safe_for_public_serving=false` pass.
- 39/39 recorded Silver/Gold heads giữ nguyên.
- Focused runner unit tests: 16/16 pass.

## Legacy differences

- Core/trend: 0 sai lệch KPI, observed denominator hoặc rates. 16 rows
  `n_retained_ineligible_code` đổi từ legacy về 0 đúng semantics 0.3.0.
- Maternal: 0 sai lệch factor/eligibility/outcome; 16 rows retained education
  value đổi về 0.
- DQ: 372 Silver rows chung không đổi giá trị. Tăng 248 rows là 4 run 0.3.0
  mới (31 metric/run). 12 Gold metric changes đều là
  `education_retained_ineligible_pct`, từ 0.14–0.24% về 0%.
- Statistical: mọi rows/outcomes/observed denominators/status counts bằng legacy;
  chỉ 30.398 `not_reported` education values chuyển thành NULL.

## Evidence và blockers

- Evidence: `backups/phase6c2-{core-030-02,maternal-030,dq-030,stat-030}/`.
- Preservation: `backups/phase6c2-preservation.json`.
- Attempt `gold_test_marts_2021_2024_030_01` giữ nguyên: build/acceptance pass,
  nhưng manifest dừng do runner chọn nhầm `mart_birth_trend` cho KPI rows.
  Runner đã được sửa; candidate mới `...030_02` pass.
- Statistical record-level legacy join vượt 512 MB; không retry. Exact acceptance
  64-batch đã cover record-level; comparison aggregate được lưu
  `stat-030/comparison-memory-limit.txt`.
- Không publication, approval, export, extension hoặc Phase 3G.

Phase 6C.3 đã sẵn sàng về kỹ thuật; còn cần scope/approval M2/M4/M6 và kế hoạch
release trước khi activation.
