# UNICEF SDMX — Low birth weight (NUTRITION) — tài liệu Bronze

> Đối tượng đọc: nhóm Bronze → Silver. Số liệu kiểm chứng trên bản nạp `2026-12-03` (03/12/2026).
> Code: `ingestion/sources/unicef.py` · DAG: `orchestration/dags/unicef_bronze.py` · Test: `tests/unit/test_unicef.py`.

## 1. Tóm tắt
- **Phát hành:** UNICEF Data Warehouse (SDMX REST), dataflow `UNICEF,NUTRITION,1.0`, chỉ số `NT_BW_LBW` — *Prevalence of low birth weight among new-borns* (% trẻ sinh sống có cân nặng < 2500 g).
- **Bản chất số liệu:** ước tính mô hình của **UNICEF-WHO Global Low Birthweight Estimates (bản tháng 7/2023)**, không phải số đo trực tiếp từng năm. Có cận dưới/trên (khoảng bất định) cho cấp quốc gia.
- **Vai trò với PTB/LBW:** chỉ số LBW cấp **quốc gia / vùng / toàn cầu**, 2000–2020, gồm **Việt Nam (`VNM`)**. **Không có PTB** (UNICEF không công bố). `NT_BW_UNW` (chưa cân) **không có dữ liệu** → không nạp.
- **Bảng Bronze:** `lakehouse.bronze.unicef__nutrition_observations` — **1 dòng = 1 quan sát** (khu vực × chỉ số × các chiều phân tách × năm) **của một lần trích xuất** (`_source_version`).

## 2. Truy cập & phiên bản
| Mục | Giá trị |
|---|---|
| Endpoint | `https://sdmx.data.unicef.org/ws/public/sdmxapi/rest/data/UNICEF,NUTRITION,1.0/.NT_BW_LBW.......?format=csv&labels=both` (base đổi được bằng env `UNICEF_SDMX_BASE`) |
| Định dạng gốc | CSV UTF-8 (không BOM), dấu phẩy, có header, `labels=both` (mỗi cột mã kèm cột nhãn) |
| Phiên bản (`<version>`) | API không có số phát hành ⇒ version = **ngày logic của lần chạy DAG** (`YYYY-MM-DD`). Mỗi version là một ảnh chụp đầy đủ |
| Raw | `s3://raw-files/unicef/nutrition/<version>/unicef_nutrition_lbw.csv` + `_manifest.json` (URL, SHA-256, kích thước, số dòng, thời điểm tải) |
| SHA-256 (bản 2026-12-03) | `e5bbd158080dcf47f41ff06f320d60232af18e9ca9e99e97c1b3422d3a13c7a6` (2.920.178 byte) |
| Lịch | DAG `unicef_bronze`, `@monthly`, `catchup=False` |
| Tài liệu gốc | https://data.unicef.org/topic/nutrition/low-birthweight/ ; UNICEF-WHO Low Birthweight Estimates 2023 |

## 3. Điều khoản sử dụng
Dữ liệu công khai của UNICEF; **ghi nguồn** "UNICEF/WHO Low Birthweight Estimates, UNICEF Data Warehouse" khi sử dụng/công bố. Cột `OBS_CONF` = `F` (Free) cho mọi dòng. Namespace `bronze` (không hạn chế).

## 4. Số dòng đối chiếu
| Version | Số dòng file gốc | Số dòng Bronze | Khớp |
|---|---|---|---|
| 2026-12-03 | 6.573 | 6.573 | ✅ |

| `REPORTING_LVL` | Ý nghĩa | Số dòng | Số khu vực | Năm |
|---|---|---|---|---|
| `C` | Quốc gia | 3.297 | 157 | 2000–2020 |
| `R` | Vùng / nhóm nước | 3.255 | 155 | 2000–2020 |
| `G` | Toàn cầu | 21 | 1 | 2000–2020 |

## 5. Từ điển cột
- Mọi cột nguồn là **STRING, giữ nguyên giá trị gốc** (vd `OBS_VALUE` = `"9.9095"`, ô trống = chuỗi rỗng `''`, **không phải NULL**).
- **Quy tắc đặt tên:** cột mã giữ nguyên tên (`REF_AREA`); cột nhãn đứng sau nó đổi thành `<MÃ>__label` vì Spark/Trino không phân biệt hoa/thường (`INDICATOR` và `Indicator` sẽ trùng). Header gốc nằm trong **comment của cột** Iceberg. Trino hiển thị tên **chữ thường** (`ref_area`, `ref_area__label`).

| Cột Bronze | Header gốc | Ý nghĩa | Giá trị (bản 2026-12-03) |
|---|---|---|---|
| `REF_AREA` / `__label` | REF_AREA / Geographic area | Mã khu vực: ISO3 cho quốc gia (`VNM`), mã nhóm cho vùng (`UNSDG_SIDS`, `AU_AFRICA`, `AUREC_ECOWAS`…) | 313 mã |
| `INDICATOR` / `__label` | INDICATOR / Indicator | Mã chỉ số | chỉ `NT_BW_LBW` |
| `SEX`, `AGE`, `WEALTH_QUINTILE`, `RESIDENCE`, `MATERNAL_EDU_LVL`, `HEAD_OF_HOUSE` (+ `__label`) | Sex, Current age, Wealth Quintile, Residence, Mother's Education Level, Head of House | Các chiều phân tách | hiện **chỉ có `_T` (Total)** |
| `REPORTING_LVL` / `__label` | Reporting level | Cấp báo cáo | `C` Country, `R` Regional, `G` Global |
| `INDICATOR_METADATA` | — | Metadata chỉ số | rỗng |
| `UNIT_MULTIPLIER` / `__label` | Unit multiplier | Hệ số đơn vị | `0` (Units) |
| `UNIT_MEASURE` / `__label` | Unit of measure | Đơn vị | `PCNT` (%) |
| `SOURCE_LINK` | — | Trang nguồn | data.unicef.org/topic/nutrition/low-birthweight |
| `SERIES_FOOTNOTE` | — | Ghi chú chuỗi | "UNICEF-WHO Global Low Birthweight Estimates Databases, July 2023" (chỉ dòng `C`) |
| `CUSTODIAN` | — | Đơn vị chịu trách nhiệm | UNICEF Innocenti; WHO (chỉ dòng `C`) |
| `PUBLICATION_DATE` | — | Ngày công bố | rỗng |
| `TIME_PERIOD` | — | **Năm** quan sát | `2000`…`2020` |
| `OBS_VALUE` | — | **Giá trị** (% LBW), 4 chữ số thập phân | quốc gia: 3,58–32,47; trung vị ≈ 10,4 |
| `DATA_SOURCE_PRIORITY` | — | Ưu tiên nguồn | `1` (dòng `C`), rỗng (R/G) |
| `SOWC_FLAG_A` / `__label` | SOWC flag A | Cờ báo cáo SOWC | rỗng |
| `DATA_SOURCE` | — | Tệp nguồn nội bộ UNICEF | `CMRS_SERIES_LBW.csv` (dòng `C`), rỗng (R/G) |
| `OBS_STATUS` / `__label` | Observation Status | Trạng thái quan sát | rỗng |
| `OBS_CONF` / `__label` | Observation confidentaility *(lỗi chính tả gốc)* | Mức bảo mật | `F` (Free) |
| `LOWER_BOUND`, `UPPER_BOUND` | — | Cận dưới/trên của ước tính (%) | có cho dòng `C`; **rỗng** cho R/G |
| `STD_ERR`, `WGTD_SAMPL_SIZE` | — | Sai số chuẩn, cỡ mẫu có trọng số | rỗng |
| `TIME_PERIOD_METHOD` / `__label` | Time period activity related to when the data are collected | Phương pháp thời gian | rỗng |
| `COVERAGE_TIME` | — | Thời gian bao phủ | rỗng |
| `FREQ_COLL` / `__label` | Time interval at which the source data are collected | Tần suất thu thập | rỗng |
| `OBS_FOOTNOTE` | — | Ghi chú quan sát | chỉ dòng R/G: phương pháp gộp vùng (số nước, % dân số bao phủ, nhóm vùng tại 08/04/2026, trọng số dân số WPP 2024) |
| `_source` | | `unicef` | |
| `_source_file` | | URI file raw | |
| `_source_version` | | Version (partition) | |
| `_ingested_at` | | Thời điểm ghi (UTC, TIMESTAMP) | |
| `_batch_id` | | Khoá nối sang `bronze._ingestion_log`, `bronze._dq_results` | |

## 6. Biến cốt lõi cho LBW
- **LBW (%) = `OBS_VALUE`** với `INDICATOR='NT_BW_LBW'`, đơn vị % trẻ sinh sống. Ép kiểu `DECIMAL(9,4)` ở Silver.
- **Việt Nam:** 9,9095% (2000; 9,08–10,80) → 6,3112% (2020; 5,37–7,40).
- Không có tuổi thai ⇒ không tính được PTB/SGA từ nguồn này.

## 7. Lưu ý chất lượng & bẫy
1. **Quốc gia lẫn với vùng/toàn cầu trong cùng bảng** → Silver lọc `REPORTING_LVL='C'` cho chỉ số quốc gia; dòng R/G là **tổng hợp có trọng số dân số**, không cộng dồn lại với quốc gia.
2. **Mã vùng chồng chéo** (UNICEF, UNSDG, AU, khối kinh tế…) — một nước thuộc nhiều nhóm.
3. **Ước tính mô hình** (không phải số đo năm đó) → `bw_method` ở Silver không phải `measured`; ghi `quality_flags` = modelled estimate.
4. **Nhiều version trong bảng**: mỗi lần chạy thêm một partition ảnh chụp đầy đủ. Silver lấy **version mới nhất** (`max(_source_version)`), hoặc so sánh version để phát hiện UNICEF sửa số.
5. Ô trống là `''` chứ không phải NULL — dùng `NULLIF(col, '')` khi ép kiểu.
6. LBW của World Bank WDI **trùng nguồn** này và dừng 2020 — không gộp hai nguồn như hai quan sát độc lập.
7. Số liệu sẽ thay đổi khi UNICEF-WHO phát hành bộ ước tính mới (bản 2023 hiện tại phủ 2000–2020).

## 8. Gợi ý ánh xạ Silver (`silver.country_indicator`)
| Cột Bronze | Cột Silver đề xuất | Biến đổi |
|---|---|---|
| `REF_AREA` | `area_code` | giữ nguyên; `area_type` từ `REPORTING_LVL` (C→country, R→region, G→world) |
| `REF_AREA__label` | `area_name` | |
| `INDICATOR` | `indicator_code` | ánh xạ sang mã chung, vd `lbw_prevalence_pct` |
| `TIME_PERIOD` | `year` | `CAST AS INTEGER` |
| `OBS_VALUE` | `value` | `CAST(NULLIF(OBS_VALUE,'') AS DECIMAL(9,4))` |
| `LOWER_BOUND`, `UPPER_BOUND` | `value_lower`, `value_upper` | như trên |
| `UNIT_MEASURE` | `unit` | `PCNT` → `percent` |
| `SERIES_FOOTNOTE`, `OBS_FOOTNOTE` | `notes` | |
| — | `source` = `unicef`, `estimate_type` = `modelled` | hằng |
| `_source_version`, `_batch_id` | `lineage_*` | giữ để truy vết |

## 9. Kiểm tra DQ đang chạy
| Check | Mức | Engine |
|---|---|---|
| `raw_sha256_matches_manifest` — SHA-256 file trong `raw-files` = manifest | error | python |
| `raw_header_matches_layout` — header = 47 cột khai báo (`EXPECTED_HEADER`) | error | python |
| `row_count_equals_raw_file` — số dòng partition = số dòng file gốc | error | GX/Trino |
| `columns_present` — bảng có đủ cột nguồn | error | GX/Trino |
| `ref_area_not_null` | error | GX/Trino |
| `observation_key_unique` — (REF_AREA, INDICATOR, 6 chiều, TIME_PERIOD) duy nhất | warning | GX/Trino |
| `obs_value_numeric` — `OBS_VALUE` là số thập phân | warning | GX/Trino |
| `time_period_year` — `TIME_PERIOD` dạng `YYYY` | warning | GX/Trino |

Kết quả: `SELECT * FROM lakehouse.bronze._dq_results WHERE table_name = 'unicef__nutrition_observations'`.

## 10. Lịch sử thay đổi
| Ngày | Version | Thay đổi |
|---|---|---|
| 03/12/2026 | 2026-12-03 | Nạp lần đầu: 6.573 dòng, 47 cột nguồn |
