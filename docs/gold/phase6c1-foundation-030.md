# Phase 6C.1 - Natality Gold Foundation trên Silver 0.3.0

**Trạng thái:** `candidate_validated_not_published`, 15/12/2026.

## Candidate

Namespace: `lakehouse.gold_test_history_2021_2024_030_01`

| Bảng | Dòng | Snapshot |
|---|---:|---:|
| `dim_birth_month` | 48 | 1421173356593365936 |
| `dim_mother_education` | 40 | 5957309343372939743 |
| `fact_birth_outcome` | 14.681.046 | 1590019405525355981 |

Input: `lakehouse.silver_030`, package SHA-256
`994c4d95def5a02ab62a30d6c688e537b058685ba0bd7546e2601a7eb1931850`,
snapshots birth/maternal/ref `9115536262653787839`,
`4795441758377343740`, `4587950446424666102`.

## Acceptance

- Runner hiện có chạy với `--silver-namespace silver_030`, profile 0.3.0 và
  dbt `--threads 1`.
- 3/3 model build thành công; 48/48 schema tests pass.
- Exact preflight và Gold acceptance pass: counts, keys, joins, dimension
  coverage, outcomes, NULL propagation, eligibility, fully qualified lineage,
  contract và pinned snapshots.
- Lần chạy lại `dim_birth_month` bị từ chối vì candidate đã tồn tại; snapshot
  không đổi.
- 20 heads Silver/Gold đã biết được kiểm tra và giữ nguyên.

## So sánh với Foundation legacy

| Năm | Rows | PTB / observed GA | LBW / observed BW | VLBW | ELBW |
|---|---:|---:|---:|---:|---:|
| 2021 | 3.693.386 | 387.247 / 3.690.210 | 314.787 / 3.689.910 | 50.944 | 23.299 |
| 2022 | 3.699.040 | 383.931 / 3.696.193 | 318.204 / 3.695.911 | 50.278 | 23.144 |
| 2023 | 3.627.522 | 377.409 / 3.624.707 | 311.354 / 3.624.498 | 49.276 | 22.787 |
| 2024 | 3.661.098 | 380.592 / 3.656.454 | 312.006 / 3.657.983 | 48.533 | 22.539 |

Các count cohort (`in_us_total`, occurrence, resident, singleton) và mọi
outcome/denominator đều bằng legacy. Phân phối status education không đổi.
Khác biệt duy nhất đã dự kiến: `not_reported` còn value ở legacy
5.240/7.802/8.473/8.883 dòng theo năm 2021–2024; candidate 0.3.0 có 0 dòng
ineligible-with-value. Không phát hiện khác biệt ngoài sửa semantics đã ghi.

## Evidence và bước tiếp

- Evidence: `backups/phase6c1-foundation-030/`
- Manifest: `inputs.json`; comparison/head preservation:
  `comparison.json`; dbt results: `03_build_normal/target/run_results.json`.
- Candidate chưa publish, không sửa frozen release hoặc export.
- Phase 6C.2 có thể dùng candidate này để rebuild/revalidate các core marts
  theo Silver 0.3.0; chưa triển khai marts, extensions, multisource hoặc Phase 3G.
