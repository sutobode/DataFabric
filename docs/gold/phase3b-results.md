# Phase 3B — Kết quả maternal descriptive mart

## Trạng thái và coverage

**Đã build/accept subset hợp lệ, chưa publish**: `lakehouse.gold_test_maternal_2021_2024_01.mart_maternal_risk`, **792 rows**. Contract: [phase3b-contract.md](phase3b-contract.md).

Chỉ hai factors đã xác minh trên schema Gold thực:
- `mother_age_years` + `mother_age_status`; tuổi theo giá trị/mã nguồn, không age bins mới.
- `mother_education` + `mother_education_status` + `is_education_eligible`.

Không có smoking, diabetes, hypertension/eclampsia, prior preterm birth, BMI, prenatal care hoặc `mother_age_group9` trong fact hiện tại. Không truy Silver để bổ sung và không mở rộng Foundation ngầm. Đây là các yêu cầu **Foundation version/candidate mới**, không phải blocker cho subset tuổi/học vấn đã triển khai.

Grain: publication × năm × cohort × factor × total/factor-value-status. Total lặp cho từng factor; **không cộng giữa factors hoặc các cohorts chồng lấn**. Birth counts không phải unique mother counts. Mọi kết quả là liên hệ mô tả chưa điều chỉnh, không tác động nhân quả, prediction, odds ratio hay kiểm định thống kê.

## Số dòng và eligibility thực

| Năm | Age/status rows | Education/status rows | Tổng rows |
|---|---:|---:|---:|
| 2021 | 165 | 33 | 198 |
| 2022 | 165 | 33 | 198 |
| 2023 | 165 | 33 | 198 |
| 2024 | 165 | 33 | 198 |
| **Tổng** | **660** | **132** | **792** |

Các members được lấy từ snapshot Foundation và đối soát hai chiều, không giả định trước số nhóm. Có 1 structural-zero age cell ở 2022 và 1 structural-zero education cell mỗi năm; không tự che hoặc loại các cells này.

US exploratory (`in_us_total`), mỗi factor có cùng cohort births/outcome totals:

| Năm | Cohort births | Age eligible | Age source-imputed (nằm trong eligible) | Education eligible | Education ineligible | Ineligible education còn raw value |
|---|---:|---:|---:|---:|---:|---:|
| 2021 | 3.669.928 | 3.669.928 | 491 | 3.607.726 | 62.202 | 5.206 |
| 2022 | 3.676.029 | 3.676.029 | 518 | 3.606.559 | 69.470 | 7.781 |
| 2023 | 3.605.081 | 3.605.081 | 602 | 3.531.622 | 73.459 | 8.432 |
| 2024 | 3.638.436 | 3.638.436 | 703 | 3.560.095 | 78.341 | 8.852 |

Age imputed ở bảng này là **US cohort**, khác profile toàn Foundation trong contract (có territories). Không gộp imputed thành valid. Retained ineligible education codes không trở thành eligible levels; được đếm riêng. Source values/statuses ở Foundation không thay đổi.

## Ví dụ KPI thực (không phải ngưỡng/nhóm tuổi mới)

Các ô dưới là **giá trị nguồn riêng lẻ**, `factor_status='valid'`, cohort `us_all_exploratory_v1`. Chọn 30/40 để minh họa truy vấn, không định nghĩa nhóm “risk cao/thấp”. Với mã tuổi 12/50 phải giữ nghĩa ≤12/≥50 của nguồn; không diễn giải hai mã biên như tuổi chính xác.

| Năm | Age code 30 births | PTB % | LBW % | Age code 40 births | PTB % | LBW % |
|---|---:|---:|---:|---:|---:|---:|
| 2021 | 240.115 | 9,86 | 7,80 | 50.499 | 13,67 | 10,24 |
| 2022 | 235.428 | 9,81 | 7,91 | 53.022 | 13,43 | 10,36 |
| 2023 | 228.338 | 9,82 | 7,86 | 53.653 | 13,61 | 10,35 |
| 2024 | 229.959 | 9,90 | 7,86 | 54.791 | 13,25 | 10,03 |

Ví dụ 2024 age code 30: PTB **22.749/229.714**, LBW **18.050/229.765**; denominator khác birth count vì outcome missing. Không dùng birth count làm denominator mặc định.

Giữ mã học vấn nguồn, không tạo category mapping mới:

| Năm | Education code 3 births | PTB % | LBW % | Education code 6 births | PTB % | LBW % |
|---|---:|---:|---:|---:|---:|---:|
| 2021 | 945.616 | 11,56 | 9,85 | 794.709 | 8,69 | 6,72 |
| 2022 | 957.696 | 11,39 | 9,91 | 796.249 | 8,67 | 6,85 |
| 2023 | 953.118 | 11,42 | 9,90 | 789.400 | 8,67 | 6,85 |
| 2024 | 964.549 | 11,46 | 9,86 | 805.707 | 8,69 | 6,79 |

Rates chỉ round ở báo cáo; bảng lưu DOUBLE và numerator/known-denominator/missing counts. So sánh thô này không kiểm soát confounding hoặc chứng minh lợi ích/tác hại của tuổi/học vấn. Hai cohort resident/singleton cũng đã tính và kiểm chứng với đúng định nghĩa Phase 3A, không additive.

## Kiểm thử và acceptance

- **31/31 dbt schema tests** và physical schema check đạt trên mart thật; count/rate/status/serving invariants, PK và not-null đạt.
- Exact reconciliation trực tiếp với pinned Foundation cho từng **năm × cohort × factor × grain**, cả total và value/status categories. Test projection độc lập theo từng factor, không dùng UNNEST của model để làm expected.
- Bidirectional category coverage, completeness, missingness, factor eligibility và sum strata → total đều đạt; rates từ tổng numerator/denominator, không AVG(rate).
- Fixture maternal **240 rows**, 31 tests + full acceptance đạt: đủ bảy status states, boundary source codes 12/50, source-imputed, retained value/not_reported, NULL denominator, zero numerator, structural zero và cohort filters.
- Sai publication/snapshot metadata bị chặn. Thử ghi lại table hiện hữu bị từ chối, snapshot không đổi.
- Regression fixture Phase 3A trong namespace mới: **56/56 tests**, 72 annual + 36 trend rows, full acceptance đạt. Không chạy build vào candidate Phase 3A thật.
- Unit evidence/feature-gate tests **4/4**: thiếu age fields hoặc sai type không được tự suy đoán/bổ sung; core profile không bị thay đổi; unsupported mart set bị từ chối. Ruff lint/format/whitespace đạt. SQLFluff chưa có trên host, không báo SQL lint pass.

## Snapshot lineage và preservation

Source publication `gold_test_history_2021_2024_01`, snapshot set vẫn là:
- Fact **804635036927490179**.
- Month dimension **5382557955535977871**.
- Education dimension **5602034750738763806**.

Runner đối chiếu acceptance evidence, live refs và required fields/types trước build, đọc time travel, kiểm refs/schema fingerprints sau acceptance. Không có Foundation write/rebuild.

Output publication `gold_test_maternal_2021_2024_01`, mart snapshot **3066056493354283186**. Hai Phase 3A snapshots xác nhận vẫn nguyên: annual **9065534424054956328**, trend **1577082761990391575**. `lakehouse.gold` vẫn trống; không publication pointer/view mới.

## Hiệu năng

Một query ghi mỗi năm, bốn write queries FINISHED. Aggregate factors/cohorts theo năm, chỉ đọc các cột cần; không JOIN fact-to-fact, không cần 64 batches của Foundation.

- Build + schema tests: **68,723 s**.
- Exact acceptance: **56,196 s**; preflight: **8,190 s**.
- Write query elapsed: **9,65–19,15 s**, tổng **57,04 s**.
- Peak user query memory lớn nhất **81.765.464 B ≈ 78,0 MiB**, dưới giới hạn 512 MB/query, không tăng RAM.
- Physical input bốn writes: **73.231.130 B ≈ 69,8 MiB**, chưa tính scans kiểm chứng.
- Số đo một lượt chạy, cache không reset; không phải benchmark thống kê hoặc RSS container.

## Files, vận hành và OPEN

Model/schema mới: `transform/dbt/models/gold/marts/mart_maternal_risk.sql`, `maternal_schema.yml`; macro mới `gold_mart_maternal.sql`. Runner `gold_marts.py` thêm **`--mart-set maternal`**, dùng lại evidence gate, source pinning, create-only materialization, cohort/rate/serving utilities. Default `--mart-set core` giữ luồng Phase 3A. Không sửa Foundation models/contract để thêm fields.

Evidence host tại `C:\Users\Asus\AppData\Local\Temp\opencode\gold_maternal_2021_2024_01\`, fixtures ở `gold_maternal_fixture_01\` và `gold_core_regression_3b_01\`. `inputs.json` trạng thái `candidate_validated_not_published`, lưu input snapshots/schema, working code, KPI totals và timings; dbt artifacts/query stats nằm trong các thư mục bước. Giữ evidence tạm cho phát triển, chuyển sang lưu bền vững trước publication.

Lệnh mẫu chỉ cho **namespace/evidence directory mới**:

```powershell
docker compose run --rm --no-deps -v 'C:\DataFabricPackages\gold-evidence:/evidence' --entrypoint python airflow -m transform.jobs.gold_marts --mode foundation --mart-set maternal --schema gold_test_maternal_new --evidence-dir /evidence/maternal_new --foundation-evidence /evidence/foundation-validated/inputs.json --code-commit <git-head-40-ky-tu>
```

**Không còn blocker kỹ thuật cho subset tuổi/học vấn.** Smoking/diabetes/hypertension/prior PTB cần Foundation version mới có value/status/lineage và evidence được kiểm trước khi thêm factors. M4 chốt cohort/grouping/diễn giải missing/imputed; M5 chốt design và timing trước inference/prediction; M6 cùng M4 chốt suppression/serving. Toàn bộ **792 rows** hiện safe public serving FALSE, suppression threshold/state NULL, approvals OPEN. Không tự publish hoặc biến descriptive associations thành clinical risk claims.
