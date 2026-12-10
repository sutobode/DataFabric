# Phase 5 — OLAP & benchmarking methodology (suite 1.0.0)

Mục tiêu: chứng minh khả năng truy vấn warehouse và giá trị của precomputed marts bằng **kết quả tương đương và số đo thực**, không thêm publication, mô hình thống kê hoặc dashboard. Tất cả cohorts vẫn exploratory; approvals M4/M5/M6 không đổi.

## 1. Phạm vi thí nghiệm hữu hạn

| Case | OLAP / câu hỏi | Các variants tương đương |
|---|---|---|
| `annual_rollup` | Roll-up tháng → năm 2021–2024, US exploratory | Foundation GROUP BY năm; SUM counts từ month mart; yearly-total rows của annual mart |
| `education_slice` | Slice năm 2024 và US resident; drill-down học vấn/status | Foundation aggregate + small dimension spine; annual education mart |
| `age_dice` | Dice 2024 × US singleton × exact age codes 30/40 × valid/imputed | Foundation GROUP BY age/status; maternal mart, chỉ observed cells (`n_births>0`) |

Không tạo age bins hoặc clinical thresholds. B2 giữ cả zero/ineligible groups: retained raw code không thành valid education level. B3 chủ ý bỏ structural-zero cells ở cả hai đường để khớp GROUP BY observed strata; không gọi chúng là missing data.

Hai query minh họa rẻ, chạy một lần và **không dùng để tuyên bố performance improvement**:
- `monthly_drilldown.sql`: tháng 2024 của một cohort, count/denominator/missingness/policy fields.
- `dq_context.sql`: Gold completeness ở cùng US scope, không trộn Silver historical runs hoặc whole-source denominators.

SQL templates ở `transform/sql/benchmarks/`; runner `transform/jobs/gold_benchmark.py` render immutable relations/snapshot IDs và publication filters từ Phase 4A. Không có DBT build, DDL/DML hoặc data mutation.

## 2. Semantics trước tốc độ

- PTB = COUNT_IF(is_preterm) / COUNT(is_preterm); LBW tương tự. Missing = births trừ known.
- Monthly roll-up dùng SUM numerator / SUM denominator; **không AVG rates**. Không cộng total với strata, nhiều factors hoặc các cohort chồng lấn.
- Denominator 0 → NULL; numerator 0 với denominator dương → 0. Structural zero = không có birth records trong cell, không đồng nghĩa no event hoặc suppressed.
- Numerators/denominators, keys, NULL và boolean so **exact**; rates DOUBLE sai số tuyệt đối tối đa 1e-10. Không cho tolerance làm lệch count. Kiểm unique output grain, không chỉ so tổng row count/hash.
- Warm-up là correctness query của từng variant; mọi kết quả đo sau đó cũng phải khớp baseline. Mismatch/OOM/timeout dừng suite, không retry query đắt.

## 3. Measurement protocol

Mặc định **1 warm-up/variant + 3 measured repeats**; 3 cases/7 variants → **28 benchmark queries**, cộng 2 demos và metadata/environment checks. Giới hạn CLI repeats 1–5. Thứ tự variants xoay vòng theo trial để giảm thiên lệch do luôn chạy Foundation trước; không chạy song song.

- Không flush cache hoặc restart services: correctness/warm-ups đã làm nóng cache; không gọi lượt đầu là cold-cache benchmark.
- Record từng query ID, result rows, SQL/hash, snapshot/publication, client elapsed (submit→consume result), Trino elapsed/execution/CPU, peak user memory, physical read bytes/rows và processed rows **khi API trả về**. Không thay metric thiếu bằng estimates/0.
- Trino queryStats là số đo, không phải EXPLAIN cost estimates. Client elapsed khác server execution/CPU; CPU có thể lớn hơn wall time do nhiều workers/drivers.
- Summary median/min/max với n thực tế; chỉ diễn giải tỷ số median quan sát, không p-value/statistical significance hoặc SLA.
- Environment gồm Trino version/nodes, observed query-memory session, request session settings, host Python/platform/logical CPUs và declared Trino config hashes/content. Host CPU count không phải CPU quota container; repo config không thay runtime telemetry.

## 4. Snapshot và safety

Chỉ đọc frozen release `gold_release_2021_2024_r1`, manifest SHA-256:
`72ceeb5b36eacc43fc0152772561fa18f1d812502c28c97f27fe01c870f2f599`.

Reuse `validation-01.json` PASS và exact IDs; **không lặp audit 107 evidence artifacts**. Sáu tables dùng: Foundation fact/education dimension, annual/trend/maternal/DQ marts. Kiểm heads trước/sau; mọi SQL data query có `FOR VERSION AS OF` và đúng publication ID. Không dùng statistical microdata product cho benchmark.

Giới hạn mặc định 60 giây/query, task_concurrency=2, trần RAM Trino 512 MB không đổi. SQL guard chỉ chấp nhận SELECT/WITH và SHOW SESSION read-only, từ chối DDL/DML/multiple statements. Result tối đa 1.000 aggregate rows để tránh nhầm microdata extraction.

Khi timeout/OOM, dừng và cố hủy **chính query ID vừa submit** bằng Trino HTTP query-cancellation endpoint. HTTP DELETE ở đây là cancel read query, **không phải DELETE SQL**, không xóa table/data/snapshot. Server execution deadline cũng được đặt. Không tăng RAM, restart hay tác động project khác.

Không overwrite result directory; ghi kết quả riêng dưới Git-ignored `backups/gold-benchmarks/`. Frozen manifest/evidence Phase 4A không thay đổi. Mọi `is_safe_for_public_serving` vẫn FALSE, suppression NULL vẫn chưa được đánh giá, không tự chọn threshold.

## 5. Reproduce trên PowerShell

Từ repo root, chọn output directory mới:

```powershell
python -m unittest tests.unit.test_gold_benchmark -v
python -m transform.jobs.gold_benchmark --output-dir backups/gold-benchmarks/phase5_run_01 --repeats 3 --timeout-seconds 60
```

Runner lưu SQL đã render và `results.json` gồm raw trials, summary, correctness, demos, environment, code/SQL hashes, source IDs, lỗi và danh sách `not_performed` nếu dừng sớm. Không chạy lại suite nếu không có thay đổi/failure/hypothesis mới cần kiểm chứng.

## 6. Giới hạn phân tích

Pre-aggregation chỉ so khi cùng cohort/grain/eligibility; Foundation linh hoạt hơn với dimensions chưa materialize. Tốc độ SELECT chưa bao gồm chi phí xây, lưu, bảo trì hoặc refresh marts. B3 là associations mô tả, không causal/clinical risk.

Không thực hiện: cold-cache reset, concurrency/load test, nhiều máy/cấu hình RAM, throughput SLA, compression/partition rewrite, inference/prediction hoặc Phase 4B. Host load không được cô lập; 3 repeats chỉ cho biến thiên quan sát trên máy hiện tại.
