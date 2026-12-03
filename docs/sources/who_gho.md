# WHO Global Health Observatory (GHO) — tài liệu Bronze

> Đối tượng đọc: nhóm Bronze → Silver. Số liệu kiểm chứng trên bản nạp `2026-12-01` (03/12/2026).
> Code: `ingestion/sources/who_gho.py` (+ `ingestion/jsonapi.py`) · DAG: `orchestration/dags/who_gho_bronze.py` · Test: `tests/unit/test_who_gho.py`.

## 1. Tóm tắt
- **Phát hành:** WHO, Global Health Observatory, OData API.
- **Vai trò với PTB/LBW:** nguồn **duy nhất có PTB cấp quốc gia** trong dự án:
  - `PRETERMBIRTH_RATE`: tỷ lệ sinh non, % trẻ sinh sống.
  - `PRETERMBIRTH_NUMBER`: số ca sinh non.
  - `LBW_PREVALENCE`: tỷ lệ LBW, %.
  - Đều là **ước tính mô hình** có khoảng bất định (`Low`–`High`), không phải số đo.
- **Phạm vi:**
  - LBW: 2000–2020, 158 quốc gia + vùng.
  - PTB: 2010–2020, 103 quốc gia + vùng.
  - Có **Việt Nam** (`VNM`).
- **Bảng Bronze** (partition `_source_version`):
  - `lakehouse.bronze.who_gho__observations` — 1 dòng = 1 quan sát (chỉ số × khu vực × năm) của một lần trích xuất.
  - `lakehouse.bronze.who_gho__countries` — danh mục `COUNTRY`: mã ISO3 → tên, vùng WHO.
  - `lakehouse.bronze.who_gho__indicators` — danh mục toàn bộ chỉ số GHO (mã → tên).

## 2. Truy cập & phiên bản
| Mục | Giá trị |
|---|---|
| Endpoint | `https://ghoapi.azureedge.net/api/<path>`. Base đổi được bằng env `WHO_GHO_BASE`, vì WHO đã thông báo API OData sẽ được thay thế |
| Các lời gọi | `LBW_PREVALENCE`, `PRETERMBIRTH_RATE`, `PRETERMBIRTH_NUMBER`, `DIMENSION/COUNTRY/DimensionValues`, `Indicator` |
| Định dạng gốc | JSON OData `{"@odata.context":…, "value":[…]}`. **Không phân trang**: nếu xuất hiện `@odata.nextLink` thì batch lỗi |
| Phiên bản (`<version>`) | Ngày logic của lần chạy DAG (`YYYY-MM-DD`). Mỗi version là một ảnh chụp đầy đủ |
| Raw | `s3://raw-files/who_gho/<dataset>/<version>/<dataset>.json` + `_manifest.json` (URL, SHA-256, số dòng). `<dataset>` = `lbw_prevalence`, `pretermbirth_rate`, `pretermbirth_number`, `dimension_country`, `indicator` |
| Lịch | DAG `who_gho_bronze`, `@monthly`, `catchup=False` |
| Tài liệu gốc | https://www.who.int/data/gho/info/gho-odata-api ; trang chỉ số: https://www.who.int/data/gho/data/indicators |

## 3. Điều khoản sử dụng
- Dữ liệu công khai của WHO; **ghi nguồn** khi dùng hoặc công bố.
- Nguồn của LBW ghi trong cột `Comments`: "UNICEF & WHO. 2023. UNICEF-WHO joint low birthweight estimates, 2023 edition".
- Namespace `bronze`.

## 4. Số dòng đối chiếu
| Version | Bảng / chỉ số | Số dòng file gốc | Số dòng Bronze | Khớp |
|---|---|---|---|---|
| 2026-12-01 | `LBW_PREVALENCE` | 4.368 | 4.368 | ✅ |
| 2026-12-01 | `PRETERMBIRTH_RATE` | 1.408 | 1.408 | ✅ |
| 2026-12-01 | `PRETERMBIRTH_NUMBER` | 1.408 | 1.408 | ✅ |
| 2026-12-01 | `who_gho__countries` | 234 | 234 | ✅ |
| 2026-12-01 | `who_gho__indicators` | 3.095 | 3.095 | ✅ |

Phân bố theo `SpatialDimType` (bản 2026-12-01):

| Chỉ số | COUNTRY | GLOBAL | REGION (WHO) | UNREGION | UNSDGREGION | WORLDBANKINCOMEGROUP |
|---|---|---|---|---|---|---|
| LBW_PREVALENCE | 3.318 (158 nước) | 21 | 126 | 777 | — | 126 |
| PRETERMBIRTH_RATE / _NUMBER | 1.133 (103 nước) | 11 | 66 | 66 | 88 | 44 |

## 5. Từ điển cột
**Quy tắc chung:**
- Mọi cột là **STRING, giữ nguyên chữ của JSON**. Số giữ đúng như API trả, ví dụ `NumericValue` = `"6.300000000"` (WHO trả đúng 9 chữ số thập phân), không đi qua float.
- JSON `null` → **NULL**.
- Tên cột giữ nguyên tên trường JSON. Trino hiển thị chữ thường (`numericvalue`).
- Comment cột ghi đường dẫn JSON.
- Cột kỹ thuật: `_source` (`who_gho`), `_source_file` (URI file raw của **chính dòng đó**), `_source_version`, `_ingested_at`, `_batch_id`.

### 5.1 `who_gho__observations`
| Cột | Ý nghĩa | Giá trị (bản 2026-12-01) |
|---|---|---|
| `Id` | Id quan sát của GHO (duy nhất trong một version) | số nguyên |
| `IndicatorCode` | Mã chỉ số | `LBW_PREVALENCE`, `PRETERMBIRTH_RATE`, `PRETERMBIRTH_NUMBER` |
| `SpatialDimType` | Loại khu vực | `COUNTRY`, `GLOBAL`, `REGION` (vùng WHO), `UNREGION`, `UNSDGREGION`, `WORLDBANKINCOMEGROUP` |
| `SpatialDim` | Mã khu vực | `COUNTRY`: ISO3 (`VNM`); `UNREGION`: mã số M49 (`722`); `REGION`: `AFR`, `AMR`, `SEAR`, `EUR`, `EMR`, `WPR`; `UNSDGREGION`: `UNSDG_*` (vd `UNSDG_EASTERNASIASOUTHEASTERNASIA`); `WORLDBANKINCOMEGROUP`: `WB_LI`, `WB_LMI`, `WB_UMI`, `WB_HI`, `WB_LIMI`, `WB_MI`; `GLOBAL`: `GLOBAL` |
| `ParentLocationCode`, `ParentLocation` | Vùng WHO của quốc gia | vd `WPR` / `Western Pacific`; NULL với dòng vùng |
| `TimeDimType`, `TimeDim` | Loại thời gian, **năm** | `YEAR`, `2000`…`2020` |
| `Dim1Type`, `Dim1`, `Dim2*`, `Dim3*`, `DataSourceDim*` | Chiều phân tách | hiện **toàn NULL** (không phân tách) |
| `Value` | Chuỗi hiển thị (giá trị + khoảng) | `"6.3 [5.4-7.4]"`; số lớn có dấu cách nghìn: `" 127 855 [ 82 615- 197 092]"` — **không dùng để tính toán** |
| `NumericValue` | **Giá trị số** | `%` với RATE/PREVALENCE; số ca với NUMBER |
| `Low`, `High` | Cận dưới / trên của khoảng bất định | |
| `Comments` | Nguồn ước tính | LBW: UNICEF/WHO Joint LBW Estimates; PTB: NULL |
| `Date` | Thời điểm cập nhật bản ghi trên GHO | ISO 8601 |
| `TimeDimensionValue`, `TimeDimensionBegin`, `TimeDimensionEnd` | Năm và khoảng thời gian | |

### 5.2 `who_gho__countries`
`Code` (ISO3), `Title` (tên), `Dimension` (`COUNTRY`), `ParentDimension` (`REGION`), `ParentCode` (vùng WHO), `ParentTitle`. 234 dòng.

### 5.3 `who_gho__indicators`
`IndicatorCode`, `IndicatorName`, `Language` (`EN`). 3.095 dòng (toàn bộ catalog, không chỉ 3 chỉ số đã nạp).

## 6. Biến cốt lõi cho PTB / LBW
- **PTB quốc gia:** `IndicatorCode = 'PRETERMBIRTH_RATE'`, `SpatialDimType = 'COUNTRY'`, giá trị ở `NumericValue` (%), khoảng ở `Low`/`High`.
- **LBW quốc gia:** `IndicatorCode = 'LBW_PREVALENCE'`.
- **Việt Nam 2020:**
  - LBW 6,3 % (5,4–7,4).
  - PTB 8,59 % (5,55–13,24).
  - 127.855 ca sinh non (82.615–197.092).

## 7. Lưu ý chất lượng & bẫy
1. **`LBW_PREVALENCE` của WHO và `NT_BW_LBW` của UNICEF là cùng một bộ ước tính** (UNICEF-WHO Joint LBW Estimates 2023). Không cộng dồn hay trung bình hai nguồn:
   - Chọn **một** nguồn chính cho LBW quốc gia.
   - UNICEF có 4 chữ số thập phân (`9.9095`), WHO làm tròn 1 chữ số (`9.9`).
2. **Ước tính mô hình**, không phải số đo. Khoảng bất định của PTB rất rộng (VN: 5,6–13,2 %). Khi lên Silver nên đặt `ga_method` = `unknown`, `quality_flags` = `modeled_estimate`.
3. **Dòng vùng lẫn dòng quốc gia**: luôn lọc `SpatialDimType = 'COUNTRY'` khi phân tích cấp quốc gia. Mã `UNREGION` là số M49, có thể trùng dạng với mã khác.
4. **`Value` là chuỗi hiển thị** (có khoảng, có dấu cách nghìn). Dùng `NumericValue`/`Low`/`High` để tính.
5. Số trong Bronze là chuỗi có thể có nhiều số 0 thừa (`"6.300000000"`). Ép kiểu `DECIMAL`/`DOUBLE` ở Silver.
6. Mỗi version là ảnh chụp đầy đủ. WHO có thể sửa lùi số liệu cũ, nên so sánh giữa các version theo khoá (`IndicatorCode`, `SpatialDim`, `TimeDim`) chứ không theo `Id`.
7. Hiện có hai version (`2026-12-01` từ lịch tháng 12 và `2026-12-03` từ lần chạy tay). Silver lấy **version mới nhất**.

## 8. Gợi ý ánh xạ Silver
| Cột Bronze | Silver đề xuất | Biến đổi | Ghi chú |
|---|---|---|---|
| `SpatialDim` (COUNTRY) | `country_indicator.country_iso3` | — | join `who_gho__countries` để lấy tên, vùng |
| `TimeDim` | `country_indicator.year` | INT | |
| `IndicatorCode` | `country_indicator.indicator_code` | ánh xạ: `PRETERMBIRTH_RATE` → `ptb_rate_pct`, `LBW_PREVALENCE` → `lbw_prevalence_pct`, `PRETERMBIRTH_NUMBER` → `ptb_births` | |
| `NumericValue`, `Low`, `High` | `value`, `value_low`, `value_high` | DECIMAL | |
| — | `source = 'who_gho'`, `estimate_type = 'modeled'` | | |

## 9. Kiểm tra DQ đang chạy
| Kiểm tra | Mức | Engine |
|---|---|---|
| `<dataset>:raw_sha256_matches_manifest` | error | python |
| `<dataset>:no_pagination` (không có `@odata.nextLink`) | error | python |
| `<dataset>:fields_match_layout` (tập trường JSON đúng như khai báo) | error | python |
| `<dataset>:rows_loaded_equal_raw` (số dòng theo từng file) | error | spark |
| `row_count_equals_raw_files` | error | gx/Trino |
| `id_unique`, `indicator_codes` (observations); `code_unique` / `indicatorcode_unique` (danh mục) | error | gx |
| `numeric_value_decimal`, `time_dim_year`, `vietnam_present` | warning | gx |

## 10. Lịch sử thay đổi
| Ngày | Phiên bản | Thay đổi |
|---|---|---|
| 03/12/2026 | `2026-12-01`, `2026-12-03` | Nạp lần đầu |
