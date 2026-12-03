# CDC NCHS Linked Birth/Infant Death (2024 period / 2023 cohort) — tài liệu Bronze

> Đối tượng đọc: nhóm Bronze → Silver. Số liệu kiểm chứng ngày 03/12/2026.
> Code: `ingestion/sources/nchs_linked.py`, `ingestion/fixedwidth.py` · Layout: `ingestion/schemas/nchs_linked/2024PE2023CO.yaml` (sinh bằng `ingestion/tools/nchs_linked_layout.py`) · DAG: `orchestration/dags/nchs_linked_bronze.py` · Test: `tests/unit/test_nchs_linked.py`.

## 1. Tóm tắt
- **Phát hành:** CDC / NCHS (National Vital Statistics System).
- **Nội dung:** giấy khai sinh được liên kết với giấy chứng tử của trẻ chết trước 1 tuổi.
  - **Numerator** = các ca tử vong sơ sinh, mỗi dòng = 1 trẻ, gồm toàn bộ trường của giấy khai sinh cộng các trường tử vong (tuổi lúc chết, nguyên nhân ICD-10, trọng số).
  - **Denominator** = tất cả trẻ sinh trong năm, dùng làm mẫu số khi tính tỷ suất.
- **Vai trò với PTB/LBW:** nguồn **kết cục tử vong sơ sinh theo tuổi thai và cân nặng**. Đây là nguồn duy nhất trong dự án cho biết PTB/LBW dẫn tới tử vong ra sao.
- **Không có địa lý** trong file US (từ năm 2005). File lãnh thổ có địa lý chi tiết (Puerto Rico, Guam).
- **Bảng Bronze** (partition `data_year`; `_source_version` = tên file trong zip):

| Bảng | Nội dung | `data_year` có |
|---|---|---|
| `lakehouse.bronze.nchs__linked_den_us` | Trẻ sinh, 50 bang + DC | 2024, 2023 |
| `lakehouse.bronze.nchs__linked_num_us` | Tử vong sơ sinh đã liên kết, 50 bang + DC | 2024, 2023 |
| `lakehouse.bronze.nchs__linked_den_territories` | Trẻ sinh, Puerto Rico + Guam | 2024, 2023 |
| `lakehouse.bronze.nchs__linked_num_territories` | Tử vong sơ sinh, Puerto Rico + Guam | 2024, 2023 |

`data_year` = năm sinh (den) hoặc **năm chết** (num).

### Period và cohort: hai cách dùng cùng các file

| Cách dùng | Tử số | Mẫu số | Trọng số |
|---|---|---|---|
| **Period 2024**: tử vong năm 2024, trẻ sinh 2023 hoặc 2024 | `num` `data_year = 2024` | `den` `data_year = 2024` | **dùng `RECWT`** |
| **Cohort 2023**: trẻ sinh 2023, chết trước 1 tuổi trong 2023 hoặc 2024 | `num` 2023 + `num` 2024, **nối với `den` 2023 qua `CO_SEQNUM` + `CO_YOD`**, chỉ giữ các dòng khớp | `den` `data_year = 2023` | **không** dùng `RECWT` (guide: làm phồng số đếm) |

Cohort được NCHS khuyến nghị cho phân tích đa biến.

## 2. Truy cập & phiên bản
| Mục | Giá trị |
|---|---|
| Trang nguồn | https://www.cdc.gov/nchs/nvss/linked-birth.htm · dữ liệu: https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/DVS/period-cohort-linked/ |
| User Guide | `24PE23CO_linkedUG.pdf` (bản này) và `23PE22CO_linkedUG.pdf` (số dòng các file 2023), thư mục `.../Dataset_Documentation/DVS/period-cohort-linked/` |
| File | `2024PE2023CO.zip` (US): 432.493.258 byte, Last-Modified 22/01/2026, SHA-256 `24742c15…35c8`. `2024PE2023CO-PS.zip` (lãnh thổ): 2.438.560 byte, Last-Modified 26/02/2026, SHA-256 `7094a65a…6d53`. Nén Deflate thường, giải bằng `7z` |
| Thành phần zip | 4 file mỗi zip, không có đuôi. Ví dụ `VS2024LINK.Public.USDENPUB_r2026_01_08`. Tên lãnh thổ 2024 viết sai thành `PSDemPUB` (code nhận cả `DEM`). File 2023 num là bản của đợt phát hành trước (`R2024_11_27`), được đóng gói lại |
| Phiên bản | Release `2024PE2023CO`. `_source_version` = tên từng file (có ngày phát hành lại `r2026_01_08`…) |
| Raw | `s3://raw-files/nchs/linked_us/2024PE2023CO/2024PE2023CO.zip`, `s3://raw-files/nchs/linked_territories/2024PE2023CO/2024PE2023CO-PS.zip` + `_manifest.json` (SHA-256, danh sách file) |
| Lịch | DAG `nchs_linked_bronze`, `schedule=None`, NCHS phát hành 1 lần/năm. Thứ tự nạp: lãnh thổ trước, US sau. Task load dùng pool `spark_heavy` (1 slot) nên không chạy song song với NCHS Natality |

Chạy lại:
```bash
docker compose exec airflow airflow dags trigger nchs_linked_bronze
```

## 3. Điều khoản sử dụng
- Public-use file của NCHS (thuộc phạm vi công cộng của Chính phủ Mỹ), theo **NCHS Data Use Agreement**:
  - **cấm mọi nỗ lực xác định danh tính** cá nhân hay cơ sở;
  - cấm liên kết với dữ liệu khác nhằm mục đích đó;
  - phải ghi nguồn NCHS khi công bố.
- File lãnh thổ có mã quận (FIPS) và dân số quận. Khi đếm theo quận ở PR/Guam số ca rất nhỏ (162 ca chết năm 2024), nên **mọi dashboard/mart phải ẩn ô < 10** (CLAUDE.md mục 6).

## 4. Số dòng đối chiếu
| File (`_source_version`) | Bảng / `data_year` | Theo User Guide | Byte ÷ (độ dài + CRLF) | Bronze |
|---|---|---|---|---|
| `VS2024LINK.Public.USDENPUB_r2026_01_08` | `den_us` / 2024 | 3.638.436 (1346 ký tự) | 3.638.436 | **3.638.436** ✅ |
| `VS2024LINK.Public.USNUMPUB_R2026_01_14` | `num_us` / 2024 | 19.836 (1743) | 19.836 | **19.836** ✅ |
| `VS2023LINK.Public.USDENPUB_add_Seq_for2023Cohort_r2026_01_14` | `den_us` / 2023 | 3.605.081 | 3.605.081 | **3.605.081** ✅ |
| `VS2023LINK.Public.USNUMPUB_R2024_11_27` | `num_us` / 2023 | 19.947 (guide 23PE22CO) | 19.947 | **19.947** ✅ |
| `VS2024LINK.Public.PSDemPUB_R2026_01_27` | `den_territories` / 2024 | 20.524 | 20.524 | **20.524** ✅ |
| `VS2024LINK.Public.PSNUMPUB_R2026_01_27` | `num_territories` / 2024 | 162 | 162 | **162** ✅ |
| `VS2023LINK.Public.PSDENPUB_add_Seq_for2023Cohort_r2026_02_18` | `den_territories` / 2023 | 21.026 (guide 23PE22CO) | 21.026 | **21.026** ✅ |
| `VS2023LINK.Public.PSNUMPUB_R2025_02_05` | `num_territories` / 2023 | 170 (guide 23PE22CO) | 170 | **170** ✅ |

Các số khác cần biết:
- **Cohort 2023:** guide ghi 19.772 ca tử vong. Bronze đếm được **19.772** dòng `den` 2023 có `CO_SEQNUM`, khớp chính xác.
- **Period 2024:**
  - 19.836 ca đã liên kết + 250 ca không liên kết. Theo guide, tổng có trọng số là 20.081.
  - 20.081 / 3.638.436 ⇒ **tỷ suất tử vong sơ sinh 5,52‰**.
- **Denominator khác Natality:**
  - US: trùng số dòng với Natality cùng năm (3.638.436 / 3.605.081).
  - Lãnh thổ: **chỉ có PR + Guam**, nên ít hơn Natality (20.524 so với 22.662 năm 2024). NCHS loại American Samoa, Bắc Mariana, Quần đảo Virgin vì số quá nhỏ.

## 5. Từ điển cột
### 5.1 Quy tắc chung
- Mọi cột là **STRING, giữ nguyên ký tự của file**: không trim, khoảng trắng là "trống" (thường nghĩa là "không" hoặc "không áp dụng"). Mô tả + vị trí nằm trong comment cột (`SHOW CREATE TABLE`) và file layout YAML.
- Tên cột = tên trong User Guide (giữ hoa/thường, ví dụ `OEGest_Comb`, `f_APGAR10`). Trino hiển thị chữ thường.
- **Tên cột khác Natality** cho cùng khái niệm, ví dụ `BRTHWGT` thay vì `DBWT`, `FAGE11` thay vì `FAGEREC11`, `F_CA_CLEFT` ở vị trí 556 thay vì 557. Silver phải ánh xạ riêng, **không giả định** trùng tên với `nchs__natality_*`.
- Số cột:

| | US | Lãnh thổ |
|---|---|---|
| den | 248 | 258 |
| num | 266 | 284 |

  Lãnh thổ có thêm địa lý (ADDENDUM) và `UNDOC_1643`.
- Cột kỹ thuật: `_source` (`nchs`), `_source_file` (URI zip), `_source_version` (tên file trong zip), `_ingested_at`, `_batch_id`, `data_year` (INT, partition).

### 5.2 Cột lõi
| Cột | Vị trí | File | Ý nghĩa | Mã |
|---|---|---|---|---|
| `DOB_YY`, `DOB_MM` | 9–12, 13–14 | den, num | Năm/tháng sinh | |
| `OEGest_Comb` | 499–500 | den, num | **Tuổi thai (tuần), ước tính sản khoa** | 17–47; 99 = không rõ |
| `OEGest_R10`, `OEGest_R3` | 501–502, 503 | den, num | Nhóm tuổi thai | R3: 1 = < 37 tuần, 2 = ≥ 37 tuần, 3 = không rõ |
| `COMBGEST`, `GESTREC10`, `GESTREC3`, `LMPUSED` | 490–498 | den, num | Tuổi thai "kết hợp" (LMP), dùng để so sánh với dữ liệu trước 2014 | |
| `BRTHWGT` | 512–515 | den, num | **Cân nặng khi sinh (gram)** | 9999 = không rõ |
| `BWTIMP` | 516 | den, num | Cân nặng được **NCHS điền khuyết** | 1 = imputed |
| `BWTR4`, `BWTR14` | 511, 509–510 | den, num | Nhóm cân nặng | |
| `DPLURAL`, `SEX` | 454, 475 | den, num | Số thai, giới tính | |
| `FLGND` | 1346 | den, num | Match status: 1 = có trong cả 2 file | den: 1 = trẻ này chết trong năm của file |
| `CO_SEQNUM`, `CO_YOD` | 365–371, 372–375 | den, num | **Khoá nối cohort**: số thứ tự + năm chết | den 2024 có 17.380 giá trị (trẻ sinh 2024 chết trong 2024) |
| `AGEDX`, `AGER5X`, `AGER22X` | 1356–1361 | num | **Tuổi lúc chết** (ngày; nhóm 5; nhóm 22), tính từ ngày giờ sinh trên giấy khai sinh (từ 2019) | AGEDX 000–364 |
| `UCOD` | 1368–1371 | num | Nguyên nhân chính, ICD-10 | ví dụ `P072` |
| `UCODR130` | 1373–1375 | num | Nhóm 130 nguyên nhân tử vong sơ sinh | |
| `EANUM`, `ENTITY`, `RANUM`, `RECORD` | 1387–1632 | num | Nguyên nhân phụ (entity-axis 20 × 7 ký tự, record-axis 20 × 5 ký tự) | |
| `RECWT` | 1377–1384 | num | **Trọng số** cho file period | `1.0` … |
| `DOD_YY`, `DOD_MM`, `DWEEKDAY` | 1672–1675, 1742–1743, 1671 | num | Năm/tháng/thứ của ngày chết | |
| `MANNER`, `DISPO`, `AUTOPSY`, `PLACE`, `HOSPD` | 1362–1366, 1670 | num | Hình thức tử vong, mai táng, khám nghiệm, nơi bị thương, nơi chết | |

## 6. Biến cốt lõi cho PTB / LBW
- **PTB:** `OEGest_Comb < 37` (loại 99) hoặc `OEGest_R3 = '1'`. `ga_method = obstetric_estimate`. Có `LMPUSED`/`OBGEST_FLG` để biết khi nào NCHS phải dùng LMP.
- **LBW:** `BRTHWGT < 2500` (loại 9999). `bw_method = measured`. **Khác Natality:** `BRTHWGT` có **giá trị điền khuyết** (`BWTIMP = '1'`). Năm 2024 có 850 ca ở numerator và 2.072 ca ở denominator. Muốn dùng giá trị đo thật thì loại `BWTIMP = '1'`.
- **Tử vong sơ sinh theo PTB/LBW:**
  - num nối với den (cohort) hoặc num ÷ den (period, có trọng số);
  - chia theo `AGEDX` < 28 (sơ sinh sớm/muộn) và ≥ 28 (hậu sơ sinh).

## 7. Lưu ý chất lượng & bẫy
1. **Layout trong User Guide 24PE23CO có lỗi; Bronze đã sửa và kiểm trên dữ liệu thật.** Cách làm: đếm ký tự khác trắng tại **từng vị trí** của cả 8 file. Kết quả:
   - `156-159 FILLER13` chồng lên `159 FHISPX`. Vị trí 159 có dữ liệu ở mọi dòng ⇒ giữ `FHISPX`.
   - Vị trí 1330–1338, 1340–1345 guide gộp vào `FILLER54 571-1345`, chỉ nhắc "see fields 1330-1345". Dữ liệu có ở mọi dòng (1339 trống). Tên và vị trí lấy từ **guide 17PE16CO**: `uBFacil`, `uRF_Diab`, `uRF_Chype`, `uRF_Phype`, `uRF_Ehype`, `uME_Forc`, `uME_Vacu`, `uOB_Indu`, `uLD_Bree`, `uCA_Anen`, `uCA_Spina`, `uCA_Omph`, `uCA_Clip`, `uCA_Hern`, `uCA_Down`. Đây là các mục "so sánh được với chứng chỉ chưa sửa đổi", mã 1 = có / 2 = không / 9 = không rõ.
   - Lãnh thổ: 17 trường địa lý nằm ở phần ADDENDUM (`OSTATE`, `OCNTYFIPS`, `MBCNTRY`, `MRSTATEPSTL`, `MRCNTYFIPS`, `RECTYPE`, `D_RESTATUS`, `DOSTATE`, `DRCNTY`…). Có trường mã chỉ `G` (`MRCNTRY`, `RCITY_POP`) nhưng vẫn có dữ liệu trong file lãnh thổ.
   - **`UNDOC_1643`** (numerator lãnh thổ): guide ghi filler, dữ liệu có giá trị 2/9. Có thể là dân số quận nơi chết; NCHS chưa xác nhận.
   - `487 COMPGST_IMP` (không có mã file) chồng lên `FILLER46` và **trống** trong mọi file ⇒ không đưa vào.
   - Guide in sai độ dài vài filler (`1-7` ghi 1, `80-83` ghi 2…). Vị trí được dùng làm chuẩn.
   - Kiểm tra `uncovered_positions_blank` (mức error) chạy ở **mỗi lần nạp**: mọi vị trí ngoài layout phải trắng.
2. **`f_APGAR10` ở vị trí 451** (cờ báo cáo APGAR 10 phút) được guide Linked ghi rõ. Đây là bằng chứng cho trường `UNDOC_451` của `nchs__natality_us` 2025 (xem `nchs_natality.md`).
3. **RECWT chỉ dùng cho period.** Cohort dùng trọng số sẽ làm phồng số. Denominator không có trọng số.
4. **num 2023 ≠ cohort 2023.** num 2023 = ca chết **trong năm 2023** (period 2023, có trẻ sinh 2022). Cohort 2023 = nối den 2023 với num 2023 + num 2024 qua `CO_SEQNUM`.
5. **California:** không có tình trạng hôn nhân (`DMAR`) từ 2017 (luật bang). **New York** (trừ NYC) suy luận tình trạng hôn nhân.
6. **Tuổi lúc chết** từ 2019 được tính lại từ ngày giờ sinh, nên không so sánh hoàn toàn được với ≤ 2018 cho trẻ sống < 24 giờ.
7. Mục checkbox 313–432 chỉ cho bang dùng chứng chỉ sửa đổi. Cần số toàn quốc thì dùng nhóm `u*` (1330–1345). Cờ báo cáo `F_*` (0/1) cho biết bang có báo cáo mục đó không.
8. Số liệu chỉ tính sự kiện **xảy ra tại** 50 bang + DC (theo nơi xảy ra), kể cả người không cư trú.

## 8. Gợi ý ánh xạ Silver
| Cột Bronze | Silver đề xuất | Biến đổi |
|---|---|---|
| `den.*` (US + lãnh thổ) | `birth_event` (`source = 'nchs_linked'`) | Thường **không cần**: den US trùng Natality cùng năm. Dùng Natality làm `birth_event` chính và chỉ dùng den để tính mẫu số của linked |
| `num.OEGest_Comb`, `BRTHWGT`, `BWTIMP` | `infant_outcome.ga_weeks`, `birth_weight_g`, `quality_flags` | 99/9999 → NULL; `BWTIMP = 1` → flag `bw_imputed` |
| `num.AGEDX`, `UCOD`, `UCODR130`, `DOD_*` | `infant_outcome.age_at_death_days`, `underlying_cause_icd10`, `cause_recode_130`, `death_year/month` | INT; trim |
| `num.RECWT` | `infant_outcome.sample_weight` | DOUBLE; chỉ cho period |
| `CO_SEQNUM` + `CO_YOD` | khoá cohort | Nối num (2023, 2024) ↔ den 2023 |
| `data_year`, kind | `period_year`, `country = 'USA'` / mã lãnh thổ từ `OSTATE` | |

## 9. Kiểm tra DQ đang chạy
| Kiểm tra | Mức | Engine |
|---|---|---|
| `staged_lines_match_spark_rows`, `row_count_matches_user_guide` | error | python/spark |
| `record_length` (1346 / 1743) | error | spark |
| `uncovered_positions_blank` | error | spark |
| `dob_yy_equals_data_year` (den) / `dod_yy_equals_data_year` (num) | error | spark |
| `ptb_share_plausible` (den US, 7–13%) | warning | spark |
| `cohort_deaths_match_user_guide` (den US 2023: 19.772 `CO_SEQNUM`) | warning | spark |
| `row_count_equals_raw_file` | error | gx/Trino |
| `agedx_under_one_year`, `ucod_not_blank` (num) | error | gx |
| `sex_codes`, `brthwgt_format`, `oegest_r3_codes` | warning | gx |

## 10. Cách tạo lại layout (khi NCHS phát hành release mới)
1. Tải User Guide mới, rồi `pdftotext -raw <guide>.pdf ug.txt`.
2. Thêm release vào `RELEASES` trong `ingestion/tools/nchs_linked_layout.py`: tên zip, 8 file, số dòng theo guide, số ca tử vong cohort.
3. Chạy `python -m ingestion.tools.nchs_linked_layout --guide ug.txt --release <release> --out ingestion/schemas/nchs_linked`. Parser báo lỗi nếu layout không phủ đủ 1–1743.
4. Đổi `RELEASE` trong `nchs_linked.py`, rồi chạy DAG. Nếu `uncovered_positions_blank` báo vị trí có dữ liệu, tra guide các năm trước và thêm vào `EXTRA_FIELDS`.

## 11. Lịch sử thay đổi
| Ngày | Release | Thay đổi |
|---|---|---|
| 03/12/2026 | `2024PE2023CO` | Nạp lần đầu |
