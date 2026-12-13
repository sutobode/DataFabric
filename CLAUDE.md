# CLAUDE.md — DataFabric Lakehouse (Sức khỏe Bà mẹ & Trẻ sơ sinh: PTB / LBW)

Hướng dẫn cho Claude Code khi làm việc trong repo này. Trả lời và viết tài liệu bằng **tiếng Việt**; tên biến, code, commit message bằng **tiếng Anh**.

**Bắt đầu mỗi phiên: đọc `PROGRESS.md`** (trạng thái hiện tại, việc đang chạy, bước tiếp theo) và cập nhật nó khi xong việc hoặc trước khi kết thúc phiên.

Tài liệu liên quan: `docs/README.md` (mục lục), `docs/handoff.md` (bàn giao), `TASKS.md` (kế hoạch MVP), `docs/implementation-analysis.md` (phân tích kỹ thuật trước triển khai), `docs/architecture.md` (sơ đồ), `docs/verification-report.md` (kiểm chứng nguồn dữ liệu).

## 1. Tổng quan dự án

Xây dựng **Lakehouse mã nguồn mở, chạy trên một máy bằng Docker Compose**, tích hợp dữ liệu về **sinh non (PTB)** và **nhẹ cân khi sinh (LBW)**.

**Phạm vi hiện tại:**
1. Dựng lakehouse chạy bằng **Docker Compose trên máy cá nhân** — làm **MVP trước** (mục 2.1), bổ sung các thành phần **Sau MVP** (mục 2.2) khi MVP chạy ổn.
2. **Nạp dữ liệu nguồn vào tầng Bronze.**

Silver, Gold, dashboard phân tích, mô hình ML **do thành viên khác trong nhóm làm** — là **giai đoạn sau** (Backlog trong `TASKS.md`). Không tự ý triển khai các phần Sau MVP hay Backlog khi chưa được yêu cầu; thiết kế MVP sao cho các phần đó dựng tiếp được mà không phải làm lại.

Định nghĩa (chi tiết trong `docs/definitions.md`):
- **PTB**: sinh < 37 tuần (cực non < 28, rất non 28–31, non trung bình 32–33, non muộn 34–36).
- **LBW**: < 2500 g (VLBW < 1500 g, ELBW < 1000 g).
- **SGA**: < bách phân vị 10 theo INTERGROWTH-21st (áp dụng 24–42 tuần).

Nguyên tắc bắt buộc:
- **100% mã nguồn mở (license OSI), không dùng dịch vụ cloud.** Mọi thành phần chạy trong container trên máy cá nhân. Không dùng sản phẩm thương mại hay license không phải OSI (đã loại: MinIO bản mới, Elasticsearch, Redis 7.4+, Soda Core 4.x, HashiCorp Vault, Confluent Schema Registry). Không dùng SaaS (GitHub Actions, S3 của AWS…). "S3" trong tài liệu là **giao thức** do SeaweedFS cung cấp nội bộ. Thành phần mới phải ghi rõ license.
- **Docker Compose trên một host** (máy 32 GB; MVP giáo dục chạy trong RAM mặc định của Docker Desktop ~15 GB). Runtime hiện tại là Docker Desktop có sẵn trên máy; file compose giữ chuẩn Compose Spec để chạy được trên Docker Engine (Moby) mà không sửa. Mọi service phải có `mem_limit`.
- **Mọi thứ là code**: hạ tầng, pipeline, schema, phân quyền đều được version hoá.
- **Tôn trọng điều khoản dữ liệu** (mục 6) — đây là ràng buộc pháp lý, không phải khuyến nghị.

## 2. Stack

Chi tiết tích hợp, cấu hình và rủi ro: `docs/implementation-analysis.md`. Version kiểm chứng 03/12/2026; xác minh lại khi viết Dockerfile/compose và cập nhật bảng nếu đổi.

### 2.1 MVP (làm trước)

| Lớp | Công nghệ | Version | License | Ghi chú |
|---|---|---|---|---|
| Object storage | SeaweedFS (`weed server -s3`) | 4.56 | Apache-2.0 | Thay MinIO (archived, không còn image, CVE chưa vá). Chỉ dùng API S3 chuẩn (path-style, static key, mỗi service một key). Bucket: `raw-files`, `staging`, `warehouse`, `spark-checkpoints` |
| Metadata DB | PostgreSQL | 17 | PostgreSQL | Mỗi service một database/user |
| Table format | Apache Iceberg | 1.12.0, **format v2** | Apache-2.0 | Không dùng v3 |
| Catalog | Apache Polaris (Iceberg REST) | 1.9.1 | Apache-2.0 | relational-jdbc trên PostgreSQL; `stsUnavailable=true`, không credential vending; principal riêng cho Spark/Trino |
| Xử lý batch + streaming | Spark **1 container** (`local[4]`) chạy **Spark Connect** + Structured Streaming (ADR 0007) | 4.1.4 | Apache-2.0 | Image tự build từ `python:3.11-slim` + JDK 17 và `/opt/spark` copy từ `apache/spark:4.1.4` (image chính thức không có Python); JAR tải sẵn: `iceberg-spark-runtime-4.1_2.13:1.12.0`, `iceberg-aws-bundle:1.12.0`, `hadoop-aws:3.4.2`, `spark-sql-kafka-0-10_2.13:4.1.4` (+ `kafka-clients` 3.9.1, `commons-pool2` 2.12.1), `s3-transfer-manager` + `apache-client` AWS SDK 2.54.17 (cho `s3a`, phải cùng bản SDK trong `iceberg-aws-bundle`). **Không dùng Spark 4.2/4.3** |
| Query engine | Trino | 484 | Apache-2.0 | `iceberg.catalog.type=rest` (OAuth2 tới Polaris), `fs.native-s3.enabled=true`, `vended-credentials-enabled=false`. MVP chưa bật xác thực, chỉ bind `127.0.0.1` |
| Orchestration | Apache Airflow (`standalone`, LocalExecutor) | 3.4.0 | Apache-2.0 | Image tự build từ `apache/airflow:3.4.0-python3.11` + `7zip` + `pyspark-client==4.1.4`, GX, `trino[sqlalchemy]` + **dbt-core 1.12.8 / dbt-trino 1.12.0** (venv `/opt/dbt-venv`, ADR 0009). **Dùng chung** cho task ingestion, service init, container test (ADR 0007) |
| Data quality | GX Core | 1.25.0 | Apache-2.0 | Chạy SQL qua **Trino** (table asset + `row_condition` theo `_source_version`; query asset không đọc được cột trên Trino). Checksum/header kiểm bằng Python |
| Streaming broker | Apache Kafka (KRaft, 1 node) + kafbat kafka-ui | 4.3.2 / v1.5.1 | Apache-2.0 | Topic `physionet.tpehg.signal`; message JSON |
| Streaming producer | `signal-replayer` (confluent-kafka 2.16.2, wfdb) | — | Apache-2.0 / MIT | Phát lại tín hiệu EHG TPEHG như monitor đầu giường |
| Ingestion | **Code** trong `ingestion/` chạy trên image `airflow` (gói `7zip` 25.01, LGPL, giải Deflate64) | — | OSI | Không có image ingestion riêng |
| Secret | File `.env` | — | — | **Được commit** (ADR 0011: secret ngẫu nhiên chỉ cho stack local, cổng bind `127.0.0.1`; khớp snapshot). Trước khi mở cổng/máy chủ dùng chung: sinh secret mới, bỏ `.env` khỏi Git. `detect-secrets` cho file khác; service chỉ đọc qua biến môi trường |

### 2.2 Sau MVP (thiết kế đích — chưa làm)

| Hạng mục | Công nghệ (license) |
|---|---|
| Write–Audit–Publish | Iceberg branch + GX + `fast_forward` |
| Metadata, lineage | OpenMetadata 2.1.1 + OpenSearch 3.4.0 (Apache-2.0); ingestion container riêng (Airflow 2.10) |
| Xác thực / HTTPS | Keycloak 26.8.2 + Caddy (Apache-2.0); TLS kết thúc ở Caddy; back-channel `http://keycloak:8080` |
| Phân quyền 3 lớp + audit | Trino file-based (+ group sync từ Keycloak), Polaris RBAC, key S3 theo service; audit → Loki |
| Monitoring | Prometheus (Apache-2.0), Grafana, Loki (AGPL), Alloy, cAdvisor, JMX exporter |
| Streaming mở rộng | Kafka Connect (Debezium 3.7.1) + Iceberg sink 1.12.0 (build từ mã nguồn) + Apicurio Registry 3.3.6, Avro |
| BI / notebook (ADR 0008) | Apache Superset 6.1.0 (image từ `6.1.0-py311` + `trino`, `psycopg2-binary`), JupyterLab 4.x (BSD; `pyspark-client`, `trino`, `wfdb`) |
| Tiện ích | Spark History Server, Valkey (BSD) |
| Vận hành | Backup/khôi phục, registry image nội bộ (CNCF Distribution) |

**Không thuộc phạm vi:** Apache Ranger, Kubernetes, dịch vụ cloud, MLflow, CI server (kiểm tra chất lượng code chạy local bằng `pre-commit` + container test), Makefile (dùng thẳng `docker compose`).

### Ngân sách RAM MVP (`mem_limit` là trần) — **MVP giáo dục, RAM tối thiểu** (ADR 0007)

| Nhóm | Service | mem_limit |
|---|---|---|
| storage + catalog | seaweedfs · postgres · polaris | 1g (`GOMEMLIMIT` 768MiB; 512m bị OOM khi ghi NCHS) · 0,5g · 0,75g |
| compute | spark (Spark Connect, `local[4]`, driver 2g) | 3g |
| query | trino (`-Xmx1G`) | 1,5g |
| orchestration | airflow (`standalone`, 1 container) | 2g |
| streaming | kafka (heap 512m) · kafka-ui · signal-replayer | 0,75g · 0,375g · 0,25g |
| **Tổng trần** | | **≈ 10 GB** — chạy được với Docker Desktop mặc định (~15 GB), không cần `.wslconfig` |
| bi (Sau MVP, profile `bi`, không bật mặc định) | superset (gunicorn 1 worker, không Redis) · superset-init (một lần) | 1g · 0,25g — dashboard M6, `docs/viz/m6-report.md` |

Nguyên tắc: **ít RAM nhất có thể** (mục đích giáo dục). Khi nạp NCHS mà thiếu RAM: `docker compose stop kafka-ui signal-replayer`. Muốn tăng tốc thì nâng `mem_limit`/driver memory của Spark trước.

## 3. Kiến trúc dữ liệu — Medallion

- **Bronze** (`bronze.<source>__<table>`) — *phạm vi hiện tại*: dữ liệu thô, giữ nguyên tên cột và **giá trị mã gốc** của nguồn (fixed-width: cắt cột theo layout YAML, giá trị dạng chuỗi; không ép kiểu, không làm sạch, không lọc) + cột kỹ thuật `_source`, `_source_file`, `_ingested_at`, `_batch_id`. File gốc lưu nguyên vẹn ở bucket `raw-files/<source>/<version>/` kèm SHA-256. Mỗi lần nạp ghi `bronze._ingestion_log`; kết quả DQ ghi `bronze._dq_results`. Tiêu chí "Bronze xong" cho một nguồn: xem đầu `TASKS.md`. Mỗi nguồn **bắt buộc** có tài liệu `docs/sources/<source>.md` (theo `_template.md`) đủ để nhóm Silver làm việc độc lập.
- **Silver** (`silver.<entity>`) — *giai đoạn sau*: mô hình chung đa nguồn — `birth_event`, `maternal_factor`, `infant_outcome`, `country_indicator`, `signal_record`, `ref__*`.
- **Gold** (`gold.<fact|dim|mart|ml>_<name>`) — *giai đoạn sau*: `fact_birth_outcome`, `dim_*`, `mart_*`, `ml_features_*`.
- Dữ liệu hạn chế (DHS, MICS, MIMIC, DASH…) nằm trong namespace riêng theo dự án đã duyệt: `restricted_<source>_<project>`.

(Giai đoạn sau) `silver.birth_event` luôn có: `ga_method` (obstetric_estimate / lmp / unknown), `bw_method` (measured / card / recall / unknown), `sample_weight`, `strata`, `cluster` (cho khảo sát), `quality_flags`. **Không gộp chỉ số từ các phương pháp đo khác nhau** mà không ghi rõ.

## 4. Nguồn dữ liệu (tóm tắt — chi tiết trong `docs/data-sources.md`)

| Nhóm | Nguồn | Vai trò |
|---|---|---|
| Lõi | **CDC NCHS Natality 2016–2025** (fixed-width, ~3,6 triệu dòng/năm, không có địa lý) | Nguồn chính cá thể có tuổi thai (`OEGest_Comb`, `OEGest_R3`) + cân nặng |
| Lõi | NCHS Linked Birth/Infant Death (2024 period / 2023 cohort, 1 zip) | Kết cục tử vong sơ sinh |
| Lõi | WHO GHO API: `LBW_PREVALENCE`, `PRETERMBIRTH_RATE` (+ `_NUMBER`) | Chỉ số quốc gia (gồm Việt Nam). Endpoint OData cũ sắp ngừng → endpoint phải cấu hình được |
| Lõi | UNICEF SDMX: `UNICEF,NUTRITION,1.0` / `NT_BW_LBW` (`NT_BW_UNW` không có dữ liệu — bỏ) | LBW quốc gia (không có PTB) |
| Lõi | World Bank WDI | Chỉ số kinh tế–xã hội (LBW của WB trùng UNICEF, dừng 2020) |
| Lõi | PhysioNet TPEHG (300 bản ghi, 38 non / 262 đủ tháng, ODC-By) | Tín hiệu EHG dự đoán PTB |
| Tuỳ chọn | PhysioNet CTU-CHB (chỉ ≥ 36 tuần), UCI CTG/Maternal Health Risk (không có kết cục PTB/LBW), Synthea (không có tuổi thai/cân nặng) | **Không** dùng làm nguồn PTB/LBW; chỉ để demo/test pipeline |
| Mở rộng | DHS Việt Nam 2002, MICS VN (2013–14: MN22/MN22A; 2020–21: MN34/MN34A), MIMIC-III (7.870 trẻ sơ sinh), PIC, NICHD DASH | Cần đăng ký; không có tuổi thai ở DHS/MICS |
| Loại | CDC PRAMS | Ngừng nhận yêu cầu dữ liệu |

## 5. Quy ước code

### Docker Compose
- **Một lệnh duy nhất từ thư mục gốc: `docker compose up -d`** dựng toàn bộ stack MVP. Không dùng Makefile hay script bọc ngoài.
- `compose.yaml` ở **thư mục gốc repo** (`include` các file con) + `.env` ở thư mục gốc (Compose tự đọc). File con trong `infra/compose/`: MVP `storage.yml`, `catalog.yml`, `compute.yml`, `orchestration.yml`, `streaming.yml`, `test.yml` (profile `test`), `snapshot.yml` (profile `snapshot`, ADR 0010); Sau MVP thêm `bi.yml`, `governance.yml`, `security.yml`, `monitoring.yml`.
- Service MVP **không gắn profile** (để `up` bật hết). Chỉ dùng profile cho thứ không chạy thường trực: `test` (container chạy test), `snapshot` (xuất/nhập dữ liệu), sau này là các nhóm Sau MVP.
- Image tự build khai báo bằng `build:` → `up` tự build lần đầu; `up -d --build` sau khi sửa Dockerfile.
- Khởi tạo (tạo bucket, bootstrap Polaris, tạo catalog/namespace/principal, tạo topic Kafka) là **service chạy một lần** (`restart: "no"`), service khác chờ bằng `depends_on: condition: service_completed_successfully`. Script khởi tạo phải idempotent (chạy lại `up` không lỗi).
- Chỉ dùng tính năng chuẩn Compose Spec (chạy được trên Docker Desktop và Docker Engine). File shell mount vào container phải là LF (`.gitattributes`).
- **Pin version** mọi image (không `latest`); version đặt trong `.env`.
- Mỗi service: `healthcheck`, `restart: unless-stopped`, `mem_limit`, `depends_on: condition: service_healthy`.
- Named volume cho dữ liệu bền vững; network nội bộ `lakehouse-net`; chỉ expose cổng UI/API cần thiết, bind `127.0.0.1`.
- Chỉ build image cho **dịch vụ** (`infra/images/<service>/Dockerfile`: hiện `spark`, `airflow`). **Luồng dữ liệu là code** mount vào container, không tạo image theo pipeline. File cấu hình mount: `infra/config/<service>/`; script khởi tạo: `infra/scripts/`.

### Python / PySpark
- Python 3.11+, `ruff` (lint + format), type hint đầy đủ, `pytest`.
- Mọi job (batch, kể cả NCHS, và streaming `availableNow`) chạy qua **Spark Connect** (`SparkSession.builder.remote(...)`) — tránh API không hỗ trợ trên Connect (`sparkContext`, RDD). Tín hiệu WFDB xử lý bằng `mapInPandas`.
- Không hardcode endpoint/credential/bucket — đọc qua `common/config.py`.
- Job **idempotent**: tham số `--run-date`/`--data-year`, ghi bằng `MERGE INTO` hoặc overwrite theo partition.
- Không `collect()` / `toPandas()` trên dữ liệu lớn. NCHS xử lý **từng năm một**.

### SQL / dbt
- `snake_case`, keyword viết hoa, `sqlfluff` dialect `trino`.
- Mọi model có `schema.yml` (mô tả + test `not_null`, `unique` cho khoá). Incremental khai báo `unique_key` và strategy `merge`.

### Iceberg
- Format v2. Partition theo cách truy vấn thực tế (NCHS: `data_year`); tránh cột cardinality cao.
- Bảo trì định kỳ: `rewrite_data_files`, `rewrite_manifests`, `expire_snapshots`, `remove_orphan_files`.
- Schema evolution tương thích ngược; đổi tên/xoá cột cần ADR.

### Airflow 3
- Import từ `airflow.sdk`; dùng `schedule`, `logical_date`, Assets; **không** truy cập metadata DB trong task; SLA đã bị bỏ (dùng Deadline Alerts / callback).
- Một DAG một file; `catchup`, `max_active_runs` khai báo rõ; retry + callback cảnh báo.
- Task chỉ gọi Spark Connect / dbt / script — không nhúng logic xử lý dữ liệu trong DAG.

## 6. Dữ liệu nhạy cảm, pháp lý, điều khoản nguồn

- **Pháp lý Việt Nam (khi có dữ liệu trong nước):** Luật Bảo vệ dữ liệu cá nhân **91/2025/QH15** + **Nghị định 356/2025/NĐ-CP** (hiệu lực 01/01/2026, thay Nghị định 13/2023); Nghị định **102/2025/NĐ-CP** (dữ liệu y tế); Luật Khám bệnh, chữa bệnh **15/2023/QH15** (hồ sơ bệnh án). Dữ liệu sức khỏe là dữ liệu cá nhân nhạy cảm.
- **NCHS:** cấm mọi nỗ lực tái định danh và liên kết với dữ liệu định danh cá nhân.
- **DHS, IHME, NICHD DASH:** cấm phân phối lại; chỉ dùng cho dự án đã đăng ký → namespace `restricted_*`, chỉ user được duyệt truy cập, không đưa lên dashboard dùng chung.
- **PhysioNet (ODC-By), UCI (CC BY 4.0):** ghi nguồn khi sử dụng/công bố.
- **Dashboard / mart công bố:** ẩn ô có số đếm nhỏ (< 10, cấu hình được).
- **Không bao giờ** commit credential khác ngoài `.env` của stack local (ADR 0011), keytab, chứng chỉ, hay dữ liệu tải về (`data/`, `*.parquet`, `*.zip`). Dùng `.env.example` với giá trị giả. Test chỉ dùng dữ liệu giả nhỏ trong `tests/fixtures/`.

## 7. Kiểm thử & chất lượng

- Unit test cho parser/ingestion (pytest, fixture nhỏ trong `tests/fixtures/`).
- Integration test chạy trên stack Compose (`docker compose --profile test run --rm e2e`).
- DQ Bronze (GX): checksum, số dòng khớp tài liệu nguồn, schema khớp layout, không trùng, độ tươi; mức `error` dừng DAG. Bronze **không sửa dữ liệu** — chỉ cảnh báo về nội dung.
- Đối chiếu với tài liệu nguồn: ví dụ NCHS 2025 = 3.619.990 bản ghi US; dòng thực tế dài 1345 ký tự + CRLF (guide ghi 1330, phần dư là khoảng trắng); zip US nén Deflate64 (giải nén bằng `7z`).
- Trước khi báo "xong": chạy lint + test liên quan, báo cáo kết quả thật.

## 8. Lệnh thường dùng

> Toàn bộ là lệnh Docker chuẩn, chạy từ thư mục gốc repo.

```bash
docker compose up -d                          # bật toàn bộ (lần đầu tự build image)
docker compose up -d --build                  # build lại sau khi sửa Dockerfile
docker compose up -d seaweedfs polaris        # chỉ bật một số service (khi phát triển)
docker compose ps                             # trạng thái + health
docker compose logs -f trino                  # log một service
docker compose stop kafka-ui signal-replayer  # tạm dừng để nhường RAM
docker compose down                           # tắt, GIỮ dữ liệu
docker compose down -v                        # tắt và XOÁ SẠCH dữ liệu — chỉ khi được xác nhận
docker stats                                  # RAM/CPU từng container
docker compose --profile test run --rm tests  # unit test
docker compose --profile test run --rm e2e    # test end-to-end
pre-commit run --all-files                    # lint
```

## 9. Cách Claude làm việc trong repo

- Thay đổi kiến trúc (đổi catalog, storage, engine, partition) → viết ADR trong `docs/adr/` trước khi code.
- Thêm service mới → kiểm tra license (OSI, không cloud), đặt `mem_limit`, cập nhật bảng RAM (mục 2). Thành phần Sau MVP chỉ làm khi được yêu cầu.
- Chỉ commit khi được yêu cầu. Commit message tiếng Anh, **không** thêm `Co-Authored-By: Claude` hay bất kỳ dòng ghi công AI nào (kể cả mô tả PR).
- Không xoá bucket/bảng/snapshot/volume khi chưa được xác nhận.
- Khi chưa rõ yêu cầu nghiệp vụ hay điều khoản dữ liệu, hỏi lại thay vì tự giả định.
- Khi dẫn version, mã chỉ số, tên biến nguồn: kiểm tra tài liệu gốc thay vì dựa vào trí nhớ.
