# `silver.birth_event` — Đặc tả biến đổi, Quality Gates và Kết quả thực nghiệm

> **Chủ sở hữu:** Member 2 (Data Quality & Canonical Transformation)
> **Contract áp dụng:** `docs/silver/contract.md` · **Nguồn Bronze:** `docs/sources/nchs_natality.md`
> **Code:** `transform/dbt/models/silver/` · `transform/dbt/models/silver_sim/` · `transform/dbt/macros/nchs.sql`
> **Orchestration:** `orchestration/dags/silver_birth_event.py` · `orchestration/dags/silver_sim_validation.py`
> **Kiểm thử:** `tests/fixtures/nchs_natality_silver_16rows.json` · `tests/unit/test_silver_nchs_fixture.py` · `tests/integration/test_silver_birth_event.py`

---

## 1. Mục đích và phạm vi

`silver.birth_event` là bảng thực thể chuẩn hoá cấp cá thể (canonical entity) cho từng ca sinh sống từ nguồn **CDC NCHS Natality** (gồm cả file 50 bang + DC và file lãnh thổ Mỹ). Bảng đóng vai trò điểm bàn giao chuẩn từ tầng Silver sang:

- **Member 3 (Gold):** xây dựng `gold.fact_birth_outcome`, `dim_*` và các domain marts (`mart_ptb_lbw_rate`, `mart_risk_factor`, mart DQ).
- **Member 4 (Business Analytics & EDA):** tính toán KPI tỷ lệ sinh non (PTB), nhẹ cân khi sinh (LBW) và phân tầng dân số trên mẫu số chuẩn xác.
- **Member 5 (Statistical Modelling):** xây dựng analytical cohort hồi cứu (2021–2024; năm 2025 giữ làm locked test theo mục 1.3 của contract).
- **Member 6 (Visualization):** khai thác chỉ số chất lượng qua `silver.dq_metrics` (tuyệt đối không đọc bảng cá thể hay `quarantine__birth_event`).

Các bảng đi kèm trong cùng pipeline:

| Bảng | Vai trò | Đối tượng đọc |
|---|---|---|
| `silver.ref__nchs_code` | Seed tra cứu mã gốc → nhãn Anh/Việt và `missing_state` | Gold (`dim_*`), tra cứu |
| `silver.ref__kpi_reference` | Seed tỷ lệ PTB/LBW chuẩn của CDC (2020–2025) cho gate G10 | Nội bộ Silver (G10, `dq_metrics`) |
| `silver.birth_event` | 1 dòng = 1 ca sinh sống hợp lệ (đã loại bản ghi vi phạm G03) | Member 3, 4, 5 |
| `silver.maternal_factor` | Đặc điểm mẹ và yếu tố nguy cơ, quan hệ **1–1** với `birth_event` (xem `docs/silver/maternal_factor.md`) | Member 3, 4, 5 |
| `silver.quarantine__birth_event` | Nhật ký từng vi phạm mức bản ghi/cột (`excluded`, `nulled`, `flagged`) | Chỉ nội bộ Silver |
| `silver.dq_metrics` | Chỉ số chất lượng tổng hợp theo `run_id × năm × nguồn × biến` (`before_cleaning` vs `after_cleaning`) | Member 3 (mart DQ), Member 6 |
| `silver.sim__*` | Bộ bảng tách biệt cấy lỗi có kiểm soát trên mẫu 2021 để đo Recall/Precision từng gate | Kiểm chứng DQ (không trộn vào Gold) |

---

## 2. Kiến trúc biến đổi & tối ưu tài nguyên trên Trino MVP

```mermaid
flowchart LR
    B1["bronze.nchs__natality_us"] --> S1["silver.stg_nchs_natality__hashed<br/>(Quét Bronze 1 lần/năm + SHA-256)"]
    B2["bronze.nchs__natality_territories"] --> S1
    S1 --> S2["silver.stg_nchs_natality<br/>(Khử trùng G11, record_key, giải mã)"]
    S2 --> BE["silver.birth_event"]
    S2 --> MF["silver.maternal_factor"]
    S2 --> QR["silver.quarantine__birth_event"]
    S2 --> DQ["silver.dq_metrics"]
    BE --> DQ
    MF --> DQ
    QR --> DQ
```

Các thiết kế kỹ thuật trọng tâm để chạy mượt 3,69 triệu dòng/năm trên Trino MVP (`-Xmx1G`, giới hạn `512 MB`/truy vấn):

1. **Quét Bronze đúng một lần mỗi năm (`stg_nchs_natality__hashed`):** phép băm `SHA-256` toàn dòng cần đọc đủ ~240 cột nguồn của Bronze; gom bước này vào một bảng trung gian duy nhất và chỉ giữ lại 86 cột cần thiết giúp giảm mạnh lượng đọc Parquet cho các bước sau.
2. **Phát hiện trùng lặp tiết kiệm bộ nhớ (`row_hash64`):** thay vì chạy `window function` trên toàn bộ 3,69 triệu chuỗi hash 64 ký tự, `stg_nchs_natality` rút trích 8 byte đầu thành `BIGINT` (`row_hash64`), gom nhóm `HAVING count(*) > 1` để lọc riêng các dòng nghi trùng rồi mới đánh số `dup_ordinal` bằng `row_number()`.
3. **Thay partition theo năm thay cho `MERGE`:** `MERGE INTO` 3,69 triệu khoá vượt trần 512 MB của Trino. Các bảng cá thể dùng `materialized='incremental'`, `incremental_strategy='append'` kết hợp `pre_hook` xoá metadata partition của đúng năm đang chạy (`DELETE FROM {{ this }} WHERE data_year IN (...)`), đảm bảo tính **idempotent** tuyệt đối.
4. **Cấu hình phiên chạy nhẹ (`trino_low_memory_session` + `--threads 1`):** đặt `task_max_writer_count = 1`, `task_concurrency = 2`, tắt `scale_writers` và chạy tuần tự từng model để hai model lớn không tranh chấp bộ nhớ heap của Trino.

---

## 3. Grain, khoá `record_key` và Lineage

- **Grain:** một dòng tương ứng với một giấy khai sinh trẻ sinh sống trong file NCHS (đa thai gồm nhiều dòng độc lập).
- **Khoá bản ghi (`record_key`):** hiện dùng phương án B trong contract mục 4.1 do Bronze chưa có số dòng `_source_line`:
  $$\text{record\_key} = \text{hex}\big(\text{SHA-256}(\text{source\_system} \mid \text{source\_file\_kind} \mid \text{data\_year} \mid \text{\_source\_version} \mid \text{source\_row\_hash} \mid \text{dup\_ordinal})\big)$$
  Khi Member 1 bổ sung `_source_line` (yêu cầu **R1**), khoá có thể chuyển sang phương án A (`nchs:<kind>:<year>:<line>`).
- **Truy vết ngược (Lineage):** mọi dòng giữ đủ `source_system`, `source_file_kind`, `_source_version`, `_source_file`, `_batch_id`, `_source_line`, `source_row_hash`, `silver_contract_version`, `_silver_loaded_at`. Từ `_batch_id` nối trực tiếp về `bronze._ingestion_log` và `bronze._dq_results`.

---

## 4. Quy tắc giải mã, trạng thái thiếu (`*_status`) và định nghĩa nghiệp vụ

### 4.1 Mô hình 7 trạng thái thiếu (thứ tự ưu tiên giảm dần)
Mọi cột giá trị lõi có thể `NULL` đều đi kèm một cột `<biến>_status` không bao giờ `NULL`:

1. `not_in_layout`: cột nguồn là `NULL` ở Bronze (cột không tồn tại trong layout năm đó, ví dụ `F_BFACIL` năm 2021).
2. `not_reported`: khu vực đăng ký khai sinh không thu thập mục đó (cờ báo cáo `F_* = '0'`).
3. `not_applicable`: câu hỏi không áp dụng theo logic lâm sàng (mã `'X'`, ví dụ `RF_FEDRG` khi không điều trị vô sinh).
4. `unknown`: nguồn ghi không rõ / không khai (mã `'99'`, `'999'`, `'9999'`, `'99.9'`, `'9'`, `'U'` hoặc chuỗi rỗng sau `trim`).
5. `invalid`: có giá trị nhưng ngoài miền hợp lệ hoặc sai định dạng → giá trị chuyển thành `NULL` và ghi vào `quarantine__birth_event`.
6. `imputed`: giá trị hợp lệ nhưng do NCHS gán thay (cờ `MAGE_IMPFLG`, `MRACEIMP`, `MAR_IMP`, `IMP_SEX`, `IMP_PLUR`, `COMPGST_IMP` khác rỗng).
7. `valid`: giá trị hợp lệ do nguồn ghi nhận trực tiếp.

### 4.2 Định nghĩa PTB, LBW và gộp cột qua các năm
- **Tuổi thai & PTB:** lấy duy nhất từ ước tính sản khoa `OEGest_Comb` (miền hợp lệ `17–47` tuần, `99` → `NULL`, `ga_method = 'obstetric_estimate'`). `is_preterm = (gestational_age_weeks < 37)`. Cột `COMBGEST` (theo LMP) được lưu tách riêng ở `gestational_age_weeks_lmp` để đối chiếu lịch sử, **không bao giờ gộp** vào `gestational_age_weeks`.
- **Phân nhóm tuổi thai (`gestational_age_category`):** `extremely_preterm` (< 28), `very_preterm` (28–31), `moderate_preterm` (32–33), `late_preterm` (34–36), `term` (37–41), `post_term` (≥ 42).
- **Cân nặng & LBW:** lấy từ `DBWT` (miền hợp lệ `227–8165` g, `9999` → `NULL`, `bw_method = 'measured'`). Các cờ `is_lbw` (< 2500 g), `is_vlbw` (< 1500 g), `is_elbw` (< 1000 g) **lồng nhau** (một ca 850 g có cả ba cờ bằng `TRUE`). Phân nhóm rời nhau nằm ở `birth_weight_category` (`elbw`, `vlbw`, `lbw`, `normal` 2500–3999, `macrosomia` ≥ 4000).
- **Hài hoà schema xuyên năm:** cờ báo cáo nơi sinh đổi tên từ `F_FACILITY` (2016–2021) sang `F_BFACIL` (2022–2025) ở cùng vị trí 33 được hợp nhất thành `birth_place_reporting_flag = coalesce(f_bfacil, f_facility)`. `SETORDER_R = '9'` (đơn thai hoặc không rõ — 3,55 triệu ca đơn thai năm 2021 mang mã `9`) chuyển về `NULL`.

### 4.3 Cờ Cohort (không lọc cứng ở Silver)
Silver giữ mọi ca sinh hợp lệ (kể cả lãnh thổ và người cư trú nước ngoài) và gắn cờ để tầng sau lọc nhất quán:
- `in_cohort_occurrence = TRUE`: mọi ca sinh xảy ra tại khu vực báo cáo.
- `in_cohort_resident = (residence_status <> '4')`: loại cư dân nước ngoài (khớp bảng CDC theo nơi cư trú).
- `in_us_total = (geo_scope = 'US')`: chỉ 50 bang + DC (không gồm lãnh thổ — khớp tổng "United States" của CDC).
- `is_singleton = (plurality = 1)`: phục vụ phân tích đơn thai và chuẩn SGA.

---

## 5. Quality Gates (G00–G13) và trạng thái G08

| Gate | Cấp độ | Quy tắc kiểm tra | Mức | Hành động | Nơi thực thi |
|---|---|---|---|---|---|
| **G00** | Bảng/năm | Mỗi năm/file có đúng 1 `_source_version` và mọi DQ `error` của Bronze trên `_batch_id` đang dùng đều đạt | `error` | Dừng build | `tests/silver/assert_bronze_nchs_g00_dq_and_version.sql` |
| **G01** | Bảng/năm | `count(birth_event) + count(DISTINCT excluded) = count(Bronze)` theo từng năm và file | `error` | Dừng build | `tests/silver/assert_birth_event_reconciles_with_bronze.sql` |
| **G02** | Bảng/năm | `record_key` duy nhất, không `NULL`; `maternal_factor` khớp 1–1 với `birth_event` (số dòng + XOR hash khoá) | `error` | Dừng build | `schema.yml` (`unique_by_hash`), `assert_maternal_factor_matches_birth_event.sql` |
| **G03** | Bản ghi | `DOB_YY <> data_year` hoặc `DOB_MM` ngoài `01–12` | `error` | `excluded` | `stg_nchs_natality.sql`, `quarantine__birth_event.sql` |
| **G04** | Giá trị | Mã phân loại (`SEX`, `DPLURAL`, `RESTATUS`…) nằm ngoài danh mục hợp lệ | `warning` | `nulled` (`invalid`) | `macros/nchs.sql`, `quarantine__birth_event.sql` |
| **G05** | Giá trị | Biến liên tục (`OEGest_Comb`, `COMBGEST`, `DBWT`…) ngoài miền hoặc không ép được kiểu số | `warning` | `nulled` (`invalid`) | `macros/nchs.sql`, `quarantine__birth_event.sql` |
| **G06** | Bản ghi | `OEGest_R3` mâu thuẫn với `OEGest_Comb < 37` (bỏ qua khi G05 đã bắt `invalid`) | `warning` | `flagged` (`ptb_recode_mismatch`) | `stg_nchs_natality.sql`, `birth_event.sql` |
| **G07** | Bản ghi | `BWTR4` mâu thuẫn với `DBWT` (bỏ qua khi G05 đã bắt `invalid`) | `warning` | `flagged` (`bw_recode_mismatch`) | `stg_nchs_natality.sql`, `birth_event.sql` |
| **G08** | Bản ghi | Cặp tuổi thai–cân nặng bất hợp lý sinh học (**chờ Member 5 chốt D5**: Alexander 1996 hay INTERGROWTH-21st) | `warning` | `flagged` (`ga_bw_implausible`) | Đã mở sẵn mã `G08` trong `schema.yml`; sẽ bật khi chốt D5 |
| **G09** | Bản ghi | `birth_order_in_set > plurality` khi `plurality < 4` (`DPLURAL = 4` là ≥ 4 thai nên không giới hạn trên) | `warning` | `flagged` (`set_order_exceeds_plurality`) | `stg_nchs_natality.sql`, `birth_event.sql` |
| **G10** | Bảng/năm | Tỷ lệ PTB và LBW file US lệch quá `±0,02` điểm % so với số đối chiếu CDC (`ref__kpi_reference`) | `error` | Dừng build | `assert_birth_event_kpi_matches_reference.sql`, `dq_metrics.sql` |
| **G11** | Bản ghi | Dòng trùng hệt toàn bộ cột nguồn trong cùng năm và file (`exact_duplicate_row`) | `warning` | `flagged` (giữ cả hai, tách bằng `dup_ordinal`) | `stg_nchs_natality.sql`, `quarantine__birth_event.sql` |
| **G12** | Biến/năm | `unknown_rate` / `invalid_rate` tăng đột biến > 2 lần so với chuẩn 2021 | `warning` | Cảnh báo trong `dq_metrics` | `dq_metrics.sql`, `sim__gate_metrics.sql` |
| **G13** | Schema | Tập cột Bronze thiếu cột bắt buộc hoặc sai cột theo layout năm (`F_FACILITY` vs `F_BFACIL`) | `error` | Dừng build | `tests/silver/assert_bronze_nchs_g13_schema_layout.sql` |

---

## 6. Kết quả thực nghiệm trên dữ liệu thật (2021–2024)

### 6.1 Đối soát số dòng và KPI với chuẩn CDC (Gates G01, G10)

| Năm | File US (dòng) | Lãnh thổ (dòng) | Tổng Silver | PTB US thực đo (%) | Chuẩn CDC (%) | LBW US thực đo (%) | Chuẩn Bronze A8 (%) | Dòng trùng G11 (US) | Gate G10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **2021** | 3.669.928 | 23.458 | 3.693.386 | **10,4848** | 10,48 | **8,5194** | 8,52 | 10 | `pass` |
| **2022** | 3.676.029 | 23.011 | 3.699.040 | **10,3786** | 10,38 | **8,6008** | 8,60 | 20 | `pass` |
| **2023** | 3.605.081 | 22.441 | 3.627.522 | **10,4001** | 10,40 | **8,5768** | 8,58 | 18 | `pass` |
| **2024** | 3.638.436 | 22.662 | 3.661.098 | **10,4008** | 10,40 | **8,5169** | 8,52 | 39 | `pass` |

*(Số bản ghi bị loại bởi G03 trên dữ liệu NCHS công bố của cả 4 năm đều bằng `0` vì CDC đã biên tập năm/tháng sinh trước khi phát hành.)*

### 6.2 Đo lường tác động Before vs. After Cleaning (2021 US, `N = 3.669.928`)

Bảng dưới trích xuất trực tiếp từ `silver.dq_metrics` trên năm 2021 (`source_file_kind = 'us'`), so sánh cách đọc mã gốc "ngây thơ" (`before_cleaning`: không tách mã đặc biệt `99`/`9999`, giữ cả dòng không rõ và khu vực không thu thập trong mẫu số) với dữ liệu Silver đã làm sạch (`after_cleaning`):

| Chỉ số | `before_cleaning` (ngây thơ) | `after_cleaning` (chuẩn Silver) | Chênh lệch & Ý nghĩa thống kê |
|---|---:|---:|---|
| **Tỷ lệ mẹ chưa kết hôn (`unmarried_rate`)** | 35,5089 % (`1.303.150 / 3.669.928`) | **40,1112 %** (`1.303.150 / 3.248.840`) | **+4,60 điểm %**: 420.015 ca thuộc bang không thu thập tình trạng hôn nhân (`F_MAR_P = 0`, điển hình California) và 1.073 ca không rõ nếu để trong mẫu số sẽ đánh giá thấp nghiêm trọng tỷ lệ thực |
| **Cân nặng sơ sinh TB (`birth_weight_g` mean)** | 3.256,09 g | **3.249,79 g** | **−6,30 g**: 3.423 ca mang mã không rõ `'9999'` bị cộng như trẻ nặng ~10 kg làm phồng trung bình quần thể |
| **Tuổi thai TB (`gestational_age_weeks` mean)** | 38,3832 tuần | **38,3315 tuần** | **−0,052 tuần**: 3.126 ca mang mã `'99'` kéo lệch trung bình lên phía thai già tháng |
| **Tỷ lệ cử nhân trở lên (`bachelor_or_higher_rate`)** | 35,0373 % | **35,5717 %** | **+0,53 điểm %**: loại 5.594 ca `not_reported` và 56.608 ca `unknown` khỏi mẫu số (3.607.726). Bản ≤ 0.2.1 ghi 35,5900 % vì lỗi `not_reported` còn giá trị (sửa ở 0.3.0) |
| **Tỷ lệ hút thuốc thai kỳ (`smoking_rate`)** | 4,5816 % | **4,6066 %** | **+0,025 điểm %**: loại 5.594 ca `not_reported` và 15.541 ca `unknown` (mẫu số 3.648.793). Bản ≤ 0.2.1 ghi 4,6013 % (cùng lỗi trên) |
| **Tỷ lệ sinh non (`ptb_rate`)** | 10,4759 % | **10,4848 %** | **+0,0089 điểm %**: khớp chính xác số CDC công bố (`10,48 %`) sau khi bỏ 3.126 ca không rõ tuổi thai khỏi mẫu số |
| **Tỷ lệ nhẹ cân (`lbw_rate`)** | 8,5114 % | **8,5194 %** | **+0,0080 điểm %**: khớp số chuẩn `8,52 %` sau khi bỏ 3.423 ca không rõ cân nặng |

---

## 7. Kiểm thử Fixture 16 dòng & Đánh giá Recall/Precision trên dữ liệu lỗi giả lập (`silver.sim__*`)

Vì dữ liệu công khai của CDC đã qua khâu biên tập sơ bộ nên các gate chặn lỗi bẩn nguồn (`G03`–`G09`, `G12`, `G13`, xung đột đa nguồn `D6`) không phát sinh vi phạm trên file thật. Để kiểm chứng đầy đủ cơ chế phòng vệ chất lượng dữ liệu, hệ thống triển khai hai tầng kiểm thử độc lập:

### 7.1 Unit & Integration Test trên Fixture 16 dòng (`tests/fixtures/nchs_natality_silver_16rows.json`)
- Chứa 16 bản ghi giả lập hoàn toàn (không chứa dữ liệu cá thể NCHS), thiết kế bao phủ **đủ 7 trạng thái `*_status`** (`valid`, `imputed`, `unknown`, `not_reported`, `not_applicable`, `invalid`, `not_in_layout`), các phân nhóm PTB/LBW lồng nhau, cư dân nước ngoài (`RESTATUS = 4`), lãnh thổ (`PR`) và từng gate `G03`, `G04`, `G05`, `G06`, `G07`, `G09`, `G11` (kèm ca đối chứng tứ thai `DPLURAL = 4, SETORDER_R = 5` không báo nhầm G09 và G05 không báo trùng sang G06/G07).
- `tests/integration/test_silver_birth_event.py` dựng bảng cô lập `silver.zz_fix_<uuid>_*` trên Trino, chạy trọn vẹn `dbt build -s silver` và xoá sạch bảng tạm sau khi kiểm tra.

### 7.2 Benchmark cấy lỗi trên mẫu 2021 và bảng `silver.sim__*`
Pipeline `dbt build -s silver_sim --threads 1` lấy mẫu tất định **10.000 bản ghi sạch** từ năm 2021 (`origin_record_key` nối về `silver.birth_event`), giả lập hai nguồn độc lập `sim_registry_a` (nạp lúc `08:00 UTC`) và `sim_registry_b` (nạp lúc `09:00 UTC`) với tổng cộng **10.090 dòng đầu vào** và đối chiếu kết quả bắt lỗi ở `silver.sim__quarantine` / `sim__gate_metrics` với đáp án gốc `silver.sim__fault_manifest`:

| Gate / Quy tắc | Kịch bản lỗi cấy vào mẫu 2021 | Cấp đánh giá | Lỗi đã cấy (`TP + FN`) | Gate bắt đúng (`TP`) | Báo nhầm (`FP`) | Bỏ sót (`FN`) | Recall (%) | Precision (%) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| **G03** | Sai năm sinh (`2020`) hoặc tháng sinh (`13`) → `excluded` | Bản ghi | 50 | 50 | 0 | 0 | **100,00** | **100,00** |
| **G04** | Sai mã phân loại (`SEX='Z'`, `DPLURAL='9'`, `RESTATUS='9'`) → `nulled` | Giá trị | 60 | 60 | 0 | 0 | **100,00** | **100,00** |
| **G05** | Ngoài miền (`OEGest=12`, `COMBGEST=52`, `DBWT=9000`), chữ (`12a4`) & **lệch đơn vị sang pound** (`0007` lb) → `nulled` | Giá trị | 80 | 80 | 0 | 0 | **100,00** | **100,00** |
| **G06** | `OEGest_R3` ngược chiều `OEGest_Comb < 37` → `flagged` | Bản ghi | 50 | 50 | 0 | 0 | **100,00** | **100,00** |
| **G07** | `BWTR4` ngược chiều `DBWT` → `flagged` | Bản ghi | 50 | 50 | 0 | 0 | **100,00** | **100,00** |
| **G09** | Đa thai `DPLURAL=2` nhưng `SETORDER_R=3` (kèm 10 ca `DPLURAL=4, SETORDER_R=5` đối chứng) → `flagged` | Bản ghi | 40 | 40 | 0 | 0 | **100,00** | **100,00** |
| **G11** | 20 cặp trùng hệt cùng batch + 20 cặp trùng khác `_batch_id` retry (80 dòng, `dup_ordinal` giữ khoá G02 duy nhất) | Bản ghi | 80 | 80 | 0 | 0 | **100,00** | **100,00** |
| **D6** | Xung đột `DBWT` giữa `sim_registry_a` (+350 g, cũ hơn) và `sim_registry_b` (mới hơn): giữ bản mới, ghi cả hai vào `sim__quarantine` | Liên nguồn | 100 | 100 | 0 | 0 | **100,00** | **100,00** |
| **G12** | Cấy thiếu dữ liệu đột biến (`99`/`9999`/`9`) trên 3 biến (`gestational_age_weeks` ~10 %, `birth_weight_g` ~10 %, `mother_education` ~5 %) trong 10 biến theo dõi | Biến | 3 | 3 | 0 | 0 | **100,00** | **100,00** |
| **G13** | Kiểm định 6 manifest schema (2 hợp lệ + 4 lệch: đổi tên `dbwt`, mất `oegest_comb`, sai cờ năm `f_bfacil`, thêm cột lạ) | Schema | 4 | 4 | 0 | 0 | **100,00** | **100,00** |

Sau khi giải quyết xung đột theo D6, toàn bộ **50/50 bản ghi thắng xung đột** trong `silver.sim__birth_event` khớp 100 % giá trị `birth_weight_g` gốc của năm 2021 qua `origin_record_key` (kiểm tự động bởi `assert_sim_reconciles_and_resolves_conflicts.sql`).

---

## 8. Hướng dẫn sử dụng & Giới hạn khoa học

### Lệnh dựng lại
```bash
# Dựng seed và Silver cho một năm (ví dụ 2021)
docker compose exec airflow dbt seed -s ref__nchs_code ref__kpi_reference
docker compose exec airflow dbt build -s silver --threads 1 --vars '{data_years: [2021]}'

# Chạy bộ giả lập lỗi & đo Recall/Precision các gate (ghi vào silver.sim__* và silver.dq_metrics)
docker compose exec airflow dbt build -s silver_sim --threads 1
```

### Truy vấn mẫu chuẩn cho Gold / Analytics
```sql
-- Tỷ lệ PTB và LBW chuẩn theo năm trên cohort US (loại giá trị thiếu khỏi mẫu số)
SELECT
    data_year,
    count(*) AS total_births,
    count_if(is_preterm) AS n_preterm,
    count(is_preterm) AS n_known_ga,
    ROUND(100.0 * count_if(is_preterm) / count(is_preterm), 2) AS ptb_pct,
    count_if(is_lbw) AS n_lbw,
    count(is_lbw) AS n_known_bw,
    ROUND(100.0 * count_if(is_lbw) / count(is_lbw), 2) AS lbw_pct
FROM lakehouse.silver.birth_event
WHERE in_us_total AND in_cohort_occurrence
GROUP BY data_year
ORDER BY data_year;
```

### Giới hạn dữ liệu & phương pháp cần lưu ý
1. **Chỉ gồm ca sinh sống (live births):** không bao gồm thai lưu hay sẩy thai; không phải luồng theo dõi thai kỳ theo thời gian thực.
2. **Không có định danh mẹ:** một bà mẹ sinh nhiều lần trong năm hoặc sinh đa thai không thể liên kết thành hồ sơ dọc (longitudinal); điều khoản NCHS nghiêm cấm mọi hành vi tái định danh.
3. **Ẩn địa lý ở file US:** file công khai từ 2005 trở đi không có mã bang/hạt cho Mỹ lục địa; chỉ phân tách được `US` và các lãnh thổ (`PR`, `GU`, `VI`, `AS`, `MP`).
4. **Quy tắc khoá năm 2025:** không dùng phân bố năm 2025 để tinh chỉnh quy tắc làm sạch hay chọn biến mô hình; chỉ chạy 2025 bằng bản contract đã gắn tag `v1.0.0`.
