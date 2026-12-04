# Kế hoạch triển khai — Lakehouse Sức khỏe Bà mẹ & Trẻ sơ sinh (PTB / LBW)

> **Phạm vi:** dựng lakehouse **mã nguồn mở, chạy bằng Docker Compose trên máy cá nhân**, và **nạp dữ liệu nguồn vào tầng Bronze**.
> **Phân công:** phần này (lakehouse + Bronze đầy đủ + tài liệu nguồn) do mình làm; Silver/Gold/dashboard/ML do các thành viên khác đảm nhận, dựa trên tài liệu `docs/sources/`.
> Làm theo hai mức: **MVP** (làm trước) và **Sau MVP** (bổ sung khi MVP chạy ổn). Silver/Gold/dashboard phân tích/ML nằm trong [Backlog](#backlog--ngoài-phạm-vi-hiện-tại).
>
> **Stack MVP:** SeaweedFS 4.56 · PostgreSQL 17 · Apache Polaris 1.9.1 · Iceberg 1.12.0 (v2) · Spark 4.1.4 (1 container local[4] + Spark Connect, ADR 0007) · Trino 484 · Airflow 3.4.0 (LocalExecutor) · GX Core 1.25 · Kafka 4.3.2 (KRaft) + kafka-ui. Superset, JupyterLab: Sau MVP (ADR 0008).
> Chi tiết kỹ thuật, cấu hình và rủi ro: `docs/implementation-analysis.md`.
>
> Ký hiệu: `[ ]` chưa làm · `[x]` xong · **Effort**: S (≤ 1 ngày), M (2–3 ngày), L (≥ 1 tuần) · **Dep**: phụ thuộc · ❓ = phải chứng minh bằng smoke test.
> Cập nhật: 03/12/2026.

---

## Tổng quan MVP (lát cắt dọc — mỗi bước phải qua điểm kiểm tra)

| Bước | Nội dung | Điểm kiểm tra |
|---|---|---|
| M0 | Chuẩn bị repo | pre-commit pass (MVP giáo dục chạy trong RAM mặc định ~15 GB — ADR 0007) |
| M1 | Storage + catalog | Smoke test S3 + tạo catalog/namespace |
| M2 | Compute + query | Spark ghi Iceberg, Trino đọc cùng bảng |
| M3 | Orchestration + khung ingestion | DAG nạp nguồn nhỏ (UNICEF) end-to-end |
| M4 | Nạp Bronze các nguồn lõi | Mọi nguồn lõi đạt "Bronze xong" |
| M5 | Streaming | Tín hiệu TPEHG phát lại xuất hiện trong Bronze |
| M6 | ~~Khai thác~~ | Chuyển Sau MVP (ADR 0008) |
| M7 | Hoàn thiện MVP | Test e2e pass, runbook |
| M8 | Bàn giao dùng ngay (ADR 0009) | Clone sạch + 2 lệnh → stack + Bronze tự nạp; dbt sẵn cho Silver/Gold |

**Tiêu chí "Bronze xong" cho một nguồn:**
1. File gốc lưu nguyên vẹn trong `raw-files/<source>/<version>/` kèm SHA-256.
2. Bảng Iceberg `bronze.<source>__<table>` giữ nguyên tên cột và **mã gốc dạng chuỗi** (không ép kiểu, không làm sạch) + `_source`, `_source_file`, `_ingested_at`, `_batch_id`.
3. Số dòng khớp tài liệu nguồn; ghi `bronze._ingestion_log`.
4. Chạy lại không sinh bản ghi trùng.
5. Có DAG Airflow và kiểm tra DQ (kết quả trong `bronze._dq_results`).
6. **Có tài liệu nguồn `docs/sources/<source>.md`** (theo `docs/sources/_template.md`) đủ để nhóm Bronze → Silver làm việc mà không cần hỏi lại: nguồn gốc & phiên bản, điều khoản, từ điển cột (vị trí, ý nghĩa, bảng mã, giá trị thiếu), số dòng đối chiếu, lưu ý chất lượng, gợi ý ánh xạ Silver.

---

## M0 — Chuẩn bị

- [x] ~~**M0.1 Cấu hình WSL2 cho Docker Desktop**~~ — **bỏ** (ADR 0007: RAM tối thiểu, không cần `.wslconfig`) · S *(người dùng làm, mình hướng dẫn)*
  - `%UserProfile%\.wslconfig`: `[wsl2]` `memory=26GB`, `swap=8GB`, `processors=14` → `wsl --shutdown` → mở lại Docker Desktop.
  - DoD: `docker info` báo ~26 GB.

- [x] **M0.2 Khởi tạo repo** · S
  - `.gitattributes` (`* text=auto eol=lf`; `*.ps1`, `*.bat` giữ CRLF) — bắt buộc vì `core.autocrlf=true`.
  - Thư mục: `infra/{compose,images,config}`, `ingestion/{sources,schemas,lib}`, `quality/`, `orchestration/dags/`, `streaming/`, `notebooks/`, `common/`, `tests/{unit,integration,fixtures}`, `docs/{adr,runbook}`.
  - `.gitignore`, `.env.example` (giá trị giả), `pyproject.toml` (Python 3.11, ruff, pytest), `.pre-commit-config.yaml` (ruff, yamllint, detect-secrets).
  - DoD: `pre-commit run --all-files` pass; không có CRLF trong `*.sh`.
  - ✅ 03/12: ruff, yamllint, detect-secrets đạt (chạy trực tiếp — repo chưa có commit nên pre-commit chưa có file để quét); không có CRLF.

- [x] **M0.3 Khung Compose — một lệnh `docker compose up -d`** · S · Dep: M0.2
  - `compose.yaml` ở thư mục gốc, `include` `infra/compose/{storage,catalog,compute,orchestration,streaming,bi}.yml`; `.env` ở thư mục gốc; network `lakehouse-net` (subnet cố định); cổng bind `127.0.0.1`.
  - Service MVP không gắn profile; profile `test` cho container `tests`/`e2e`.
  - Quy ước service khởi tạo chạy một lần (`depends_on: service_completed_successfully`, script idempotent).
  - DoD: `docker compose config` hợp lệ; `docker compose up -d` trên máy sạch dựng được toàn bộ stack đã có (tăng dần theo từng bước M1–M5).
  - ✅ 03/12: `compose.yaml` include `storage.yml`, `catalog.yml`, `test.yml`; subnet `172.30.0.0/16`; `down` → `up` chạy lại init không lỗi.

- [x] **M0.4 ADR** · S
  - `0001-mvp-stack.md` (thành phần MVP, license, những gì hoãn), `0002-seaweedfs.md` (thay MinIO), `0003-polaris.md`, `0004-spark-connect.md`, `0005-bronze-conventions.md`, `0006-streaming-spark.md` (Spark Structured Streaming thay Kafka Connect cho MVP).
  - DoD: 6 ADR ngắn gọn được review.

- [x] **M0.5 Danh mục nguồn & điều khoản** · S
  - `docs/data-sources.md` (URL, license, định dạng, kích thước, số dòng kỳ vọng); `docs/compliance.md` (NCHS cấm tái định danh/liên kết; ghi nguồn WHO/WB/PhysioNet).
  - Đọc thủ công điều khoản NCHS/UNICEF (trang chặn truy cập tự động).
  - DoD: đủ nguồn lõi MVP.
  - ✅ 03/12: `docs/data-sources.md` (tổng quan) + `docs/compliance.md`. Tài liệu chi tiết từng nguồn `docs/sources/<source>.md` hoàn thiện cùng pipeline ở M3.4/M4.

---

## M1 — Storage + Catalog

- [x] **M1.1 PostgreSQL 17** · S · Dep: M0.3
  - Init script: DB + user riêng cho `polaris`, `airflow`, `superset`. Named volume.
  - DoD: healthy; dữ liệu còn sau restart.
  - ✅ 03/12: DB `polaris` (schema `polaris`), `airflow`, `superset`; dữ liệu còn sau `down`/`up`.

- [x] **M1.2 SeaweedFS 4.56** · M · Dep: M0.3
  - `weed server -s3` (master + volume + filer + S3); named volume; `s3.json` với access key riêng: `polaris`, `spark`, `trino`, `ingestion` (quyền theo bucket).
  - Job init tạo bucket: `raw-files`, `staging`, `warehouse`, `spark-checkpoints`.
  - ❓ **Smoke test S3** (script Python boto3 + AWS CLI chạy trong container): put/get, multipart file > 5 GB, `ListObjectsV2` phân trang, `DeleteObjects`, path-style, key bị từ chối ngoài bucket được phép.
  - DoD: toàn bộ smoke test pass. Nếu fail không khắc phục được → dừng, đánh giá Garage/Ceph RGW (ADR).
  - ✅ 03/12: `tests/integration/test_m1_storage.py` pass, gồm multipart 5,25 GB (82×64 MB, SHA-256 khớp, 6,5 phút). ⚠️ RAM SeaweedFS chạm trần 512 MiB khi upload lớn (không OOM, chủ yếu page cache) — theo dõi ở M4, có thể nâng 1g.

- [x] **M1.3 Apache Polaris 1.9.1** · M · Dep: M1.1, M1.2
  - `polaris-admin-tool bootstrap` (service một lần) → `polaris` (relational-jdbc PostgreSQL, S3 key riêng).
  - Script bootstrap catalog `lakehouse`: `storageType=S3`, `endpoint=http://seaweedfs:8333`, `pathStyleAccess=true`, `stsUnavailable=true`; namespace `bronze`, `silver`, `gold`; principal `spark`, `trino` + role.
  - DoD: lấy token, liệt kê namespace thành công; script chạy lại không lỗi (idempotent).
  - ✅ 03/12: catalog `lakehouse`, namespace `bronze/silver/gold`, tạo/drop bảng v2 qua REST (`test_m1_catalog.py`). Principal riêng `spark`/`trino` **hoãn**: MVP dùng root principal (ADR 0003). `DROP ... PURGE` giữ tắt (mặc định an toàn).

---

## M2 — Compute + Query

- [x] **M2.1 Image Spark** · M · Dep: M0.2
  - `infra/images/spark/Dockerfile`: `apache/spark:4.1.4-scala2.13-java17-ubuntu` + Python 3.11 (`PYSPARK_PYTHON`), JAR tải sẵn: `iceberg-spark-runtime-4.1_2.13:1.12.0`, `iceberg-aws-bundle:1.12.0`, `hadoop-aws:3.4.2` (+ SDK tương ứng), `spark-sql-kafka-0-10_2.13:4.1.4`; Python libs: `wfdb`, `great-expectations`.
  - DoD: image build được; `python3 --version` = 3.11 trên driver và worker.
  - ✅ 03/12: build từ `python:3.11-slim` + JDK 17 và `/opt/spark` copy từ image chính thức (image chính thức **không có Python**). JAR kiểm SHA-1. Phát hiện: `s3a` cần thêm `s3-transfer-manager` + `apache-client` của AWS SDK **2.54.17** (= bản SDK trong `iceberg-aws-bundle` 1.12.0). GX chưa cài (để M3).

- [x] **M2.2 Spark + Spark Connect** · M · Dep: M2.1, M1.3
  - **1 container `spark`** (ADR 0007): Spark Connect :15002, `local[4]`, driver 2 GB, trần 3 GB; `spark-defaults.conf`: catalog `lakehouse` → Polaris REST (OAuth2 client credentials), S3FileIO + endpoint SeaweedFS.
  - ❓ Smoke test qua Spark Connect: tạo/ghi/đọc/xoá bảng; `ALTER TABLE ... CREATE BRANCH`; `CALL lakehouse.system.rewrite_data_files` và `expire_snapshots`; `mapInPandas`.
  - DoD: smoke test pass (hoặc ghi rõ thao tác nào phải chạy bằng `spark-submit`).
  - ✅ 03/12: `tests/integration/test_m2_compute.py` pass qua Spark Connect: bảng v2, `CREATE BRANCH` + `fast_forward`, `rewrite_data_files`, `rewrite_manifests`, `expire_snapshots`, `mapInPandas`, đọc/ghi `s3a://`. **Không cần `spark-submit`.** RAM lúc rảnh ~1,3 GB.

- [x] **M2.3 Trino 484** · S · Dep: M1.3
  - Catalog `lakehouse` (REST + OAuth2 Polaris, `vended-credentials-enabled=false`, `fs.native-s3.enabled=true`, path-style; `-Xmx1G`). MVP: **không bật xác thực**, chỉ bind `127.0.0.1`.
  - DoD: Trino đọc bảng do Spark tạo; tạo bảng từ Trino và Spark đọc lại được.
  - ✅ 03/12: cả hai chiều pass. RAM lúc rảnh ~0,95 GB.

---

## M3 — Orchestration + khung ingestion

- [x] ~~**M3.1 Image ingestion**~~ — **gộp vào image `airflow`** (ADR 0007: chỉ build image dịch vụ, luồng dữ liệu là code). Image `airflow` có `7zip` 25.01 (Deflate64). `confluent-kafka`, `wfdb` thêm khi làm M4.6/M5.
  - DoD còn lại: `7z x` giải nén file Deflate64 — kiểm ở M4.2 với zip NCHS thật.

- [x] **M3.2 Airflow 3.4.0** · M · Dep: M1.1, M2.2, M3.1
  - Image `apache/airflow:3.4.0` (Python 3.11) + `pyspark-client==4.1.4`, provider `trino`, `great-expectations`, thư viện `common/` + `ingestion/`.
  - Compose dựa trên bản chính thức, đổi sang **LocalExecutor** (bỏ Redis/Celery/flower); api-server, scheduler, dag-processor, triggerer.
  - DoD: DAG `smoke_test` (Airflow 3 SDK) gọi Spark Connect + Trino thành công.
  - ✅ 03/12: `airflow standalone` 1 container (ADR 0007), LocalExecutor, metadata PostgreSQL, UI `127.0.0.1:8088` không đăng nhập (MVP). DAG `unicef_bronze` gọi Spark Connect + Trino thành công (thay cho DAG smoke riêng). RAM rảnh 1,1 GB / đỉnh 1,6 GB, trần 2 GB.

- [x] **M3.3 Thư viện `common/` + khung ingestion** · M · Dep: M3.1
  - `config.py`, `s3.py`, `download.py` (retry/backoff, resume, SHA-256), `spark.py` (session Spark Connect), `iceberg.py` (create-if-not-exists, overwrite partition, cột kỹ thuật), `ingestion_log.py`, `dq.py` (GX: số dòng, schema, không trùng, checksum).
  - Cấu hình nguồn YAML (`ingestion/sources/<source>.yaml`) → DAG sinh từ template.
  - DoD: unit test pass.
  - ✅ 03/12: `common/{config,s3,download,spark,iceberg,ingestion_log}.py`, `ingestion/framework.py` (raw + manifest SHA-256 idempotent, load, log), `quality/bronze_dq.py` (GX qua Trino + check Python). Cấu hình nguồn bằng **module Python** (`ingestion/sources/<source>.py`) thay YAML — đơn giản hơn cho MVP; YAML chỉ dùng cho layout fixed-width NCHS (M4.1). Unit test: `docker compose --profile test run --rm tests` (7 pass).

- [x] **M3.4 Nguồn đầu tiên: UNICEF SDMX** · S · Dep: M3.2, M3.3
  - `NT_BW_LBW` (CSV, ~6.573 dòng, `labels=both`) + snapshot DSD/codelist. `NT_BW_UNW` không có dữ liệu → bỏ.
  - Bảng `bronze.unicef__nutrition_observations`, `bronze.unicef__codelists`.
  - DoD: đạt "Bronze xong"; giá trị Việt Nam khớp data.unicef.org; chạy lại không trùng.
  - ✅ 03/12: 6.573 dòng = file gốc; chạy lại cùng version vẫn 6.573; 8 check DQ đạt; VNM 2000 = 9,9095%, 2020 = 6,3112%; tài liệu `docs/sources/unicef.md`. `bronze.unicef__codelists` **không cần**: `labels=both` đã kèm nhãn trong từng dòng. ⚠️ Đối chiếu tay với data.unicef.org chưa làm (trang chặn truy cập tự động) — nhờ bạn kiểm 1 giá trị.

---

## M4 — Nạp Bronze các nguồn lõi

- [x] **M4.1 NCHS Natality — layout YAML** · L · Dep: M3.3
  - `ingestion/schemas/nchs_natality/<year>.yaml` (tên, vị trí, độ dài, mô tả) cho 2016–2025: sinh khung từ NBER `.dct` 2016–2024 (**không commit file `.dct`** — GPL), đối chiếu User Guide PDF; 2025 viết từ PDF.
  - Kiểm tra tự động: các trường không chồng lấn, không vượt cột 1345; vị trí then chốt (`MAGER` 75–76, `OEGest_Comb` 499–500, `OEGest_R3` 503, `DBWT` 504–507).
  - DoD: 10 file YAML được review.
  - ✅ 03/12: generator `ingestion/tools/nchs_layout.py` (vị trí = hợp các `.dct` NBER; trường có mặt theo User Guide từng năm; sửa lỗi tài liệu `MRACE6` dài 1, `F_MM_ PLAC`; 7 cờ mới 2025 từ User Guide). Mô tả: tự trích từ User Guide + `descriptions.yaml` đối chiếu tay (126 trường, ưu tiên khi trích tự động lệch cột). 236–242 trường/năm, không trường nào thiếu mô tả. Unit test `tests/unit/test_nchs_natality.py` (chồng lấn, vị trí then chốt, thay đổi theo năm). Kiểm trên dữ liệu thật bằng DQ `uncovered_positions_blank` ở M4.2.

- [x] **M4.2 NCHS Natality — pipeline** · L · Dep: M4.1, M2.2
  - Tải `Nat{YYYY}us.zip` + `Nat{YYYY}ps.zip` (tên file khai báo từng năm vì hoa/thường không thống nhất) → `raw-files/nchs_natality/<year>/` + SHA-256.
  - `7z` giải nén (Deflate64) → `staging/` → `spark-submit` đọc text, kiểm `length == 1345`, cắt cột theo YAML, giữ chuỗi → `bronze.nchs__natality_us` / `__natality_territories` (partition `data_year`, overwrite partition) → xoá staging.
  - `version` = tên file `.txt` trong zip (NCHS có phát hành lại).
  - Chạy năm 2025 trước, sau đó backfill **2020–2024** từng năm (phạm vi chốt 03/12/2026; layout 2016–2019 vẫn giữ để nạp thêm khi cần).
  - DoD: số dòng khớp guide từng năm 2020–2025 (2020: 3.619.826 … 2025: 3.619.990; territories 23.484 … 22.372); không OOM.
  - ✅ 03/12: 2025 xong (US 3.619.990, lãnh thổ 22.372; toàn bộ DQ đạt; PTB 10,41 % khớp CDC). Thiết kế thực tế: raw `raw-files/nchs/<dataset>/<version>/`, giải nén `7z e -so` stream thẳng lên `staging/` (không cần đĩa tạm), Spark Connect (không `spark-submit`). DQ phát hiện 2 vị trí không có trong User Guide 2025 (451, 513) → thêm `UNDOC_451`, `UNDOC_513`. SeaweedFS 512m bị OOM khi ghi → nâng 1g + `GOMEMLIMIT`. Chạy lại 2025: không tải lại zip, không nhân bản dòng. Backfill 2020–2024 đang chạy.
  - ✅ 03/12: backfill 2020–2024 xong. 12 file (6 năm × US/lãnh thổ) khớp User Guide, DQ đạt. PTB US: 2020 10,09 %, 2021 10,48 %, 2022 10,38 %, 2024 10,40 %. Ngoại lệ duy nhất: lãnh thổ 2021 có 23.458 dòng (guide 23.448; lệch ở số ca cư trú nước ngoài `RESTATUS=4`: 58 so với 48). Đã kiểm chứng, ghi `KNOWN_ROW_DIFFS`, tài liệu `docs/sources/nchs_natality.md` mục 4. Load lớn xếp hàng qua pool `spark_heavy`.

- [x] **M4.3 NCHS Linked Birth/Infant Death** · M · Dep: M4.2
  - `2024PE2023CO.zip` (432 MB, deflate) → 4 bảng: `bronze.nchs__linked_den_2024` (3.638.436), `__linked_den_2023` (3.605.081), `__linked_num_2024` (19.836), `__linked_num_2023` (19.947); layout YAML từ `24PE23CO_linkedUG.pdf`.
  - DoD: số dòng khớp guide.
  - ✅ 03/12: zip có 8 file (US + lãnh thổ PR/Guam), nên thiết kế lại thành 4 bảng `nchs__linked_{den,num}_{us,territories}` partition `data_year`. Layout sinh từ guide (`ingestion/tools/nchs_linked_layout.py`, 284 trường; sửa lỗi guide, thêm `EXTRA_FIELDS` 1330–1345 và `UNDOC_1643`). File stream thẳng từ zip lên S3 (`ingestion/fixedwidth.py`). Cả 8 file khớp số dòng guide; cohort 2023 có 19.772 dòng `CO_SEQNUM` (khớp guide); PTB US 2024 = 10,4008 % (trùng Natality); DQ đạt toàn bộ. Tài liệu `docs/sources/nchs_linked.md`.

- [x] **M4.4 WHO GHO** · S · Dep: M3.3
  - Endpoint cấu hình được (mặc định `ghoapi.azureedge.net`); `LBW_PREVALENCE` (4.368), `PRETERMBIRTH_RATE` (1.408), `PRETERMBIRTH_NUMBER` (1.408) + indicator catalog + dimension COUNTRY. JSON thô lưu raw.
  - DoD: số dòng khớp response; có dữ liệu Việt Nam.
  - ✅ 03/12: `ingestion/sources/who_gho.py` + `ingestion/jsonapi.py` (JSON giữ nguyên chữ số, `parse_float=str`; nhiều file → một lần ghi partition). 3 bảng `who_gho__observations` (4.368 + 1.408 + 1.408), `__countries` (234), `__indicators` (3.095); VN 2020: LBW 6,3 %, PTB 8,59 %. DAG `who_gho_bronze` `@monthly`; DQ đạt toàn bộ; chạy lại không nhân bản. Tài liệu `docs/sources/who_gho.md`.

- [x] **M4.5 World Bank WDI** · S · Dep: M3.3
  - Danh sách indicator YAML; `per_page=20000`; retry/backoff cho 5xx; fail nguyên batch nếu thiếu trang; metadata country/indicator.
  - DoD: số dòng khớp `total`.
  - ✅ 03/12: 22 chỉ số trong `ingestion/schemas/worldbank_wdi_indicators.yaml` (mã kiểm trên API; bỏ `SH.STA.BRTW.ZS` trùng UNICEF). 3 bảng `worldbank__wdi_observations` (386.232 = 22 × 17.556), `__countries` (296), `__indicators` (22). Mỗi lời gọi phải gọn 1 trang, sai thì fail cả batch. DQ 94/94 đạt. Tài liệu `docs/sources/worldbank.md`.

- [x] **M4.6 PhysioNet TPEHG** · S · Dep: M3.3
  - Tải zip từ `physionet.org` (245,5 MB), kiểm tra với `SHA256SUMS.txt`, lưu `.hea`/`.dat` vào raw; `bronze.physionet__tpehg_records` (trường header + đường dẫn file).
  - DoD: 300 bản ghi; 38 non / 262 đủ tháng.
  - ✅ 03/12: 606 file khớp `SHA256SUMS.txt`; `.hea`/`.dat` ở `raw-files/physionet/tpehgdb_files/1.0.1/`. `physionet__tpehg_records` 300 (38 non `Gestation < 37` / 262), `physionet__tpehg_signals` 3.600. DQ 11/11 đạt. Tài liệu `docs/sources/physionet_tpehg.md`.

- [x] **M4.7 Lịch nạp** · S · Dep: M4.2–M4.6
  - NCHS: thủ công/kiểm tra năm mới mỗi quý; API: hàng tháng; PhysioNet: một lần.
  - DoD: tất cả DAG chạy xanh trên môi trường sạch.
  - ✅ 03/12:
    - `unicef_bronze`, `who_gho_bronze`, `worldbank_bronze`: `@monthly`. Đổi từ "hàng tuần" vì mỗi lần chạy ghi một partition `_source_version` mới (bản chụp đầy đủ), mà nguồn chỉ cập nhật vài lần/năm; chạy hàng tuần nhân 4 dung lượng mà không có dữ liệu mới.
    - `physionet_tpehg_bronze`: `@once`.
    - `nchs_natality_bronze`: không lịch, trigger theo `data_year`.
    - `nchs_natality_release_check` (`@quarterly`): chỉ HEAD, không tải. Fail + cảnh báo khi một năm đã nạp bị CDC phát hành lại, hoặc khi năm kế tiếp xuất hiện. Chạy thử 03/12: không có gì cần làm, 2026 chưa phát hành.
    - Phần "môi trường sạch" kiểm trong e2e M7.

---

## M5 — Streaming (Kafka)

- [x] **M5.1 Kafka 4.3.2 (KRaft) + kafka-ui** · S · Dep: M0.3
  - Một node `broker,controller`, `CLUSTER_ID` riêng, heap 1 GB, RF=1; kafbat kafka-ui v1.5.1.
  - Topic `physionet.tpehg.signal` (key = record id, retention 7 ngày).
  - DoD: tạo topic, gửi/nhận thử thành công; xem được trên kafka-ui.
  - ✅ 03/12: `infra/compose/streaming.yml`: Kafka 4.3.2 KRaft (heap 512m, `mem_limit` 768m, RF=1), `kafka-init` tạo topic idempotent (3 partition, retention 7 ngày), kafka-ui `127.0.0.1:8089`.

- [x] **M5.2 signal-replayer** · M · Dep: M5.1, M4.6
  - Python (confluent-kafka): đọc WFDB TPEHG từ `raw-files`, gửi **JSON** (MVP; Avro + registry sau MVP), 1 message = cửa sổ 1 giây tất cả kênh, tốc độ phát cấu hình được (x1, x10, x100).
  - DoD: phát lại đủ 1 bản ghi, số mẫu nhận được khớp file gốc.
  - ✅ 03/12: `streaming/signal_replayer.py` chạy trên image `airflow` (không image riêng), key S3 chỉ đọc `raw-files`. Producer idempotent, 1 message = 1 giây × 12 kênh, giá trị ADC gốc. Phát lại 3 bản ghi ở tốc độ x10: 1.759 / 1.765 / 1.763 message, khớp `ceil(n_samples/20)`.

- [x] **M5.3 Spark Structured Streaming → Bronze** · M · Dep: M5.2, M2.2
  - `spark-submit` job: Kafka → `bronze.stream__tpehg_signal` (giữ nguyên payload JSON + key, partition, offset, timestamp Kafka + cột kỹ thuật); checkpoint `s3a://spark-checkpoints/`; trigger 1 phút.
  - DoD: dữ liệu xuất hiện trong bảng, truy vấn được bằng Trino; restart job không mất/không trùng (exactly-once theo checkpoint).
  - ✅ 03/12: thay `spark-submit` bằng Spark Connect `trigger(availableNow=True)`, Airflow gọi mỗi 15 phút (ADR 0007). `streaming/tpehg_signal_bronze.py` → `bronze.stream__tpehg_signal` (partition `event_date`). Lần chạy 1 nạp 5.287 dòng, không trùng; lần 2 nạp 0 dòng (exactly-once theo checkpoint). DQ đạt. Tài liệu `docs/sources/stream_tpehg_signal.md`.

---

## M6 — Khai thác → **chuyển Sau MVP** (ADR 0008, chủ dự án quyết định 03/12/2026)

> Phạm vi là lakehouse + Bronze; dashboard/khai thác thuộc Silver/Gold. Khai thác Bronze trong MVP qua Trino (CLI hoặc `127.0.0.1:8080`) và Spark Connect. Kế hoạch cũ giữ lại bên dưới để làm sau.

- [-] **M6.1 Superset 6.1.0** · S · Dep: M2.3, M1.1
  - Image tự build từ `apache/superset:6.1.0-py311` + `trino`, `psycopg2-binary`; kết nối Trino; dashboard "Data inventory" (số dòng theo nguồn/năm, lần nạp gần nhất, kết quả DQ từ `_ingestion_log`, `_dq_results`). Export dashboard vào repo.
  - DoD: dashboard hiển thị đúng sau khi nạp.

- [-] **M6.2 JupyterLab** · S · Dep: M2.2, M2.3
  - Image Python 3.11 + `pyspark-client==4.1.4`, `trino`, `pandas`, `wfdb`, `matplotlib`; notebook mẫu: truy vấn NCHS qua Trino, vẽ một bản ghi TPEHG, đọc bảng streaming.
  - DoD: notebook chạy từ đầu đến cuối trên stack sạch.

---

## M7 — Hoàn thiện MVP

- [x] **M7.1 Bảo trì Iceberg** · S · Dep: M4.7, M5.3
  - DAG hàng tuần: `rewrite_data_files` (quan trọng với bảng streaming), `expire_snapshots`, `remove_orphan_files`.
  - DoD: số file nhỏ của bảng streaming giảm.
  - ✅ 03/12: DAG `iceberg_maintenance` (Chủ nhật 03:00) chạy đủ 18 bảng. Gồm `rewrite_data_files` cho `stream__*`, `rewrite_manifests`, đếm snapshot hết hạn, `remove_orphan_files` (liệt kê qua `s3a://`). Xoá thật chỉ khi Variable `iceberg_maintenance_apply_deletes=true` (mặc định chỉ báo cáo). DoD "file nhỏ giảm" chưa kiểm được: bảng streaming mới có 1 file, compaction chạy đúng nhưng chưa có gì để gộp.

- [x] **M7.2 Test end-to-end** · M · Dep: M3.4, M5.3
  - `docker compose --profile test run --rm e2e`: dựng stack → nạp UNICEF → DQ → Trino query → phát lại 1 bản ghi TPEHG → kiểm tra bảng streaming.
  - DoD: pass bằng một lệnh.
  - ✅ 03/12: `tests/integration/` có 34 test pass: catalog, storage, compute; số dòng mọi bảng Bronze so với tài liệu nguồn (NCHS 2020–2025, Linked 8 file + cohort, TPEHG, API, giá trị VN); không còn DQ error; topic; quyền chỉ đọc của replayer; streaming exactly-once. Unit test 58 pass.

- [x] **M7.3 Đo tài nguyên & runbook** · S · Dep: M7.2
  - `docs/runbook/local-setup.md`, `docs/runbook/operations.md` (khởi động/dừng, thêm nguồn mới, xử lý lỗi thường gặp), `docs/runbook/resources.md` (RAM/đĩa đo thực tế).
  - DoD: người mới dựng được MVP trong < 2 giờ.
  - ✅ 03/12: `docs/runbook/local-setup.md`, `operations.md`, `data-access.md`, `resources.md` (RAM khi nạp ≈ 6,3 GiB, khi rảnh ≈ 7,3 GiB; dữ liệu ≈ 3,5 GB), tài liệu bàn giao `docs/handoff.md`, `docs/definitions.md`.

## M8 — Bàn giao dùng ngay (yêu cầu chủ dự án 04/12/2026, ADR 0009)

- [x] **M8.1 Một lệnh dựng + tự nạp Bronze** · M
  - `infra/scripts/gen_env.py` (sinh `.env`, chạy được bằng Docker); mọi DAG unpaused khi tạo; DAG `bronze_bootstrap` trigger NCHS còn thiếu; `signal-replayer` chờ file TPEHG.
  - DoD: clone sạch + volume trống → `up` tự nạp Bronze, không thao tác tay.
  - ✅ 04/12: chạy thử project `dftest` với volume trống. Stack healthy sau khoảng 3 phút. Bootstrap trigger đúng 7 run (Natality 2020–2025 + Linked). WHO, World Bank, UNICEF, TPEHG nạp xong và DQ đạt. Replayer chờ file rồi phát 5.287 message. NCHS 2020 lãnh thổ nạp và validate đạt (23.484 dòng). Trên máy đã đủ dữ liệu, bootstrap báo "none".
- [x] **M8.2 Hệ sinh thái Silver/Gold sẵn sàng** · S
  - dbt-core 1.12.8 + dbt-trino 1.12.0 trong image `airflow` (venv riêng); `transform/` mount sẵn; source Bronze cho dbt; Polaris `drop-with-purge` để Trino/dbt xoá/thay bảng.
  - DoD: `dbt build` tạo, merge và test được bảng `silver`/`gold`.
  - ✅ 04/12: model thử Silver (table) + Gold (incremental merge) chạy 2 lần đều đạt; Spark đọc được bảng do dbt tạo. Thêm e2e `test_transform_ready.py`. Unit 61, e2e 38 pass.

- [x] **M8.3 Snapshot chia sẻ trong nhóm + bảo trì 60 ngày** · S (ADR 0010)
  - `snapshot-export` / `snapshot-import` (profile `snapshot`): volume + `.env` → `./backups/*.tar` + SHA-256. Lệnh nhập từ chối ghi đè volume đã có dữ liệu.
  - Bảo trì xoá thật, giữ 60 ngày + 5 snapshot gần nhất. Biến được đặt bằng `airflow-init`.
  - ✅ 04/12: xuất 3,6 GB trong khoảng 10 phút. Nhập vào project sạch `dftest` trong khoảng 7 phút, e2e 38/38 đạt. Chạy nhập lần 2 bị từ chối đúng. Image `datafabric/toolbox:0.1.0` (không dùng) đã xoá.

---

## Sau MVP (bổ sung theo thứ tự ưu tiên)

| Ưu tiên | Hạng mục | Nội dung |
|---|---|---|
| 1 | Write–Audit–Publish | Nạp vào branch Iceberg → GX → `fast_forward` vào `main` (cần ❓ `CALL` qua Connect ở M2.2) |
| 2 | OpenMetadata 2.1.1 + OpenSearch 3.4.0 | Catalog, mô tả cột từ layout YAML, glossary PTB/LBW, lineage (OpenLineage từ Airflow, API cho Kafka → Iceberg) |
| 3 | Keycloak 26.8.2 + Caddy HTTPS | SSO cho Trino/Airflow/Superset/OpenMetadata/Grafana; cần sửa `hosts` và import CA (quyền admin) |
| 4 | Phân quyền 3 lớp + audit | Trino `rules.json` + group sync từ Keycloak; Polaris RBAC theo namespace; audit log → Loki |
| 5 | Monitoring | Prometheus, Grafana, Loki, Alloy, cAdvisor, JMX exporter; cảnh báo; dashboard độ tươi dữ liệu |
| 6 | Kafka Connect + Apicurio | Avro + schema registry; Iceberg sink (build từ mã nguồn); Debezium cho CDC |
| 7 | Spark History Server, Valkey | Tiện ích vận hành |
| 8 | Backup & khôi phục | `pg_dump`, mirror bucket, diễn tập khôi phục |
| 9 | Nguồn demo | CTU-CHB, UCI CTG, UCI Maternal Health Risk, Synthea |
| 10 | Nguồn đăng ký | MICS VN, DHS, MIMIC-III/PIC vào `restricted_*` (gửi đơn đăng ký sớm vì cần thời gian duyệt) |

---

## Backlog — ngoài phạm vi hiện tại

- **Silver:** `ref__*`, `birth_event` (`ga_method`, `bw_method`, `sample_weight`, `quality_flags`), `maternal_factor`, `infant_outcome`, `country_indicator`, `signal_record`.
- **Gold (dbt):** `dim_*`, `fact_birth_outcome` (`is_ptb`, `is_lbw`, `is_sga` theo INTERGROWTH-21st), các mart; ẩn ô số nhỏ.
- **Dashboard phân tích, ML**, dữ liệu bệnh viện Việt Nam.

---

## Rủi ro MVP

| Rủi ro | Kiểm ở | Dự phòng |
|---|---|---|
| SeaweedFS thiếu API S3 cho Iceberg/Trino | M1.2, M2.2–M2.3 | Tinh chỉnh cấu hình `s3.*`; cuối cùng: Garage/Ceph RGW (ADR) |
| `CALL` Iceberg qua Spark Connect | M2.2 | ✅ Đã kiểm chứng chạy được (03/12) |
| Layout NCHS sai | M4.1–M4.2 | Kiểm số dòng, độ dài dòng, phân bố trường với guide |
| Thiếu RAM khi backfill NCHS | M4.2 | Một năm/lần; pool Airflow `spark_heavy` (1 slot) cho mọi load lớn |
| World Bank 502, WHO đổi API | M4.4–M4.5 | Retry/backoff, endpoint cấu hình được |
| CPU laptop giới hạn nhiệt | M4.2 | Giới hạn core Spark, chạy backfill ngoài giờ |
