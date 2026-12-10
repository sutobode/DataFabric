# Phase 5 — OLAP & performance: actual results

## Kết luận ngắn

**Ba cases / bảy SQL variants hoàn tất**, mọi warm-up và measured repeat khớp semantics/counts. Precomputed marts giảm lượng đọc và CPU rõ rệt trong các queries đã chọn; observed median client latency thấp hơn khoảng **2,58–4,81 lần**. Không suy ra mức cải thiện chung cho mọi workload, SLA hoặc statistical significance.

Không publish/rollback, không sửa data/snapshots/contracts/approval states. Các use cases là exploratory/descriptive, không causal hoặc clinical risk claims.

## Evidence và experiment scope

- Method: [phase5-olap-benchmark.md](phase5-olap-benchmark.md), suite **1.0.0**.
- Actual successful run: `backups/gold-benchmarks/phase5_run_02/results.json` (**83.841 bytes**), kèm 9 rendered SQL files. Git-ignored, tách khỏi frozen Phase 4A.
- **28 benchmark queries** = 7 correctness/warm-ups + 21 measured executions (3/variant); **2 OLAP demos** chạy một lần, không dùng so performance. `not_performed=[]` cho kế hoạch hữu hạn này.
- Lượt `phase5_run_01` dừng an toàn ở metadata trước data benchmark do lỗi ghép tên `$refs`; sửa và thêm regression test rồi dùng output directory mới. **Không** coi lượt lỗi là cold run hoặc benchmark, không retry failing full-table query.
- Manifest Phase 4A giữ SHA `72ceeb5b36eacc43fc0152772561fa18f1d812502c28c97f27fe01c870f2f599`; không chạy lại broad evidence audit.

Snapshots thực dùng, heads không đổi trước/sau:

| Relation | Snapshot |
|---|---:|
| Foundation `fact_birth_outcome` | 804635036927490179 |
| Foundation `dim_mother_education` | 5602034750738763806 |
| `mart_ptb_lbw_rate` | 9065534424054956328 |
| `mart_birth_trend` | 1577082761990391575 |
| `mart_maternal_risk` | 3066056493354283186 |
| `mart_data_quality` | 8869597602217907275 |

## Environment và cache

Trino **484**, một active coordinator/worker (`df55b705658d`); client Windows/Python, platform reported `Windows-10-10.0.26300-SP0`, **16 host logical CPUs** (không phải container quota). Request session: `task_concurrency=2`, execution deadline 60s. Config files được lưu/hash trong results: query/node memory **512 MB**, JVM `-Xmx1G`; không thay cấu hình.

`SHOW SESSION LIKE 'query_max_memory%'` trả **không có rows** ở môi trường này: không giả đó là runtime limit đã được introspect. Memory limit nêu trên là declared config hiện hành; peak/query measurements bên dưới là telemetry thực.

Không flush cache/restart dịch vụ, host load không cô lập. First correctness queries làm warm-up. Ví dụ annual Foundation warm-up client **3,249 s** so với measured median **0,643 s**; education Foundation warm-up **2,790 s** so với **0,934 s**. Cache/JIT/planning/host activity đều có thể góp phần; không gán toàn chênh lệch cho cache và không gọi đây là cold-cache experiment.

## Measured trials — mỗi variant n=3, không tính warm-up

Times: seconds. `Peak` là **max observed Trino peak user reservation** trong 3 trials, không RSS/JVM high-water mark. Read bytes/rows ở bảng không đổi giữa ba trials của từng variant.

| Case / variant | Client median [min–max] | Server execution median | CPU median | Peak MiB | Physical read bytes | Physical read rows |
|---|---:|---:|---:|---:|---:|---:|
| Annual — Foundation | **0,643 [0,600–0,680]** | 0,519 | 2,580 | 1,02 | 33.219.675 | 14.681.046 |
| Annual — monthly roll-up | **0,249 [0,247–0,252]** | 0,143 | 0,037 | 4,01 | 30.857 | 144 |
| Annual — annual total mart | **0,196 [0,189–0,253]** | 0,115 | 0,030 | 4,00 | 32.693 | 132 |
| Education — Foundation + small spine | **0,934 [0,861–1,770]** | 0,719 | 5,060 | 20,05 | 9.953.602 | 3.661.170 |
| Education — mart | **0,194 [0,173–0,235]** | 0,103 | 0,009 | 1,00 | 8.233 | 33 |
| Age dice — Foundation | **0,529 [0,430–0,833]** | 0,407 | 3,240 | 0,019 | 11.702.889 | 3.661.098 |
| Age dice — mart | **0,195 [0,191–0,217]** | 0,109 | 0,012 | 1,00 | 14.844 | 198 |

Observed median client-time ratios (Foundation / alternative): annual monthly roll-up **2,58×**, annual direct **3,29×**, education **4,81×**, age dice **2,72×**. Đây là tỷ số của medians quan sát, không confidence interval hoặc kết quả hypothesis test.

### Diễn giải hiệu năng

1. Foundation vẫn interactive trong workload nhẹ: aggregation chỉ đọc các cột cần, một năm cho B2/B3. Columnar scans tốt dù bảng có ~14,7 triệu records.
2. Marts tránh scan hàng triệu records cho các grain đã materialize: annual đọc 132/144 rows thay 14.681.046; education đọc 33 thay 3.661.170. Con số education Foundation gồm 3.661.098 fact records + 72 dimension records. Input rows là rows reader xử lý, không phải rows sau cohort filter hoặc output.
3. Giảm I/O hàng trăm–hơn nghìn lần không chuyển thành latency improvement cùng tỷ lệ, vì planning/HTTP/scheduling overhead chi phối queries nhỏ. Annual direct đọc bytes hơi nhiều hơn monthly mart dù ít rows hơn: projection/footer/compression và layout khác nhau, không phải mỗi row có cùng chi phí.
4. Memory **không giảm đơn điệu**: ví dụ API báo Foundation age reservation rất nhỏ, còn mart ~1 MiB. Đây là observed queryStats, không chứng minh Foundation cần ít RAM hơn trong mọi trường hợp; granularity/accounting của queries ngắn và cache cần thận trọng. Không suy RSS từ reservation. Max reservation trong **21 measured executions** là **20,05 MiB** (warm-ups ghi riêng), không OOM/timeout thực.
5. Biến thiên đáng kể ở education Foundation: client **0,861–1,770 s**, CPU **4,22–16,49 s**. Ba repetitions và host không cô lập không đủ để tuyên bố statistical significance hoặc production SLA.

## OLAP results và data-quality interpretation

### Roll-up tháng → năm

Foundation GROUP BY, month-mart SUM counts và annual-total mart đều trả cùng 4 rows, count/NULL/key **exact** và rates trong tolerance 1e-10.

| Năm | US exploratory births | PTB numerator/denominator | PTB % | LBW numerator/denominator | LBW % |
|---|---:|---:|---:|---:|---:|
| 2021 | 3.669.928 | 384.457 / 3.666.802 | 10,48 | 312.364 / 3.666.505 | 8,52 |
| 2022 | 3.676.029 | 381.231 / 3.673.224 | 10,38 | 315.904 / 3.672.945 | 8,60 |
| 2023 | 3.605.081 | 374.643 / 3.602.293 | 10,40 | 308.943 / 3.602.070 | 8,58 |
| 2024 | 3.638.436 | 377.948 / 3.633.827 | 10,40 | 309.617 / 3.635.330 | 8,52 |

Rates là exploratory cohort `in_us_total`, không định nghĩa chính thức đã duyệt. Không AVG monthly rates.

### Drill-down / slice / dice

- Monthly drill-down 2024 trả **12 rows**. Tháng 7 có **319.953 births**, **318.291 PTB-known**, **1.662 missing**, PTB **32.643/318.291 = 10,2557%**. Không dùng total births làm denominator, không suy nguyên nhân hoặc seasonality từ quan sát này.
- Education 2024 US resident trả **10 groups** ở cả hai đường. `not_reported` có zero births, structural_zero TRUE, rate NULL — **không phải suppression**. Nhóm unknown có **68.905 births**, PTB-known **66.266**, missing **2.639**; phải nhìn missingness trước khi diễn giải tỷ lệ. Các nhóm ineligible không mang retained raw code như một trình độ hợp lệ.
- Age dice 2024 US singleton trả **3 observed strata**: age 30 imputed (66 births), age 30 valid (222.491), age 40 valid (52.955). PTB tương ứng **18,1818% / 8,1520% / 11,5802%**, denominators **66 / 222.251 / 52.866**. Đây là associations thô với sample sizes rất khác, không causal/clinical risk và không age-bin thresholds.
- DQ context trả **16 observations** đúng Gold/US scope. Năm 2024 missing PTB **4.609/3.638.436 = 0,126675%**, education eligible **97,846850%**, retained ineligible codes **8.852**. Không trộn với whole Foundation (có territories) hoặc Silver multi-run history.

## Tests, safety và phần chưa thực hiện

- **9/9 focused automated tests**: weighted roll-up thay AVG, missing/zero/structural-zero semantics, exact grain/count/NULL equivalence, float tolerance chỉ cho rate, metrics thiếu không giả 0, SQL write refusal, snapshot-ref/drift regression, mocked OOM/timeout không retry và cancel đúng own query.
- **28/28 benchmark executions** kiểm equivalence/invariants thành công; 2 demos thành công; heads của sáu inputs không đổi. Các values/policy fields ở demos vẫn serving FALSE, threshold/suppression NULL.
- Ruff lint/format và whitespace checks đạt. Không chạy tests/rebuild của các pha trước hoặc sửa frozen Phase 4A evidence.
- Không thực hiện cold-cache reset, concurrency/throughput tests, multi-host/resource sweeps, snapshot/partition rewrites, modelling hoặc Phase 4B. OOM/timeout safety được unit-mock, **không cố gây OOM trên stack thật**.
- Chi phí build/storage/refresh marts không nằm trong latency SELECT này; benchmark không xác định break-even query frequency hay tổng chi phí sở hữu.

## Files và kết luận cho dự án

Runner `transform/jobs/gold_benchmark.py`, 9 SQL templates `transform/sql/benchmarks/`, tests `tests/unit/test_gold_benchmark.py`. `results.json` lưu query IDs, exact outputs, SQL hashes, snapshots, environment, all trials và median/min/max; rendered SQL dùng được trực tiếp cho kiểm chứng nội bộ.

Kết quả hỗ trợ luận điểm Data Warehouse: Foundation linh hoạt cho truy vấn mới; marts tăng tốc các questions đã biết và chuẩn hóa denominator/eligibility/coverage. Giá trị không chỉ là nhanh hơn mà còn là **semantics tương đương, lineage tái lập và missingness rõ ràng**. Benchmark đủ làm evidence thực nghiệm nhỏ cho dự án; không thay approval hoặc claim clinical insight. Không có blocker kỹ thuật trong suite đã hoàn tất; Phase 4B vẫn deferred và approvals giữ OPEN.
