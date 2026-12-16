# Phase 3G - Kết quả BMI và weight gain

**Trạng thái:** `candidate_validated_not_published`, 16/12/2026.

## Candidate

| Product | Rows | Snapshot |
|---|---:|---:|
| `gold_test_anthropometry_2021_2024_030_01.int_maternal_anthropometry_partial` | 2.752 | 7053634749443784742 |
| `gold_test_anthropometry_2021_2024_030_01.mart_maternal_anthropometry_outcome` | 172 | 7105698562984080581 |

Inputs: Foundation fact `1590019405525355981`, `silver_030.maternal_factor` `4795441758377343740`, `silver_030.ref__nchs_code` `4587950446424666102`, core KPI `6650065257414936580`.

## Source evidence

- `BMI_R`: 6 valid categories, từ underweight `<18.5` đến obesity III `>=40.0`.
- `WTGAIN_REC`: 5 valid categories, `<11` đến `41–98` pounds; đây là mức tuyệt đối, không phải guideline adherence.
- Cả hai mapping hiệu lực 2016–2025, `verified_against='UG2021'`; mã `9` là unknown và không đi vào category eligible.
- 2021–2024 chỉ quan sát `valid`, `unknown`, `not_reported`; mọi missing value là NULL. Không có retained ineligible value.

Trong cohort US all, BMI eligible lần lượt 3.590.966 / 3.592.141 / 3.513.886 / 3.540.639; weight gain eligible 3.563.607 / 3.564.542 / 3.493.557 / 3.520.518.

## Acceptance

- dbt build/schema tests: `PASS=79`, `WARN=0`, `ERROR=0`.
- Exact source reconciliation theo 16 hash buckets × 4 năm đạt; final roll-up đạt.
- Đối chiếu mỗi factor với core KPI theo năm/cohort: `0` mismatch cho births, PTB/LBW numerators và observed denominators.
- Overwrite refusal đạt; 46/46 Silver/Gold heads trước đó giữ nguyên.
- Profiling suppression D-08: 0/172 dòng có births, PTB, non-PTB, LBW hoặc non-LBW trong 1–9; không apply suppression.

Build evidence: `backups/phase3g-anthropometry-030/`. Read-only revalidation evidence (77/77 tests, full suppression profile và snapshot trước/sau không đổi): `backups/phase3g-anthropometry-030-validation/`. Candidate không publish, export hoặc activate serving.
