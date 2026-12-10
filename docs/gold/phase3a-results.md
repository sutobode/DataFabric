# Phase 3A — Kết quả core analytical marts

## Trạng thái và phạm vi

**Hai marts đã qua acceptance kỹ thuật, chưa publish** trong `lakehouse.gold_test_marts_2021_2024_01`. Publication ID của marts là `gold_test_marts_2021_2024_01`; nguồn là Foundation đã validated `gold_test_history_2021_2024_01`. Không rebuild/chỉnh sửa Foundation hoặc đọc Bronze/Silver.

Contract sử dụng: [phase3a-contract.md](phase3a-contract.md), KPI **`exploratory_0.1.0`**. Cohorts là lựa chọn thử nghiệm chưa được M4 phê duyệt, không phải tuyên bố định nghĩa chính thức của CDC.

| Model | Grain | Rows thực |
|---|---|---:|
| `mart_ptb_lbw_rate` | publication × năm × cohort × total/education category | **132** (33/năm) |
| `mart_birth_trend` | publication × năm × cohort × tháng | **144** (36/năm) |

132 annual rows gồm ba cohort, mỗi cohort/năm có một total và các education categories lấy từ Foundation; raw code trong nhóm ineligible được gộp theo status, không coi là trình độ học vấn. Monthly spine lấy đúng members từ month dimension.

## KPI thật — US exploratory (`in_us_total`)

Rates trong bảng chỉ làm tròn để trình bày; marts lưu DOUBLE chưa round. Numerator/denominator/missing counts được lưu độc lập.

| Năm | Cohort births | PTB numerator / known GA | Missing GA | PTB % | LBW numerator / known BW | Missing BW | LBW % |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2021 | 3.669.928 | 384.457 / 3.666.802 | 3.126 | **10,48** | 312.364 / 3.666.505 | 3.423 | **8,52** |
| 2022 | 3.676.029 | 381.231 / 3.673.224 | 2.805 | **10,38** | 315.904 / 3.672.945 | 3.084 | **8,60** |
| 2023 | 3.605.081 | 374.643 / 3.602.293 | 2.788 | **10,40** | 308.943 / 3.602.070 | 3.011 | **8,58** |
| 2024 | 3.638.436 | 377.948 / 3.633.827 | 4.609 | **10,40** | 309.617 / 3.635.330 | 3.106 | **8,52** |

### Các biến thể cùng version (không cộng giữa cohorts)

| Năm | US resident births | PTB % | LBW % | US singleton births | PTB % | LBW % |
|---|---:|---:|---:|---:|---:|---:|
| 2021 | 3.664.292 | 10,49 | 8,52 | 3.552.604 | 8,75 | 6,92 |
| 2022 | 3.667.758 | 10,38 | 8,60 | 3.558.362 | 8,66 | 7,01 |
| 2023 | 3.596.017 | 10,41 | 8,58 | 3.491.735 | 8,70 | 7,00 |
| 2024 | 3.628.934 | 10,41 | 8,52 | 3.526.370 | 8,75 | 6,99 |

Resident = `in_us_total AND in_cohort_resident`; singleton = `in_us_total AND is_singleton`. Không thêm các điều kiện vào cohort nền ngoài những gì contract ghi. Không tự loại imputed flags, không weighted-rate hoặc recompute outcomes từ GA/BW.

## Missingness, structural zero và suppression

US exploratory education groups:

| Năm | Eligible valid births | Unknown births | Not-reported births | Retained code trong not-reported |
|---|---:|---:|---:|---:|
| 2021 | 3.607.726 | 56.608 | 5.594 | 5.206 |
| 2022 | 3.606.559 | 61.235 | 8.235 | 7.781 |
| 2023 | 3.531.622 | 64.458 | 9.001 | 8.432 |
| 2024 | 3.560.095 | 68.907 | 9.434 | 8.852 |

Retained codes chỉ được đếm trong `n_retained_ineligible_code`, không biến thành eligible education. Rates ở nhóm missing/ineligible mô tả outcome của nhóm thiếu exposure, không diễn giải như một mức học vấn. Source imputation vẫn được hỗ trợ riêng; fixture có ca education imputed để kiểm đường xử lý này.

- Annual mart có **1 structural-zero cell/năm**; trend thực có **0** structural-zero cells. Zero do spine/cohort không được coi là privacy suppression.
- Cả **276 rows** có `is_safe_for_public_serving=FALSE`, `cohort_approval_status=OPEN_M4`, `suppression_policy_status=OPEN_M4_M6`.
- `suppression_threshold` và `is_suppressed` **đều NULL**. Không dùng macro threshold mặc định 10, không che hoặc sửa count. `lakehouse.gold` vẫn trống, không có serving views/publication pointer.

## Tests và acceptance

- **56/56 dbt schema tests đạt**, hai models thành công; physical column names/types khớp YAML.
- Exact reconciliation trực tiếp với pinned fact cho **mọi năm × cohort × grain** (annual total, education, month); counts khớp tuyệt đối, kể cả missing outcomes và education states.
- Bidirectional EXCEPT kiểm annual category spine và year/month coverage; PK uniqueness/not-null kiểm không nhân bản cells.
- Sum các monthly numerators/denominators = annual totals; sum education counts = annual totals. Rate được kiểm lại từ counts, không AVG(rate).
- Metadata/publication/snapshot IDs, count/rate invariants và trạng thái không đủ điều kiện serving đều đạt.
- Fixture bốn năm: **72 annual / 36 trend rows**, full acceptance đạt. Hand-calculated expectations bắt territory exclusion, foreign resident, singleton/NULL flags, missing outcomes, all-missing denominator, structural-zero month, zero numerator/positive denominator, eligible/imputed/retained-not-reported codes và roll-up không trọng số sai.
- Sai foundation publication hoặc snapshot metadata bị acceptance từ chối. Thử ghi lại mart hiện hữu bị từ chối; snapshot trend không đổi. Candidate partial phải dùng namespace mới, không retry ghi tự động.
- Unit evidence gate **3/3 đạt**: từ chối evidence failed/unvalidated/published, incomplete years/counts hoặc thiếu snapshot. Ruff lint/format và whitespace checks đạt. SQLFluff chưa có trên host; không tuyên bố SQL lint pass.

## Snapshot lineage

Runner kiểm Foundation acceptance evidence có state validated/unpublished, đủ bốn năm, count 14.681.046, rồi đối chiếu live refs và required fields/types **trước khi build**. Toàn bộ query nguồn pin vào các IDs sau:

| Foundation input | Snapshot ID |
|---|---:|
| `fact_birth_outcome` | **804635036927490179** |
| `dim_birth_month` | **5382557955535977871** |
| `dim_mother_education` | **5602034750738763806** |

Cả ba refs/schema fingerprints vẫn giống hệt sau acceptance. Không cập nhật dòng hoặc snapshot Foundation. Source publication ID được giữ trong mỗi row mart, tách khỏi mart publication ID.

SHA-256 của **file evidence Foundation** (không phải TAR): `464f0e345f85f427c27c126eec08411b7065fc9d224684c19cf6a0a6898aacc8`.

Output snapshot IDs quan sát sau nghiệm thu:
- `mart_ptb_lbw_rate`: **9065534424054956328**.
- `mart_birth_trend`: **1577082761990391575**.

## Hiệu năng và cách ghi

- Bốn năm × hai models = **8 write queries**, CTAS năm đầu và INSERT các năm tiếp theo trong candidate vừa tạo; không append vào candidate cũ. Không cần 64 hash batches của fact: query chỉ aggregate các cột nhẹ theo **một năm**, nhóm nhỏ, không full-data JOIN.
- Toàn dbt build + schema tests: **23,247 s**. Preflight: **8,147 s**. Exact acceptance: **22,126 s**. Parse: 7,444 s; overwrite-refusal test: 8,007 s.
- Write query elapsed: **0,535–1,970 s**, tổng **9,910 s**.
- Peak user query memory lớn nhất trong tám writes: **24.732.208 B ≈ 23,6 MiB**; không đổi trần 512 MB/query hoặc JVM/container RAM.
- Physical input tám writes: **106.403.845 B ≈ 101,5 MiB** (chỉ các cột cần, không tính scans acceptance).
- Đây là số đo một lượt chạy, cache không reset; không phải benchmark thống kê hoặc RSS container.

## Files, evidence và cách chạy

Models/schema: `transform/dbt/models/gold/marts/`. Macros: `gold_marts.sql`, `gold_mart_fixture.sql`, `gold_mart_acceptance.sql`. Runner: `transform/jobs/gold_marts.py`. Unit tests: `tests/unit/test_gold_mart_evidence.py`. Foundation models/runner không bị sửa.

Evidence host dưới `C:\Users\Asus\AppData\Local\Temp\opencode\`:
- `gold_marts_fixture_01\`: fixture/negative tests.
- `gold_marts_2021_2024_01\`: `inputs.json` validated/not published, inputs/schema fingerprints, working code, KPI counts/rates, dbt results và `03_build/query-stats.json` đủ 8 writes.

Lệnh mẫu chỉ dùng **namespace và evidence directory mới**, Foundation evidence path phải tồn tại trong mount:

```powershell
docker compose run --rm --no-deps -v 'C:\DataFabricPackages\gold-evidence:/evidence' --entrypoint python airflow -m transform.jobs.gold_marts --mode foundation --schema gold_test_marts_new --evidence-dir /evidence/marts_new --foundation-evidence /evidence/foundation-validated/inputs.json --code-commit <git-head-40-ky-tu>
```

## OPEN và readiness

Không còn blocker kỹ thuật cho hai marts exploratory. Có thể tiếp tục marts Phase 3 trên Foundation đã pin. **Chưa sẵn sàng public serving**: M4 phải duyệt cohort/KPI/filters, diễn giải ineligible groups; M4/M6 phải chốt threshold/complementary suppression/structural zero. Publication và lưu evidence bền vững là bước riêng, chưa được kích hoạt. Không biến kết quả tests thành business approval.
