# Nguồn dữ liệu — DataFabric (PTB / LBW)

> **Tài liệu chi tiết từng nguồn** (từ điển cột, bảng mã, lưu ý chất lượng, gợi ý ánh xạ Silver) nằm ở `docs/sources/<source>.md`, viết theo `docs/sources/_template.md`, hoàn thiện cùng pipeline Bronze của nguồn đó. File này là tổng quan.

Kiểm chứng 02–03/12/2026 (chi tiết: `docs/verification-report.md`). Khi viết pipeline, **kiểm tra lại tài liệu gốc** trước khi dùng vị trí cột / mã chỉ số.

## 1. Nguồn lõi (MVP → Bronze)

| Nguồn | Truy cập | Định dạng | Quy mô | License / điều khoản | Bảng Bronze |
|---|---|---|---|---|---|
| CDC NCHS Natality 2016–2025 (**MVP đã nạp 2020–2025**) | `https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/DVS/natality/Nat{YYYY}us.zip` (+ `Nat{YYYY}ps.zip` lãnh thổ) — tên file viết hoa không đồng nhất, khai báo theo năm | zip **Deflate64** (giải bằng `7z`), 1 file `.txt` fixed-width | ~3,6–4,0 triệu dòng/năm | Public use; **cấm tái định danh, cấm liên kết** | `nchs__natality_us`, `nchs__natality_territories` |
| NCHS Linked Birth/Infant Death (2024 period / 2023 cohort) | `2024PE2023CO.zip` (432 MB, deflate thường) + file `-PS` lãnh thổ | 8 file fixed-width (4 mỗi zip) | xem bảng 3 | như trên | `nchs__linked_den_*`, `nchs__linked_num_*` |
| WHO GHO | `https://ghoapi.azureedge.net/api/<IndicatorCode>` (OData, không phân trang). Endpoint cũ sắp ngừng → URL cấu hình được | JSON | LBW_PREVALENCE 4368 · PRETERMBIRTH_RATE 1408 · PRETERMBIRTH_NUMBER 1408 dòng | WHO terms (ghi nguồn) | `who_gho__observations` |
| UNICEF SDMX | `https://sdmx.data.unicef.org/ws/public/sdmxapi/rest/data/UNICEF,NUTRITION,1.0/.NT_BW_LBW.......?format=csv&labels=both` | CSV | 6573 dòng | UNICEF terms (ghi nguồn) | `unicef__nutrition_observations` |
| World Bank WDI | API v2, `per_page=20000`; endpoint dữ liệu có lúc trả 502 → retry/backoff | JSON | tuỳ chỉ số | CC BY 4.0 | `worldbank__wdi_observations` |
| PhysioNet TPEHG | `physionet.org` (zip 245,5 MB, có `SHA256SUMS.txt`) | WFDB `.hea` + `.dat` | 300 bản ghi (38 non / 262 đủ tháng) | ODC-By (ghi nguồn) | `physionet__tpehg_records`, `stream__tpehg_signal` |

Ghi chú:
- UNICEF không có PTB; `NT_BW_UNW` không có dữ liệu — bỏ.
- LBW của World Bank trùng UNICEF và dừng 2020 — chỉ lấy chỉ số kinh tế–xã hội từ WDI.
- WHO: giá trị số ở `NumericValue`, `Low`, `High`; lọc theo `SpatialDimType`.

## 2. NCHS Natality — số bản ghi đối chiếu (DQ "số dòng")

| Năm | US | Lãnh thổ |
|---|---|---|
| 2016 | 3.956.112 | 35.185 |
| 2017 | 3.864.754 | 29.851 |
| 2018 | 3.801.534 | 25.919 |
| 2019 | 3.757.582 | 24.373 |
| 2020 | 3.619.826 | 23.484 |
| 2021 | 3.669.928 | 23.448 |
| 2022 | 3.676.029 | 23.011 |
| 2023 | 3.605.081 | 22.441 |
| 2024 | 3.638.436 | 22.662 |
| 2025 | 3.619.990 | 22.372 |

- Dòng thực tế dài **1345 ký tự + CRLF**, ASCII (User Guide ghi 1330; cột 571–1330 là FILLER, phần dư là khoảng trắng).
- Vị trí chính (ổn định 2016–2025): `MAGER` 75–76, `OEGest_Comb` 499–500, `OEGest_R3` 503, `DBWT` 504–507.
- Layout YAML (`ingestion/schemas/nchs_natality/<year>.yaml`) sinh bởi `ingestion/tools/nchs_layout.py` từ User Guide từng năm + từ điển `.dct` của NBER (chỉ dùng cục bộ, **không commit `.dct`** — GPL); chi tiết: `docs/sources/nchs_natality.md`. CSV của NBER mất số 0 đầu → không dùng cho Bronze.
- Kiểm tra hợp lý: PTB (OE) 2025 = 10,41%.

## 3. NCHS Linked 2024PE2023CO

2 zip (`2024PE2023CO.zip` US, `2024PE2023CO-PS.zip` Puerto Rico + Guam) × 4 file. Chi tiết, lỗi layout đã sửa và cách nối cohort: `docs/sources/nchs_linked.md`.

| File | US | Lãnh thổ | Độ dài dòng |
|---|---|---|---|
| Denominator 2024 | 3.638.436 | 20.524 | 1346 |
| Numerator 2024 (tử vong 2024) | 19.836 | 162 | 1743 |
| Denominator 2023 (cohort, có `CO_SEQNUM`) | 3.605.081 | 21.026 | 1346 |
| Numerator 2023 (tử vong 2023) | 19.947 | 170 | 1743 |

Cohort 2023 = 19.772 ca tử vong (den 2023 có `CO_SEQNUM`).

## 4. Tuỳ chọn (chỉ demo/test pipeline — KHÔNG dùng làm nguồn PTB/LBW)
PhysioNet CTU-CHB (chỉ ≥ 36 tuần), UCI CTG, UCI Maternal Health Risk (1013 dòng, không có kết cục PTB/LBW), Synthea (không có tuổi thai/cân nặng).

## 5. Mở rộng (cần đăng ký — Sau MVP, namespace `restricted_*`)
DHS Việt Nam 2002, MICS VN (2013–14: MN22/MN22A; 2020–21: MN34/MN34A), MIMIC-III (7.870 trẻ sơ sinh), PIC, NICHD DASH. DHS/MICS không có tuổi thai.

## 6. Loại
CDC PRAMS — ngừng nhận yêu cầu dữ liệu.
