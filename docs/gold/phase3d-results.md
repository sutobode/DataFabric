# Phase 3D — Statistical analysis data product: kết quả

## Trạng thái và lựa chọn lưu trữ

**Validated, unpublished:** `lakehouse.gold_test_stat_2021_2024_01.stat_birth_analysis`.

Contract **`birth_analysis_0.1.0`**; một birth record / Foundation publication / năm / record_key. Product có **36 columns**: 24 fields nguồn đã xác minh, 9 lineage/readiness fields, 3 exposure-eligibility/label-observed flags. Handoff và dictionary: [Member 5](phase3d-member5-handoff.md). Consumer aggregate guide: [Member 6](member6-consumer-guide.md).

Materialized subset thay pinned view vì retention của source snapshots chưa được cam kết cho cả vòng đời modelling. Không duplicate toàn bộ Foundation, không có raw GA weeks/BW grams, split labels, hospital/date/person IDs giả hoặc features chưa có. Không impute, complete-case drop, deduplicate hoặc nhân records theo cohort. Table không phải ML-ready.

## Coverage thực tế (US + territories, không lọc cohort)

| Năm | Records | PTB observed | PTB missing | LBW observed | LBW missing | Education eligible |
|---|---:|---:|---:|---:|---:|---:|
| 2021 | 3.693.386 | 3.690.210 | 3.176 | 3.689.910 | 3.476 | 3.630.882 |
| 2022 | 3.699.040 | 3.696.193 | 2.847 | 3.695.911 | 3.129 | 3.629.347 |
| 2023 | 3.627.522 | 3.624.707 | 2.815 | 3.624.498 | 3.024 | 3.553.890 |
| 2024 | 3.661.098 | 3.656.454 | 4.644 | 3.657.983 | 3.115 | 3.582.535 |
| **Tổng** | **14.681.046** | **14.667.564** | **13.482** | **14.668.302** | **12.744** | **14.396.654** |

- Age eligible trên toàn bộ 14.681.046 records hiện tại; source-imputed age vẫn giữ **504/538/620/709** rows theo năm, tổng **2.371**.
- Education ineligible **284.392** rows được giữ, gồm **30.398** retained non-null codes không đủ eligibility (5.240/7.802/8.473/8.883 theo năm). Không coi non-null là valid exposure.
- Metadata labels vẫn **prediction_ready=FALSE**, timing `UNVERIFIED_OPEN_M5`, split `OPEN_M5`, safe public serving FALSE trên toàn bộ product. Không tự gán train/validation/test.
- Grain là birth records, không phải mothers/patients; source hashes/keys/duplicate flags không chứng minh patient-level independence.

## Build, tests và fail-closed

Tái sử dụng evidence gate, source snapshot pinning và year × 16 hex-prefix batching: **64 write queries FINISHED**, create-only; không replay partial batches. Một projection scan, không JOIN dữ liệu cá thể. Mỗi batch count khớp cùng Foundation slice.

- **37/37 dbt schema tests** và physical column/type checks đạt.
- Exact source/product key multiplicity qua mọi năm/prefix: đúng một source và một output mỗi composite key; no duplicates/missing/extra records.
- Exact GROUP BY/multiplicity reconciliation của **tất cả 24 source fields** đạt, bao gồm nullable outcomes, statuses, cohort bits, source hashes, quality flag arrays và lineage. Không dùng sampling/checksum thay equality.
- Derived eligibility/label-observed flags, year coverage, candidate/Source publication/snapshot và prediction guards đều đạt.
- Fixture bốn năm **40 rows**, 37 tests + full acceptance đạt: 3 missing PTB/LBW labels mỗi năm, capped ages 12/50, các missing statuses, retained ineligible age/education, singleton NULL và các keys khác nhau dùng cùng source fingerprint.
- Ngắt fixture sau 2024/prefix 3 còn **36/40 rows**: acceptance từ chối, retry ghi bị chặn, snapshot không đổi. Sai source publication/snapshot cũng bị chặn.
- Unit contract/evidence tests **9/9**: chronological proposal, overlap/reversed/future-year rejection, field-role boundaries, required fields và completed-build gate. Ruff lint/format/whitespace checks đạt. Không chạy SQLFluff (host thiếu module trong các pha trước).

### Lỗi read-only acceptance được xử lý

Build và toàn bộ schema tests đã thành công. Lần acceptance đầu qua exact key/value/count checks cả bốn năm nhưng query regex trên **toàn bảng** vượt 512 MB ở Parquet page source. Không có lỗi ghi hoặc dữ liệu partial.

Đã giới hạn query regex cuối theo năm, giữ nguyên điều kiện. Nghiệm thu lại **chỉ đọc** qua `--validate-built-manifest`, yêu cầu:
- Đúng một completed build, đủ models/schema tests pass trong run_results.
- Cùng variables và source input snapshots/schema; candidate đã tồn tại.
- Chỉ parse/preflight/test/acceptance, không run/build/INSERT; ghi evidence mới.
- Candidate snapshot trước/sau giống nhau. Bằng chứng build partial hoặc không rõ bị từ chối; vẫn cần namespace mới để tải lại.

Full acceptance cuối đạt; không rebuild, overwrite hoặc sửa candidate để làm tests pass. Manifest lần thất bại ban đầu được giữ nguyên.

## Source/output lineage và preservation

Source publication **`gold_test_history_2021_2024_01`**, pinned fact snapshot **804635036927490179**. Bundle validation giữ month **5382557955535977871**, education **5602034750738763806**.

Output publication **`gold_test_stat_2021_2024_01`**, snapshot **816210909517844841**. Trước/sau nghiệm thu chỉ đọc, snapshot output không đổi; các inputs/schema fingerprints cũng không đổi.

Các marts cũ giữ snapshots: annual **9065534424054956328**, trend **1577082761990391575**, maternal **3066056493354283186**, DQ **8869597602217907275**. Không đổi Bronze/Silver/Foundation/marts, không tạo publication pointer/serving view; `lakehouse.gold` vẫn trống.

## Performance quan sát

Không thay giới hạn 512 MB/query. Số đo một lượt, cache không reset; không phải benchmark thống kê hoặc RSS container.

| Năm | Batches | Rows ghi | Tổng elapsed write queries | Peak user query memory lớn nhất |
|---|---:|---:|---:|---:|
| 2021 | 16 | 3.693.386 | 74,44 s | 179.545.472 B (~171,2 MiB) |
| 2022 | 16 | 3.699.040 | 67,47 s | 196.830.591 B (~187,7 MiB) |
| 2023 | 16 | 3.627.522 | 64,68 s | 176.441.888 B (~168,3 MiB) |
| 2024 | 16 | 3.661.098 | 66,63 s | 184.946.470 B (~176,4 MiB) |

- Tổng 64 writes **273,22 s**; mỗi write **3,09–5,49 s**.
- Build + schema tests **508,083 s (~8 phút 28 s)**, gồm repeated scans/batch reconciliation.
- Preflight ban đầu **23,754 s**. Acceptance đầu bị memory error **457,624 s**, không tính pass.
- Nghiệm thu chỉ đọc: preflight **14,734 s**, tests **16,003 s**, full acceptance **302,696 s (~5 phút 3 s)**; parse 8,393 s.
- Physical input của writes **8.972.306.794 B (~8,36 GiB)** do đọc lại theo prefix; chưa tính acceptance scans. Đổi I/O lấy bounded memory, không tuyên bố hiệu năng tối ưu tuyệt đối.

## Files, evidence và bước tiếp theo

Thêm `stat_birth_analysis.sql`, `stat_schema.yml`, `gold_mart_stat.sql`, `transform/jobs/stat_contract.py`, tests temporal contract. Runner `gold_marts.py` thêm `--mart-set statistical` và read-only acceptance retry có completed-build proof. Không thực hiện modelling hoặc dashboard.

Evidence host dưới `C:\Users\Asus\AppData\Local\Temp\opencode\`:
- `gold_stat_fixture_01\`: fixture/negative cases.
- `gold_stat_2021_2024_01\`: completed build, 64 query stats, schema tests; manifest giữ lỗi acceptance đầu.
- **`gold_stat_2021_2024_validation_02\inputs.json`**: kết luận hiện hành `candidate_validated_not_published`, coverage từng năm, snapshots trước/sau và liên kết bằng chứng build gốc. Cần lưu bền vững trước publication.

Ví dụ tạo candidate mới (không tái dùng schema/evidence directory):

```powershell
docker compose run --rm --no-deps -v 'C:\DataFabricPackages\gold-evidence:/evidence' --entrypoint python airflow -m transform.jobs.gold_marts --mode foundation --mart-set statistical --schema gold_test_stat_new --evidence-dir /evidence/stat_new --foundation-evidence /evidence/foundation-validated/inputs.json --code-commit <git-head-40-ky-tu>
```

**Sẵn sàng handoff mô tả/association cho M5**, không prediction-ready. M5 cần duyệt index time/feature availability, source-imputation, cohort/missingness/estimand, temporal plan và train-only preprocessing. 2024 đã được EDA, không gọi là blind holdout; 2025 chưa có. M6 chỉ dùng aggregate candidates theo guide, không product cá thể; serving/suppression/publication vẫn OPEN.
