# Báo cáo kiểm chứng — Nguồn dữ liệu, Kiến trúc, Task (02/12/2026)

> **Tài liệu lịch sử** (kiểm chứng 02/12/2026, trước khi triển khai). Version và số dòng thực tế đã dùng: `CLAUDE.md` mục 2, `docs/sources/*.md` mục 4.

Kiểm chứng trên trang chính thức (CDC, PhysioNet, UCI, WHO, UNICEF, DHS, World Bank, tài liệu Trino/Spark/Iceberg/Airflow…) ngày 02/12/2026.
Ký hiệu: ✅ đúng · ⚠️ đúng một phần / có rủi ro · ❌ sai, cần sửa · ❓ chưa kiểm chứng được.

---

## 0. Kết luận nhanh

1. **Lakehouse vẫn làm được**, nhưng giá trị phân tích phụ thuộc gần như hoàn toàn vào **CDC NCHS Natality (Mỹ)**. Đây là nguồn duy nhất có **đồng thời tuổi thai và cân nặng ở mức cá thể với cỡ mẫu lớn**.
2. **Với Việt Nam:** không có nguồn mở nào ở mức cá thể có tuổi thai, nên **không đo được PTB cho Việt Nam từ dữ liệu cá thể**. Chỉ có:
   - LBW tự khai báo từ MICS,
   - ước tính tổng hợp của WHO/UNICEF (dừng ở năm 2020).

   Nếu mục tiêu là PTB tại Việt Nam thì **dữ liệu bệnh viện là đường găng (critical path)** của dự án, không phải "giai đoạn sau".
3. **Bốn nguồn đã liệt kê không có nhãn PTB/LBW dùng được:** Synthea, CTU-CHB, UCI CTG, UCI Maternal Health Risk → hạ cấp hoặc loại khỏi phạm vi.
4. **Hai thành phần kiến trúc phải thay:**
   - MinIO đã ngừng phát triển (repo archived từ 25/04/2026).
   - REST endpoint của Nessie vẫn là experimental, nên đổi catalog sang Apache Polaris.
5. **Pháp lý:** Nghị định 13/2023 **đã bị thay thế** bởi Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 và Nghị định 356/2025/NĐ-CP (hiệu lực từ 01/01/2026).

---

## 1. Nguồn dữ liệu

### 1.1 Nguồn mở

| Nguồn | Kết quả | Chi tiết đã kiểm chứng / chỉnh sửa |
|---|---|---|
| **NCHS Natality** | ✅ | Có các năm 2016–**2025** (file 2025 đăng ngày 15/10/2026). Fixed-width, độ dài bản ghi 1330, ~3,62 triệu dòng/năm, ~230 MB nén (~4,8 GB giải nén) mỗi năm. Tải tự do, không cần đăng ký. Tuổi thai dùng ước tính sản khoa (obstetric estimate) từ 2014: cột `OEGest_Comb`, `OEGest_R3`. Tỷ lệ PTB 2025 = 10,41%. |
| | ⚠️ | **Không có thông tin địa lý** (bang/quận) trong file public từ 2005, nên mọi bản ghi chỉ ở mức "USA". **Data Use Agreement của NCHS cấm tái định danh và cấm liên kết với dữ liệu định danh cá nhân.** |
| **NCHS Linked Birth/Infant Death** | ⚠️ | Mới nhất là **2024 period / 2023 cohort**, gộp **trong 1 file zip** (~432 MB). |
| **CDC WONDER** | ⚠️ | API chỉ trả **số liệu toàn quốc**, không nhóm theo bang/quận. Có quy tắc ẩn ô số liệu nhỏ (suppression). |
| **PhysioNet TPEHG** | ✅ | 300 bản ghi: 38 sinh non / 262 đủ tháng. License ODC-By 1.0. ~245 MB. |
| **PhysioNet CTU-CHB** | ❌ cho PTB | 552 bản ghi, nhưng **chỉ gồm thai từ 36 tuần trở lên** (tiêu chí chọn mẫu), nên gần như không có ca PTB. Có cân nặng. Chỉ hữu ích cho phân tích CTG. |
| **UCI Cardiotocography** | ❌ cho PTB/LBW | 2126 dòng, CC BY 4.0. Nhãn là trạng thái thai (NSP), **không có PTB/LBW**. |
| **UCI Maternal Health Risk** | ❌ | **1013 dòng** (không phải 1014). Nhãn là mức rủi ro, **không có kết cục sinh**. |
| **WHO GHO API** | ⚠️ | Mã chỉ số đúng: `LBW_PREVALENCE`, `LBW_NUMBER` (2000–2020), `PRETERMBIRTH_RATE`, `PRETERMBIRTH_NUMBER` (2010–2020). Mã cũ `WHOSIS_000005` và `WHS_PBR` trả về 0 dòng. **WHO đã thông báo ngừng OData API cũ** (endpoint hiện vẫn chạy), nên code ingest phải cho phép thay endpoint. |
| **World Bank `SH.STA.BRTW.ZS`** | ⚠️ | Mã vẫn tồn tại nhưng **dữ liệu chỉ đến năm 2020**, và chính là bản sao ước tính của UNICEF/WHO, nên trùng nguồn. Chỉ giữ để lấy các chỉ số kinh tế–xã hội. |
| **UNICEF SDMX** | ⚠️ | Có LBW: dataflow `UNICEF,NUTRITION,1.0`, mã `NT_BW_LBW`, `NT_BW_UNW`. **Không có chỉ số sinh non**, nên PTB phải lấy từ WHO GHO. |
| **Synthea** | ❌ | Module `pregnancy.json` **không sinh tuổi thai hay cân nặng**. Sinh non chỉ là một nhánh xác suất cố định 6,82%, và không có liên kết mẹ–con. Chỉ dùng để test pipeline FHIR, **không dùng làm dữ liệu PTB/LBW**. |

### 1.2 Nguồn đăng ký / hạn chế

| Nguồn | Kết quả | Chi tiết |
|---|---|---|
| **DHS Việt Nam** | ⚠️ | Chỉ có **1997, 2002 (DHS) và AIS 2005**, đều đã quá cũ. AIS 2005 **không có cân nặng**. Biến: `m19` (gram; 9996 = không cân), `m19a` (1 = thẻ, 2 = nhớ lại), `m18` (kích cỡ khi sinh), `v005`/1.000.000 (trọng số). Duyệt trong 24–48 giờ. **Cấm chia sẻ lại; chỉ dùng cho dự án đã đăng ký.** |
| **MICS Việt Nam** | ⚠️ | Các vòng: 2000, 2006, **2010–2011**, **2013–2014**, **2020–2021 (SDGCW = MICS6)**. Biến cân nặng **khác nhau theo vòng**: MN34/MN34A (2020–21), MN22/MN22A (2013–14). **Không có tuổi thai.** Cân nặng bị dồn về các mốc 0,5 kg, và chỉ có một phần trẻ được cân (có thiên lệch chọn mẫu). |
| **MIMIC-III** | ✅ | 7.870 trẻ sơ sinh (2001–2008). Cần chứng chỉ CITI và ký DUA. MIMIC-IV đã loại trẻ sơ sinh. |
| **PIC database** (mới) | ➕ | Cơ sở dữ liệu hồi sức nhi của Bệnh viện Nhi, ĐH Chiết Giang, 2010–2018, có NICU. Nguồn châu Á gần với Việt Nam nhất. Cần credential. |
| **NICHD DASH** (nuMoM2b 10.038; CSL ~228.000) | ⚠️ | Số liệu đúng. **DASH đang chuyển sang nền tảng NIH BRICS**, nên quy trình đăng ký có thể thay đổi. |
| **CDC PRAMS** | ❌ | Hiện **không nhận yêu cầu dữ liệu** (hệ thống bị ngừng từ 01/2025) → loại khỏi kế hoạch. |
| **IHME GBD** | ⚠️ | Hiện là GBD 2023. **Cấm cung cấp lại dữ liệu cho bên thứ ba** và cấm xây dataset có chức năng tương tự. |
| **Nguồn Việt Nam** | ⚠️ | Không có bằng chứng Bộ Y tế dùng DHIS2 ở cấp quốc gia (có eMCH thí điểm 2025, Niên giám thống kê y tế). Tổng cục Thống kê đã đổi thành **Cục Thống kê** (Bộ Tài chính) từ 01/03/2025. Viện Dinh dưỡng chỉ công bố báo cáo, không có microdata. Dữ liệu Từ Dũ và các bệnh viện khác chỉ có qua bài báo, phải xin trực tiếp tác giả hoặc bệnh viện. |
| **INTERGROWTH-21st (tính SGA)** | ⚠️ | Gói R `gigs` **không có trên CRAN**; cài từ r-universe hoặc GitHub (GPL-3). Phạm vi 168–300 ngày tuổi thai. Stack đang dùng Python, nên **phải port công thức sang Python** hoặc gọi R. |

### 1.3 Pháp lý

| Văn bản | Trạng thái |
|---|---|
| Nghị định 13/2023/NĐ-CP | ❌ **Hết hiệu lực**, thay bằng **Luật 91/2025/QH15** (hiệu lực 01/01/2026) và **Nghị định 356/2025/NĐ-CP** |
| Nghị định 102/2025/NĐ-CP | Quản lý dữ liệu y tế (hiệu lực 01/07/2025) |
| Luật Khám bệnh, chữa bệnh 15/2023/QH15 | Hiệu lực 01/01/2024, sửa đổi bởi Luật 113/2025. Điều 69 quy định về hồ sơ bệnh án |
| Điều khoản nguồn | NCHS: cấm tái định danh. DHS, IHME, DASH: **cấm phân phối lại**, dữ liệu phải gắn với từng dự án được duyệt |

---

## 2. Kiến trúc

| Thành phần | Kết quả | Khuyến nghị |
|---|---|---|
| **MinIO** | ❌ | Repo archived ngày 25/04/2026, không còn image chính thức → **SeaweedFS** (Apache-2.0, nhẹ, có sẵn Iceberg REST). Lựa chọn khác: Ceph RGW (đầy đủ tính năng nhưng nặng), Garage (AGPL). Trino chỉ test chính thức với AWS S3 và MinIO, nên cần `s3.path-style-access=true` và test kỹ. |
| **Nessie** | ⚠️ | Vẫn được bảo trì (0.110.1), nhưng REST endpoint là **experimental** và Spark extension không hỗ trợ Spark 4.1 → **Apache Polaris 1.9.1** (dự án Apache cấp cao từ 02/2026; lưu trên PostgreSQL; Iceberg REST; hỗ trợ OIDC). |
| **Spark 3.5.x** | ⚠️ | Vẫn chạy được nhưng là dòng cũ → **Spark 4.1.4 + Iceberg 1.12.0** (`iceberg-spark-runtime-4.1_2.13`). **Không dùng Spark 4.2/4.3** vì chưa có runtime Iceberg. Dùng `S3FileIO` + `iceberg-aws-bundle`. |
| **Iceberg format** | ✅ | Giữ v2. v3 vẫn experimental trên Trino. |
| **Trino** | ⚠️ | Bản 484. Cấu hình S3 là `fs.s3.enabled=true` (`fs.native-s3.enabled` là tên cũ). **OAuth2/Keycloak bắt buộc Trino chạy HTTPS.** |
| **Airflow** | ⚠️ | 3.4.0. File compose chính thức dùng Celery → phải sửa sang LocalExecutor. Code DAG theo chuẩn Airflow 3: `airflow.sdk`, `logical_date`, `schedule`, Assets; **SLA đã bị bỏ** (thay bằng Deadline Alerts). Dùng provider Keycloak 0.13.0. |
| **dbt-trino** | ✅ | 1.12.0 + dbt-core 1.12.x. Có incremental merge cho Iceberg. |
| **Great Expectations** | ✅ | GX Core 1.25, hỗ trợ Spark. Lưu ý **Soda Core 4.x dùng license Elastic (không phải OSI)**, nên không được thay bằng Soda. |
| **Apache Ranger** | ⚠️ | Nặng (≥3 container, Solr, 2–3 GB RAM) → **Trino file-based access control**, hoặc **OPA** nếu cần lọc dòng hay che cột. |
| **OpenMetadata** | ⚠️ | 2.1.0, cần **≥6 GB RAM** (Elasticsearch + server + Airflow riêng) → đưa vào profile riêng, chỉ bật khi cần. |
| **Superset / Keycloak / MLflow** | ✅ | Superset 6.1.0, Keycloak 26.8.1. |
| **Kafka + Debezium** | ⚠️ | Hiện **không có nguồn CDC nào** trong phạm vi → loại khỏi giai đoạn này. |
| **wfdb (Python)** | ✅ | 5.14.0, cần Python ≥3.11. Không phải data source của Spark → đọc file qua `mapInPandas`. |
| **RAM** | ⚠️ | Ước tính tổng 27–40 GB → **khuyến nghị 64 GB**. Bắt buộc dùng **Compose profiles** (`core`, `governance`, `bi`, `ml`). |

### Bộ version đề xuất (pin)
SeaweedFS 4.x (mới nhất) · Apache Polaris 1.9.1 · PostgreSQL 17 · Iceberg 1.12.0 · Spark 4.1.4 (Python 3.11+) · Trino 484 · Airflow 3.4.0 (LocalExecutor) · dbt-core 1.12.x + dbt-trino 1.12.0 · GX Core 1.25.x · Superset 6.1.0 · Keycloak 26.8.1 · OpenMetadata 2.1.0 · MLflow 3.x · wfdb 5.14.0.
*Một số version lấy từ một nguồn duy nhất; kiểm tra lại khi viết Dockerfile/compose.*

---

## 3. Những điểm cần sửa trong `TASKS.md`

| Task | Vấn đề | Sửa |
|---|---|---|
| P0.2, P6.4, CLAUDE.md | Còn dẫn chiếu Nghị định 13/2023 | Đổi sang Luật 91/2025 + Nghị định 356/2025 + Nghị định 102/2025 |
| P0.6 | Có PRAMS; thiếu PIC | Bỏ PRAMS, thêm PIC; ghi chú DASH đang chuyển sang BRICS |
| P1.3 | MinIO | SeaweedFS |
| P1.4 | Nessie | Polaris |
| P1.5 | Spark 3.5 + nessie-extensions + hadoop-aws | Spark 4.1.4 + Iceberg 1.12 + iceberg-aws-bundle |
| P1.6 | Cấu hình S3 | `fs.s3.enabled=true`, path-style |
| P1.7 | Airflow chung chung | Airflow 3.4, LocalExecutor, chuẩn DAG Airflow 3 |
| P1.x (thiếu) | Không có reverse proxy/TLS mà Trino OAuth2 bắt buộc | **Thêm task: Traefik/Caddy + chứng chỉ nội bộ** |
| P1.1 | Chưa có profiles | Thêm Compose profiles |
| P2.2 | Mốc năm | 2016–2025; dùng `OEGest_Comb`/`OEGest_R3`; quốc gia luôn là USA |
| P2.3 | File period/cohort | Một file zip gộp mới nhất (2024PE2023CO) |
| P2.4 | Mã chỉ số và endpoint | `LBW_PREVALENCE`, `PRETERMBIRTH_RATE`; endpoint cấu hình được |
| P2.6 | Kỳ vọng có PTB từ UNICEF | Chỉ có LBW (`NT_BW_LBW`) |
| P2.7 / P3.6 | CTU-CHB được coi là dữ liệu PTB | Chỉ TPEHG cho PTB; CTU-CHB là tuỳ chọn |
| P2.8 | Hai bộ UCI | Hạ xuống tuỳ chọn hoặc bỏ (không có kết cục) |
| P2.9 / P3.7 | Synthea được coi là ca sinh có tuổi thai và cân nặng | Chỉ dùng test pipeline FHIR; hoặc tự viết module Synthea riêng |
| P3.2 | Mô hình chưa có trọng số khảo sát | Thêm `sample_weight`, `survey_design` (strata, cluster) cho DHS/MICS |
| P4.3 | SGA dùng INTERGROWTH | Port công thức sang Python (hoặc gọi `gigs` qua R); chỉ áp dụng cho 24–42 tuần |
| P6.2 | Ranger | Trino file-based ACL / OPA |
| P6.3 | OpenMetadata luôn bật | Đưa vào profile `governance`, bật theo nhu cầu |
| P6.x (thiếu) | Chưa có ẩn ô số liệu nhỏ | **Thêm task: ẩn ô < ngưỡng (ví dụ < 10) trên dashboard/mart** |
| P6.x (thiếu) | Dữ liệu hạn chế chưa tách theo dự án | Namespace riêng cho từng dự án đã duyệt; không mirror dữ liệu DHS/IHME/DASH |
| P10.1 | DHS kỳ vọng có dữ liệu Việt Nam dùng được | Chỉ có DHS 2002 (1997 chưa chắc có `m19`) — giá trị thấp |
| P10.2 | Biến MICS | Bảng ánh xạ biến theo từng vòng |
| P10.4 | DHIS2 | Không có bằng chứng dùng ở cấp quốc gia → làm việc trực tiếp với bệnh viện / eMCH |
| Rủi ro | Thiếu | Thêm: WHO ngừng API cũ; dữ liệu PTB Việt Nam không có ở mức cá thể |

---

## 4. Quyết định cần chốt trước khi implement

1. **Mục tiêu phân tích chính:**
   - (a) xây nền tảng và phân tích yếu tố nguy cơ trên dữ liệu Mỹ + so sánh quốc tế, **hay**
   - (b) PTB/LBW tại Việt Nam?

   Nếu (b), cần bắt đầu ngay làm việc với bệnh viện (Từ Dũ, Phụ sản Trung ương…) và xin phê duyệt đạo đức.
2. **Object storage:** SeaweedFS (đề xuất) hay Ceph RGW.
3. **Catalog:** Polaris (đề xuất) hay giữ Nessie (khi đó phải ở lại Spark 3.5).
4. **Phân quyền:** Trino file-based (đề xuất) hay OPA.
5. **Phần cứng:** có máy 64 GB RAM không? Nếu chỉ có 32 GB thì phải chạy theo từng profile.
