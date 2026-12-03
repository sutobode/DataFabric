# CDC NCHS Natality (Birth Data) 2016–2025 — tài liệu Bronze

> Đối tượng đọc: nhóm Bronze → Silver. Số liệu kiểm chứng trên lần nạp 03/12/2026.
> Code: `ingestion/sources/nchs_natality.py` · Layout: `ingestion/schemas/nchs_natality/<năm>.yaml` (sinh bởi `ingestion/tools/nchs_layout.py`) · DAG: `orchestration/dags/nchs_natality_bronze.py` · Test: `tests/unit/test_nchs_natality.py`.

## 1. Tóm tắt
- **Phát hành:** CDC / National Center for Health Statistics (NCHS), National Vital Statistics System — *Natality Public Use File*. Mỗi năm một file: toàn bộ giấy khai sinh của trẻ **sinh sống** tại Mỹ.
- **Vai trò với PTB/LBW:** **nguồn lõi cấp cá thể** — có tuổi thai theo ước tính sản khoa (`OEGest_Comb`, `OEGest_R3`) và cân nặng khi sinh tính bằng gam (`DBWT`), cùng các yếu tố của mẹ (tuổi, học vấn, hút thuốc, BMI, tiền sử sinh non, đái tháo đường, tăng huyết áp, điều trị vô sinh…) và kết cục của trẻ (NICU, thở máy, dị tật…).
- **Đơn vị quan sát:** 1 ca sinh sống (trẻ). Sinh đôi = 2 dòng. **Không có mã định danh** bản ghi, mẹ hay trẻ.
- **Phạm vi nạp:** năm **2020–2025** (chốt 03/12/2026). Layout 2016–2019 đã có sẵn (`ingestion/schemas/nchs_natality/`) để nạp thêm khi cần; vì schema bảng là hợp các layout 2016–2025 nên các cột chỉ có ở 2016–2019 (`MBRACE`, `FBRACE`) hiện luôn NULL. File **US** = 50 bang + DC; file **PS** = lãnh thổ (Puerto Rico, Quần đảo Virgin, Guam, Samoa thuộc Mỹ, Bắc Mariana). File US **không có địa lý** (bang/hạt bị ẩn trong file công khai); các cột địa lý chỉ có giá trị trong file lãnh thổ.
- **Bảng Bronze** (partition `data_year`):
  - `lakehouse.bronze.nchs__natality_us` — 1 dòng = 1 ca sinh tại 50 bang + DC.
  - `lakehouse.bronze.nchs__natality_territories` — 1 dòng = 1 ca sinh tại lãnh thổ.

## 2. Truy cập & phiên bản
| Mục | Giá trị |
|---|---|
| URL | `https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/DVS/natality/<file>.zip` — tên file **viết hoa không đồng nhất** giữa các năm (`Nat2017US.zip`, `nat2021us.zip`, `Nat2025US.zip`…), khai báo trong `files.<us|ps>.url` của YAML từng năm |
| Định dạng gốc | zip nén **Deflate64** (`unzip`/`zipfile` của Python không giải được → dùng `7z`), bên trong **1 file `.txt` fixed-width**, ASCII, mỗi dòng **1345 ký tự + CRLF** |
| Phiên bản (`<version>`) | **Tên file `.txt` bên trong zip** (bỏ `.txt`), vd `Nat2025PublicPS.c20260624.r20260926` — `c` = ngày cắt dữ liệu, `r` = ngày phát hành. NCHS có thể phát hành lại file với tên mới ⇒ version mới |
| Raw | `s3://raw-files/nchs/<natality_us\|natality_territories>/<version>/<zip gốc>` + `_manifest.json` (URL, SHA-256 của zip, kích thước, `Last-Modified`, tên file txt, năm) |
| Staging | `s3://staging/nchs/<dataset>/<version>.txt` — file giải nén tạm, **xoá sau khi DQ đạt** |
| Idempotent | DAG HEAD URL; nếu kích thước + `Last-Modified` trùng manifest đã lưu thì **không tải lại**; nạp lại một năm ghi đè đúng partition `data_year` đó |
| Lịch | DAG `nchs_natality_bronze`, `schedule=None` (NCHS phát hành 1 lần/năm), tham số `data_year`; mỗi lần chạy nạp **lãnh thổ trước, US sau**. DAG `nchs_natality_release_check` (`@quarterly`, chỉ HEAD) báo lỗi khi CDC phát hành lại một năm đã nạp (đổi size/Last-Modified) hoặc khi có năm mới. Phát hành lại chỉ đổi timestamp, cùng nội dung: `extract` đối chiếu SHA-256 rồi cập nhật fingerprint trong manifest, không tạo version mới |
| Tài liệu gốc | *User Guide to the <năm> Natality Public Use File* — https://www.cdc.gov/nchs/nvss/vital-statistics-online.htm (mục Birth Data) |

Nạp thêm / nạp lại một năm:
```bash
docker compose exec airflow airflow dags trigger nchs_natality_bronze --conf '{"data_year": 2024}'
```

| File (năm 2025) | Kích thước zip | SHA-256 zip | Last-Modified |
|---|---|---|---|
| `Nat2025US.zip` | 231.711.170 B | `f5de5435144780919d00d73f508bfb2d5ac1589817a7e6f9173e6a5065368d88` | 15/10/2026 12:59 GMT |
| `Nat2025ps.zip` | 1.549.695 B | `34182c8e6dcd6154dd3f3e6beb0d8025613c8495439702fdab4ce8d722ea2b06` | 15/10/2026 13:04 GMT |

Thời gian nạp một năm trên MVP (Spark `local[4]`, driver 2 GB): tải zip ~1,5 phút · giải nén → staging ~8 phút · kiểm tra + ghi Iceberg ~15 phút · GX ~1 phút.

SHA-256 các file khác: xem `_manifest.json` hoặc bảng `bronze._ingestion_log` (cột `sha256` = zip, `message` chứa SHA-256 của file `.txt`).

## 3. Điều khoản sử dụng
- Dữ liệu công khai (public use), miễn phí, không cần đăng ký. Namespace `bronze`.
- **Ràng buộc bắt buộc của NCHS** (Data Use Restrictions trong User Guide): **cấm mọi nỗ lực xác định danh tính** cá nhân/cơ sở trong dữ liệu và **cấm liên kết** với dữ liệu khác nhằm mục đích đó. Không công bố ô có số đếm nhỏ (dự án dùng ngưỡng < 10, xem `docs/compliance.md`).
- Ghi nguồn: "National Center for Health Statistics. Natality public-use data file <năm>. Hyattsville, MD: NCHS".

## 4. Số dòng đối chiếu
Số dòng theo User Guide nằm trong `files.<us|ps>.expected_rows` của YAML và là **kiểm tra mức `error`** (lệch ⇒ DAG dừng).

| Năm | US (User Guide) | Lãnh thổ (User Guide) | Bronze US | Bronze lãnh thổ |
|---|---|---|---|---|
| 2016 | 3.956.112 | 35.185 | — (ngoài phạm vi) | — |
| 2017 | 3.864.754 | 29.851 | — (ngoài phạm vi) | — |
| 2018 | 3.801.534 | 25.919 | — (ngoài phạm vi) | — |
| 2019 | 3.757.582 | 24.373 | — (ngoài phạm vi) | — |
| 2020 | 3.619.826 | 23.484 | 3.619.826 ✅ | 23.484 ✅ |
| 2021 | 3.669.928 | 23.448 | 3.669.928 ✅ | 23.458 ✅ (ngoại lệ, xem dưới) |
| 2022 | 3.676.029 | 23.011 | 3.676.029 ✅ | 23.011 ✅ |
| 2023 | 3.605.081 | 22.441 | 3.605.081 ✅ | 22.441 ✅ |
| 2024 | 3.638.436 | 22.662 | 3.638.436 ✅ | 22.662 ✅ |
| 2025 | 3.619.990 | 22.372 | 3.619.990 ✅ | 22.372 ✅ |

**Ngoại lệ đã kiểm chứng: lãnh thổ 2021 có 23.458 dòng, guide ghi 23.448.**
- Bảng "Control Count of Records" của guide 2021 tách 23.448 thành 23.400 ca sinh theo nơi xảy ra và 48 ca của người cư trú nước ngoài (`RESTATUS = 4`).
- File thật (`Nat2021PS`) cũng có đúng 23.400 dòng `RESTATUS` 1–3, nhưng có **58** dòng `RESTATUS = 4`. File không có dòng trùng, mọi dòng có `DOB_YY = 2021`, và các kiểm tra độ dài, vị trí đều đạt.
- Không tìm thấy errata của NCHS cho lệch này (kiểm 03/12/2026). Bronze giữ nguyên cả 23.458 dòng, không lọc.
- Code ghi ngoại lệ trong `KNOWN_ROW_DIFFS` (`ingestion/sources/nchs_natality.py`). Kiểm tra `row_count_matches_user_guide` chỉ chấp nhận **đúng** 23.458; số khác vẫn lỗi.
- Gợi ý cho Silver: nếu cần khớp số công bố, phân tích theo nơi xảy ra (`RESTATUS` 1–3).

## 5. Từ điển cột
### 5.1 Quy tắc chung
- **Mọi cột nguồn là STRING, cắt đúng vị trí, KHÔNG trim**: giữ nguyên số 0 đầu (`DBWT` = `"0850"`) và khoảng trắng. Ô trống trong file = chuỗi toàn dấu cách (vd `" "`), **không phải NULL**.
- **NULL** chỉ có một nghĩa: **cột không tồn tại trong layout của năm đó** (vd `MBRACE` từ 2020 trở đi).
- Một schema chung cho mọi năm = **hợp các layout 2016–2025**, sắp theo vị trí. **Comment của từng cột** ghi: mô tả theo User Guide | vị trí | các năm có cột. Xem bằng `SHOW CREATE TABLE` (Trino) hoặc `DESCRIBE TABLE` (Spark).
- Tên cột giữ cách viết của User Guide (`OEGest_Comb`, `M_Ht_In`…); Trino hiển thị chữ thường (`oegest_comb`).
- Cột kỹ thuật: `_source` (`nchs`), `_source_file` (URI zip trong raw-files), `_source_version` (tên file txt), `_ingested_at`, `_batch_id`, **`data_year`** (INT, partition).
- **Giá trị trống do "không có trên giấy khai sinh"** (bang chưa dùng mẫu 2003 — không còn từ 2016) và **cờ báo cáo `F_*`** (`1` = khu vực có báo cáo mục này, `0` = không): khi tính tỷ lệ một mục, chỉ lấy các bản ghi có cờ tương ứng = `1`.
- Danh sách đầy đủ ~240 cột với vị trí: `ingestion/schemas/nchs_natality/<năm>.yaml`. **Bảng mã đầy đủ: User Guide của đúng năm** (ví dụ dưới đây theo User Guide 2025).

### 5.2 Cột lõi cho PTB / LBW
| Cột | Vị trí | Ý nghĩa | Mã / đơn vị | Thiếu / không rõ |
|---|---|---|---|---|
| `DOB_YY` | 9–12 | Năm sinh | `2025` | — |
| `DOB_MM` | 13–14 | Tháng sinh | `01`–`12` | — |
| `OEGest_Comb` | 499–500 | **Tuổi thai theo ước tính sản khoa (OE), đã hiệu chỉnh**, tuần — *NCHS standard item* | `17`–`47` | `99` |
| `OEGest_R10` | 501–502 | OE nhóm 10 | `01` <20 tuần · `02` 20–27 · `03` 28–31 · `04` 32–33 · `05` 34–36 · `06` 37–38 · `07` 39 · `08` 40 · `09` 41 · `10` ≥42 | `99` |
| `OEGest_R3` | 503 | OE nhóm 3 | `1` **< 37 tuần (sinh non)** · `2` ≥ 37 tuần | `3` |
| `COMBGEST` | 490–491 | Tuổi thai "kết hợp" (theo kỳ kinh cuối LMP, thay bằng OE khi LMP không hợp lệ) — **chỉ dùng để so sánh với số liệu trước 2014** | `17`–`47` | `99` |
| `GESTREC10` / `GESTREC3` | 492–493 / 494 | Nhóm của `COMBGEST` (mã như OE) | | `99` / `3` |
| `LMPUSED` / `OBGEST_FLG` / `COMPGST_IMP` | 498 / 489 / 488 | Cờ: dùng tuổi thai kết hợp · dùng OE thay LMP · tuổi thai được gán (imputed) | trống / `1` | |
| `DBWT` | 504–507 | **Cân nặng khi sinh, gam** (đã hiệu chỉnh) | `0227`–`8165` | `9999` |
| `BWTR12` | 509–510 | Cân nặng nhóm 12 | `01` 227–499 g · `02` 500–999 · `03` 1000–1499 · `04` 1500–1999 · `05` 2000–2499 · `06` 2500–2999 · … · `11` 5000–8165 | `12` |
| `BWTR4` | 511 | Cân nặng nhóm 4 | `1` 227–1499 g (**VLBW**) · `2` 1500–2499 g · `3` 2500–8165 g | `4` |
| `DPLURAL` | 454 | Số thai | `1` đơn · `2` đôi · `3` ba · `4` ≥ bốn | — |
| `SEX` | 475 | Giới tính trẻ | `M` / `F` | (gán nếu thiếu, cờ `IMP_SEX`) |
| `MAGER` | 75–76 | Tuổi mẹ (năm) | `12` = 10–12 tuổi, `13`…`49` = đúng tuổi, `50` = ≥ 50 tuổi | — (gán, cờ `MAGE_IMPFLG`) |
| `MAGER9` | 79 | Tuổi mẹ nhóm 9 | `1` <15 · `2` 15–19 · … · `9` 50–54 | |
| `RESTATUS` | 104 | Tình trạng cư trú | `1` cư dân · `2` khác hạt cùng bang · `3` khác bang · `4` **cư dân nước ngoài** | |
| `MRACE6`, `MRACE15`, `MRACE31`, `MHISP_R`, `MRACEHISP` | 107, 108–109, 105–106, 115, 117 | Chủng tộc / gốc Hispanic của mẹ | xem User Guide | |
| `MEDUC` | 124 | Học vấn mẹ | `1` ≤ lớp 8 … `8` tiến sĩ/chuyên môn | `9` |
| `PAY_REC` | 436 | Nguồn chi trả | `1` Medicaid · `2` bảo hiểm tư · `3` tự trả · `4` khác | `9` |
| `RF_PPTERM` | 318 | Mẹ có **tiền sử sinh non** | `Y`/`N` | `U` |
| `RF_PDIAB`, `RF_GDIAB`, `RF_PHYPE`, `RF_GHYPE`, `RF_EHYPE` | 313–317 | ĐTĐ trước mang thai / thai kỳ, THA trước mang thai / thai kỳ, sản giật | `Y`/`N` | `U` |
| `RF_INFTR`, `RF_FEDRG`, `RF_ARTEC` | 325–327 | Điều trị vô sinh, thuốc kích thích, hỗ trợ sinh sản | `Y`/`N`, `X` = không áp dụng | `U` |
| `CIG_0`…`CIG_3`, `CIG_REC` | 253–260, 269 | Số điếu thuốc/ngày trước & trong 3 tam cá nguyệt; có hút | `00`–`97`, `98` ≥98 | `99` / `U` |
| `BMI`, `M_Ht_In`, `PWgt_R`, `WTGAIN` | 283–286, 280–281, 292–294, 304–305 | BMI, chiều cao (inch, 30–78), cân trước mang thai (pound), tăng cân (pound, `98` = ≥ 98) | | `99.9`, `99`, `999`, `99` |
| `PRECARE`, `PREVIS` | 224–225, 238–239 | Tháng bắt đầu khám thai, số lần khám | | `99` |
| `AB_NICU`, `AB_AVEN1`, `AB_AVEN6`, `AB_SURF` | 519, 517, 518, 520 | Nhập NICU, thở máy ngay / > 6 giờ, surfactant | `Y`/`N` | `U` |
| `ILIVE` | 568 | Trẻ còn sống khi báo cáo | `Y`/`N` | `U` |
| `ME_ROUT`, `DMETH_REC` | 402, 408 | Cách sinh (thường/forceps/hút/mổ) · nhóm (`1` thường, `2` mổ) | | `9` |

## 6. Biến cốt lõi cho PTB / LBW
- **Tuổi thai:** từ dữ liệu 2014, NCHS dùng **ước tính sản khoa (OE)** làm chuẩn → dùng `OEGest_Comb` / `OEGest_R3` (`ga_method = obstetric_estimate`). `COMBGEST` (dựa trên LMP) chỉ để nối chuỗi với số liệu cũ (`ga_method = lmp`).
- **PTB** = `OEGest_R3 = '1'` (tương đương `OEGest_Comb` < 37). Mẫu số: `OEGest_R3 IN ('1','2')` (bỏ `3` = không rõ). Phân nhóm WHO: cực non < 28 (`OEGest_R10` ∈ `01`,`02`), rất non 28–31 (`03`), non trung bình 32–33 (`04`), non muộn 34–36 (`05`).
- **LBW** = `DBWT` < `2500` (so sánh sau khi ép kiểu, loại `9999`); VLBW < 1500 (`BWTR4 = '1'`), ELBW < 1000 (`BWTR12` ∈ `01`,`02`). `bw_method = measured` (cân tại cơ sở/người đỡ đẻ, ghi trên giấy khai sinh).
- **SGA** (INTERGROWTH-21st, 24–42 tuần): cần `OEGest_Comb` + `DBWT` + `SEX`; chỉ áp dụng cho **đơn thai** (`DPLURAL = '1'`) nếu theo chuẩn INTERGROWTH.
- **Kiểm tra hợp lý đã chạy (warning `ptb_share_plausible`):** lãnh thổ 2025 = **11,01 %**; US 2025 = **10,41 %** (10,4072 %; CDC công bố 10,41 %).

## 7. Lưu ý chất lượng & bẫy
1. **Độ dài dòng 1345, không phải 1330** như User Guide ghi; vị trí 571–1345 là filler (trống) — đã kiểm tra trống trên toàn bộ dữ liệu (DQ `uncovered_positions_blank`).
2. **Layout tạo từ hợp các từ điển + tên có trong User Guide từng năm**, không đoán. Vị trí các trường **không đổi** giữa 2016–2025; chỉ thêm/bớt trường:
   - 2016: có `FBRACE` (bỏ từ 2017), `MBRACE` (bỏ từ 2020); chưa có `F_FEDUC` (thêm 2017).
   - 2018: thêm `MHISPX`, `FHISPX`.
   - 2022: `F_FACILITY` → `F_BFACIL` (cùng vị trí 33 ⇒ **hai cột** trong Bronze, mỗi cột NULL ở các năm còn lại — Silver gộp lại); mô tả `BFACIL3` đổi "Facility Recode" → "Birth Place Recode" (cùng mã).
   - 2025: bỏ `MRCNTRY`, `RCITY_POP`; thêm cờ báo cáo `F_MBCntry` (127), `F_OTno` (219), `F_TBO` (220), `F_ILOO` (221), `F_ILP` (222), `F_ATTEND` (439), `F_LMPyy` (512).
3. **Hai vị trí không có trong layout của User Guide 2025** (bảng ghi là Filler) nhưng **có dữ liệu trong file US 2025** — phát hiện bởi DQ `uncovered_positions_blank` ngày 03/12/2026, nên được giữ lại thành cột. Tên cột trung tính vì NCHS không công bố tên:
   - `UNDOC_513` (vị trí 513): nhận `1` (3.612.080 bản ghi) và `0` (7.910). Mục `DLMP_MM` trong User Guide ghi "Use reporting flag in field 513" ⇒ đây là **cờ báo cáo cho tháng của kỳ kinh cuối**.
   - `UNDOC_451` (vị trí 451): luôn là `1`. Vị trí này nằm ngay sau `APGAR10R`, giống `F_APGAR5` nằm sau `APGAR5R`, **có thể** là cờ báo cáo của APGAR 10 phút. Bằng chứng thêm (03/12/2026): User Guide **Linked** 24PE23CO ghi rõ vị trí 451 = `f_APGAR10` ("Reporting Flag for Ten minute APGAR Score") cho file 2023–2024 cùng layout khai sinh (xem `nchs_linked.md`). User Guide Natality 2025 vẫn chưa ghi ⇒ giữ tên trung tính (đổi tên cột cần ADR). Silver có thể ánh xạ `UNDOC_451` → cờ báo cáo APGAR10 kèm ghi chú nguồn.
   - Trong file lãnh thổ 2025 hai vị trí này để trống. Với các năm 2016–2024, DQ của lần nạp từng năm sẽ cho biết chúng có xuất hiện không.
4. Lỗi tài liệu đã xử lý: User Guide in "`F_MM_ PLAC`" (thừa dấu cách) → cột `F_MM_PLAC`; một số từ điển ghi `MRACE6` dài 2 — đúng là **1** (vị trí 107).
5. **Không có địa lý trong file US** (bang, hạt bị ẩn) ⇒ không phân tích theo bang. File lãnh thổ có `OCTERR`, `OCNTYFIPS`, `MBCNTRY`, `MRTERR`, `RCNTY`.
6. **Cư dân nước ngoài** (`RESTATUS = '4'`): có trong file (số liệu theo nơi xảy ra) nhưng CDC **loại khỏi hầu hết bảng công bố theo nơi cư trú** — muốn khớp số CDC theo nơi cư trú thì lọc `RESTATUS <> '4'`.
7. **Giá trị "không rõ" nằm trong mã**, không phải NULL: `99`, `999`, `9999`, `U`, `9`, `X` (không áp dụng), hoặc chuỗi trống. Silver phải ánh xạ tường minh.
8. **Giá trị được gán (imputed)** có cờ riêng: `MAGE_IMPFLG`, `MRACEIMP`, `MAR_IMP`, `IMP_PLUR`, `IMP_SEX`, `COMPGST_IMP` ⇒ đưa vào `quality_flags`.
9. **Số đếm nhỏ:** bảng tổng hợp công bố phải ẩn ô < 10 (điều khoản NCHS + `docs/compliance.md`).
10. File chứa trẻ sinh tại Mỹ của **mọi** bà mẹ (kể cả cư dân nước ngoài); file lãnh thổ **không** gộp vào số liệu "United States" của CDC.

## 8. Gợi ý ánh xạ Silver
| Cột Bronze | Silver đề xuất | Biến đổi | Ghi chú |
|---|---|---|---|
| `data_year`, `DOB_MM`, `DOB_WK` | `birth_event.birth_year/month/weekday` | INT | |
| `OEGest_Comb` | `birth_event.gestational_age_weeks` | INT, `99` → NULL | `ga_method = obstetric_estimate` |
| `COMBGEST` | `birth_event.gestational_age_weeks_lmp` (tuỳ chọn) | INT, `99` → NULL | `ga_method = lmp`; không gộp với OE |
| `OEGest_R3` | `birth_event.is_preterm` | `'1'`→true, `'2'`→false, `'3'`→NULL | |
| `DBWT` | `birth_event.birth_weight_g` | INT, `9999` → NULL | `bw_method = measured` |
| `SEX`, `DPLURAL`, `SETORDER_R` | `birth_event.infant_sex / plurality / birth_order_in_set` | | |
| `MAGER`, `MEDUC`, `MRACE*`, `MHISP_R`, `DMAR`, `PAY_REC`, `RESTATUS` | `maternal_factor.*` | mã → nhãn qua `ref__nchs_*` | lấy nhãn từ User Guide đúng năm |
| `RF_*`, `CIG_*`, `BMI`, `PRECARE`, `PREVIS`, `WTGAIN` | `maternal_factor.*` | `Y/N/U/X` → bool/NULL | dùng cờ `F_*` để biết khu vực có báo cáo |
| `AB_*`, `CA_*`, `ILIVE`, `ITRAN` | `infant_outcome.*` | `Y/N/U` → bool/NULL; `CA_DOWN`/`CA_DISOR`: `C` xác nhận, `P` chờ | |
| `*_IMP*`, `*IMPFLG` | `birth_event.quality_flags` | | |
| — | `birth_event.source = 'nchs_natality'`, `country = 'USA'` | | không có `sample_weight` (dữ liệu toàn bộ, không phải khảo sát) |

## 9. Kiểm tra DQ đang chạy
Kết quả ghi vào `bronze._dq_results` (lọc `table_name`), log nạp ở `bronze._ingestion_log`.

| Kiểm tra | Mức | Engine | Nội dung |
|---|---|---|---|
| (stage) checksum zip | error | python | SHA-256 zip tải từ raw-files = manifest |
| `staged_lines_match_spark_rows` | error | python | số dòng đếm khi giải nén = số dòng Spark đọc |
| `row_count_matches_user_guide` | error | spark | số dòng = User Guide |
| `record_length` | error | spark | mọi dòng dài 1345 |
| `uncovered_positions_blank` | error | spark | mọi vị trí ngoài layout đều trống (báo vị trí lệch nếu có) |
| `dob_yy_equals_data_year` | error | spark | `DOB_YY` = năm của file |
| `ptb_share_plausible` | warning | spark | tỷ lệ `OEGest_R3=1` trong 7–13 % |
| `row_count_equals_raw_file` | error | gx/Trino | số dòng trong bảng = số dòng file |
| `dbwt_not_null` | error | gx | `dbwt` không NULL |
| `sex_codes`, `oegest_r3_codes` | warning | gx | mã trong tập hợp lệ |
| `dbwt_format`, `oegest_comb_format` | warning | gx | 4 / 2 chữ số |

## 10. Cách tạo lại layout (khi NCHS phát hành năm mới)
1. Tải User Guide PDF của năm mới, `pdftotext -layout` ra `.txt`.
2. Tải từ điển Stata của NBER (`natl<năm>.dct`) **về máy, không commit** (GPL).
3. Thêm năm vào `ZIP_NAMES`, `EXPECTED_ROWS` (và `EXTRA_FIELDS` nếu có trường mới chỉ có trong User Guide) trong `ingestion/tools/nchs_layout.py`; thêm mô tả còn thiếu vào `ingestion/schemas/nchs_natality/descriptions.yaml`.
4. `python -m ingestion.tools.nchs_layout --dct ... --guide <năm>=UG.txt --out ingestion/schemas/nchs_natality`, mở rộng `YEARS` trong `nchs_natality.py` và `Param(maximum=...)` của DAG.
5. Chạy unit test; nạp năm mới — DQ `uncovered_positions_blank` sẽ báo nếu layout sót trường.

## 11. Lịch sử thay đổi
| Ngày | Phiên bản | Thay đổi |
|---|---|---|
| 03/12/2026 | `Nat2025PublicUS.c20260624.r20260922`, `Nat2025PublicPS.c20260624.r20260926` | Nạp lần đầu năm 2025 (US + lãnh thổ). Thêm `UNDOC_451`, `UNDOC_513` sau khi DQ phát hiện dữ liệu ngoài layout |
