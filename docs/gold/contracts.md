# Gold Phase 1 — Contract đề xuất 0.1.0

**DRAFT, chưa là schema runtime.** Tất cả cột mới dưới đây là output Gold được đề xuất, không phải cột Silver có sẵn. Chỉ triển khai subset này trước; thêm trường phải cập nhật contract.

Phase 2/2B hiện thực §1–3 trong schema cách ly `gold_test_*` với đúng tập cột/type; §4–5 chưa triển khai. Snapshot-pinned inputs, bằng chứng checks và trạng thái candidate lưu ngoài DB; không coi file này là publication manifest đã được M2 duyệt. Row-level version 0.1.4 đã được [review tương thích](silver-compatibility.md) cho đúng package/snapshots local: preflight chấp nhận có điều kiện, không viết lại lineage thành 0.2.1. Candidate đầy đủ 2021–2024 đã build/accept bằng 64 year × prefix batches, một publication ID; chưa publish. Xem [kết quả](phase2-results.md).

Quy ước: `NN` = bắt buộc non-null qua tests, `N` = cho phép NULL. Kiểu là Trino SQL. PK/FK là invariant do dbt kiểm, không giả định Iceberg enforce. Các tên cùng một ô là các cột riêng có cùng kiểu/nullability. Mọi model dữ liệu có `publication_id VARCHAR NN` lấy từ tham số run. Không dùng `SELECT *` từ Silver.

## 1. `gold.dim_birth_month`

PK `(publication_id, birth_month_key)`.

| Cột | Kiểu | NULL | Mapping |
|---|---|---|---|
| `birth_month_key` | INTEGER | NN | `b.birth_year * 100 + b.birth_month` |
| `birth_year`, `birth_month` | INTEGER | NN | DISTINCT `b.birth_year`, `b.birth_month` trong release |
| `birth_quarter` | INTEGER | NN | `CAST(floor((birth_month - 1) / 3.0) + 1 AS INTEGER)` |

Không tạo ngày giả. Khóa năm–tháng không phải ngày sinh cá thể.

## 2. `gold.dim_mother_education`

PK `(publication_id, education_key)`; unique thêm `(publication_id, data_year, education_code, education_status)` với so sánh NULL-safe.

| Cột | Kiểu | NULL | Mapping |
|---|---|---|---|
| `education_key` | VARCHAR | NN | `year || ':' || status || ':' || coalesce(code, '~')` |
| `data_year` | INTEGER | NN | `m.data_year` |
| `education_code` | VARCHAR | N | `m.mother_education`, giữ nguyên |
| `education_status` | VARCHAR | NN | `m.mother_education_status`, giữ nguyên |
| `is_education_eligible` | BOOLEAN | NN | status IN (`valid`, `imputed`) AND code IS NOT NULL |
| `label_en`, `label_vi` | VARCHAR | N | `r.label_en`, `r.label_vi`; chỉ gắn nhãn code khi eligible |

`b` = `silver.birth_event`, `m` = `silver.maternal_factor`, `r` = `silver.ref__nchs_code`, tất cả cùng bộ snapshot đăng ký.

Tạo DISTINCT từ các cặp code/status thực tế trong maternal của release. Join nhãn: `r.variable='meduc' AND r.code=m.mother_education AND data_year BETWEEN r.valid_from_year AND r.valid_to_year`. Kiểm một match tối đa; eligible phải có nhãn EN. `label_vi` có thể NULL. Nếu ineligible, không dùng code còn sót để phân loại học vấn: nhãn NULL, consumer hiển thị **status**. Không ghi đè code/status nguồn. Test code không chứa `:` hoặc `~`; NULL status là lỗi, không tự gán unknown.

## 3. `gold.fact_birth_outcome`

PK `(publication_id, data_year, record_key)`; partition `(publication_id, data_year)`. Join b/m 1–1 trên `(data_year,record_key)` sau preflight exact key check. Phần lineage maternal phải bằng birth theo invariant bên dưới; giữ timestamp của từng bảng riêng.

| Cột | Kiểu | NULL | Mapping |
|---|---|---|---|
| `record_key` | VARCHAR | NN | `b.record_key`; không phải patient ID |
| `data_year` | INTEGER | NN | `b.data_year` |
| `birth_month_key` | INTEGER | NN | công thức dim month |
| `education_key` | VARCHAR | NN | công thức dim education từ m |
| `geo_scope` | VARCHAR | NN | `b.geo_scope` |
| `territory_code`, `residence_status` | VARCHAR | N | cùng tên từ b; không suy ra bang/hạt |
| `in_us_total`, `in_cohort_occurrence`, `in_cohort_resident` | BOOLEAN | NN | cùng tên từ b |
| `gestational_age_weeks` | INTEGER | N | b, không thay bằng LMP |
| `gestational_age_status`, `ga_method` | VARCHAR | NN | b |
| `is_preterm` | BOOLEAN | N | b, không tính lại trong model |
| `birth_weight_g` | INTEGER | N | b |
| `birth_weight_status`, `bw_method` | VARCHAR | NN | b |
| `is_lbw`, `is_vlbw`, `is_elbw` | BOOLEAN | N | b |
| `infant_sex` | VARCHAR | N | b |
| `infant_sex_status` | VARCHAR | NN | b |
| `plurality` | INTEGER | N | b; nullable theo implementation |
| `plurality_status` | VARCHAR | NN | b |
| `is_singleton` | BOOLEAN | N | b |
| `mother_age_years` | INTEGER | N | m; 12/50 là nhóm biên, không tuổi chính xác |
| `mother_age_status` | VARCHAR | NN | m |
| `mother_education`, `mother_education_status` | VARCHAR | N / NN | m; khớp code/status dimension |
| `is_education_eligible` | BOOLEAN | NN | cùng quy tắc dimension |
| `quality_flags` | ARRAY(VARCHAR) | NN | b; giữ cả flags source-imputed và duplicate |
| `source_system`, `source_file_kind`, `_source_version`, `_batch_id`, `source_row_hash`, `silver_contract_version` | VARCHAR | NN | cùng tên từ b |
| `_source_file` | VARCHAR | N | b; URI lineage có thể không truy cập được khi không có Bronze |
| `_source_line` | BIGINT | N | b, hiện có thể luôn NULL |
| `birth_silver_loaded_at` | TIMESTAMP(6) WITH TIME ZONE | NN | `b._silver_loaded_at` |
| `maternal_silver_loaded_at` | TIMESTAMP(6) WITH TIME ZONE | NN | `m._silver_loaded_at` |
| `gold_loaded_at` | TIMESTAMP(6) WITH TIME ZONE | NN | timestamp cố định của run |

Không loại bản ghi vì maternal ineligible. Giữ giá trị/status nguyên vẹn; eligibility chỉ phục vụ mẫu số. Không thêm sentinel mapping hay imputation Gold. `sample_weight=1` không cần sao chép cho count mart; Phase 1 không xử lý survey weights.

## 4. `gold.mart_ptb_lbw_rate`

> **Đề xuất lịch sử, chưa áp dụng.** Phase 3A hiện dùng [phase3a-contract.md](phase3a-contract.md), version `exploratory_0.1.0`: cohorts provisional, count thô nội bộ, suppression threshold/state NULL và safe serving FALSE. Các đề xuất threshold=10, NULL rate mọi ineligible group và cohort mặc định dưới đây **không được kích hoạt**. Kết quả thực tại [phase3a-results.md](phase3a-results.md).

PK `(publication_id,data_year,cohort_id,stratum_type,stratum_key)`; partition `publication_id`. Có hàng `all/ALL` mỗi năm và các hàng `education/<education_key>` hiện có. Chưa thêm tháng hoặc tổ hợp nhiều chiều.

| Cột | Kiểu | NULL | Mapping |
|---|---|---|---|
| `data_year` | INTEGER | NN | fact |
| `cohort_id` | VARCHAR | NN | literal `us_occurrence_all_births_v1` (đề xuất, OPEN M4) |
| `stratum_type` | VARCHAR | NN | `all` / `education` |
| `stratum_key` | VARCHAR | NN | `ALL` / fact.education_key |
| `kpi_contract_version` | VARCHAR | NN | literal `0.1.0` |
| `n_births` | BIGINT | N | COUNT(*) |
| `n_preterm`, `n_known_ga` | BIGINT | N | COUNT_IF(is_preterm), COUNT(is_preterm) |
| `n_lbw`, `n_known_bw` | BIGINT | N | COUNT_IF(is_lbw), COUNT(is_lbw) |
| `n_missing_ga`, `n_missing_bw` | BIGINT | N | COUNT(*) trừ respective known count |
| `n_education_eligible`, `n_education_ineligible` | BIGINT | N | COUNT_IF(eligibility), phần bù |
| `n_education_imputed` | BIGINT | N | COUNT_IF(eligible AND mother_education_status='imputed') |
| `ptb_pct`, `lbw_pct` | DOUBLE | N | `100.0 * numerator / NULLIF(denominator,0)` |
| `is_suppressed` | BOOLEAN | NN | chính sách toàn hàng bên dưới |
| `suppression_threshold` | INTEGER | NN | `small_cell_threshold`, mặc định 10 |

Cohort: `source_system='nchs_natality' AND in_us_total AND in_cohort_occurrence`; mọi plurality. Không cộng territories. Hàng tổng dùng mọi ca thuộc cohort, không lọc học vấn. Hàng education vẫn giữ các nhóm ineligible để nhìn missingness, nhưng **rates PTB/LBW của các nhóm ineligible là NULL**; phân tích theo trình độ chỉ lấy eligible. Các outcome counts ở nhóm ineligible chỉ mô tả missingness, không được diễn giải thành nhóm học vấn đã biết.

Tính aggregates chưa che trong CTE nội bộ cho tests; không tạo thêm bảng công bố raw counts. Khi một cell có bất kỳ count liệt kê ở schema hoặc số ca không mắc (`n_known_ga-n_preterm`, `n_known_bw-n_lbw`) < threshold, che **mọi count và rate của cell**. Bảo thủ: nếu bất kỳ cell nào trong một publication/năm cần che, che cả tổng và mọi education cell của năm đó để tránh suy ngược qua tổng. Zero cũng bị che theo macro hiện tại. Flags/keys vẫn hiển thị. Đây là chính sách pilot; M4/M6 duyệt trước công bố ngoài nhóm. Không expose fact/raw CTE qua dashboard công khai.

Giữ DOUBLE chưa làm tròn khi tính; UI làm tròn 2 chữ số. Chỉ roll-up bằng tổng numerator/denominator chưa che, không trung bình tỷ lệ; không cộng hàng `all` với hàng `education`. Missing counts bao gồm mọi lý do NULL, không gọi tất cả là `unknown`; các status cụ thể còn trong fact/dimension.

## 5. Metadata publication (Gold mới, không phải Silver)

### `gold.publication_input`

Một hàng/publication/input relation; PK `(publication_id,input_relation)`. Toàn bộ cột NN:

| Cột | Kiểu | Nguồn |
|---|---|---|
| `publication_id`, `input_relation` | VARCHAR | run ID; tên fully qualified của b/m/r |
| `input_snapshot_id` | BIGINT | Iceberg metadata local tại capture |
| `input_schema_sha256` | VARCHAR | hash schema có thứ tự/tên/type |
| `input_package_sha256` | VARCHAR | checksum package đã được xác minh |
| `data_years` | ARRAY(INTEGER) | danh sách năm publication |
| `silver_contract_version`, `gold_contract_version`, `kpi_contract_version`, `code_commit` | VARCHAR | versions đã kiểm tra và Git commit build |
| `captured_at` | TIMESTAMP(6) WITH TIME ZONE | thời điểm capture |

Đúng ba inputs Phase 1; khi thêm DQ mart mới bổ sung `dq_metrics`. Chưa thể có package checksum thì dừng đăng ký, không ghi placeholder. Manifest này mô tả inputs, **không phải bằng chứng đã pass tests**.

### `gold.publication_current`

Một hàng duy nhất sau publish, PK `warehouse_id`; các cột NN: `warehouse_id VARCHAR` (literal `nchs_natality`), `publication_id VARCHAR`, `published_at TIMESTAMP(6) WITH TIME ZONE`, `validation_artifact_uri VARCHAR`.

URI trỏ báo cáo kiểm chứng lưu bền vững (dbt results + counts/KPI/exact key checks); không trỏ `/tmp` sẽ mất. Commit pointer cuối cùng sau validation; một publisher, không publish đồng thời. Artifact storage/retention: OPEN M2/M3. Consumer chỉ dùng release được pointer chọn, không dùng MAX(publication_id).

## 6. Invariants và xử lý lỗi

1. Source chỉ `nchs_natality`; years đúng tập yêu cầu, subset 2021–2024. 2025 không vào fact/mart; năm hiệu lực của bảng mã không phải coverage birth records.
2. b/m mỗi bảng unique/non-null `(data_year,record_key)`; exact anti-join cả hai chiều bằng 0, không chỉ XOR checksum. Chạy từng năm, kiểm cả duplicate keys bằng GROUP BY HAVING COUNT(*) <> 1.
3. Cùng key: b/m phải khớp NULL-safe `source_system`, `source_file_kind`, `_source_version`, `_batch_id`, `source_row_hash`, `silver_contract_version`; timestamps không bắt buộc bằng nhau. Fail thì dừng, không tự chọn một bên.
4. Fact count = b count = m count theo năm; giữ multiplicity. Không sửa Silver hoặc loại duplicate flag.
5. Dimension lookup duy nhất; exact FK anti-join = 0 với publication ID. Month 1–12, year khớp fact.data_year; không overlap effective intervals của `meduc` trong năm dùng.
6. Giá trị/status được bảo toàn NULL-safe so với input. Status thuộc tập bảy trạng thái Silver. Eligible nhưng code NULL → error. Ineligible có value còn sót → warning có số đếm + OPEN M2; không đưa vào eligible denominator, không tự null value. Outcome status/value mâu thuẫn → error, không tự sửa flag.
7. Tests kiểm (không tái biến đổi): PTB tương ứng OE <37; LBW/VLBW/ELBW theo ngưỡng, flags nested; outcome NULL khi phép đo NULL. Không có G08 nghĩa là chưa chứng minh plausibility GA–BW.
8. Aggregates trước suppression: `0 <= event <= known <= births`; `missing + known = births`; eligible + ineligible = births. Sum các education strata = total cho counts; rates không cộng. Zero denominator → NULL, không infinity/0 giả.
9. Pinned snapshots, schema fingerprints, input contract phải khớp run; fail không đổi pointer. Tất cả joins/filter có publication ID; không đọc candidate chưa pass.
10. Suppression tests phải kiểm cả count/rate và suy ngược qua total. Source-imputed không bị đổi thành valid; không có Gold imputation.

## 7. OPEN decisions

| ID | Chủ sở hữu | Quyết định / phạm vi chặn |
|---|---|---|
| G01 | M2/M3 | Freeze subset Silver 0.2.1, nullable thực và key stability qua schema/reissue; chặn interface production |
| G02 | M2/M4 | Sửa value/status bất nhất tại Silver; duyệt eligibility dựa status khi dùng package hiện tại; pilot có cảnh báo, chưa duyệt maternal claims |
| G03 | M4 | D3/D4: US occurrence/all births và tolerance ±0,02 điểm %; resident/singleton chỉ thêm bằng KPI version mới |
| G04 | M2/M3 | Bộ snapshot đồng bộ, evidence validation của package và retention/artifact URI; chặn automated publication |
| G05 | M4/M6 | Suppression bảo thủ và cách hiển thị missing groups; chặn công bố ngoài nhóm |
| G06 | M5 | G08 plausibility, prediction horizon, features, split/source-imputation policy; chặn model-ready dataset, không chặn descriptive pilot |
| G07 | M2/M3/M4 | Nhãn theo năm 2022–2024 và D7 bảng mã chung; missing/overlap lookup chặn mở rộng năm |
| G08 — RESOLVED có giới hạn | M3 | COMPATIBLE cho Foundation 2021–2024 của artifact/snapshots đã review và qua preflight/acceptance từng năm ở Phase 2B; version khác, package/snapshots mới vẫn cần review. Không chứng nhận toàn Silver hoặc publication |

**Bất nhất cần giải quyết trước mart (G05):** chính sách che mọi count <10 ở §4 sẽ che toàn bộ năm khi một nhóm eligible có `n_education_ineligible=0` (và ngược lại). Structural zero không tự động đồng nghĩa ô nhạy cảm. Phase 2 chưa có mart; M4/M6 cần duyệt phân biệt structural zero, outcome cells và complementary suppression trước khi hiện thực, không âm thầm đổi định nghĩa.

Chưa duyệt OPEN vẫn có thể build/test candidate nội bộ; không đổi DRAFT thành approved hoặc tuyên bố production-ready.
