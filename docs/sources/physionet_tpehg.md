# PhysioNet — Term-Preterm EHG Database (TPEHG DB) 1.0.1 — tài liệu Bronze

> Đối tượng đọc: nhóm Bronze → Silver (và nhóm streaming M5). Số liệu kiểm chứng ngày 03/12/2026.
> Code: `ingestion/sources/physionet_tpehg.py` · DAG: `orchestration/dags/physionet_tpehg_bronze.py` · Test: `tests/unit/test_physionet_tpehg.py`.

## 1. Tóm tắt
- **Phát hành:** PhysioNet. Dữ liệu từ University Medical Centre Ljubljana (Slovenia), thu 1997–2005.
- **Nội dung:** 300 bản ghi **điện tử cung (EHG / uterine EMG)** từ 300 thai kỳ (1 bản ghi / thai kỳ). Mỗi bản ghi dài 30 phút, ghi trong lần khám định kỳ quanh tuần 22 hoặc tuần 32.
- **Vai trò với PTB:** bộ tín hiệu có nhãn **sinh non** để dự đoán PTB từ EHG:
  - **38 sinh non** (19 ghi trước tuần 26, 19 ghi từ tuần 26);
  - **262 đủ tháng** (143 trước tuần 26, 119 từ tuần 26).
- **Không có cân nặng khi sinh (LBW).**
- **Tiêu chí chọn mẫu của nguồn:** đã loại bản ghi có nhiễu, ca **khởi phát chuyển dạ** và ca **mổ lấy thai** ⇒ không đại diện cho quần thể chung.
- **Bảng Bronze** (partition `_source_version` = `1.0.1`):
  - `lakehouse.bronze.physionet__tpehg_records` — 1 dòng = 1 bản ghi (thai kỳ): header WFDB + 14 trường lâm sàng + đường dẫn file tín hiệu.
  - `lakehouse.bronze.physionet__tpehg_signals` — 1 dòng = 1 tín hiệu (kênh × bộ lọc) của một bản ghi, 12 tín hiệu/bản ghi.
- **Tín hiệu** (`.dat`) **không nạp vào bảng batch**. File nằm nguyên vẹn ở raw-files; `signal-replayer` (M5) phát lại qua Kafka vào `bronze.stream__tpehg_signal`.

## 2. Truy cập & phiên bản
| Mục | Giá trị |
|---|---|
| Trang nguồn | https://physionet.org/content/tpehgdb/1.0.1/ |
| Tải | Zip: `https://physionet.org/content/tpehgdb/get-zip/1.0.1/`. PhysioNet chuyển hướng (302) sang kho phân phối chính thức `physionet-open.s3.amazonaws.com` — đây là **nguồn tải dữ liệu công khai**, dự án không dùng dịch vụ cloud nào làm hạ tầng. Checksum: `https://physionet.org/files/tpehgdb/1.0.1/SHA256SUMS.txt`. Base đổi được bằng env `PHYSIONET_BASE` |
| Kích thước | zip 257.471.447 byte, 607 file (300 `.hea`, 300 `.dat`, `RECORDS`, `tpehgdb.smr`, 3 `.fvl`, `tpehgdb.pdf`, `SHA256SUMS.txt`) |
| Phiên bản | `1.0.1` (bản phát hành tĩnh; 1.0.0 từ 11/2010, thêm 8 trường lâm sàng vào header từ 08/2012) |
| Raw | `s3://raw-files/physionet/tpehgdb/1.0.1/tpehgdb-1.0.1.zip` + `_manifest.json`; `s3://raw-files/physionet/tpehgdb_sha256sums/1.0.1/SHA256SUMS.txt` |
| File WFDB đã giải nén | `s3://raw-files/physionet/tpehgdb_files/1.0.1/tpehgdb/<record>.hea` và `.dat`. **Từng file được đối chiếu SHA-256 với `SHA256SUMS.txt`** trước khi chép |
| Lịch | DAG `physionet_tpehg_bronze`, `@once` (bản tĩnh); chạy lại bằng trigger tay (idempotent) |
| Định dạng WFDB | https://physionet.org/physiotools/wag/header-5.htm (header), format `16` = số nguyên 16-bit little-endian |

## 3. Điều khoản sử dụng
- **Open Data Commons Attribution License v1.0 (ODC-By)**.
- **Bắt buộc ghi nguồn** khi sử dụng hoặc công bố:
  - Fele-Žorž G, Kavšek G, Novak-Antolič Ž, Jager F. *A comparison of various linear and non-linear signal processing techniques to separate uterine EMG records of term and pre-term delivery groups.* Med Biol Eng Comput. 2008;46(9):911–922.
  - Trích dẫn chuẩn của PhysioNet (Goldberger et al., Circulation 2000).
- Dữ liệu đã khử định danh; không có thông tin định danh. Namespace `bronze`.

## 4. Số dòng đối chiếu
| Bảng | Theo tài liệu nguồn | Bronze | Khớp |
|---|---|---|---|
| `physionet__tpehg_records` | 300 (38 sinh non / 262 đủ tháng) | 300 (38 / 262; nhóm ghi sớm 19 non + 143 đủ tháng) | ✅ |
| `physionet__tpehg_signals` | 300 × 12 = 3.600 | 3.600 (12 mô tả × 300) | ✅ |
| File trong zip đối chiếu `SHA256SUMS.txt` | 606 | 606 khớp | ✅ |

## 5. Từ điển cột
Mọi cột là **STRING, giữ nguyên token của file header**. Không đổi đơn vị; `None` là cách nguồn ghi "không có thông tin" và được **giữ nguyên chuỗi `None`**, không chuyển thành NULL. Cột kỹ thuật: `_source` (`physionet`), `_source_file` (URI zip), `_source_version` (`1.0.1`), `_ingested_at`, `_batch_id`.

### 5.1 `physionet__tpehg_records`
| Cột | Nguồn | Ý nghĩa | Giá trị |
|---|---|---|---|
| `record_name` | dòng record | Tên bản ghi | `tpehg1151` |
| `n_signals` | dòng record | Số tín hiệu | `12` |
| `sampling_frequency` | dòng record | Tần số lấy mẫu (Hz) | `20.000000` |
| `n_samples` | dòng record | Số mẫu mỗi tín hiệu | 15.060–39.873 (danh nghĩa 30 phút × 20 Hz = 36.000; độ dài thực tế khác nhau theo bản ghi) |
| `RecID` | comment | Số bản ghi | `1151` |
| `Gestation` | comment | **Tuổi thai khi sinh (tuần)** — nhãn PTB | `40.3`; xem 7.1 |
| `Rectime` | comment | **Tuổi thai lúc ghi tín hiệu (tuần)** | `22.3` |
| `Age` | comment | Tuổi mẹ | số hoặc `None` |
| `Parity` | comment | Số lần sinh trước | số hoặc `None` |
| `Abortions` | comment | Số lần sẩy/phá thai trước | số hoặc `None` |
| `Weight` | comment | Cân nặng mẹ lúc ghi (kg) | số hoặc `None` |
| `Hypertension`, `Diabetes` | comment | Tăng huyết áp, đái tháo đường | `yes`/`no`/`None` |
| `Placental_position` | comment | Vị trí bánh nhau | vd `front`, `end`, `None` |
| `Bleeding_first_trimester`, `Bleeding_second_trimester` | comment | Chảy máu tam cá nguyệt 1/2 | `yes`/`no`/`None` |
| `Funneling` | comment | Hình phễu cổ tử cung | `positive`/`negative`/`None` |
| `Smoker` | comment | Hút thuốc | `yes`/`no`/`None` |
| `hea_file`, `dat_file` | — | URI `s3://raw-files/physionet/tpehgdb_files/1.0.1/tpehgdb/<record>.hea/.dat` | |
| `hea_sha256`, `dat_sha256` | `SHA256SUMS.txt` | Checksum từng file | |

8 trường từ `Weight` đến `Smoker` được nguồn bổ sung vào 08/2012.

### 5.2 `physionet__tpehg_signals`
| Cột | Ý nghĩa (chuẩn header WFDB) | Giá trị TPEHG |
|---|---|---|
| `record_name`, `signal_index` | Bản ghi, thứ tự tín hiệu (0–11) | |
| `file_name` | File dữ liệu | `<record>.dat` (12 tín hiệu ghép xen kẽ trong 1 file) |
| `format` | Định dạng lưu | `16` |
| `adc_gain` | Hệ số ADC **kèm đơn vị** | `13107/mV` ⇒ giá trị mV = (mẫu − `adc_zero`) / 13107 |
| `adc_resolution`, `adc_zero` | Độ phân giải bit, giá trị 0 | `16`, `0` |
| `initial_value`, `checksum`, `block_size` | Giá trị mẫu đầu, checksum WFDB, block size | |
| `description` | Tên tín hiệu | `1`, `2`, `3` = kênh S1, S2, S3 **chưa lọc**; `<k>_DOCFILT-4-0.08-4`, `<k>_DOCFILT-4-0.3-3`, `<k>_DOCFILT-4-0.3-4` = kênh k đã lọc Butterworth 4 cực, dải 0,08–4 Hz / 0,3–3 Hz / 0,3–4 Hz |

Kênh: S1 = E2−E1, S2 = E2−E3, S3 = E4−E3 (4 điện cực quanh rốn, cách 3,5 cm). ADC 16-bit, dải ±2,5 mV.

## 6. Biến cốt lõi cho PTB
- **Nhãn PTB** = `CAST(Gestation AS DOUBLE) < 37`. Cho đúng 38/262, khớp cờ `Premature` trong `tpehgdb.smr`. Các bản ghi đúng 37,0 tuần (`tpehg1142`, `tpehg1741`, `tpehg552`, `tpehg553`) là **đủ tháng**.
- **Nhóm thời điểm ghi:** `Rectime < 26` (sớm) / `>= 26` (muộn). Mô hình dự đoán PTB thường tách theo nhóm này.
- `ga_method` = `unknown`: nguồn không ghi phương pháp ước tính tuổi thai.

## 7. Lưu ý chất lượng & bẫy
1. **Phần thập phân của tuổi thai không phải phần mười tuần.**
   - Trong `tpehgdb.smr`, `36.57` = 36 tuần + 4/7 (tức **ngày/7**).
   - Header `.hea` làm tròn còn 1 chữ số (`36.6`).
   - Cần tuổi thai theo ngày thì lấy từ `.smr` (trong zip raw) hoặc quy đổi gần đúng.
2. Trang mô tả viết "pregnancy duration ≤ 37 weeks" cho nhóm sinh non, nhưng dữ liệu và cờ `Premature` dùng **< 37** ⇒ dùng < 37.
3. **Tín hiệu đã lọc**: bỏ **180 giây đầu và cuối** (hiệu ứng quá độ của bộ lọc), theo khuyến cáo của nguồn.
4. **Mẫu có chọn lọc** (loại ca khởi phát chuyển dạ, mổ lấy thai, bản ghi nhiễu); tỷ lệ 38/300 không phải tỷ lệ PTB của quần thể. Không dùng để ước tính tỷ lệ.
5. `None` trong trường lâm sàng = không có thông tin. Silver chuyển `None` → NULL.
6. Zip còn có `tpehgdb.smr` (bảng tóm tắt: Gestation 2 chữ số, Group, Premature, Early) và 3 file `.fvl` (đặc trưng RMS, tần số trung vị/đỉnh, sample entropy theo từng bộ lọc). Hiện **chỉ lưu ở raw**, chưa nạp thành bảng. Có thể thêm nếu nhóm ML cần.
7. Dữ liệu từ Slovenia 1997–2005; không có biến chủng tộc, kinh tế–xã hội.

## 8. Gợi ý ánh xạ Silver
| Cột Bronze | Silver đề xuất | Biến đổi | Ghi chú |
|---|---|---|---|
| `record_name` | `signal_record.record_id` | | |
| `Gestation` | `signal_record.gestational_age_at_birth_weeks`, `is_preterm` | DOUBLE; `< 37` | `ga_method = unknown` |
| `Rectime` | `signal_record.gestational_age_at_recording_weeks` | DOUBLE | |
| `Age`, `Parity`, `Abortions`, `Weight`, `Hypertension`, `Diabetes`, `Placental_position`, `Bleeding_*`, `Funneling`, `Smoker` | `maternal_factor.*` | `None` → NULL; `yes/no` → bool | |
| `dat_file`, `sampling_frequency`, `n_samples` + `physionet__tpehg_signals` | `signal_record.*` | | đọc tín hiệu bằng `wfdb` hoặc `mapInPandas` |
| — | `source = 'physionet_tpehg'`, `country = 'SVN'` | | |

## 9. Kiểm tra DQ đang chạy
| Kiểm tra | Mức | Engine |
|---|---|---|
| `zip_sha256_matches_manifest`, `sums_sha256_matches_manifest` | error | python |
| `members_match_sha256sums` (606 file, đủ và đúng checksum) | error | python |
| `no_unlisted_members` | warning | python |
| `row_count_equals_headers` (2 bảng) | error | gx/Trino |
| `record_count_documented` (300), `record_name_unique`, `gestation_decimal`, `dat_file_present` | error | gx |
| `signal_key_unique` | error | gx |
| `preterm_count_documented` (38 sinh non / 262 đủ tháng) | error | spark |

## 10. Lịch sử thay đổi
| Ngày | Phiên bản | Thay đổi |
|---|---|---|
| 03/12/2026 | `1.0.1` | Nạp lần đầu. SHA-256 zip `8634a1ef…647f`, SHA256SUMS `6da37c0d…bf3e`. DQ 11/11 đạt |
