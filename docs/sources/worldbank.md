# World Bank — World Development Indicators (WDI) — tài liệu Bronze

> Đối tượng đọc: nhóm Bronze → Silver. Số liệu kiểm chứng trên bản nạp `2026-12-01` (03/12/2026).
> Code: `ingestion/sources/worldbank.py` (+ `ingestion/jsonapi.py`) · Danh sách chỉ số: `ingestion/schemas/worldbank_wdi_indicators.yaml` · DAG: `orchestration/dags/worldbank_bronze.py` · Test: `tests/unit/test_worldbank.py`.

## 1. Tóm tắt
- **Phát hành:** World Bank, World Development Indicators (source id `2`), API v2.
- **Vai trò với PTB/LBW:** **biến ngữ cảnh cấp quốc gia** (hiệp biến) cho phân tích PTB/LBW:
  - kinh tế, nghèo;
  - chi tiêu y tế;
  - chăm sóc thai sản, thiếu máu thai kỳ;
  - tử vong mẹ / sơ sinh / trẻ em;
  - sinh sản, dân số;
  - học vấn nữ, nước sạch, vệ sinh.
- **Không có PTB.** Không nạp LBW của WB (`SH.STA.BRTW.ZS`): trùng bộ ước tính UNICEF và dừng ở 2020.
- **Phạm vi:** 1960–2025, 217 nền kinh tế + 79 nhóm tổng hợp (vùng, nhóm thu nhập…). Có Việt Nam (`VNM`).
- **Bảng Bronze** (partition `_source_version`):
  - `lakehouse.bronze.worldbank__wdi_observations` — 1 dòng = 1 (chỉ số × nước/nhóm × năm) của một lần trích xuất. Có cả dòng không có số liệu (`value` NULL).
  - `lakehouse.bronze.worldbank__countries` — danh mục nước và nhóm (vùng, nhóm thu nhập, loại vay).
  - `lakehouse.bronze.worldbank__indicators` — metadata của các chỉ số đã nạp (định nghĩa, tổ chức nguồn).

## 2. Truy cập & phiên bản
| Mục | Giá trị |
|---|---|
| Endpoint | `https://api.worldbank.org/v2/…`. Base đổi được bằng env `WORLDBANK_API_BASE` |
| Lời gọi | `country/all/indicator/<code>?format=json&per_page=20000` (mỗi chỉ số), `country?format=json&per_page=20000`, `indicator/<code>?format=json` |
| Định dạng gốc | JSON `[meta, records]`, với `meta` = `{page, pages, per_page, total, sourceid, lastupdated}`. `records` = null nếu không có dữ liệu |
| Phân trang | Mỗi lời gọi phải gói gọn trong **1 trang** (`pages = 1` và số bản ghi = `total`); nếu không thì **cả batch lỗi**, không nạp dở. Hiện mỗi chỉ số có 17.556 bản ghi, nhỏ hơn 20.000 |
| Phiên bản (`<version>`) | Ngày logic của lần chạy DAG (`YYYY-MM-DD`). Mỗi version là ảnh chụp đầy đủ |
| Raw | `s3://raw-files/worldbank/<dataset>/<version>/<dataset>.json` + `_manifest.json`. `<dataset>`: `wdi_<mã chỉ số, chữ thường, . → _>`, `countries`, `indicator_<mã>` |
| Lịch | DAG `worldbank_bronze`, `@monthly`, `catchup=False`. Endpoint đôi khi trả 502, đã có retry/backoff |
| Thêm/bớt chỉ số | Sửa `ingestion/schemas/worldbank_wdi_indicators.yaml`; lần chạy sau tạo version mới với danh sách mới |
| Tài liệu gốc | https://datahelpdesk.worldbank.org/knowledgebase/articles/889392 (API) ; https://databank.worldbank.org/source/world-development-indicators |

## 3. Điều khoản sử dụng
- **CC BY 4.0**: ghi nguồn "World Bank, World Development Indicators" khi dùng hoặc công bố.
- Một số chỉ số có tổ chức nguồn riêng (WHO, UN IGME…); xem cột `sourceOrganization` của bảng `worldbank__indicators`.
- Namespace `bronze`.

## 4. Số dòng đối chiếu
| Version | Bảng | Số dòng file gốc | Số dòng Bronze | Khớp |
|---|---|---|---|---|
| 2026-12-01 | `worldbank__wdi_observations` (22 file × 17.556) | 386.232 | 386.232 | ✅ |
| 2026-12-01 | `worldbank__countries` | 296 | 296 | ✅ |
| 2026-12-01 | `worldbank__indicators` (22 file) | 22 | 22 | ✅ |

Trong 386.232 dòng quan sát, **219.216** dòng có `value`; còn lại là năm không có số liệu.

## 5. Từ điển cột
**Quy tắc chung:**
- Mọi cột là **STRING, giữ nguyên chữ của JSON**. Số không đi qua float, ví dụ `"4322.82572261566"`.
- JSON `null` → NULL.
- JSON lồng nhau được làm phẳng bằng `__`: `country.id` → `country__id`. Comment cột ghi đường dẫn JSON. Trino hiển thị chữ thường (`incomelevel__value`).
- Mảng (`topics`) giữ dạng chuỗi JSON.
- Cột kỹ thuật: `_source` (`worldbank`), `_source_file` (URI file raw của chính dòng đó), `_source_version`, `_ingested_at`, `_batch_id`.

### 5.1 `worldbank__wdi_observations`
| Cột | JSON | Ý nghĩa | Ghi chú |
|---|---|---|---|
| `indicator__id` | `indicator.id` | Mã chỉ số | 22 mã, xem 5.4 |
| `indicator__value` | `indicator.value` | Tên chỉ số | |
| `country__id` | `country.id` | Mã **ISO2** của nước, hoặc mã nhóm (`ZH`, `1W`…) | |
| `country__value` | `country.value` | Tên nước/nhóm | |
| `countryiso3code` | | Mã **ISO3** (`VNM`) | nhóm tổng hợp có mã riêng (`AFE`, `WLD`…); **7.260 dòng rỗng** (một số nhóm không có mã ISO3) |
| `date` | | **Năm** | `1960`…`2025` |
| `value` | | **Giá trị** | NULL = không có số liệu |
| `unit`, `obs_status` | | Đơn vị, trạng thái | hiện rỗng |
| `decimal` | | Số chữ số thập phân gợi ý hiển thị | không ảnh hưởng `value` |

### 5.2 `worldbank__countries`
| Cột | Ý nghĩa |
|---|---|
| `id` | Mã **ISO3** (`VNM`) hoặc mã nhóm |
| `iso2Code` | Mã ISO2, khớp `country__id` của bảng quan sát |
| `name` | Tên |
| `region__id`, `region__iso2code`, `region__value` | Vùng. **`region__value = 'Aggregates'` ⇒ dòng là nhóm tổng hợp, không phải nước** (79 dòng) |
| `adminregion__*` | Vùng hành chính (chỉ nước đang phát triển) |
| `incomeLevel__*` | Nhóm thu nhập: `LIC`, `LMC`, `UMC`, `HIC`, `NA` (không xếp hạng / nhóm tổng hợp) |
| `lendingType__*` | Loại vay: `IBD` (IBRD), `IDX` (IDA), `IDB` (Blend), `LNX` (không vay); rỗng với nhóm tổng hợp |
| `capitalCity`, `longitude`, `latitude` | Thủ đô, toạ độ (chuỗi) |

### 5.3 `worldbank__indicators`
`id`, `name`, `unit`, `source__id`, `source__value`, `sourceNote` (định nghĩa đầy đủ), `sourceOrganization`, `topics` (chuỗi JSON).

### 5.4 Danh sách chỉ số và độ phủ Việt Nam (bản 2026-12-01)
| Mã | Tên | Năm có số liệu VN | Số năm |
|---|---|---|---|
| `NY.GDP.PCAP.CD` | GDP per capita (current US$) | 1985–2025 | 41 |
| `NY.GNP.PCAP.CD` | GNI per capita, Atlas (current US$) | 1989–2025 | 37 |
| `SI.POV.DDAY` | Poverty headcount at $3.00/day (2021 PPP) | 1992–2022 | 13 |
| `SH.XPD.CHEX.GD.ZS` | Current health expenditure (% GDP) | 2000–2023 | 24 |
| `SH.XPD.CHEX.PC.CD` | Current health expenditure per capita (US$) | 2000–2023 | 24 |
| `SH.XPD.OOPC.CH.ZS` | Out-of-pocket (% of CHE) | 2000–2023 | 24 |
| `SH.STA.ANVC.ZS` | Pregnant women receiving prenatal care (%) | 1997–2021 | 7 |
| `SH.STA.BRTC.ZS` | Births attended by skilled staff (%) | 1997–2021 | 7 |
| `SH.PRG.ANEM` | Anemia among pregnant women (%) | 2000–2023 | 24 |
| `SH.ANM.ALLW.ZS` | Anemia among women 15–49 (%) | 2000–2023 | 24 |
| `SH.STA.MMRT` | Maternal mortality ratio (per 100,000 live births) | 1985–2023 | 39 |
| `SH.DYN.NMRT` | Neonatal mortality rate (per 1,000) | 1974–2024 | 51 |
| `SP.DYN.IMRT.IN` | Infant mortality rate (per 1,000) | 1964–2024 | 61 |
| `SH.DYN.MORT` | Under-5 mortality rate (per 1,000) | 1964–2024 | 61 |
| `SP.ADO.TFRT` | Adolescent fertility rate (per 1,000 women 15–19) | 1960–2024 | 65 |
| `SP.DYN.TFRT.IN` | Total fertility rate | 1960–2024 | 65 |
| `SP.DYN.CBRT.IN` | Crude birth rate (per 1,000) | 1960–2024 | 65 |
| `SP.POP.TOTL` | Population, total | 1960–2025 | 66 |
| `SP.URB.TOTL.IN.ZS` | Urban population (%) | 1960–2025 | 66 |
| `SE.SEC.ENRR.FE` | Secondary enrollment, female (% gross) | 1976–2022 | 11 |
| `SH.H2O.BASW.ZS` | Basic drinking water (%) | 2000–2024 | 25 |
| `SH.STA.BASS.ZS` | Basic sanitation (%) | 2000–2024 | 25 |

## 6. Biến cốt lõi cho PTB / LBW
WDI không có PTB/LBW, chỉ cung cấp hiệp biến. Các biến hay dùng cùng PTB/LBW:
- `SH.DYN.NMRT` (tử vong sơ sinh);
- `SH.STA.ANVC.ZS`, `SH.STA.BRTC.ZS` (chăm sóc thai sản);
- `SH.PRG.ANEM` (thiếu máu thai kỳ);
- `SP.ADO.TFRT` (sinh ở tuổi vị thành niên);
- `NY.GNP.PCAP.CD` + `incomeLevel__id` (mức thu nhập).

Join với WHO/UNICEF theo `countryiso3code` + `date`.

## 7. Lưu ý chất lượng & bẫy
1. **Dòng nhóm tổng hợp lẫn với nước**: lọc theo `worldbank__countries.region__value <> 'Aggregates'`.
2. **Hai loại mã nước**:
   - `country__id` là ISO2 (hoặc mã nhóm như `ZH`), `countryiso3code` là ISO3.
   - Join với WHO/UNICEF bằng `countryiso3code`.
   - Join với bảng `worldbank__countries` bằng `country__id = iso2Code`, hoặc `countryiso3code = id`.
3. **Có dấu cách thừa cuối chuỗi** trong một số tên (vd `region__value = 'Sub-Saharan Africa '`). Bronze giữ nguyên; Silver `TRIM`.
4. **Độ phủ thưa**: chăm sóc thai sản và người đỡ đẻ của VN chỉ có 7 năm (các đợt khảo sát MICS/DHS). Không nội suy ở Silver nếu không ghi rõ.
5. **Chuỗi ước tính mô hình** (`SH.STA.MMRT`, `SH.DYN.NMRT`, thiếu máu) được sửa lùi mỗi lần phát hành. So sánh giữa các version theo khoá (`indicator__id`, `countryiso3code`, `date`).
6. **Ngưỡng nghèo gắn với năm PPP**: tên `SI.POV.DDAY` hiện là "$3.00 a day (2021 PPP)". Ngưỡng và năm PPP đổi khi WB cập nhật PPP ⇒ luôn đọc `indicator__value` của đúng version, không so sánh trực tiếp giữa các version khác ngưỡng.
7. Silver lấy **version mới nhất**.

## 8. Gợi ý ánh xạ Silver
| Cột Bronze | Silver đề xuất | Biến đổi | Ghi chú |
|---|---|---|---|
| `countryiso3code` | `country_indicator.country_iso3` | bỏ dòng nhóm tổng hợp | |
| `date` | `country_indicator.year` | INT | |
| `indicator__id` | `country_indicator.indicator_code` | giữ mã WDI | nhãn từ `worldbank__indicators.name` |
| `value` | `country_indicator.value` | DOUBLE; NULL giữ NULL | |
| `worldbank__countries.incomeLevel__id`, `region__id` | `ref__country.income_group`, `region` | TRIM | |
| — | `source = 'worldbank_wdi'` | | |

## 9. Kiểm tra DQ đang chạy
| Kiểm tra | Mức | Engine |
|---|---|---|
| `<dataset>:raw_sha256_matches_manifest` | error | python |
| `<dataset>:single_complete_page` (pages = 1, số bản ghi = `total`) | error | python |
| `<dataset>:fields_match_layout` | error | python |
| `<dataset>:rows_loaded_equal_raw` | error | spark |
| `row_count_equals_raw_files` | error | gx/Trino |
| `key_unique` (`indicator__id`, `country__id`, `date`), `indicator_codes` | error | gx |
| `id_unique` (countries, indicators) | error | gx |
| `value_decimal`, `date_year`, `vietnam_present` | warning | gx |

## 10. Lịch sử thay đổi
| Ngày | Phiên bản | Thay đổi |
|---|---|---|
| 03/12/2026 | `2026-12-01` | Nạp lần đầu, 22 chỉ số |
