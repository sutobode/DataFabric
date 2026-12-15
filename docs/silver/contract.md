# Data contract Bronze → Silver (NCHS Natality)

| Mục | Giá trị |
|---|---|
| Phiên bản contract | **0.3.0, bản nháp (DRAFT)**: chưa có hiệu lực cho đến khi các bên ở mục 0 xác nhận |
| Chủ sở hữu | Member 2 (Data Quality & Canonical Transformation) |
| Bên bàn giao đầu vào | Member 1 (Bronze) |
| Bên tiếp nhận đầu ra | Member 3 (Gold), Member 4 (KPI/EDA), Member 5 (Modelling); Member 6 đọc `silver.dq_metrics` |
| Nguồn | NCHS Natality (mục 1–8); từ 0.3.0 thêm WHO GHO, UNICEF, World Bank WDI, NCHS Linked, PhysioNet TPEHG (mục 5.6–5.8) |
| Phạm vi dữ liệu | CDC NCHS Natality, **lát cắt 2021 trước**, mở rộng 2022–2024; 2025 xử lý bằng quy tắc đã khoá (mục 1.3) |
| Liên quan | `docs/definitions.md`, `docs/sources/nchs_natality.md`, `docs/handoff.md` mục 4, `docs/team-guide.md` A3–A5, B1 |

---

## 0. Phê duyệt và quy trình thay đổi

| Bên | Xác nhận phần | Trạng thái |
|---|---|---|
| Member 1 | Mục 2 (đầu vào Bronze), yêu cầu R1–R3, mục 9 (nguồn mô phỏng) | ☐ |
| Member 3 | Mục 4–5 (grain, khoá, cột), mục 10 | ☐ |
| Member 4 | Mục 6 (định nghĩa PTB/LBW, mẫu số, cohort) | ☐ |
| Member 5 | Mục 6, mục 1.3 (2025 locked test), mục 10 | ☐ |
| Member 6 | Mục 5.5 (`dq_metrics`) | ☐ |

**Quy tắc phiên bản (semver):**
- **Patch** (0.1.x): sửa mô tả, thêm mã vào bảng `ref__*`. Không cần báo trước.
- **Minor** (0.x.0): **thêm** cột, thêm bảng, thêm quy tắc DQ mức `warning`. Báo trong PR, bên tiếp nhận không phải sửa code.
- **Major** (x.0.0): đổi tên/xoá cột, đổi kiểu, đổi grain, đổi định nghĩa PTB/LBW/cohort, đổi quy tắc từ `flagged` sang `excluded`. **Cần ADR** (`docs/adr/`) và xác nhận của mọi bên bị ảnh hưởng trước khi merge (CLAUDE.md mục 5 "Iceberg", team-guide A3).

---

## 1. Phạm vi

### 1.1 Trong phạm vi contract này
| Bảng Silver | Nội dung | Mốc |
|---|---|---|
| `silver.ref__nchs_code` | Bảng mã → nhãn, trạng thái thiếu của từng mã | 2021 |
| `silver.birth_event` | Một dòng một ca sinh sống: thời gian, tuổi thai, cân nặng, kết cục PTB/LBW, cờ cohort, lineage | 2021 |
| `silver.maternal_factor` | Đặc điểm mẹ và yếu tố nguy cơ, quan hệ 1–1 với `birth_event` | 2021 |
| `silver.quarantine__birth_event` | Bản ghi/giá trị vi phạm quy tắc và hành động đã áp dụng | 2021 |
| `silver.dq_metrics` | Chỉ số chất lượng theo nguồn × năm × biến, trước và sau làm sạch | 2021 |
| `silver.ref__kpi_reference` | Số đối chiếu PTB/LBW theo năm cho gate G10 (seed) | 2021 |
| `silver.country_indicator` | Chỉ số quốc gia/vùng/thế giới của WHO, UNICEF, World Bank, dạng dài (mục 5.6) | 0.3.0 |
| `silver.ref__country` | Danh mục nước ISO3, vùng WHO, vùng và nhóm thu nhập World Bank (mục 5.6) | 0.3.0 |
| `silver.infant_outcome` | Ca tử vong trẻ dưới 1 tuổi của NCHS Linked, period 2023 và 2024 (mục 5.7) | 0.3.0 |
| `silver.signal_record`, `silver.signal_sample` | Bản ghi EHG PhysioNet TPEHG và mẫu tín hiệu streaming đã khử trùng (mục 5.8) | 0.3.0 |

Bảng nội bộ, **không thuộc giao diện** (bên tiếp nhận không đọc, có thể đổi mà không cần ADR): `silver.stg_nchs_natality__hashed` (bảng duy nhất quét Bronze, một lần mỗi năm: mã gốc cần dùng + hash cả dòng) và `silver.stg_nchs_natality` (khoá, mã gốc và biến đã giải mã). Đây là nơi duy nhất chứa quy tắc giải mã, để `birth_event`, `maternal_factor` và `quarantine__birth_event` dùng chung.

### 1.2 Ngoài phạm vi (contract riêng, làm sau)
- ~~`silver.infant_outcome`, `silver.country_indicator`, `silver.signal_record`~~: đã đưa vào phạm vi từ 0.3.0 (mục 5.6–5.8).
- Bảng chuẩn INTERGROWTH-21st cho SGA (chưa có nguồn Bronze), đặc trưng tín hiệu EHG (`.fvl`) cho mô hình.
- Feature engineering, xử lý thiếu dữ liệu **riêng cho một mô hình**, chia train/valid/test (Member 5).
- Fact/dimension, mart, ẩn ô nhỏ (Member 3). Silver chứa dữ liệu cá thể, **không phải dữ liệu công bố**.

### 1.3 Quy tắc theo năm
- **2021**: dùng để thiết kế và hiệu chỉnh mọi quy tắc làm sạch và ngưỡng DQ.
- **2022–2024**: chạy cùng quy tắc; chỉ được sửa quy tắc khi phát hiện lỗi thật của nguồn (ghi vào mục 12 và tăng phiên bản).
- **2025 (locked test)**: Silver vẫn xử lý để Member 5 có dữ liệu kiểm tra cuối, nhưng **chỉ chạy bằng phiên bản contract/code đã gắn tag** (ví dụ `silver-contract-v1.0.0`). Không được thay đổi quy tắc, ngưỡng hay bảng mã dựa trên những gì quan sát thấy ở 2025. Ngoại lệ duy nhất: cột mới chỉ có ở 2025 (`F_MBCntry`, `UNDOC_451`, `UNDOC_513`…) được ánh xạ theo User Guide, không theo phân bố dữ liệu.

---

## 2. Đầu vào: những gì Silver dựa vào từ Bronze

### 2.1 Bảng nguồn
| Bảng | Partition | Số dòng 2021 | Ghi chú |
|---|---|---:|---|
| `lakehouse.bronze.nchs__natality_us` | `data_year` | 3.669.928 | 50 bang + DC |
| `lakehouse.bronze.nchs__natality_territories` | `data_year` | 23.458 | PR, GU, VI, AS, MP. Hơn User Guide 10 dòng `RESTATUS = 4` (ngoại lệ đã kiểm chứng) |

### 2.2 Cam kết của Bronze mà Silver dựa vào
Nếu một cam kết dưới đây bị vi phạm, đó là **lỗi của Bronze**: Silver dừng (gate G00) và báo Member 1, không tự sửa.

1. Mỗi `data_year` có đúng một `_source_version` đang dùng; số dòng khớp User Guide (đã kiểm ở `bronze._dq_results`, `row_count_matches_user_guide`).
2. Mọi cột nguồn là `VARCHAR`, cắt đúng vị trí, **chưa trim**; ô trống là chuỗi toàn dấu cách, không phải NULL.
3. `NULL` chỉ có nghĩa là **cột không tồn tại trong layout của năm đó**.
4. Cột kỹ thuật luôn có: `_source`, `_source_file`, `_source_version`, `_ingested_at`, `_batch_id`, `data_year`.
5. Kiểm tra DQ mức `error` của Bronze đều đạt cho batch Silver đọc (kiểm lại bằng `bronze._dq_results`, gate G00).
6. Bronze không xoá/ghi đè một `_source_version` đã bàn giao mà không báo trước (NCHS phát hành lại → version mới).

### 2.3 Cột Bronze Silver sử dụng (2021)
Cột được đọc ít nhất:
- **Thời gian, nơi sinh:** `DOB_YY`, `DOB_MM`, `DOB_WK`, `OCTERR`, `BFACIL3`, `RESTATUS`.
- **Tuổi thai:** `OEGest_Comb`, `OEGest_R10`, `OEGest_R3`, `COMBGEST`, `GESTREC10`, `GESTREC3`, `LMPUSED`, `OBGEST_FLG`, `COMPGST_IMP`.
- **Cân nặng:** `DBWT`, `BWTR12`, `BWTR4`.
- **Trẻ:** `SEX`, `IMP_SEX`, `DPLURAL`, `IMP_PLUR`, `SETORDER_R`, `DMETH_REC`, `ME_ROUT`, `ILIVE`.
- **Mẹ:** `MAGER`, `MAGER9`, `MAGE_IMPFLG`, `MRACE6`, `MHISP_R`, `MRACEHISP`, `MRACEIMP`, `DMAR`, `MAR_IMP`, `MEDUC`, `PAY_REC`, `WIC`, `PRIORLIVE`, `LBO_REC`, `TBO_REC`.
- **Khám thai:** `PRECARE`, `PREVIS`.
- **Thể trạng:** `M_Ht_In`, `BMI`, `PWgt_R`, `WTGAIN`.
- **Hút thuốc:** `CIG_0`…`CIG_3`, `CIG_REC`.
- **Yếu tố nguy cơ:** `RF_PDIAB`, `RF_GDIAB`, `RF_PHYPE`, `RF_GHYPE`, `RF_EHYPE`, `RF_PPTERM`, `RF_INFTR`, `RF_FEDRG`, `RF_ARTEC`, `RF_CESAR`.
- **Cờ báo cáo `F_*`:** các cờ tương ứng với những cột trên (bảng ở mục 7.3).

Toàn bộ cột còn lại vẫn nằm ở Bronze; cần thêm thì bổ sung theo quy tắc **minor**.

### 2.4 Yêu cầu gửi Member 1 (cần trả lời trước khi khoá v1.0.0)
| Mã | Yêu cầu | Lý do | Phương án dự phòng nếu không làm |
|---|---|---|---|
| **R1** | Thêm cột `_source_line` (BIGINT, số thứ tự dòng trong file `.txt`, bắt đầu từ 1) vào `nchs__natality_*` | NCHS không có mã định danh bản ghi; số dòng là cách truy vết duy nhất ổn định về file gốc | Khoá suy ra từ hash nội dung (mục 4.1, phương án B) |
| **R2** | Nguồn mô phỏng có kiểm soát theo mục 9, kèm **manifest lỗi đã cấy** (ground truth) | Đo khả năng phát hiện lỗi của quality gates (recall/precision) | Member 2 tự sinh lỗi trên bản sao Silver 2021, ghi rõ là kiểm thử nội bộ |
| **R3** | Asset `iceberg://lakehouse/bronze/nchs__natality_us` và `…_territories` được phát sau khi DQ Bronze đạt (đã có, cần giữ nguyên tên) | DAG Silver lên lịch theo Asset | Trigger tay |

---

## 3. Quy ước chung cho mọi bảng Silver

### 3.1 Đặt tên, kiểu, lưu trữ
- Bảng: `silver.<entity>`, bảng mã `silver.ref__<tên>`, bảng cách ly `silver.quarantine__<entity>`. Cột `snake_case`, tiếng Anh.
- Iceberg **format v2**; bảng NCHS partition theo `data_year`; bảng nhỏ không partition.
- Kiểu dữ liệu: số đếm/tuần/gram/năm là `INTEGER`; số thập phân dùng `DOUBLE` (BMI, có làm tròn 1 chữ số); cờ nhị phân dùng `BOOLEAN`; mã phân loại là `VARCHAR` **đã trim**, giữ mã gốc; nhãn đọc được nằm ở `ref__nchs_code`, không nhân bản vào bảng fact.
- Đơn vị giữ nguyên nguồn và ghi vào tên cột (`_g`, `_weeks`, `_lb`, `_in`). Không quy đổi pound/inch sang kg/cm ở Silver (Gold làm nếu cần).

### 3.2 Mô hình trạng thái thiếu (missing state)
Mỗi biến lõi có một cột giá trị và một cột trạng thái `<tên>_status` nhận **đúng một** trong các giá trị sau:

| `*_status` | Nghĩa | Giá trị cột | Ví dụ NCHS |
|---|---|---|---|
| `valid` | Có giá trị hợp lệ do nguồn báo cáo | giá trị | `DBWT = '3250'` |
| `imputed` | Có giá trị nhưng NCHS gán thay (có cờ imputed) | giá trị | `MAGER` khi `MAGE_IMPFLG = '1'` |
| `unknown` | Nguồn ghi "không rõ / không nêu" | `NULL` | `OEGest_Comb = '99'`, `DBWT = '9999'`, `RF_* = 'U'` |
| `not_reported` | Khu vực không thu thập mục này (cờ `F_* = '0'`) | `NULL` | `F_CIGS_1 = '0'` |
| `not_applicable` | Câu hỏi không áp dụng | `NULL` | `RF_FEDRG = 'X'` khi không điều trị vô sinh |
| `invalid` | Có giá trị nhưng sai miền/không đọc được; ghi vào `quarantine__birth_event` | `NULL` | `DBWT = '9000'`, `DBWT = '12a4'` |
| `not_in_layout` | Cột không có trong layout năm đó (Bronze NULL) | `NULL` | `F_BFACIL` năm 2021 |

Quy tắc:
- **`NULL` ở cột giá trị không bao giờ đứng một mình**: lý do luôn nằm ở `*_status`.
- **Ngược lại cũng bắt buộc:** khi `*_status` là `not_in_layout`, `not_reported`, `not_applicable`, `unknown` hoặc `invalid` thì cột giá trị **phải** `NULL`, kể cả khi file NCHS vẫn có mã ở khu vực không báo cáo (giá trị gốc còn ở Bronze). Test `assert_missing_value_is_null` kiểm mọi cặp cột. Bản ≤ 0.2.1 vi phạm quy tắc này với các biến có cờ `F_*` (mục 12, lịch sử 0.3.0).
- Thứ tự ưu tiên khi xác định trạng thái: `not_in_layout` → `not_reported` → `not_applicable` → `unknown` → `invalid` → `imputed` → `valid`.
- Biến phụ (không có `_status` riêng) dùng chung quy tắc ánh xạ mã nhưng chỉ có cột giá trị; ghi rõ trong `schema.yml`.

### 3.3 Cột lineage bắt buộc
Mọi bảng cá thể của Silver có:

| Cột | Kiểu | Nguồn |
|---|---|---|
| `record_key` | VARCHAR | mục 4.1 |
| `source_system` | VARCHAR | `'nchs_natality'` (hoặc `sim_*` cho nguồn mô phỏng, mục 9) |
| `source_file_kind` | VARCHAR | `'us'` hoặc `'territories'` |
| `_source_version` | VARCHAR | Bronze |
| `_source_file` | VARCHAR | Bronze |
| `_batch_id` | VARCHAR | Bronze; nối với `bronze._ingestion_log` |
| `_source_line` | BIGINT | Bronze (nếu R1 được chấp nhận), ngược lại NULL |
| `source_row_hash` | VARCHAR | SHA-256 (hex) của toàn bộ cột nguồn theo thứ tự layout, NULL → `''` |
| `silver_contract_version` | VARCHAR | ví dụ `'0.1.0'` |
| `_silver_loaded_at` | TIMESTAMP(6) WITH TIME ZONE | thời điểm dbt/Spark ghi |

Từ `record_key` lần ngược được về: dòng Bronze (`source_row_hash` hoặc `_source_line`) → batch nạp (`_batch_id`) → file gốc và SHA-256 (`_source_file`, `bronze._ingestion_log`).

---

## 4. Grain và khoá

### 4.1 `record_key`
**Grain của `birth_event`: một dòng = một bản ghi khai sinh trong file NCHS** (một ca sinh sống). Đa thai là nhiều dòng.

- **Phương án A (khi R1 được chấp nhận, khuyến nghị):**
  `record_key = 'nchs:' || source_file_kind || ':' || data_year || ':' || _source_line`
  Ổn định, đọc được, truy thẳng về dòng trong file.
- **Phương án B (dự phòng):**
  `record_key = to_hex(sha256(source_system | source_file_kind | data_year | _source_version | source_row_hash | dup_ordinal))`,
  trong đó `dup_ordinal = row_number() OVER (PARTITION BY data_year, source_file_kind, source_row_hash ORDER BY source_row_hash)`.
  Các dòng giống hệt nhau không phân biệt được với nhau, nên thứ tự giữa chúng không ảnh hưởng đến kết quả; khoá vẫn tất định giữa các lần chạy với cùng `_source_version`.
- Khi NCHS phát hành lại một năm (`_source_version` mới), `record_key` của năm đó **có thể đổi**. Đây là thay đổi dữ liệu có báo trước, không phải thay đổi contract.
- Khoá **không** mang thông tin định danh và không dùng để liên kết với nguồn cá thể khác (điều khoản NCHS, `docs/compliance.md`).

### 4.2 Quan hệ
- `maternal_factor.record_key` → `birth_event.record_key`: **1–1**, tập khoá bằng nhau.
- `quarantine__birth_event.record_key` → bản ghi Bronze (kể cả bản ghi bị loại, không có trong `birth_event`).
- `birth_event` không UNION với NCHS Linked (`docs/handoff.md` bẫy 2).

---

## 5. Đặc tả bảng

### 5.1 `silver.ref__nchs_code`
Dbt seed (CSV trong repo), sinh từ User Guide **của đúng năm**.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `variable` | VARCHAR | Tên cột Bronze, chữ thường (`dbwt`, `rf_pdiab`) |
| `code` | VARCHAR | Mã đã trim (`'1'`, `'99'`, `'U'`, `''` cho ô trống) |
| `label_en` | VARCHAR | Nhãn theo User Guide |
| `label_vi` | VARCHAR | Nhãn tiếng Việt (tuỳ chọn) |
| `missing_state` | VARCHAR | `valid` / `unknown` / `not_applicable` / `invalid`, theo mục 3.2 |
| `valid_from_year`, `valid_to_year` | INTEGER | Khoảng năm mã có hiệu lực |

- Khoá: (`variable`, `code`, `valid_from_year`). Test: `unique` khoá, `accepted_values` cho `missing_state`.
- Biến liên tục (`dbwt`, `oegest_comb`, `mager`…) chỉ khai báo **mã đặc biệt** (`9999`, `99`); miền giá trị hợp lệ khai ở mục 7.1.

### 5.2 `silver.birth_event`
Partition `data_year`. Materialization: `incremental`, chiến lược **thay partition theo năm**: pre-hook `DELETE … WHERE data_year IN (var data_years)` (xoá theo partition, chỉ sửa metadata) rồi `append`. Xử lý **từng năm một** (biến dbt `data_years`). Không dùng `merge` theo `record_key` vì MERGE 3,6 triệu khoá vượt 512 MB bộ nhớ truy vấn của Trino. Kết quả vẫn idempotent (chạy lại cùng năm cho cùng kết quả). Áp dụng chung cho các bảng staging và `quarantine__birth_event`.

**Giới hạn tài nguyên (đo 07/12/2026 trên Trino 1 GB heap, 512 MB/query):** chạy `dbt build` với `--threads 1` (hai model NCHS song song làm Trino hết heap và tự khởi động lại); các model NCHS đặt `SET SESSION` một writer, `task_concurrency = 2` (macro `trino_low_memory_session`). Silver 2021 (3.693.386 dòng) dựng xong trong khoảng 3–4 phút.

| Cột | Kiểu | Null? | Quy tắc |
|---|---|---|---|
| `record_key` | VARCHAR | không | mục 4.1 |
| `data_year` | INTEGER | không | Bronze `data_year` |
| `birth_year` | INTEGER | không | `DOB_YY`; phải bằng `data_year` (G03) |
| `birth_month` | INTEGER | không | `DOB_MM`, 1–12 |
| `birth_weekday` | INTEGER | không | `DOB_WK`, 1 = Chủ nhật … 7 = Thứ bảy |
| `geo_scope` | VARCHAR | không | `'US'` (file US) / `'TERRITORY'` |
| `territory_code` | VARCHAR | có | `OCTERR` đã trim với file lãnh thổ; NULL với file US |
| `residence_status` | VARCHAR | không | `RESTATUS` (`'1'`…`'4'`) |
| `birth_place_recode` | VARCHAR | có | `BFACIL3` |
| `gestational_age_weeks` | INTEGER | có | `OEGest_Comb`; `99` → NULL (`unknown`); ngoài 17–47 → `invalid` |
| `gestational_age_status` | VARCHAR | không | mục 3.2 |
| `ga_method` | VARCHAR | không | `'obstetric_estimate'` khi có `gestational_age_weeks`, ngược lại `'unknown'` |
| `gestational_age_weeks_lmp` | INTEGER | có | `COMBGEST`; `99` → NULL. **Không gộp** với cột OE |
| `gestational_age_category` | VARCHAR | có | Từ `gestational_age_weeks` (mục 6.1) |
| `is_preterm` | BOOLEAN | có | `gestational_age_weeks < 37`; NULL khi không rõ tuổi thai |
| `birth_weight_g` | INTEGER | có | `DBWT`; `9999` → NULL (`unknown`); ngoài 227–8165 → `invalid` |
| `birth_weight_status` | VARCHAR | không | mục 3.2 |
| `bw_method` | VARCHAR | không | `'measured'` khi có `birth_weight_g`, ngược lại `'unknown'` |
| `birth_weight_category` | VARCHAR | có | mục 6.2 |
| `is_lbw`, `is_vlbw`, `is_elbw` | BOOLEAN | có | < 2500 / < 1500 / < 1000 g; NULL khi không rõ cân nặng |
| `infant_sex` | VARCHAR | có | `SEX` (`'M'`/`'F'`); NULL chỉ khi `invalid` (G04) |
| `infant_sex_status` | VARCHAR | không | `imputed` khi `IMP_SEX` đánh dấu |
| `plurality` | INTEGER | không | `DPLURAL` 1–4 (4 = ≥ 4) |
| `plurality_status` | VARCHAR | không | `imputed` khi `IMP_PLUR` đánh dấu |
| `is_singleton` | BOOLEAN | không | `plurality = 1` |
| `birth_order_in_set` | INTEGER | có | `SETORDER_R` 1–5 (`5` = thứ 5 trở đi); `9` → NULL (đơn thai hoặc không rõ: 3.552.604 ca đơn thai năm 2021 đều mang mã `9`) |
| `delivery_method` | VARCHAR | có | `DMETH_REC`: `'vaginal'` / `'cesarean'`; `9` → NULL |
| `infant_living_at_report` | BOOLEAN | có | `ILIVE` `Y`/`N`; `U` → NULL |
| `in_cohort_occurrence` | BOOLEAN | không | mục 6.3 |
| `in_cohort_resident` | BOOLEAN | không | mục 6.3 |
| `in_us_total` | BOOLEAN | không | mục 6.3 |
| `sample_weight` | DOUBLE | không | `1.0`: NCHS là toàn bộ ca sinh, không phải khảo sát |
| `strata`, `cluster` | VARCHAR | có | Luôn NULL với NCHS (để thống nhất với nguồn khảo sát sau này) |
| `quality_flags` | ARRAY(VARCHAR) | không | Mảng rỗng nếu không có cờ; giá trị ở mục 7.4 |
| cột lineage | | | mục 3.3 |

### 5.3 `silver.maternal_factor`
Partition `data_year`, 1–1 với `birth_event`. Mỗi biến có cột trạng thái theo mục 3.2.

| Nhóm | Cột Silver (kiểu) | Bronze |
|---|---|---|
| Khoá | `record_key`, `data_year` | |
| Tuổi | `mother_age_years` INTEGER, `mother_age_status`; `mother_age_group9` VARCHAR | `MAGER` (`12` = ≤ 12, `50` = ≥ 50: giữ mã, ghi trong `schema.yml`), `MAGE_IMPFLG`, `MAGER9` |
| Chủng tộc, Hispanic | `mother_race6`, `mother_hispanic`, `mother_race_hispanic` VARCHAR (mỗi cột có `_status`) | `MRACE6` (1–6, không có mã không rõ: thiếu thì NCHS gán, cờ `MRACEIMP`); `MHISP_R` (0 không Hispanic, 1–5, `9` không rõ, cờ `F_MHISP`); `MRACEHISP` (1–7, `8` không rõ) |
| Hôn nhân | `marital_status` VARCHAR (`married` / `unmarried`), `marital_status_status` | `DMAR`, `MAR_IMP`, `F_MAR_P`. `DMAR` trống + `F_MAR_P = '0'` → `not_reported` (2021: 420.015 / 421.088 ô trống thuộc khu vực không thu thập); trống còn lại → `unknown` |
| Học vấn | `mother_education` VARCHAR, `mother_education_status` | `MEDUC` (`9` → unknown), `F_MEDUC` |
| Chi trả, WIC | `payment_source`, `wic` | `PAY_REC` + `F_PAY_REC`; `WIC` + `F_WIC` |
| Tiền sử sinh | `prior_live_births` INTEGER, `live_birth_order`, `total_birth_order` | `PRIORLIVE` (0–98, `99` → NULL), `LBO_REC` / `TBO_REC` (1–8, `8` = từ 8 trở lên, `9` → NULL) |
| Khám thai | `prenatal_care_start_month` INTEGER, `prenatal_visits` INTEGER (+ `_status`) | `PRECARE` + `F_MPCB`; `PREVIS` + `F_TPCV` |
| Thể trạng | `height_in`, `prepregnancy_weight_lb`, `weight_gain_lb` INTEGER; `bmi` DOUBLE (+ `_status`) | `M_Ht_In` + `F_M_HT`; `PWgt_R` + `F_PWGT`; `WTGAIN` + `F_WTGAIN`; `BMI` + `F_M_HT` (UG2021 vị trí 287: "Use reporting flag in field 282") |
| Recode nguồn (0.3.0) | `bmi_recode6` VARCHAR (`1`–`6`), `weight_gain_recode5` VARCHAR (`1`–`5`) (+ `_status`) | `BMI_R` (`9` không rõ) + `F_M_HT`; `WTGAIN_REC` (`9` không rõ) + `F_WTGAIN`. Nhãn ở `ref__nchs_code`. `WTGAIN_REC` là mức tăng cân tuyệt đối trên giấy khai sinh, **không** phải phân loại theo khuyến nghị BMI |
| Hút thuốc | `cigarettes_prepregnancy`, `cigarettes_tri1`, `cigarettes_tri2`, `cigarettes_tri3` INTEGER; `smoked_during_pregnancy` BOOLEAN (+ `_status`) | `CIG_0`…`CIG_3` + `F_CIGS_0`…`F_CIGS_3`; `CIG_REC` + `F_TOBACO` |
| Yếu tố nguy cơ (BOOLEAN + `_status`) | `prepregnancy_diabetes`, `gestational_diabetes`, `prepregnancy_hypertension`, `gestational_hypertension`, `eclampsia`, `prior_preterm_birth`, `infertility_treatment`, `fertility_drugs`, `assisted_reproduction`, `prior_cesarean` | `RF_*` + cờ `F_*` (mục 7.3) |
| Lineage | mục 3.3 | |

### 5.4 `silver.quarantine__birth_event`
Partition `data_year`. Mỗi lần vi phạm của một bản ghi theo một quy tắc là **một dòng**.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `record_key` | VARCHAR | Khoá theo mục 4.1 (cả bản ghi bị loại) |
| `data_year`, `source_system`, `source_file_kind` | | |
| `rule_id` | VARCHAR | Mã quy tắc ở mục 8 (`G05`…) |
| `severity` | VARCHAR | `error` / `warning` |
| `action` | VARCHAR | `excluded` (bản ghi không vào `birth_event`), `nulled` (giá trị chuyển NULL, `*_status = invalid`), `flagged` (giữ nguyên, thêm `quality_flags`) |
| `column_name` | VARCHAR | Cột vi phạm (NULL nếu vi phạm cả bản ghi) |
| `observed_value` | VARCHAR | Giá trị gốc chưa trim |
| `reason` | VARCHAR | Mô tả ngắn, tiếng Anh |
| `detected_at` | TIMESTAMP(6) WITH TIME ZONE | |
| lineage | | `_source_version`, `_batch_id`, `_source_line`, `source_row_hash`, `silver_contract_version` |

Bảng này chứa dữ liệu cá thể nên **chỉ dùng nội bộ**; không đưa lên dashboard. Dashboard dùng `dq_metrics`.

### 5.5 `silver.dq_metrics`
Không partition. Mỗi lần chạy Silver **ghi thêm** (append), không ghi đè, để theo dõi theo thời gian và so sánh trước/sau.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `run_id` | VARCHAR | `invocation_id` của dbt hoặc `run_id` của Airflow |
| `measured_at` | TIMESTAMP(6) WITH TIME ZONE | |
| `stage` | VARCHAR | `before_cleaning`: đọc mã gốc kiểu "ngây thơ" trên mọi dòng Bronze (mã `99`/`9999` coi như số, dòng không rõ / không thu thập vẫn nằm trong mẫu số) / `after_cleaning`: cùng chỉ số theo định nghĩa contract trên Silver, cộng tỷ lệ trạng thái thiếu và số đếm quarantine |
| `table_name` | VARCHAR | `birth_event`, `maternal_factor` |
| `source_system`, `source_file_kind` | VARCHAR | |
| `data_year` | INTEGER | |
| `variable` | VARCHAR | Tên cột Silver, hoặc `'*'` cho chỉ số cả bảng |
| `metric` | VARCHAR | `row_count`, `duplicate_row_count`; cặp trước/sau: `ptb_rate`, `lbw_rate`, `mean` (tuổi thai, cân nặng), `smoking_rate`, `unmarried_rate`, `bachelor_or_higher_rate`; trạng thái: `unknown_rate`, `not_reported_rate`, `not_applicable_rate`, `imputed_rate`, `invalid_rate`; quarantine: `excluded_count`, `nulled_count`, `flagged_count` |
| `numerator`, `denominator` | BIGINT | Luôn lưu cả hai |
| `metric_value` | DOUBLE | Tỷ lệ (%) = `100 × numerator / denominator`; trung bình = `numerator / denominator`; số đếm khi không có mẫu số |
| `threshold` | DOUBLE | Ngưỡng áp dụng, nếu có |
| `status` | VARCHAR | `pass` / `warn` / `fail` cho chỉ số có kiểm tra (G10, `invalid_rate`, `excluded_count`, dòng trùng), `info` cho chỉ số chỉ để theo dõi. Test `assert_dq_metrics_latest_run_has_no_fail` chặn lần đo mới nhất có `fail` |
| `rule_id` | VARCHAR | Nếu chỉ số gắn với một quy tắc |
| `silver_contract_version` | VARCHAR | |

Đây là bảng tổng hợp, không có dữ liệu cá thể; số đếm có thể nhỏ (ví dụ `invalid` = 3). Nếu Member 6 công bố bảng này ra ngoài nhóm, Gold phải ẩn ô nhỏ hơn 10 trước (CLAUDE.md mục 6).

### 5.6 `silver.country_indicator` và `silver.ref__country`
Nguồn: `who_gho__observations` (+ `__countries`), `unicef__nutrition_observations`, `worldbank__wdi_observations` (+ `__countries`, `__indicators`). Chỉ lấy **`_source_version` mới nhất** của từng bảng (mỗi version là ảnh chụp đầy đủ). Không partition, dựng lại toàn bộ (`materialized = table`).

**Grain:** một dòng = nguồn × mã chỉ số nguồn × khu vực (`source_area_type`, `area_code`) × năm (`data_year`).

| Cột | Kiểu | Quy tắc |
|---|---|---|
| `indicator_key` | VARCHAR | SHA-256 của khoá grain |
| `source_system` | VARCHAR | `who_gho` / `unicef` / `worldbank_wdi` |
| `source_indicator_code`, `indicator_code`, `indicator_name` | VARCHAR | Mã chung: `ptb_rate_pct`, `ptb_births`, `lbw_prevalence_pct`; WDI giữ mã nguồn dạng `sh_dyn_nmrt` |
| `area_type` | VARCHAR | `country` / `region` / `income_group` / `world` (WHO `SpatialDimType`, UNICEF `REPORTING_LVL`, WDI `region = Aggregates`) |
| `area_code`, `country_iso3`, `area_name` | VARCHAR | `country_iso3` chỉ có khi `area_type = country`: khoá nối giữa các nguồn |
| `data_year` | INTEGER | Năm tham chiếu (cùng tên với NCHS) |
| `indicator_value`, `value_low`, `value_high` | DOUBLE | `value_status`: `valid` / `unknown` (nguồn để trống) / `invalid` (không phải số, % ngoài 0–100) |
| `unit` | VARCHAR | `percent`, `births`; WDI: NULL (đơn vị nằm trong `indicator_name`) |
| `estimate_type` | VARCHAR | `modelled` (WHO, UNICEF: ước tính mô hình) / `source_series` (WDI) |
| `is_primary_source` | BOOLEAN | `FALSE` cho WHO `LBW_PREVALENCE`: cùng bộ UNICEF-WHO Joint LBW Estimates với UNICEF `NT_BW_LBW` (UNICEF giữ 4 chữ số và khoảng tin cậy). **Không cộng hay trung bình hai nguồn** |
| lineage | | `_source_version`, `_source_file`, `_batch_id`, `silver_contract_version`, `_silver_loaded_at` |

- WDI: dòng không có `value` là năm không có số liệu, **không** đưa vào Silver (167.016 dòng).
- `ref__country`: `iso3`, `iso2`, `country_name`, `who_region_code`, `who_region`, `wb_region`, `wb_income_group` (`LIC`/`LMC`/`UMC`/`HIC`), `is_aggregate`.
- Test: khoá grain duy nhất; (`indicator_code`, `area_type`, `area_code`, `data_year`) duy nhất trên `is_primary_source`; đối soát số dòng với Bronze; mốc Việt Nam 2020 (UNICEF LBW 6,3112 %, WHO PTB 8,59 %).

### 5.7 `silver.infant_outcome`
Nguồn: `nchs__linked_num_us`, `nchs__linked_num_territories` (file numerator: ca tử vong trẻ < 1 tuổi đã nối với giấy khai sinh; period 2023 và 2024; lãnh thổ chỉ có PR, GU). **Không UNION với `birth_event`**: file denominator của Linked chính là các ca sinh Natality (`docs/handoff.md` bẫy 2), nên mẫu số lấy từ `silver.birth_event` cùng năm.

| Cột | Kiểu | Quy tắc |
|---|---|---|
| `record_key` | VARCHAR | Như mục 4.1 phương án B, `source_system = nchs_linked` |
| `data_year` | INTEGER | Năm period của file (năm tử vong) |
| `gestational_age_weeks` (+ `_status`), `is_preterm`, `gestational_age_category`, `ga_method` | | `OEGest_Comb`, như `birth_event` |
| `birth_weight_g` (+ `_status`), `bw_method`, `is_lbw`/`is_vlbw`/`is_elbw` | | `BRTHWGT` (tên khác Natality). `BWTIMP = 1` → `imputed`, `bw_method = unknown`, cờ `bw_imputed` |
| `death_year`, `death_month`, `age_at_death_days` (+ `_status`) | INTEGER | `DOD_YY`, `DOD_MM`, `AGEDX` 0–364 |
| `age_at_death_group`, `is_neonatal_death` | | `early_neonatal` < 7 ngày, `late_neonatal` 7–27, `postneonatal` 28–364 |
| `underlying_cause_icd10`, `cause_recode_130` | VARCHAR | `UCOD`, `UCODR130` |
| `sample_weight` | DOUBLE | `RECWT`: **chỉ dùng cho tỷ suất period**, không dùng cho cohort |
| `cohort_seqnum`, `cohort_death_year` | | `CO_SEQNUM`, `CO_YOD`: khoá cohort nội bộ NCHS Linked |
| `in_us_total`, `in_cohort_resident`, `quality_flags`, lineage | | |

- **Tỷ suất tử vong trẻ dưới 1 tuổi (period)** = `1000 × sum(sample_weight) / count(birth_event)` cùng năm, cùng cohort. 2024 US: 20.081 / 3.638.436 = **5,52 ‰** (khớp User Guide).
- Test: đối soát số dòng với Bronze theo năm và file; tổng trọng số 2024 US = 20.081.

### 5.8 `silver.signal_record` và `silver.signal_sample`
Nguồn: `physionet__tpehg_records`, `physionet__tpehg_signals`, `stream__tpehg_signal`. Bộ PhysioNet TPEHG (Slovenia, 300 bản ghi) là **mẫu nghiên cứu có chọn lọc**: không dùng để ước tính tỷ lệ PTB.

- `signal_record`: một dòng một bản ghi. `gestational_age_at_birth_weeks`, `is_preterm` (`< 37`, đúng 38/300), `gestational_age_at_recording_weeks`, `recording_group` (`early` < 26 tuần / `late`), trường lâm sàng (`None` → NULL, `_status = unknown`), thông số tín hiệu, `streamed_seconds`, `is_stream_complete`. `ga_method = unknown`.
- `signal_sample`: một dòng = bản ghi × giây (`second_index`) × tín hiệu (20 mẫu ADC + mV = `(adc − adc_zero) / adc_gain`). Mỗi lần replayer khởi động lại phát lại với `session` mới: **giữ bản nhận đầu tiên** của (bản ghi, giây), số lần nhận ở `n_deliveries`. `in_filter_transient` đánh dấu 180 giây đầu/cuối của kênh đã lọc (cần bỏ, theo PhysioNet).
- Test: 300 bản ghi, 38 sinh non; (bản ghi, giây, tín hiệu) duy nhất; bản ghi đã stream phải đủ số giây.

**Dựng lại mục 5.6–5.8:** `docker compose exec airflow dbt build -s silver_multisource --threads 1` (vài chục giây). DAG `silver_multisource` chạy theo Asset của các bảng Bronze batch trên (tạo ở trạng thái tạm dừng).

---

## 6. Định nghĩa nghiệp vụ (theo `docs/definitions.md`)

### 6.1 Tuổi thai, PTB
- **Biến chuẩn:** `gestational_age_weeks` từ `OEGest_Comb` (ước tính sản khoa, `ga_method = obstetric_estimate`). `COMBGEST` (LMP) chỉ để so sánh, không dùng tính PTB.
- `is_preterm = gestational_age_weeks < 37`; NULL khi tuổi thai không rõ hoặc không hợp lệ.
- `gestational_age_category`:

| Giá trị | Tuổi thai (tuần) |
|---|---|
| `extremely_preterm` | < 28 |
| `very_preterm` | 28–31 |
| `moderate_preterm` | 32–33 |
| `late_preterm` | 34–36 |
| `term` | 37–41 |
| `post_term` | ≥ 42 |

- **Mẫu số tỷ lệ PTB** = số ca có `is_preterm IS NOT NULL`. Số ca không rõ tuổi thai được báo riêng (`dq_metrics.unknown_rate`), không cộng vào tử số hay mẫu số.
- Kiểm tra chéo: `OEGest_R3` (`1` < 37, `2` ≥ 37, `3` không rõ) phải nhất quán với `is_preterm` (G06).

### 6.2 Cân nặng, LBW
- `birth_weight_g` từ `DBWT` (gam, `bw_method = measured`).
- `birth_weight_category`: `elbw` < 1000; `vlbw` 1000–1499; `lbw` 1500–2499; `normal` 2500–3999; `macrosomia` ≥ 4000. Các cờ `is_lbw` / `is_vlbw` / `is_elbw` **lồng nhau** (một ca ELBW có cả ba cờ đều `true`).
- **Mẫu số tỷ lệ LBW** = số ca có `is_lbw IS NOT NULL`.

### 6.3 Cohort (cờ, không lọc sẵn)
Silver **giữ mọi bản ghi hợp lệ** và gắn cờ; Member 4 chọn cohort khi tính KPI.

| Cờ | Định nghĩa | Dùng khi |
|---|---|---|
| `in_cohort_occurrence` | `true` với mọi bản ghi | Số theo nơi xảy ra (gồm cư dân nước ngoài) |
| `in_cohort_resident` | `residence_status <> '4'` | Khớp các bảng CDC công bố theo nơi cư trú |
| `in_us_total` | `geo_scope = 'US'` | Số "United States" của CDC **không gồm** lãnh thổ |
| (dùng `is_singleton`) | `plurality = 1` | Phân tích đơn thai, SGA theo INTERGROWTH-21st |

**Số đối chiếu chính thức cho Silver** (team-guide A8: file US, mọi bản ghi, mẫu số là ca đã biết): 2021 PTB **10,48 %**, LBW **8,52 %**. Gate G10 so với cohort `in_us_total = true AND in_cohort_occurrence = true`.

---

## 7. Quy tắc ánh xạ mã

### 7.1 Biến lõi
Mọi giá trị được `trim` trước khi so sánh. "Trống" = chuỗi rỗng sau trim.

| Biến Bronze | Hợp lệ | `unknown` | `not_applicable` | Khác (→ `invalid`) |
|---|---|---|---|---|
| `OEGest_Comb` | 17–47 | `99`, trống | — | số ngoài miền, không phải số |
| `OEGest_R3` | `1`, `2` | `3` | — | khác |
| `COMBGEST` | 17–47 | `99`, trống | — | |
| `DBWT` | 227–8165 | `9999`, trống | — | số ngoài miền, không phải số |
| `BWTR4` | `1`–`3` | `4` | — | |
| `SEX` | `M`, `F` | — | — | khác |
| `DPLURAL` | `1`–`4` | — | — | khác |
| `MAGER` | 12–50 | — | — | khác |
| `RESTATUS` | `1`–`4` | — | — | khác |
| `DOB_MM` | `01`–`12` | — | — | khác |
| `RF_*`, `CIG_REC`, `WIC`, `ILIVE`, `AB_*` | `Y` → true, `N` → false | `U` | `X` | trống khi cờ `F_*` = `1` → `invalid` |
| `CIG_0`…`CIG_3` | `00`–`98` (`98` = ≥ 98) | `99` | — | |
| `MEDUC` | `1`–`8` | `9` | — | |
| `PAY_REC` | `1`–`4` | `9` | — | |
| `DMETH_REC` | `1`, `2` | `9` | — | |
| `PRECARE` | `00`–`10` (`00` = không khám thai) | `99` | — | |
| `PREVIS` | `00`–`98` | `99` | — | |
| `M_Ht_In` | 30–78 | `99` | — | |
| `PWgt_R` | 75–375 | `999` | — | |
| `WTGAIN` | `00`–`98` (`98` = ≥ 98) | `99` | — | |
| `BMI` | 13.0–69.9 | `99.9` | — | |

⚠️ Miền hợp lệ của `PWgt_R`, `BMI`, `PRECARE`, `SETORDER_R`, `DMAR`, `MRACE*`, `BFACIL3` **phải được đối chiếu với User Guide 2021** khi viết `ref__nchs_code`; số ở bảng trên là đề xuất, sẽ chốt ở v1.0.0.

### 7.2 Gộp cột đổi tên
- `F_FACILITY` (2016–2021) và `F_BFACIL` (2022–2025) ở cùng vị trí 33 → một cột `birth_place_reporting_flag` = `coalesce(F_BFACIL, F_FACILITY)`.
- `UNDOC_451` (chỉ 2025) giữ tên trung tính ở Bronze; ở Silver (nếu cần dùng) ánh xạ thành cờ báo cáo APGAR 10 phút, kèm ghi chú nguồn là User Guide Linked 24PE23CO.

### 7.3 Cờ báo cáo `F_*` (biến → cờ)
Khi cờ = `'0'` thì biến có trạng thái `not_reported`, bất kể giá trị biến.

| Biến | Cờ | Biến | Cờ |
|---|---|---|---|
| `RF_PDIAB` | `F_RF_PDIAB` | `CIG_0`…`CIG_3` | `F_CIGS_0`…`F_CIGS_3` |
| `RF_GDIAB` | `F_RF_GDIAB` | `CIG_REC` | `F_TOBACO` |
| `RF_PHYPE` | `F_RF_PHYPER` | `M_Ht_In` | `F_M_HT` |
| `RF_GHYPE` | `F_RF_GHYPER` | `PWgt_R` | `F_PWGT` |
| `RF_EHYPE` | `F_RF_ECLAMP` | `WTGAIN` | `F_WTGAIN` |
| `RF_PPTERM` | `F_RF_PPB` | `PRECARE` | `F_MPCB` |
| `RF_INFTR` | `f_RF_INFT` | `PREVIS` | `F_TPCV` |
| `RF_FEDRG` | `F_RF_INF_DRG` | `WIC` | `F_WIC` |
| `RF_ARTEC` | `F_RF_INF_ART` | `MEDUC` | `F_MEDUC` |
| `RF_CESAR` | `F_RF_CESAR` | `PAY_REC` | `F_PAY_REC` |
| `DMETH_REC` | `F_DMETH_REC` | `MHISP_R` | `F_MHISP` |

### 7.4 Giá trị `quality_flags`
| Cờ | Nguồn |
|---|---|
| `mother_age_imputed` | `MAGE_IMPFLG` |
| `mother_race_imputed` | `MRACEIMP` |
| `marital_status_imputed` | `MAR_IMP` |
| `plurality_imputed` | `IMP_PLUR` |
| `sex_imputed` | `IMP_SEX` |
| `lmp_gestation_imputed` | `COMPGST_IMP` (chỉ ảnh hưởng `COMBGEST`) |
| `ptb_recode_mismatch` | G06 |
| `bw_recode_mismatch` | G07 |
| `ga_bw_implausible` | G08 |
| `set_order_exceeds_plurality` | G09 |
| `exact_duplicate_row` | G11 |

---

## 8. Quality gates
`error` ở mức **bảng/năm** ⇒ `dbt build` báo lỗi, DAG thất bại và **không phát Asset Silver**, nên Gold không tự chạy theo dữ liệu lỗi. Lưu ý ở v0.1: bảng đã được ghi trước khi test chạy (dbt test chạy sau model). Muốn quay lại bản trước thì dùng lịch sử snapshot của Iceberg (`docs/runbook/teamwork.md` mục 1.4). Cách chặn hẳn việc ghi là Write–Audit–Publish, thuộc phần Sau MVP. Vi phạm ở mức **bản ghi/giá trị** xử lý theo cột "Hành động" và ghi vào `quarantine__birth_event`.

| ID | Quy tắc | Mức | Hành động |
|---|---|---|---|
| G00 | Bronze của `data_year` có DQ `error` chưa đạt, hoặc nhiều hơn một `_source_version` | error | Dừng |
| G01 | **Đối soát số dòng:** `count(birth_event) + count(DISTINCT record_key bị excluded) = count(Bronze)` theo năm và file | error | Dừng |
| G02 | `record_key` duy nhất, không NULL; `maternal_factor` có cùng tập khoá | error | Dừng |
| G03 | `DOB_YY` ≠ `data_year`, hoặc `DOB_MM` ngoài 01–12 | error | `excluded` |
| G04 | Mã nằm ngoài `ref__nchs_code` (biến phân loại) | warning | `nulled` |
| G05 | Giá trị biến liên tục ngoài miền ở mục 7.1 hoặc không phải số | warning | `nulled` |
| G06 | `OEGest_R3` mâu thuẫn với `gestational_age_weeks < 37` (bỏ qua khi tuổi thai đã `invalid`, vì G05 đã ghi) | warning | `flagged` (`is_preterm` vẫn theo `OEGest_Comb`) |
| G07 | `BWTR4` mâu thuẫn với `birth_weight_g` (bỏ qua khi cân nặng đã `invalid`) | warning | `flagged` |
| G08 | Cặp tuổi thai–cân nặng bất hợp lý (tiêu chí Alexander et al. 1996, bảng ngưỡng chốt ở v1.0.0). **Chưa cài**, chờ D5 | warning | `flagged` |
| G09 | `birth_order_in_set > plurality` khi `plurality < 4` (`DPLURAL = 4` là từ bốn thai trở lên) | warning | `flagged` |
| G10 | **Đối chiếu KPI:** PTB/LBW 2021 (cohort ở mục 6.3) lệch so với 10,48 % / 8,52 % quá **±0,02 điểm %** | error | Dừng |
| G11 | Dòng giống hệt nhau trong cùng năm/file (`source_row_hash` trùng) | warning | `flagged` (không loại: NCHS không có ID nên không chứng minh được là bản ghi lặp) |
| G12 | `unknown_rate` / `invalid_rate` của biến lõi tăng quá 2 lần so với 2021 | warning | Ghi `dq_metrics` |
| G13 | Lệch schema: tập cột Bronze của năm khác với layout YAML của năm đó | error | Dừng |

Mọi gate ghi kết quả vào `dq_metrics` (`rule_id`, `status`).

**Before/After Cleaning:** cùng một bộ `metric` được đo hai lần (`stage = before_cleaning` và `after_cleaning`). Báo cáo bảo vệ dùng chênh lệch giữa hai lần đo, ví dụ tỷ lệ PTB nếu coi `99` là số (sai) so với tỷ lệ đúng.

---

## 9. Nguồn mô phỏng và dữ liệu lỗi giả lập (cần Member 1 xác nhận, R2)
Mục tiêu: chứng minh tích hợp đa nguồn và đo hiệu quả quality gate, **không** tạo số liệu y tế mới.

1. **Gắn nhãn:** `source_system` có tiền tố `sim_` (ví dụ `sim_registry_a`). Mọi bảng có cột `is_simulated` BOOLEAN.
2. **Tách bảng:** Silver ghi nguồn mô phỏng vào `silver.sim__birth_event`, `silver.sim__maternal_factor`, `silver.sim__quarantine` (cùng schema). **Không ghi** vào `silver.birth_event`, để Gold/KPI không thể trộn nhầm.
3. **Quan hệ với dữ liệu gốc:** mỗi bản ghi mô phỏng mang `origin_record_key` trỏ về bản ghi NCHS 2021 sinh ra nó, để đối chiếu sau khi làm sạch.
4. **Kịch bản lỗi tối thiểu**, mỗi kịch bản có manifest đáp án (`record_key`, `error_type`, `column`):

| Kịch bản | Ví dụ | Gate phải bắt |
|---|---|---|
| Lệch schema | đổi tên cột, đổi đơn vị cân nặng sang pound, thêm/bớt cột | G13, G05 |
| Thiếu dữ liệu | thay giá trị bằng trống / `99` / `NULL` với tỷ lệ cho trước | G12, `dq_metrics` |
| Trùng lặp | dòng lặp y hệt; lặp gần giống (khác `_batch_id`) | G11, G02 |
| Xung đột | cùng `origin_record_key` ở hai nguồn nhưng khác `DBWT` | quy tắc xung đột (mục 12, D6) |
| Sai miền / mâu thuẫn | `DBWT = 9000`, `OEGest_R3` ngược với `OEGest_Comb` | G05, G06, G07 |

5. **Chỉ số báo cáo:** recall và precision của từng gate trên manifest; ghi vào `dq_metrics` với `source_system = sim_*`.

---

## 10. Giao diện cho bên tiếp nhận
- **Cách đọc:** chỉ đọc (`SELECT`) qua Trino `lakehouse.silver.*` hoặc dbt `ref()`. Không ghi vào namespace `silver`.
- **Dựng lại:** `docker compose exec airflow dbt seed` rồi `docker compose exec airflow dbt build -s silver --vars '{data_years: [2021]}'` (mỗi lần một năm); idempotent, chạy lại cho cùng kết quả với cùng `_source_version`.
- **Lên lịch:** DAG `silver_birth_event` (`orchestration/dags/silver_birth_event.py`, tạo ở trạng thái tạm dừng cho đến khi contract được duyệt) chạy theo Asset Bronze (R3), tham số `data_years` (mặc định `[2021, 2022, 2023, 2024]`, mỗi năm một lần `dbt build`), phát `Asset("iceberg://lakehouse/silver/birth_event")` và `…/silver/quarantine__birth_event` khi mọi gate đạt (`…/maternal_factor` thêm khi có bảng).
- **Member 3, 4:** lọc cohort bằng cờ ở mục 6.3; dùng `*_status` để tách "không rõ" và "không báo cáo" khi tính mẫu số; không tự giải mã lại Bronze.
- **Member 5:** Silver **không** điền giá trị thiếu, không chia tập train/test; giá trị `imputed` là của NCHS (xem `*_status`, `quality_flags`). Năm 2025 theo mục 1.3.
- **Member 6:** dữ liệu chất lượng lấy từ `silver.dq_metrics` qua mart DQ của Member 3; không đọc `quarantine__*`.
- **Bảng đa nguồn (0.3.0):** `country_indicator` nối giữa các nguồn bằng `country_iso3` + `data_year`, lọc `is_primary_source` khi một chỉ số có hai nguồn; `infant_outcome` không UNION với `birth_event`, mẫu số tỷ suất tử vong lấy từ `birth_event`; `signal_record`/`signal_sample` là mẫu nghiên cứu, không dùng cho tỷ lệ quần thể. Dựng: `dbt build -s silver_multisource --threads 1`; DAG `silver_multisource`.

---

## 11. Tiêu chí nghiệm thu (lát cắt 2021)
- [x] `dbt build -s silver` đạt; mọi test `not_null`, `unique`, `accepted_values`, `relationships` đạt.
- [x] G01 (đối soát số dòng) và G10 (PTB 10,48 %, LBW 8,52 %) đạt trên dữ liệu thật.
- [x] `dq_metrics` có đủ hai `stage` cho mọi biến lõi.
- [x] Unit test trên fixture nhỏ (`tests/fixtures/nchs_natality_silver_16rows.json`) bao phủ từng trạng thái ở mục 3.2 và từng gate ở mục 8.
- [x] `docs/silver/birth_event.md` và `docs/silver/maternal_factor.md` mô tả quy tắc biến đổi; `schema.yml` mô tả mọi cột.
- [x] `pre-commit run --all-files` đạt (sqlfluff, ruff).
- [ ] Các bên ở mục 0 đã xác nhận; contract nâng lên `1.0.0` và gắn tag.

---

## 12. Quyết định còn mở
| # | Vấn đề | Đề xuất | Cần xác nhận |
|---|---|---|---|
| D1 | Khoá bản ghi | Phương án A (R1: Bronze thêm `_source_line`) | Member 1 |
| D2 | Đưa lãnh thổ vào `birth_event` hay tách bảng | Cùng bảng, phân biệt bằng `geo_scope`; KPI mặc định `in_us_total` | Member 3, 4 |
| D3 | Cohort mặc định cho KPI | Theo nơi xảy ra, file US (khớp số A8); theo cư trú là phân tích phụ | Member 4 |
| D4 | Ngưỡng G10 | ±0,02 điểm % | Member 4 |
| D5 | Bảng ngưỡng tuổi thai–cân nặng cho G08 | Alexander 1996 (hoặc bảng INTERGROWTH-21st nếu nạp được) | Member 5 |
| D6 | Xung đột giữa các nguồn mô phỏng | Ưu tiên nguồn có `_ingested_at` mới nhất; luôn ghi cả hai giá trị vào `sim__quarantine` | Member 1 |
| D7 | Một bảng mã chung `ref__nchs_code` hay mỗi biến một bảng | Một bảng chung, seed CSV | Member 3 |
| D8 | Công cụ | dbt trên Trino cho cả 2021 (đã thử 77 giây/21,8 triệu dòng); PySpark chỉ khi gặp giới hạn heap Trino 1 GB | Cả nhóm |

---

## Lịch sử thay đổi
| Phiên bản | Ngày | Nội dung |
|---|---|---|
| 0.1.0 | 07/12/2026 | Bản nháp đầu tiên để nhóm review |
| 0.3.0 | 15/12/2026 | **Sửa lỗi:** biến có cờ báo cáo `F_*` vẫn giữ giá trị khi `*_status = not_reported` (macro giá trị không xét cờ; Member 3 phát hiện, `docs/gold/silver-compatibility.md`). 2021: khoảng 5.200–5.500 dòng mỗi biến (học vấn 5.240, hút thuốc 5.381, tiểu đường 5.473…); `DMETH_REC` của `birth_event` cũng vậy. Nay `not_reported` → NULL; thêm test `assert_missing_value_is_null`. `BMI` dùng cờ `F_M_HT` theo UG2021. **Thêm cột** `bmi_recode6`, `weight_gain_recode5` (BMI_R, WTGAIN_REC, Member 3 Phase 3G) và 13 mã vào `ref__nchs_code`. **Thêm bảng** đa nguồn: `country_indicator`, `ref__country`, `infant_outcome`, `signal_record`, `signal_sample` (mục 5.6–5.8, thư mục dbt `silver_multisource`, DAG `silver_multisource`). Dựng lại 2021–2024. Thay đổi giá trị ở các dòng `not_reported` là sửa lỗi theo đúng mục 3.2, không đổi định nghĩa |
| 0.2.1 | 07/12/2026 | `ref__nchs_code` đối chiếu toàn bộ với User Guide 2021 (107 mã, `verified_against = UG2021`), thêm nhãn `mrace6`, `mraceimp`, `mhisp_r`, `mracehisp`, `bfacil3`, `dmar`; User Guide xác nhận ô trống = "not on certificate" (khu vực không báo cáo). Thêm `docs/silver/gold-handoff.md` |
| 0.2.0 | 07/12/2026 | Bổ sung bộ giả lập cấy lỗi có kiểm soát trên mẫu 2021 (`silver.sim__birth_event`, `sim__maternal_factor`, `sim__quarantine`, `sim__fault_manifest`, `sim__gate_metrics` + DAG `silver_sim_validation`), ghi recall/precision từng gate vào `dq_metrics` (`source_system = sim_nchs_2021`, đạt 100 % recall & precision cho G03–G07, G09, G11–G13 và D6); thêm test G00, G13 cho Bronze; đưa fixture 16 dòng vào `tests/fixtures/` kèm unit/integration test; viết `docs/silver/birth_event.md` và `docs/silver/maternal_factor.md` |
| 0.1.5 | 07/12/2026 | Silver 2022–2024 chạy thật với cùng quy tắc (không sửa quy tắc; kiểm drift mã so với 2021: chỉ có thay đổi đã dự kiến `F_FACILITY` → `F_BFACIL`, lãnh thổ `AS` từ 2024). PTB 10,379 / 10,400 / 10,401 %, LBW 8,601 / 8,577 / 8,517 %, G10 đạt mọi năm; 125/125 test mỗi năm; khoảng 8–10 phút/năm |
| 0.1.4 | 07/12/2026 | `dq_metrics` chạy thật 2021 (335 chỉ số/lần chạy, ghi thêm theo `run_id`); cột `value` đổi thành `metric_value` (từ khoá SQL); thêm trạng thái `info`. Kết quả trước/sau: tỷ lệ chưa kết hôn 35,51 % → 40,11 %, cân nặng TB 3.256,1 → 3.249,8 g, PTB 10,476 → 10,485 % |
| 0.1.3 | 07/12/2026 | `maternal_factor` chạy thật 2021 (3.693.386 dòng, 1–1 với `birth_event`, 117/117 test). Bộ mã đối chiếu với phân bố thật năm 2021; quy tắc `DMAR` + `F_MAR_P` |
| 0.1.2 | 07/12/2026 | Chạy thật 2021: staging tách 2 bước để Bronze chỉ quét một lần; `--threads 1` và session ít bộ nhớ; sửa giải mã `SETORDER_R` (`9` = đơn thai/không rõ) và G09 cho `DPLURAL = 4`. Kết quả: PTB 10,4848 %, LBW 8,5194 % (US), 54/54 test đạt |
| 0.1.1 | 07/12/2026 | Khớp với khung dbt đầu tiên: thay partition theo năm thay cho `merge`; thêm `stg_nchs_natality` (nội bộ) và `ref__kpi_reference`; `infant_sex` có thể NULL; G06/G07 không báo trùng với G05; G08 chưa cài; nói rõ hệ quả khi gate fail |
