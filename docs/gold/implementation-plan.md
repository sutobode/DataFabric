# Gold Phase 1 — Kế hoạch triển khai

**Phase 3B:** subset maternal tuổi/học vấn đã qua acceptance trong candidate mới, chưa publish; các yếu tố smoking/diabetes/hypertension/prior PTB chưa có ở Foundation. Xem [coverage/contract](phase3b-contract.md) và [kết quả](phase3b-results.md).

**Phase 3A:** hai core marts exploratory đã được triển khai/kiểm chứng trong candidate riêng, chưa publish. Contract Phase 3A tạm thay đề xuất suppression/cohort cũ cho thử nghiệm nội bộ: [contract](phase3a-contract.md), [kết quả](phase3a-results.md).

**Cập nhật Phase 2B:** dimensions/fact 2021–2024 đã build và qua full acceptance trong một candidate mới, chưa publish. Các bước 2–5 và phần mở rộng foundation của bước 8 đã thực hiện; marts và publication vẫn là việc tiếp theo. Kết quả, memory và evidence xem [phase2-results.md](phase2-results.md), mục Phase 2B.

Thiết kế: [architecture.md](architecture.md), schema chính xác: [contracts.md](contracts.md). Phase 2 đã hiện thực foundation candidate và kiểm thử fixtures; chưa publish hoặc tạo mart. Xem lệnh chạy và kết quả thực tại [phase2-results.md](phase2-results.md). Không cần rebuild hoặc khôi phục Bronze.

## 1. Các bước nhỏ và tiêu chí hoàn thành

| Bước | Thực hiện | Tiêu chí thoát |
|---|---|---|
| 1. Chốt interface | M2/M4 review OPEN G01–G04; ghi versions, snapshots local, schema fingerprints, checksum package | Mapping kiểm được; input không thay giữa capture; chưa publish khi approvals còn thiếu |
| 2. Fixtures Gold 2021 | Tạo fixtures giả **ở interface Silver**, b/m/r, cùng schema cần thiết; expected outputs tính tay | Không cần staging/Bronze hoặc ghi Silver; nguồn fixture cách ly |
| 3. Dimensions | `dim_birth_month`, `dim_mother_education` + schema.yml | PK/FK, code intervals, nhãn, missing/imputed và key encoding tests đạt |
| 4. Fact fixture | `fact_birth_outcome`; kiểm exact key set trước join, preservation sau join | Không mất/nhân bản ca; value/status/lineage khớp |
| 5. Fact thật 2021 | Một publication candidate, snapshot pinning, `--threads 1`, một năm | 3.693.386 rows; zero duplicate/orphan keys; mọi invariant fact đạt |
| 6. Mart fixture → 2021 | `mart_ptb_lbw_rate`, numerator/denominator, NULL và suppression | US PTB 10,48%, LBW 8,52% làm mốc; ngưỡng nghiệm thu OPEN M4 |
| 7. Publication | Metadata inputs, durable validation artefact và single pointer; consumer pin ID | Failed build không đổi release đang đọc; truy vấn nhiều bảng không trộn release |
| 8. Mở 2022–2024 | Cùng contract/SQL, chạy từng năm; kiểm labels mỗi năm; publication đủ 2021–2024 | Counts, rates, keys, statuses và evidence đủ bốn năm trước đổi pointer |

Các số dòng/KPI là **expected acceptance**, chưa phải kết quả kiểm thử Gold. Mốc cho mỗi bảng birth/maternal: 2022 = 3.699.040, 2023 = 3.627.522, 2024 = 3.661.098; tổng 14.681.046. US PTB tương ứng 10,38%, 10,40%, 10,40%. M2/M4 cung cấp baseline LBW các năm sau, không tự bịa giá trị chuẩn. Không đưa 2025 vào lựa chọn năm.

## 2. Fixture cases bắt buộc

- Term/preterm, ngưỡng 36/37 tuần và 2499/2500, 1499/1500, 999/1000 gram; kiểm outcome flags, không tạo lại cleaning.
- GA/BW NULL theo unknown/invalid/not_in_layout, zero known denominator; chỉ số NULL không biến thành 0.
- US occurrence có foreign resident; territories không vào US mart; singleton/multiple cùng có trong mặc định.
- Học vấn valid, source-imputed, mọi missing status; đặc biệt **code hợp lệ nhưng status not_reported**: giữ nguyên trong fact, ineligible và không có education rate.
- Hai record keys khác nhau có cùng thuộc tính: giữ cả hai. Missing/duplicate maternal key phải fail trước join. Lineage lệch phải fail.
- Code label hết hiệu lực, không có label, intervals overlap; FK publication sai phải fail.
- Count 0/9/10, event/non-event nhỏ; che cả năm theo contract để không suy ra cell từ tổng.
- Candidate lỗi giữa các năm, hai publication cùng record keys; consumer chỉ đọc release đã chọn. Retry dùng publication mới, không nhân đôi active release.

Tests dùng inputs giả Silver-level riêng trong Gold test schema/prefix và explicit source mapping. Không bật `table_prefix` toàn project làm các `ref()` vô tình đổi sang bảng Silver không tồn tại. Chọn Gold models tường minh, **không dùng selector bao gồm upstream Silver** và không chạy `dbt seed` toàn project (seed mặc định ghi schema Silver).

## 3. Tổ chức code dự kiến

```text
transform/dbt/models/gold/
  dimensions/  # dim_birth_month, dim_mother_education
  facts/       # fact_birth_outcome
  marts/       # mart_ptb_lbw_rate
  metadata/    # publication_input; pointer cập nhật bằng publisher riêng
  schema.yml
transform/dbt/tests/gold/
tests/fixtures/gold/
```

Hiện có `dimensions/`, `facts/`, `schema.yml`, macros `gold_foundation`, `gold_fixture`, `gold_acceptance` và runner `transform/jobs/gold_foundation.py`. Fixtures là canonical SQL VALUES trong macro, không đọc/ghi Silver. Schema tests ở YAML; exact bounded-memory acceptance checks ở macro run-operation, bắt buộc qua runner sau dbt build. Chưa có marts/metadata publisher. Publication writer vẫn cần thiết kế quyền chỉ ghi Gold; không sao chép pre-hook DELETE Silver. Không triển khai Iceberg branch/WAP hoặc dịch vụ Sau MVP trong Phase 2.

## 4. Kiểm chứng và bàn giao

- Lint/format SQL với dialect Trino; dbt compile lựa chọn Gold; unit/fixture tests rồi integration từng model. Chỉ chạy checks liên quan, không rebuild Silver.
- Chạy lần lượt, `--threads 1`; exact anti-join/uniqueness theo từng năm. Nếu vượt memory, dùng hash buckets để chia **toàn bộ** keyspace thành các truy vấn exact nhỏ, không thay bằng sampling/XOR rồi gọi là exact.
- Khi refresh thử bị lỗi: giữ artefacts/candidate, pointer cũ nguyên vẹn. Không tự DROP/PURGE hoặc ghi đè release. Ghi log nguyên nhân và chọn ID mới sau khi khắc phục.
- Evidence bền vững gồm manifest inputs, versions/commit, dbt results, row counts, KPI counts/rates, key differences, warning value/status và suppression tests. Dùng local storage/SeaweedFS được phê duyệt, không SaaS.
- M4 xác nhận business semantics; M6 xác nhận chỉ đọc published mart; M5 nhận nguyên statuses/lineage, chưa nhận train/test split.
- Không dùng latest DQ row như chứng chỉ Silver đạt toàn bộ gates. Khi mở DQ mart, chọn run đã xác minh theo **năm**, lọc `source_system='nchs_natality'`, giữ stage/đơn vị và ghi rõ độ phủ gate còn thiếu.

## 5. Đóng góp nâng cao có thể đo lường

| Hướng | Thí nghiệm / deliverable sau baseline |
|---|---|
| OLAP | So fact star join với wide projection trên cùng cohort, snapshots, kết quả; monthly/education drill-down không cộng lẫn total |
| Versioned publication | Demo source reissue đổi keys, failed candidate và reader cố định release; chứng minh không mất năm hoặc trộn phiên bản |
| DQ-aware marts | Missingness theo status/source-imputed; sensitivity valid-only so với valid+imputed do M4 duyệt; không diễn giải not_reported là unknown |
| Performance | Cùng query suite và resources: latency, bytes scanned, peak memory; cold/warm cache ghi rõ, tối thiểu 3 lượt sau warm-up; so partition pruning có/không year filter |

Benchmark chỉ đo sau khi kết quả SQL bằng nhau; không tăng tốc bằng bỏ checks hoặc đổi denominator. Mở rộng maternal risk, ML dataset, DQ mart phải có contract riêng trước code; mortality/country/signal marts chờ Silver entity tương ứng.
