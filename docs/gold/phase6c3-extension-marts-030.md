# Phase 6C.3 - Natality Gold Extension Marts trên Silver 0.3.0

**Trạng thái:** `candidate_validated_not_published`, 16/12/2026.

## Candidates

| Product | Namespace | Rows | Snapshot |
|---|---|---:|---:|
| `int_extended_factor_partial` | `gold_test_phase3e_2021_2024_030_01` | 32.576 | 6902526050006922568 |
| `mart_extended_factor_outcome` | cùng namespace | 2.341 | 5857403600838053299 |
| `mart_infant_factor_outcome` | `gold_test_infant_2021_2024_030_02` | 96 | 8811480541724303150 |
| `int_cross_tab_partial` | `gold_test_crosstab_2021_2024_030_01` | 18.264 | 6657304349655279263 |
| `mart_factor_cross_tab` | cùng namespace | 1.372 | 8830469233030689596 |
| `mart_birth_weight_outcome` | `gold_test_outcomes_2021_2024_030_01` | 156 | 5147535669944620109 |

Inputs: Foundation 0.3.0 snapshot `1590019405525355981`, Silver maternal
`4795441758377343740`, core KPI `6650065257414936580`, core trend
`7096396949359525120`. All profiles use `silver_030` and dbt `--threads 1`.

## Validation

- 3E: 64/64 tests, exact 16-bucket/year acceptance; 2.341 business-key rows.
- 3F: 38/38 tests, exact acceptance; 96 rows.
- 3H: 96/96 tests, exact 64-bucket/year acceptance; 1.372 rows.
- 3I: 25/25 tests, exact annual/monthly reconciliation; 156 rows.
- 46/46 recorded Silver/Gold heads giữ nguyên.
- Fully qualified lineage checks pass; candidates remain unpublished and
  public-serving ineligible.

## Legacy differences

Comparison dùng business keys, không dùng publication ID.

- 3E: 0 semantic/measure mismatch ngoài retained-value. 134 cells giảm
  `n_retained_ineligible_value` về 0; `not_reported` counts không đổi.
- 3F: 0 semantic/measure mismatch. Không có correction 0.3.0 cho infant sex/
  plurality.
- 3H: 0 semantic/measure mismatch. 228 right-side retained-value cells giảm
  về 0 ở smoking, diabetes và prior PTB; infant sex/plurality unchanged.
- 3I: 0 measure mismatch. Birth-weight flags không phụ thuộc maternal
  `not_reported` correction.

## Suppression profiling

Không apply/approve suppression:

| Product | Rows | `n_births < 10` |
|---|---:|---:|
| 3E | 2.341 | 331 |
| 3F | 96 | 0 |
| 3H | 1.372 | 229 |
| 3I | 156 | 0 |

Chi tiết eligible/ineligible, outcome, pair và birth-weight counters nằm trong
`comparison.json` của từng evidence directory.

## Evidence và blockers

- Evidence:
  `backups/phase6c3-phase3e-030/`,
  `phase6c3-phase3f-030-02/`,
  `phase6c3-phase3h-030/`,
  `phase6c3-phase3i-030/`.
- Preservation: `backups/phase6c3-preservation.json`.
- Attempt 3F `gold_test_infant_2021_2024_030_01` giữ nguyên: build và exact
  acceptance pass nhưng reconciliation dùng legacy core snapshot đã hết
  time-travel. Runner đã sửa để dùng core 0.3.0; fresh candidate
  `...030_02` pass.
- Không export, publication, approval, new factor, Phase 3G hoặc multisource.

Phase 3G đã có Silver recodes và Foundation 0.3.0; kỹ thuật sẵn sàng để M4
chốt semantics/eligibility trước build. Chưa triển khai Phase 3G.
