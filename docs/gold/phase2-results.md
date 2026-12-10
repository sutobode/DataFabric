# Phase 2 — Gold Foundation: triển khai và kiểm chứng

**Hiện tại: Phase 2B, Foundation 2021–2024 đã qua acceptance kỹ thuật**, candidate duy nhất `lakehouse.gold_test_history_2021_2024_01`, trạng thái `candidate_validated_not_published`. Candidate 2021 cũ được giữ nguyên. Các kết quả Phase 2 bên dưới là lịch sử; kết quả hiện hành ở mục Phase 2B cuối tài liệu. Không kích hoạt publication.

## Phạm vi đã có

- `transform/dbt/models/gold/dimensions/{dim_birth_month,dim_mother_education}.sql`.
- `transform/dbt/models/gold/facts/fact_birth_outcome.sql`; schema cột/type/nullability tại `schema.yml`.
- `transform/dbt/macros/gold_foundation.sql`: validation parameters, read-only source pinning, preflight và materialization create-only.
- `gold_fixture.sql`: 10 bản ghi canonical giả, không parser/cleaning Silver; đủ bảy education statuses, ngưỡng outcome, US/territories, foreign resident, source-imputed và hai ca giống thuộc tính nhưng khác key.
- `gold_acceptance.sql`: exact key/multiplicity, row-count, FK, publication, eligibility/outcomes và bảo toàn toàn bộ trường source-to-target (NULL-safe).
- `transform/jobs/gold_foundation.py`: runner chỉ cho schema mới, mode fixture/silver, chỉ 2021; ghi log/manifest/schema fingerprint/snapshots/actual source code vào evidence. Không có publisher hoặc cleanup tự động.

CRC32 chỉ **chia toàn bộ tập khóa thành 16 phần** để giảm memory; so sánh thực dùng key và tất cả giá trị, không dùng checksum để kết luận equality. Lineage/source preservation dùng UNION ALL + GROUP BY với multiplicity thay hash join rộng để tránh vượt 512 MB/query. Giữ nguồn trong snapshot cố định, kiểm lại input schema/snapshots cuối run.

## Kết quả thực tế

| Kiểm tra | Kết quả |
|---|---|
| Fixture cuối: `lakehouse.gold_test_fixture_p2_04` | 3 models thành công, **48/48 dbt schema tests đạt** |
| Fixture row counts | Month = **1**, education = **8**, fact = **10** |
| Physical schema so với YAML | Đạt tên cột và types (normalize VARCHAR length) |
| Preflight + acceptance | Đạt exact keys/counts, 1:1, FK, mọi mapped values/statuses/lineage, publication ID/timestamp, outcome flags |
| Fault injection | Thiếu maternal key, duplicate maternal key, lineage lệch, label overlap: đều bị từ chối trước khi tạo schema |
| Sai publication | Acceptance từ chối đúng; không thay dữ liệu |
| Thử ghi lại dimension | Materialization từ chối, snapshot trước/sau giống nhau |
| Ineligible education nhưng có value | Fixture **1** ca; giữ code/status, eligibility FALSE, không gắn nhãn học vấn |
| Input thật 2021 | Exact key checks và expected count **3.693.386** đạt; preflight version **FAIL**, chưa build 3 models |
| Version thực 2021 | `birth_event`: **3.693.386** rows version **0.1.4**; `maternal_factor`: **3.693.386** rows version **0.1.4** |
| Shared `lakehouse.gold` | Không có bảng được tạo bởi Phase 2 |
| Host safety unit tests | **2/2 đạt**, bao gồm 9 namespace/SQL-fragment bị từ chối |
| Ruff lint/format Python, git diff whitespace | Đạt |
| dbt parse mặc định (Gold disabled) | Đạt; không buộc các lệnh dbt khác cung cấp Gold variables |
| SQLFluff | Chưa chạy được: host thiếu module; SQL/Jinja đã parse/build bằng dbt và chạy trên Trino ở fixture |

Không báo dữ liệu thật đã acceptance pass: preflight dừng ở phần lineage/version trước khi hoàn tất các checks còn lại. Mẫu đối chiếu có lineage hai bảng khớp nhau, nhưng khác version 0.2.1 đã khai báo; không kết luận mọi lineage khác đều đã được kiểm xong.

Lịch sử lỗi được giữ: fixture `_01` lỗi session property cũ, đã sửa sang cấu hình low-memory hiện có; fixture `_02`, `_03` thành công ở các mốc trước. Real `_01`, `_02` lỗi memory khi join lineage; đã đổi sang exact grouping, real `_03` tới được blocker version. Không xóa schema/bảng hoặc sửa Silver để làm tests pass.

Evidence hiện ở host:

```text
C:\Users\Asus\AppData\Local\Temp\opencode\gold_fixture_p2_04\
C:\Users\Asus\AppData\Local\Temp\opencode\gold_2021_p2_03\
```

Đây là **evidence phát triển tạm**, không đủ retention cho publication production. Không công bố microdata/log keys. Trước publish phải lưu evidence ở vị trí bền vững được duyệt.

## Chạy lại có kiểm soát (PowerShell)

Tạo/chọn thư mục evidence tồn tại trên host và schema/ID mới. Không tái dùng các tên ví dụ nếu đã chạy. Lệnh chỉ chạy one-shot Python, không bật Airflow scheduler:

```powershell
$commit = git rev-parse HEAD
docker compose run --rm --no-deps -v 'C:\DataFabricPackages\gold-evidence:/evidence' --entrypoint python airflow -m transform.jobs.gold_foundation --mode fixture --schema gold_test_fixture_new --evidence-dir /evidence/fixture_new --code-commit $commit
```

Nếu cần dựng candidate Silver mới, kiểm package/snapshots vẫn nằm trong review tương thích và dùng schema/evidence directory chưa tồn tại:

```powershell
docker compose run --rm --no-deps -v 'C:\DataFabricPackages\gold-evidence:/evidence' --entrypoint python airflow -m transform.jobs.gold_foundation --mode silver --schema gold_test_2021_new --evidence-dir /evidence/2021_new --package-sha256 <checksum-da-xac-minh> --code-commit $commit
```

Runner tự kiểm schema chưa tồn tại, parse trước, preflight read-only, build chỉ ba Gold models với một thread, 48 schema tests, exact acceptance và overwrite refusal. Models default disabled để không tác động các lệnh dbt thường ngày. Không dùng `dbt build +fact_birth_outcome`, full-refresh hoặc dbt seed toàn project. Nếu chạy dbt trực tiếp mà bỏ runner thì chưa được coi là candidate validated.

## OPEN / bước tiếp theo

1. **Đã giải quyết G08 cho artifact hiện tại:** xem [review](silver-compatibility.md). Row version 0.1.4 được giữ nguyên; không cần chờ M2 để thử build Foundation 2021. Blocker hiện tại là memory của fact CTAS.
2. **M2/M3:** xác nhận coherent snapshots/schema/key semantics và retention evidence; snapshot pinning không thay thế approval nghiệp vụ.
3. **M4:** duyệt cohort, missingness/eligibility; sửa thiết kế suppression structural-zero trước khi triển khai mart.
4. **Đã hoàn tất build/accept 2021** bằng bounded loading bên dưới. Tiếp theo review nghiệm thu và thiết kế publisher/mart; 2022–2024, ML và dashboard chưa triển khai.

## Giải quyết memory — kết quả thực 08/12/2026

### Root cause và EXPLAIN

`infra/config/trino/config.properties` giữ `query.max-memory=512MB`, `query.max-memory-per-node=512MB`, heap headroom 256MB; JVM `-Xmx1G`. Không sửa cấu hình hoặc tăng RAM.

Lỗi gốc `EXCEEDED_LOCAL_MEMORY_LIMIT`: allocated 510,80 MB, cấp thêm 5,19 MB; HashBuilderOperator 336,06 MB, Parquet page source 63 MB, LazyOutputBuffer 53,36 MB. Đây là giới hạn memory **của query trên node**, không phải container OOM.

EXPLAIN distributed của SELECT dùng cho CTAS xác nhận PARTITIONED hash join: probe = birth; build = maternal với 3.693.386 khóa VARCHAR và năm trường cần dùng. Ước tính build side 473,71 MB; không có sort/aggregation trong fact SELECT. Column pruning và filter `data_year=2021` đã có, nên chỉ thêm các projection tương tự không giải quyết được. Writing/buffers cùng dùng query memory, nhưng hash table là consumer lớn nhất tại thời điểm fail.

Thử `FROM_HEX(record_key)` cho join giúp khóa 64 ký tự thành 32 byte, EXPLAIN ước tính build side 314,07 MB. Nhưng CTAS cả năm vẫn fail: allocated 502,49 MB + yêu cầu 11,25 MB; HashBuilder 323,44 MB. Lần thử giữ nguyên hai dimensions ở `gold_test_2021_binary_01`; không đăng ký fact, không overwrite.

### Chiến lược thành công: 16 batch có giới hạn

- Preflight bổ sung `^[0-9A-F]{64}$` cho key cả b/m. `FROM_HEX` là ánh xạ một-một trên miền này; output fact vẫn lấy nguyên VARCHAR `b.record_key`. Không dùng hash rút gọn có khả năng collision; exact equality checks vẫn dùng key gốc.
- Model có hai predicate `SUBSTR(record_key,1,1)`, một ở **mỗi** nguồn. Materialization chỉ thay marker bằng từng ký tự **0…9,A…F** và chạy tuần tự. EXPLAIN batch 0 xác nhận filter nằm ở hai ScanFilterProject **trước JOIN**.
- Batch 0 CTAS vào bảng chưa tồn tại; 15 batch sau INSERT vào đúng candidate vừa tạo trong cùng invocation. Không có append vào candidate cũ, không DELETE, DROP, PURGE, REPLACE hoặc full-refresh.
- Miền hex bảo đảm 16 tập rời nhau, hợp lại bằng toàn bộ keyspace. Mỗi batch đối soát count với đúng Silver snapshot; sau cả 16 batch chạy toàn bộ schema/acceptance, không thay exact checks bằng sampling hoặc checksum.
- Restart safety là **fail-closed**, không resume: nếu lỗi/ngắt hoặc mất ACK sau commit, giữ candidate partial, lần chạy lại từ chối schema/table hiện hữu. Muốn thử lại phải dùng ID/schema mới; không replay INSERT hoặc tự bỏ qua batch theo log. Không có publisher nên partial không trở thành published Gold.

### Tests và nghiệm thu

Fixture `gold_test_batch_fixture_01`: ba models (1/8/10 rows), **48/48 schema tests**, physical schema và full acceptance đạt. Negative tests cũ vẫn đạt; thêm key không canonical bị chặn trước JOIN.

Test ngắt cố ý sau batch `3` ở schema riêng `gold_test_batch_fixture_01_interrupted`: còn **6/10 rows**. Acceptance từ chối thiếu key; chạy lại từ chối bảng hiện hữu; snapshot partial không đổi. Candidate này được giữ, không cleanup tự động.

**Candidate thật `lakehouse.gold_test_2021_batch_01`:**

| Bảng | Rows thực |
|---|---:|
| `dim_birth_month` | 12 |
| `dim_mother_education` | 18 |
| `fact_birth_outcome` | **3.693.386** |

- **48/48 dbt schema tests đạt**, ba model success, physical names/types khớp YAML.
- Exact key/multiplicity qua toàn keyspace: mỗi key có đúng 1 birth, 1 maternal, 1 fact; không duplicate/orphan/missing key. Count khớp 3.693.386.
- FK cùng publication, dimension semantics, eligibility, outcome flags, tất cả mapped values/statuses/lineage/timestamps đạt. Không mất hai bản ghi có cùng thuộc tính.
- Toàn fact chỉ năm **2021**, giữ row version **0.1.4**. Ineligible education có value vẫn giữ nguyên, không được coi eligible (5.240 rows theo evidence).
- Input schema fingerprints và cả ba Silver snapshot IDs không đổi trước/sau run. Version compatibility gate, snapshot pinning và các checks khác vẫn nguyên vẹn.
- Thử overwrite dimension bị từ chối, snapshot không đổi. `lakehouse.gold` vẫn **không có bảng**. Không có publication pointer/view được tạo.
- Host safety unit tests **2/2**, Ruff lint/format và whitespace checks đạt. SQLFluff vẫn chưa có trên host; không báo SQL lint pass.

Counts batch: `0=230898, 1=231322, 2=231225, 3=230847, 4=230614, 5=230004, 6=229738, 7=230860, 8=230779, 9=230904, A=231628, B=230823, C=230663, D=230787, E=231714, F=230580`.

### Benchmark quan sát

Số đo từ **một lượt chạy thực**, cache không reset/không kiểm soát cold–warm; không coi là benchmark thống kê. Runner ghi wall time mỗi dbt subprocess và lấy queryStats qua Trino API chỉ đọc. Peak query memory khác RSS container/JVM; không suy ra RSS từ các số này.

| Phép đo | Kết quả |
|---|---:|
| Mỗi batch | 229.738–231.714 rows |
| Peak user/total query memory của 16 batch | **119.145.126–152.076.008 bytes ≈ 113,6–145,0 MiB** |
| Elapsed mỗi CTAS/INSERT batch | **5,06–10,97 giây** |
| Tổng elapsed 16 write queries | **110,30 giây** |
| Fact dbt execution (gồm preflight lặp và reconciliation) | **224,344 giây** |
| Toàn dbt build + 48 tests (subprocess) | **238,482 giây** |
| Preflight độc lập (subprocess) | **97,817 giây** |
| Full acceptance (subprocess) | **286,991 giây** |
| Tổng thời gian 5 dbt subprocess | **638,359 giây ≈ 10 phút 38 giây**, chưa tính thu diagnostics ngoài subprocess |
| Physical input mỗi write query | **411.029.097 bytes** |

Trade-off: lọc prefix không phải partition pruning của file Parquet hiện tại. 16 write queries đọc tổng khoảng **6,13 GiB** (cộng queryStats, chưa tính scans kiểm chứng), đổi I/O/CPU lấy memory thấp. Không tuyên bố nhanh hơn CTAS thất bại; thành công với trần RAM không đổi là tiêu chí ở bước này.

### Evidence và bước tiếp theo

`C:\Users\Asus\AppData\Local\Temp\opencode\gold_2021_batch_01\`: `inputs.json` (validated/not published, snapshots, actual code, versions, counts, step times), `03_build_normal/target/run_results.json`, `03_build_normal/query-stats.json` (đủ 16 write queries), logs acceptance. Fixture tương ứng ở `gold_batch_fixture_01\`. Plans: `gold_fact_plan_before.txt`, `gold_fact_plan_binary.txt`, `gold_fact_plan_batch.txt` cùng thư mục temp cha.

Foundation 2021 **sẵn sàng review nghiệm thu kỹ thuật**; không đồng nghĩa approved/published business release. Tiếp theo: duyệt các OPEN nghiệp vụ, chuyển evidence tới nơi lưu bền vững được duyệt, rồi thiết kế publication/mart. Không mở thêm năm hoặc tự xóa các candidate thử.

## Phase 2B — Full Historical Foundation 2021–2024

### Triển khai và safety

- Runner nhận `--years 2021 2022 2023 2024` (mặc định vẫn `[2021]`), từ chối năm ngoài miền, danh sách rỗng, trùng hoặc không tăng dần. Một namespace mới, **một publication_id** cho toàn release.
- Dimensions lấy toàn bộ các năm đã chọn. Fact dùng **year × hex-prefix**, 64 batch tuần tự; chỉ batch đầu CTAS, 63 batch sau INSERT vào candidate vừa tạo. Giữ partition `(publication_id,data_year)`, memory/session settings và toàn bộ version/snapshot gates.
- Preflight, exact key checks và source preservation lặp từng năm với số dòng chuẩn riêng. Kiểm năm ngoài phạm vi/NULL, count từng năm, publication ID, FK, labels và timestamp vẫn bắt buộc. Exact equality mỗi năm cộng kiểm coverage/count toàn bộ bảo đảm equality/uniqueness toàn release, không dùng sampling.
- Thêm đối soát dimensions hai chiều bằng EXCEPT với thành viên/nhãn thực từ pinned Silver; không giả định số members trước khi chạy. Fixture cố ý có cùng key ở nhiều năm để bắt join bỏ `data_year`, và nhãn học vấn đổi hiệu lực từ 2022.
- Metric collector đọc Trino API trong lúc build để giữ đủ thống kê của **64** write queries trước khi query history bị loại bỏ. Không đổi cấu hình hạ tầng.

### Kết quả thực tế

Namespace: **`lakehouse.gold_test_history_2021_2024_01`**. Publication ID: **`gold_test_history_2021_2024_01`**.

| Năm | Fact rows thực = Silver | Month members thực | Education members thực | Ineligible education còn value |
|---|---:|---:|---:|---:|
| 2021 | 3.693.386 | 12 | 18 | 5.240 |
| 2022 | 3.699.040 | 12 | 18 | 7.802 |
| 2023 | 3.627.522 | 12 | 18 | 8.473 |
| 2024 | 3.661.098 | 12 | 18 | 8.883 |
| **Tổng** | **14.681.046** | **48** | **72** | **30.398** |

- **Ba models build thành công, 48/48 schema tests đạt.** Đã chạy lại đủ 48 tests khi nghiệm thu chỉ đọc, không nhân đôi số tests độc lập trong báo cáo.
- Full acceptance **đạt**: exact b/m/f key equality và multiplicity từng năm/toàn bộ; không duplicate/orphan/missing keys; per-year/global counts; FK; dimension coverage/labels đúng năm; mọi mapped values/statuses/lineage và publication consistency.
- Chỉ có 2021–2024, không có 2025. Giữ nguyên `silver_contract_version=0.1.4` và source-imputation/missing statuses. 30.398 ca ở cột cuối không bị null/clean lại hoặc coi eligible.
- Cả ba snapshots/schema fingerprints Silver không đổi; cả ba snapshots candidate cũng không đổi trong lần nghiệm thu chỉ đọc. Fact snapshot sau nghiệm thu: **804635036927490179**.
- Không tạo bảng serving/pointer hoặc cập nhật publication. Không sửa/xóa các candidates cũ.

### Lỗi acceptance và cách hoàn tất an toàn

Sau khi ghi đủ 64 batch và schema tests đã đạt, truy vấn FK/outcome quét **bốn năm cùng lúc** vượt 512 MB/query: TableScan page source 358 MB, Exchange 69,78 MB, LazyOutputBuffer 61,03 MB; allocated 509,17 MB + yêu cầu 8 MB. Đây là lỗi resource của SELECT kiểm tra, không phải thiếu batch hoặc sai dữ liệu.

Đã chia **cùng các điều kiện FK/outcome** thành bốn SELECT theo năm. Không nới ngưỡng/giảm độ phủ. Runner thêm `--validate-built-manifest` chỉ để kiểm tra đọc trên candidate **đã có bằng chứng build hoàn tất**:

1. Namespace phải tồn tại, mode Silver, đúng package, years, publication và pinned inputs của manifest gốc.
2. Manifest/run_results phải chứng minh đúng một build thành công, đủ ba models và mọi tests build pass. Build dở hoặc lỗi ghi bị từ chối; phải dùng namespace mới, không resume.
3. Chỉ chạy parse, read-only preflight, dbt tests và acceptance; không `run/build`, không INSERT/CTAS. Giữ `gold_loaded_at` gốc.
4. Ghi evidence vào **thư mục mới**; kiểm snapshots candidate trước/sau giống nhau. Không sửa manifest thất bại ban đầu hoặc bảng candidate.

Lần chỉ đọc hoàn tất thành công. Vì vậy **không phải rebuild/ghi đè candidate**, và không replay batch nào. Đây không phải cơ chế tiếp tục tải dữ liệu sau một build partial.

### Tests an toàn

- Fixture bốn năm `gold_test_history_fixture_01`: **40 fact / 4 month / 32 education rows**, 48 schema tests và full acceptance đạt.
- Negative cases: thiếu key chỉ ở năm cuối, key thiếu/trùng, lineage, nhãn overlap, key không canonical, evidence/version sai, publication sai đều bị chặn.
- Ngắt cố ý ở **2024 batch 3**: candidate riêng còn **36/40 rows**; acceptance từ chối, retry bị chặn và snapshot không đổi. Không tự cleanup.
- Host unit tests **5/5**: schema isolation, years validation, yêu cầu bằng chứng completed build cho read-only retry. Ruff lint/format và whitespace checks đạt; SQLFluff chưa có trên host như các pha trước.

### Benchmark quan sát (không reset cache)

| Năm | Batch | Tổng rows đã ghi | Tổng elapsed write queries | Peak query memory lớn nhất |
|---|---:|---:|---:|---:|
| 2021 | 16 | 3.693.386 | 110,62 s | 151.743.288 B ≈ 144,7 MiB |
| 2022 | 16 | 3.699.040 | 93,06 s | 171.612.864 B ≈ 163,7 MiB |
| 2023 | 16 | 3.627.522 | 90,12 s | 137.904.196 B ≈ 131,5 MiB |
| 2024 | 16 | 3.661.098 | 88,95 s | 154.220.860 B ≈ 147,1 MiB |
| **Toàn bộ** | **64** | **14.681.046** | **382,75 s** | **163,7 MiB**, dưới trần 512 MB |

Tất cả 64 write queries có trạng thái FINISHED trong evidence. Tổng physical input của write queries **26.106.949.312 B ≈ 24,31 GiB** (do quét lại theo prefix, chưa tính kiểm chứng).

- Preflight ban đầu: **512,341 s**.
- Toàn dbt build + schema tests: **900,472 s (~15 phút)**; riêng fact model **884,054 s**, gồm preflight lặp và reconciliation.
- Lượt acceptance bị resource error: **179,666 s**, không tính là pass.
- Nghiệm thu chỉ đọc: preflight **401,943 s**, 48 schema tests **14,938 s**, full acceptance **914,266 s (~15 phút 14 s)**; parse **7,047 s**.
- Các số là elapsed quan sát của từng subprocess/query, không phải benchmark nhiều lần hoặc RSS container. Không thay đổi memory limits; không cộng peak memory các batch tuần tự.

### Evidence, chạy lại và readiness Phase 3

Host evidence dưới `C:\Users\Asus\AppData\Local\Temp\opencode\`:

- `gold_history_fixture_01\`: fixture/failure-injection results.
- `gold_history_2021_2024_01\`: build đủ 64 batch, schema results, query stats; manifest **giữ trạng thái thất bại của acceptance đầu tiên**.
- **`gold_history_2021_2024_validation_02\inputs.json`**: evidence nghiệm thu mới, `candidate_validated_not_published`; liên kết manifest build gốc, counts theo năm/toàn bộ, DQ, source snapshots và candidate snapshots trước/sau. Đây là kết quả hiện hành, không đọc trạng thái cũ như kết luận cuối.

Lệnh build cho một namespace/evidence directory **mới** (không chạy lại vào namespace hiện có):

```powershell
docker compose run --rm --no-deps -v 'C:\DataFabricPackages\gold-evidence:/evidence' --entrypoint python airflow -m transform.jobs.gold_foundation --mode silver --years 2021 2022 2023 2024 --schema gold_test_history_new --evidence-dir /evidence/history_new --package-sha256 <checksum-da-xac-minh> --code-commit <git-head-40-ky-tu>
```

**Sẵn sàng làm Phase 3 Data Marts trên candidate lịch sử đã nghiệm thu kỹ thuật.** Không còn blocker kỹ thuật của Foundation. Các OPEN về cohort/KPI, missingness và suppression structural-zero cần M4/M6 duyệt trước mart công bố; publication/retention evidence vẫn chưa kích hoạt. Cần lưu evidence ở vị trí bền vững trước publication, không tự nâng trạng thái candidate thành release đã publish.
