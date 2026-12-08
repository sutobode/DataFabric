# Tương thích Silver nhập sẵn với Gold Foundation

**Phase 2B:** cùng artifact và ba snapshot IDs dưới đây đã qua đầy đủ preflight, schema tests và exact acceptance **cho từng năm 2021–2024** trong `gold_test_history_2021_2024_01`. Phạm vi tương thích Foundation nay bao gồm cả bốn năm, không mở thêm version/package/snapshots. Các mục dưới giữ bằng chứng review 2021 ban đầu; kết quả lịch sử hiện hành ở [phase2-results.md](phase2-results.md), mục Phase 2B.

**Cập nhật sau review:** lỗi memory ở lần build lịch sử bên dưới đã được giải quyết bằng bounded loading; candidate `gold_test_2021_batch_01` đã qua full acceptance, vẫn chưa publish. Xem [phase2-results.md](phase2-results.md). Version/snapshot gate của review này không bị nới thêm.

## Kết luận và giới hạn

**COMPATIBLE cho subset Gold Foundation 2021**, với package và snapshots local xác định dưới đây; không chứng nhận toàn bộ Silver đáp ứng mọi dòng của contract DRAFT 0.2.1, không phê duyệt publication. Không cần yêu cầu M2 xác nhận riêng về mismatch version để chạy candidate này. Các quyết định nghiệp vụ OPEN vẫn giữ nguyên.

## Hai version có nghĩa gì?

- `transform/dbt/models/silver/stg_nchs_natality.sql:146` ghi `var('silver_contract_version')` vào từng row tại lúc materialize. `birth_event.sql` và `maternal_factor.sql` chỉ chuyển tiếp cột đó. Đây là **version tại build**, không tự cập nhật khi sửa tài liệu/dbt vars.
- Commit `4771a65` đặt default **0.1.4** trong `transform/dbt/dbt_project.yml`: thêm DQ before/after, `metric_value`, trạng thái info. Sau đó `ee74ba5` nâng 0.1.5 (mở rộng năm), `bddbdd2` nâng 0.2.0 (simulation/tests), `00e0da0` nâng **0.2.1** (reference labels và Gold handoff). Xem changelog `docs/silver/contract.md` §13.
- `git diff 4771a65..00e0da0` không đổi `birth_event.sql`, `maternal_factor.sql`, `stg_nchs_natality.sql` hoặc các macro decode/hash. Hashed staging chỉ đổi cách lấy relation để hỗ trợ fixture prefix; mặc định vẫn cùng nguồn. Diff từ `00e0da0` tới HEAD cũng không đổi các transforms này.
- Không khẳng định biết CLI/commit chính xác đã tạo package: manifest không ghi thông tin đó. Bằng chứng là code semantics không đổi, schema/value invariants thực tế và preserved row lineage. Không gán lại row version thành 0.2.1.

## Package và metadata đã đọc

`C:\DataFabricPackages\silver\datafabric-silver-20261207T043737Z.tar`, SHA-256 đã xác minh từ phiên import:
`8bbd2e76c3ced67d2d32c5330b4eec83ffa2fb047a064334b59162db456e60cc`.

Manifest: `format_version=1` (**định dạng archive**, không phải contract), `created_utc=20261207T043737Z`, namespace `silver`. Chứa schema Spark/Parquet và row counts/files của sáu bảng; không có top-level contract version, snapshot ID hoặc build commit. Vì vậy mô tả “package 0.2.1” không có nghĩa tất cả rows phải mang 0.2.1.

Snapshots local đã kiểm:

| Bảng | Snapshot ID |
|---|---:|
| `birth_event` | 8288343443242429313 |
| `maternal_factor` | 4595227908151560540 |
| `ref__nchs_code` | 6200340540887172668 |

Cả birth và maternal có row version **0.1.4** trên cả bốn năm: 2021=3.693.386; 2022=3.699.040; 2023=3.627.522; 2024=3.661.098. Package schema nullable không thay thế dbt not-null tests.

## Đối chiếu semantics và schema

| Hạng mục | Bằng chứng |
|---|---|
| Required columns/types | Đủ toàn bộ projection của `gold_birth_fields`, `gold_maternal_fields`, birth year/month, timestamps và meduc lookup; INTEGER/VARCHAR/BOOLEAN/BIGINT/ARRAY(VARCHAR)/TIMESTAMP(6) WITH TIME ZONE khớp contract Gold. Package Spark types tương ứng với schema Trino sau import |
| Grain/khóa | Transform hash+duplicate ordinal không đổi; preflight trước đây đã kiểm exact unique/non-null và tập key b/m 2021. Gate sau sửa vẫn chạy lại đầy đủ; không dùng count/hash làm bằng chứng duy nhất |
| Outcomes | Truy vấn trên toàn 2021–2024: **0 vi phạm** PTB<37, LBW<2500, VLBW<1500, ELBW<1000 và NULL propagation |
| Cohort/thời gian | **0 vi phạm** US flag, occurrence=TRUE, resident coalesce, singleton/plurality, birth_year=data_year, tháng 1–12 |
| Measurement/status | **0 vi phạm** known-value ↔ valid cho GA/BW, ga_method/bw_method; sex/plurality imputed flags khớp quality_flags |
| PTB/LBW US (%) | 2021 **10,48/8,52**; 2022 **10,38/8,60**; 2023 **10,40/8,58**; 2024 **10,40/8,52** |
| Education labels | Imported meduc codes 1–9 có nhãn mới/UG2021 và hiệu lực 2016–2025, phù hợp revision 0.2.1; preflight kiểm eligible lookup đúng một match |
| Age/education | Không có age hoặc education NULL trong nhóm status valid/imputed của phép kiểm; source-imputation/status giữ nguyên, không tạo Gold imputation |

### Bất nhất value/status có thật, đã nằm trong Gold contract

Education `not_reported` nhưng value khác NULL: **5.240 / 7.802 / 8.473 / 8.883** rows lần lượt 2021–2024. Tổng not_reported là 5.638 / 8.259 / 9.059 / 9.474; unknown đều NULL.

Điều này không phù hợp lời mô tả “not_reported luôn NULL” của Silver, nhưng **không phải thay đổi 0.1.4 → 0.2.1**: code decode/status vẫn như cũ. Gold Foundation contract đã yêu cầu giữ nguyên value/status, đánh `is_education_eligible=FALSE`, không gắn label eligible cho những rows này. Không chấp nhận `COUNT(value)` làm mẫu số. Vì vậy tương thích với subset Gold đã thiết kế, không chứng nhận mọi Silver maternal field.

## Thay đổi gate nhỏ, có ràng buộc

`gold_compatible_version` tiếp tục chấp nhận 0.2.1. Chỉ chấp nhận thêm **0.1.4** khi checksum package và **cả ba snapshot IDs** khớp chính xác review này. Phase 2 vẫn chỉ cho `[2021]`; snapshot mới/package khác phải review lại. Không mở dải version hoặc truyền allowlist tùy ý.

Vẫn GROUP BY lineage đầy đủ, COUNT=2 để so b/m; mọi key/count/status/labels/schema/outcome/source-preservation gate được giữ. Fact giữ `silver_contract_version=0.1.4`. Evidence runner phân biệt `silver_interface_contract_version` với `silver_row_versions`, không còn báo giả row version 0.2.1.

Tests bổ sung: 0.1.4 thiếu evidence bị từ chối; checksum sai bị từ chối; snapshots sai bị từ chối; version không biết bị từ chối ngay cả khi evidence đúng; 0.1.4 + evidence đúng qua preflight fixture. Kết quả build thực được ghi tiếp sau khi chạy, không suy từ fixture.

## Kết quả sau thay gate

- `gold_test_compat_fixture_01`: ba models, **48/48 schema tests**, physical schema và acceptance đạt. Bốn ca từ chối version/evidence và một ca legacy hợp lệ đều đúng kỳ vọng; các fault/key/lineage/publication/overwrite tests trước đó vẫn đạt.
- `gold_test_2021_compat_01`: **preflight thực 2021 đạt đầy đủ**, kể cả exact key/multiplicity, count 3.693.386, lineage b/m và labels. Kiểm thêm các required non-null source fields: 0 vi phạm.
- Dimension tháng **12 rows**, education **18 rows**; **14 schema tests của hai dimensions đạt**.
- Fact CTAS **thất bại do EXCEEDED_LOCAL_MEMORY_LIMIT 512 MB/query**, HashBuilder ~336 MB. Không có bảng fact đăng ký trong namespace; 34 tests của fact bị skip. Chưa chạy acceptance hậu build 2021; không tuyên bố fact/Gold release đã nghiệm thu.
- Không retry destructively, không sửa model/query để né checks trong nhiệm vụ review version. Giữ hai dimension candidate, không publication pointer, `lakehouse.gold` vẫn trống. Bước kế tiếp là tối ưu memory của fact build trong một candidate mới, không cần hỏi M2 về mismatch 0.1.4 của đúng artifact này.
- Truy vấn metadata sau lần build lỗi xác nhận **cả ba snapshot IDs Silver không đổi** so với bảng ở trên.
- Safety unit tests 2/2, Ruff lint/format và whitespace checks đạt. SQLFluff vẫn chưa có trên host (giới hạn từ Phase 2).

Evidence/logs ở `C:\Users\Asus\AppData\Local\Temp\opencode\gold_compat_fixture_01\` và `gold_2021_compat_01\`. `inputs.json` real run mang trạng thái `failed_not_published`, ghi interface 0.2.1 riêng với row versions 0.1.4 và giữ snapshots/schema fingerprints/source code. Không đưa log microdata vào Git.
