# Phân tích trước triển khai — DataFabric Lakehouse (PTB / LBW)

> **Tài liệu lịch sử.** Phân tích viết *trước* khi triển khai. Nhiều phương án ở đây đã thay đổi khi dựng thật, ví dụ Spark 1 container, Superset/Jupyter chuyển Sau MVP, NCHS chỉ nạp 2020–2025, có thêm dbt và snapshot. **Hiện trạng:** `docs/architecture.md`, `CLAUDE.md`, `docs/adr/`.

> Ngày: 03/12/2026. Phạm vi: **toàn bộ thành phần lakehouse + nạp dữ liệu vào Bronze**.
> Nguồn: kiểm tra máy thực tế + 3 lượt kiểm chứng tài liệu gốc (tích hợp nền tảng, lớp streaming, chi tiết nguồn dữ liệu).
> Ký hiệu: ✅ OK · ⚠️ rủi ro đã có cách xử lý · ⛔ chặn (đã xử lý bằng quyết định) · ❓ chưa kiểm chứng — phải kiểm bằng smoke test khi triển khai.

---

## Cập nhật 03/12/2026 — Phạm vi MVP & rà soát license (ưu tiên hơn các mục bên dưới khi mâu thuẫn)

**Quyết định của người dùng:** chạy toàn bộ bằng Docker Compose trên máy cá nhân; 100% mã nguồn mở, không cloud; bỏ qua những gì không quan trọng cho MVP.

| | Thành phần |
|---|---|
| **MVP** | SeaweedFS, PostgreSQL, Polaris, Iceberg, Spark (master/worker/Connect + Structured Streaming), Trino (chưa bật xác thực, bind `127.0.0.1`), Airflow 3.4 + GX, Kafka KRaft + kafka-ui + signal-replayer (JSON), Superset, JupyterLab |
| **Sau MVP** | Write–Audit–Publish, OpenMetadata + OpenSearch, Keycloak + Caddy HTTPS, phân quyền 3 lớp + audit, Prometheus/Grafana/Loki, Kafka Connect + Iceberg sink + Apicurio (Avro), Spark History, Valkey, backup tự động, nguồn demo & nguồn đăng ký. **Đã loại hẳn (03/12):** MLflow, CI tự host |

Hệ quả:
- **Streaming MVP dùng Spark Structured Streaming** (Kafka → Bronze) thay Kafka Connect → không phải build Iceberg sink, không cần schema registry (rủi ro 9, mục 9 chuyển sang Sau MVP).
- **RAM MVP ≈ 23 GB trần** (ước dùng thực tế 14–18 GB) → vừa WSL 26 GB; quyết định RAM ở mục 10 coi như xong (phương án A).
- **Truy cập qua `localhost`** → MVP không cần sửa `hosts`, HTTPS hay quyền admin (quyết định 2 ở mục 10 hoãn sang Sau MVP).
- **Thứ tự triển khai** theo lát cắt dọc (mục 7), đánh số lại M0–M7 trong `TASKS.md`.

**Rà soát license / cloud:**

| Hạng mục | Trạng thái | Xử lý |
|---|---|---|
| Toàn bộ thành phần lakehouse | ✅ OSI: Apache-2.0 (SeaweedFS, Polaris, Iceberg, Spark, Trino, Airflow, GX, Kafka, kafbat, Superset, OpenMetadata, OpenSearch, Keycloak, Caddy, Prometheus, Alloy, cAdvisor, Debezium, Apicurio), PostgreSQL License, BSD (Valkey, Jupyter), AGPLv3 (Grafana, Loki), MIT (wfdb), LGPL (p7zip) | — |
| Đã loại vì không OSI | MinIO bản mới, Elasticsearch, Redis 7.4+, Soda Core 4.x, HashiCorp Vault, Confluent Schema Registry | — |
| "S3", thư viện `aws` | Là **giao thức** do SeaweedFS cung cấp nội bộ; AWS SDK là client Apache-2.0; `region=us-east-1` chỉ là tham số cú pháp | Không kết nối AWS |
| CI | GitHub Actions là SaaS | Không dùng CI server: `pre-commit` + container test (`docker compose --profile test run --rm ...`) chạy local |
| Tải PhysioNet | Link zip trỏ sang AWS S3 | Tải trực tiếp từ `physionet.org` |
| Kéo image | Docker Hub / Quay / GHCR (chỉ lúc tải) | Sau MVP: registry nội bộ (CNCF Distribution) để chạy offline |
| Runtime container | Docker Desktop có sẵn trên máy (không phải mã nguồn mở) | Dùng cho MVP theo yêu cầu người dùng; compose giữ chuẩn Compose Spec để chuyển sang Docker Engine (Moby, Apache-2.0) trong WSL2 mà không sửa file |
| Nguồn dữ liệu (CDC, WHO, UNICEF, WB, PhysioNet) | Là dữ liệu công khai tải về, không phải giải pháp chạy trên cloud | Lưu trữ hoàn toàn trên máy |

---

## 0. Tóm tắt

| # | Phát hiện | Mức | Xử lý |
|---|---|---|---|
| 1 | Image MinIO không còn tải được; bản cuối có CVE chưa vá (CVE-2026-41145, CVSS 8,8) | ⛔ | **Đổi sang SeaweedFS 4.56** (đã chốt) |
| 2 | Docker hiện chỉ có ~15,4 GiB RAM (chưa có `.wslconfig`) | ⛔ | Tạo `.wslconfig` (bước 0) |
| 3 | `git core.autocrlf=true` → script shell mount vào container bị CRLF | ⚠️ | `.gitattributes` ép LF |
| 4 | Image Spark chính thức dùng Python 3.10 | ⚠️ | Tự build Python 3.11; Jupyter/Airflow cùng 3.11 |
| 5 | Elasticsearch, Redis 7.4+ không phải license OSI | ⚠️ | OpenSearch 3.4.0, Valkey |
| 6 | Trino không lấy group từ token Keycloak | ⚠️ | Group provider `file`, sinh từ Keycloak bằng script |
| 7 | Superset image chính thức thiếu driver Trino, authlib, psycopg2 | ⚠️ | Tự build image |
| 8 | OpenMetadata ingestion chạy Airflow 2.10 riêng | ⚠️ | Container riêng, không gộp Airflow 3.4 |
| 9 | Iceberg Kafka Connect sink không có bản đóng gói sẵn | ⚠️ | Build từ mã nguồn Iceberg 1.12.0 trong Dockerfile |
| 10 | NCHS zip US nén **Deflate64** — `zipfile`/`java.util.zip` không đọc được | ⚠️ | Giải nén bằng `7z` trong container ingestion |
| 11 | NCHS dòng thực tế dài **1345** ký tự + CRLF (guide ghi 1330; 1331–1345 là khoảng trắng) | ⚠️ | Kiểm tra `length == 1345`, cắt cột theo layout |
| 12 | UNICEF `NT_BW_UNW` **không có dữ liệu** | ⚠️ | Bỏ; chỉ nạp `NT_BW_LBW` (cân nhắc `NT_BW_WEI`) |
| 13 | World Bank API trả 502 liên tục khi kiểm tra | ⚠️ | Retry/backoff, task fail thay vì ghi một phần |
| 14 | WHO: endpoint thay thế (xmart) đang ở trạng thái **DRAFT**, số dòng lệch | ⚠️ | Dùng `ghoapi` làm chính, endpoint cấu hình được |
| 15 | Tổng `mem_limit` sau khi thêm Kafka + Alloy ≈ 34 GB > WSL 26 GB (mức dùng thực tế ước 20–26 GB) | ⚠️ | Xem mục 8 — **cần bạn chọn** |
| 16 | OpenMetadata không tự vẽ lineage topic Kafka → Iceberg | ⚠️ | Thêm lineage qua API |

Không còn điểm chặn nào chưa có cách xử lý.

---

## 1. Môi trường máy

| Hạng mục | Thực tế | Hành động |
|---|---|---|
| RAM | 31,6 GB | WSL `memory=26GB` (mục 8) |
| CPU | i7-1270P (4P + 8E, 16 luồng, laptop — giới hạn công suất/nhiệt) | Spark worker 4–6 core; không chạy backfill NCHS song song nhiều năm |
| Ổ C: | Trống 695 GB | Đủ (cần ~200 GB) |
| Docker Desktop | 29.6.1, Compose v5.1.4 | Bật WSL2 backend; khởi động trước khi chạy |
| WSL | Ubuntu + docker-desktop, **chưa có `.wslconfig`** | Tạo file (bước 0) |
| `vm.max_map_count` | 262144 (đo trong VM Docker) | Đủ cho OpenSearch |
| Git | `core.autocrlf=true` | `.gitattributes`: `* text=auto eol=lf` (trừ `*.ps1`, `*.bat`) |
| Repo | `C:\Users\X1\Project\DataFabric` (NTFS) | **Giữ ở C:** — chỉ bind-mount file cấu hình nhỏ (read-only); mọi dữ liệu dùng **named volume** trong WSL |
| Python host | 3.13 | Chỉ dùng cho công cụ phụ; pipeline chạy trong container Python 3.11 |
| Make | GNU Make 3.81 | Không dùng — vận hành bằng lệnh `docker compose` chuẩn (quyết định 03/12) |

**Bước 0 — việc người dùng phải làm thủ công (cần quyền admin):**
1. `%UserProfile%\.wslconfig`: `[wsl2]` `memory=26GB` `swap=8GB` `processors=14` → `wsl --shutdown` → kiểm tra `docker info`.
2. File `C:\Windows\System32\drivers\etc\hosts`: thêm `127.0.0.1` cho các hostname `*.lakehouse.local` (keycloak, trino, airflow, superset, openmetadata, grafana, jupyter, kafka-ui, s3, polaris, spark).
3. Import CA gốc của Caddy vào Windows Trusted Root để trình duyệt tin HTTPS nội bộ.

---

## 2. Kiến trúc chốt (phiên bản đã kiểm chứng)

| Lớp | Thành phần | Version | Image / ghi chú |
|---|---|---|---|
| Object storage | SeaweedFS (master + volume + filer + S3) | 4.56 | `chrislusf/seaweedfs:4.56`, Apache-2.0 |
| Metadata DB | PostgreSQL | 17 | DB riêng: polaris, airflow, superset, keycloak, openmetadata, apicurio |
| Table format | Apache Iceberg (v2) | 1.12.0 | Trino 484 cũng đóng gói Iceberg 1.12.0 |
| Catalog | Apache Polaris | 1.9.1 | `apache/polaris:1.9.1` + `apache/polaris-admin-tool:1.9.1` (bootstrap) |
| Batch | Spark standalone + Connect + History | 4.1.4 | Tự build từ `apache/spark:4.1.4-scala2.13-java17-ubuntu` + Python 3.11 |
| Streaming broker | Apache Kafka (KRaft, 1 node) | 4.3.2 | `apache/kafka:4.3.2` (cùng dòng với Debezium) |
| Streaming connect | Kafka Connect (Debezium) + Iceberg sink | 3.7.1.Final + 1.12.0 | Tự build: `quay.io/debezium/connect:3.7.1.Final` + sink build từ tag `apache-iceberg-1.12.0` |
| Schema registry | Apicurio Registry | 3.3.6 | `apicurio/apicurio-registry:3.3.6`, lưu trên PostgreSQL, API tương thích Confluent `/apis/ccompat/v7` |
| Kafka UI | kafbat kafka-ui | v1.5.1 | `ghcr.io/kafbat/kafka-ui:v1.5.1` |
| Query | Trino | 484 | `trinodb/trino:484` |
| Transform | dbt-core + dbt-trino | 1.12.x / 1.12.0 | Trong image Airflow (venv riêng) |
| Orchestration | Airflow (LocalExecutor) | 3.4.0 | Tự build `apache/airflow:3.4.0` (Python 3.11) |
| Data quality | GX Core | 1.25.x | Trong image Airflow/Spark |
| Metadata | OpenMetadata + OpenSearch | 2.1.1 + 3.4.0 | Ingestion container riêng (Airflow 2.10.5) |
| Xác thực | Keycloak + Caddy | 26.8.2 | TLS kết thúc ở Caddy, CA nội bộ |
| BI | Superset + Valkey | 6.1.0 | Tự build từ `apache/superset:6.1.0-py311` |
| Notebook | JupyterLab | 4.x | Tự build Python 3.11 |
| Monitoring | Prometheus, Grafana, Loki, Alloy, cAdvisor, JMX exporter 1.7.0 | pin tag | |
| Client libs | `pyspark-client==4.1.4`, `confluent-kafka==2.16.2`, `wfdb` 5.x, `pyreadstat` 1.3.8, `inflate64` | | Python 3.11 thống nhất |

**Image tự build** (`infra/images/`): `spark`, `airflow`, `superset`, `jupyter`, `kafka-connect`, `ingestion` (Python 3.11 + 7z + wfdb + pyreadstat + confluent-kafka).

---

## 3. Phân tích tích hợp từng thành phần

### 3.1 SeaweedFS
- Chạy `weed server -s3` (một container gồm master, volume, filer, S3 gateway) — đủ cho một host; tách service khi cần.
- Danh tính S3 (`s3.json`): mỗi service một access key với quyền theo bucket (lớp phân quyền S3): `polaris`, `spark`, `trino` (đọc/ghi `warehouse`), `ingestion` (ghi `raw-files`, `staging`), `spark-history`, `backup`.
- Bucket: `raw-files`, `staging`, `warehouse`, `spark-logs`, `spark-checkpoints`, `backups`.
- ❓ Cần smoke test: multipart upload lớn (> 5 GB file NCHS giải nén), `ListObjectsV2` phân trang, `DeleteObjects` (dùng cho `remove_orphan_files`), path-style, checksum header của AWS SDK v2 (Trino/Iceberg).
- ❓ Audit log của S3 gateway và lifecycle/TTL: chưa kiểm chứng → **dọn `staging` bằng task Airflow** (xác định, không phụ thuộc tính năng lifecycle); audit lấy từ log truy cập S3 gửi về Loki nếu có, nếu không ghi nhận là hạn chế.

### 3.2 Polaris
- Persistence `relational-jdbc` trên PostgreSQL; service một lần `polaris-admin-tool bootstrap` trước khi server khởi động (`service_completed_successfully`).
- Catalog `lakehouse`: `storageType=S3`, `endpoint=http://seaweedfs:8333`, `pathStyleAccess=true`, `stsUnavailable=true`; **không** bật `SKIP_CREDENTIAL_SUBSCOPING_INDIRECTION` (lỗi bỏ qua endpoint — issue #3640). Polaris server cần S3 key riêng để ghi metadata.
- RBAC (lớp phân quyền catalog): principal riêng cho Spark, Trino, Kafka Connect; principal role → catalog role (`bronze_writer`, `reader`, `restricted_<project>_reader`) theo namespace.
- Client không gửi header `X-Iceberg-Access-Delegation`; tự cấu hình S3 key.

### 3.3 Spark
- Một image dùng cho master, worker, connect, history; Python 3.11, `PYSPARK_PYTHON=python3.11`.
- Gói: `iceberg-spark-runtime-4.1_2.13:1.12.0`, `iceberg-aws-bundle:1.12.0`, `hadoop-aws:3.4.2` (cho `s3a://` — event log, checkpoint, đọc staging), `spark-sql-kafka-0-10_2.13:4.1.4`. **Tải sẵn vào image** (không dùng `--packages` lúc chạy).
- Spark Connect: `start-connect-server.sh --master spark://spark-master:7077`; Airflow/Jupyter dùng `pyspark-client==4.1.4`.
- Job NCHS (nặng) chạy `spark-submit` vào cluster; job nhẹ qua Connect.
- ❓ `CALL lakehouse.system.*` (bảo trì, `fast_forward` cho WAP) qua Spark Connect — phải chứng minh bằng integration test; dự phòng: chạy qua `spark-submit`.

### 3.4 Trino
- Catalog `lakehouse`: `iceberg.catalog.type=rest`, `iceberg.rest-catalog.security=OAUTH2` (client credentials Polaris), `vended-credentials-enabled=false`, `fs.s3.enabled=true`, `s3.path-style-access=true`.
- Xác thực: `http-server.authentication.type=OAUTH2,PASSWORD`; người dùng đăng nhập Keycloak; service account (Superset, dbt, Airflow, OpenMetadata) dùng password file **hoặc** OAuth2 client credentials (Trino 484 hỗ trợ cho JDBC/CLI).
- TLS kết thúc ở Caddy + `http-server.process-forwarded=true`. **Client nội bộ phải đi qua Caddy** (`https://trino.lakehouse.local`, tin CA nội bộ) — gọi thẳng `http://trino:8080` sẽ bị từ chối xác thực mật khẩu.
- Group: `group-provider.name=file` + `group.txt` sinh từ Keycloak (script `governance/scripts/sync_trino_groups.py`, chạy định kỳ bằng Airflow); `principal-field=preferred_username`.
- Audit: event listener ghi log truy vấn ra file JSON → Alloy → Loki.
- Superset dùng impersonation → cần rule `impersonation` trong `rules.json`.

### 3.5 Airflow 3.4
- Dựa trên compose chính thức, bỏ Celery/Redis/flower; LocalExecutor; api-server, scheduler, dag-processor, triggerer.
- Keycloak auth manager (`apache-airflow-providers-keycloak` 0.13.0) + `airflow keycloak-auth-manager create-all`.
- OpenLineage → OpenMetadata: endpoint `api/v1/openlineage/lineage`, JWT bot của OM, chỉ sự kiện COMPLETE; bảng đích phải được ingest vào OM trước.
- Chuẩn DAG Airflow 3 (`airflow.sdk`, `logical_date`, Assets).

### 3.6 OpenMetadata
- Compose PostgreSQL chính thức + OpenSearch 3.4.0 (heap 1 GB). Ingestion container riêng (Airflow 2.10.5, DB riêng).
- Kết nối: Trino (Basic auth qua Caddy, CA nội bộ), dbt (artifact trên S3 — `endPointURL` SeaweedFS), Airflow (OpenLineage), Superset, Kafka (registry qua `/apis/ccompat/v7` — ❓ chưa kiểm chứng với Apicurio).
- Lineage topic Kafka → bảng Iceberg: thêm bằng API (task Airflow sau khi tạo connector).

### 3.7 Keycloak + Caddy
- Keycloak: `start --http-enabled=true`, `KC_PROXY_HEADERS=xforwarded`, `KC_HOSTNAME=https://keycloak.lakehouse.local`, `KC_HOSTNAME_BACKCHANNEL_DYNAMIC=true`, `KC_PROXY_TRUSTED_ADDRESSES=<subnet lakehouse-net>`.
- **Back-channel OIDC qua `http://keycloak:8080` nội bộ** → phần lớn service không cần tin CA. Front-channel (trình duyệt) qua Caddy HTTPS.
- Caddy: `tls internal`; network alias `*.lakehouse.local` cho chính Caddy để container phân giải được; CA gốc chia sẻ qua volume read-only cho service bắt buộc gọi HTTPS (Python: `REQUESTS_CA_BUNDLE`; Java: truststore).
- Realm `lakehouse` cấu hình bằng file import (version hoá), không bấm tay.

### 3.8 Superset, Jupyter
- Superset tự build (`trino`, `authlib`, `psycopg2-binary`), Valkey cache, `AUTH_OAUTH` + `AUTH_ROLES_MAPPING`.
- Jupyter Python 3.11 (pyspark-client, trino, wfdb, pandas, great-expectations); truy cập qua Caddy (auth proxy hoặc token).

### 3.9 Lớp streaming (Kafka)
- Kafka 4.3.2 KRaft 1 node (`broker,controller`), `CLUSTER_ID` riêng, heap 1 GB, replication factor 1 cho topic hệ thống, JMX exporter.
- Kafka Connect (image Debezium 3.7.1 + Iceberg sink 1.12.0 tự build — ghi SHA-256 của zip). Converter Avro qua Apicurio.
- Iceberg sink → Polaris: `iceberg.catalog.type=rest`, `credential`, `scope=PRINCIPAL_ROLE:ALL`, S3FileIO + endpoint SeaweedFS; topic `control-iceberg` **1 partition**; `commit.interval-ms=60000`; auto-create bảng.
- ❓ Sink build với kafka-clients 3.9.2 chạy trên Connect 4.3.1 — cần integration test.
- **Kịch bản:** `signal-replayer` (Python, confluent-kafka) đọc WFDB TPEHG/CTU-CHB từ `raw-files`, gửi Avro (1 message = cửa sổ 1 giây, tất cả kênh, key = record id) vào topic `physionet.tpehg.signal`, tốc độ phát cấu hình được (x1, x10…). Sink ghi `bronze.stream__tpehg_signal`.
- **Một đường ghi cho mỗi topic:** Kafka Connect → Bronze. Spark Structured Streaming dành cho Silver (giai đoạn sau), chạy bằng `spark-submit`.

---

## 4. Mạng, truy cập, bảo mật

```
Trình duyệt ──HTTPS──► Caddy (*.lakehouse.local, CA nội bộ) ──HTTP nội bộ──► UI các service
Service ──HTTP nội bộ──► Polaris, SeaweedFS, Kafka, PostgreSQL, Keycloak (back-channel)
Service ──HTTPS qua Caddy──► Trino (bắt buộc vì xác thực mật khẩu/OAuth2)
```
- Một network `lakehouse-net` (subnet cố định để khai báo `KC_PROXY_TRUSTED_ADDRESSES`).
- Chỉ Caddy publish cổng 443 ra host; cổng debug khác bind `127.0.0.1` và tắt mặc định.
- **Phân quyền 3 lớp:** Trino (`rules.json` theo group) · Polaris (RBAC theo namespace) · S3 (access key theo service/bucket). Test tự động cho cả 3 lớp.
- **Audit:** Trino event listener, Keycloak events, log truy cập S3 (❓), Airflow audit log → Loki → dashboard Grafana.
- **Secret:** `.env` (không commit), `.env.example` giá trị giả, `detect-secrets`; mọi service đọc secret qua biến môi trường.

---

## 5. Thiết kế nạp Bronze theo nguồn

**Luồng chung (batch):** tải → `raw-files/<source>/<version>/` + SHA-256 → (giải nén ra `staging/`) → Spark ghi vào **branch Iceberg `audit_<batch_id>`** → GX kiểm tra trên branch → đạt: `fast_forward` vào `main`; lỗi: giữ branch để điều tra, dừng DAG → dọn `staging` → ghi `_ingestion_log`, `_dq_results`.

| Nguồn | Chi tiết đã kiểm chứng | Thiết kế |
|---|---|---|
| **NCHS Natality 2016–2025** | Mỗi năm: US (~222–248 MB zip, **Deflate64**, 1 file `.txt` ~4,9–5,3 GB) + Territories (deflate thường). Dòng 1345 ký tự + CRLF, ASCII. Tên file trong zip có ngày tạo/sửa (`c<date>.r<date>`) — NCHS có phát hành lại. Vị trí `MAGER` 75–76, `OEGest_Comb` 499–500, `OEGest_R3` 503, `DBWT` 504–507 giữ nguyên 2016–2025. NBER có `.dct` 2016–2024 (chưa có 2025); CSV NBER **không giữ mã gốc** | Tên file nguồn khai báo theo năm (chữ hoa/thường không thống nhất). `version` = tên file trong zip. Giải nén bằng `7z` → `staging/` → `spark.read.text` → `substring` theo `ingestion/schemas/nchs_natality/<year>.yaml` (sinh từ `.dct` NBER 2016–2024 làm khung, đối chiếu PDF; 2025 viết từ PDF) — **không commit file `.dct` (GPL)**, chỉ commit YAML vị trí. Toàn bộ trường, giá trị chuỗi. Bảng `bronze.nchs__natality_us`, `bronze.nchs__natality_territories`, partition `data_year`. Mỗi lần chỉ 1 năm |
| **NCHS Linked 2024PE/2023CO** | Zip 432 MB (deflate thường), 4 file: denominator 2024 (3.638.436 dòng, 1346), denominator cohort 2023 (3.605.081), numerator 2024 (19.836, 1743), numerator 2023 (19.947, 1743). File territories riêng `-PS.zip` | 4 bảng: `bronze.nchs__linked_den_2024`, `__linked_den_2023`, `__linked_num_2024`, `__linked_num_2023` (cột `period_or_cohort`), territories job riêng |
| **WHO GHO** | `ghoapi.azureedge.net` chạy, **không phân trang**; LBW_PREVALENCE 4368 dòng, PRETERMBIRTH_RATE 1408, PRETERMBIRTH_NUMBER 1408. `Value` là chuỗi định dạng — số ở `NumericValue/Low/High`. Nhiều loại địa lý (`SpatialDimType`). xmart = DRAFT, lệch số | Endpoint cấu hình được, mặc định ghoapi. Lưu JSON thô vào raw; Bronze giữ mọi trường. Bảng observations, indicator catalog, dimension values |
| **UNICEF SDMX** | Query CSV chạy, 6573 dòng `NT_BW_LBW`, không phân trang; key 8 chiều. `NT_BW_UNW` **không có dữ liệu**; có `NT_BW_WEI` | Nạp `NT_BW_LBW` (+ `NT_BW_WEI` sau khi đọc định nghĩa). Lưu snapshot DSD/codelist mỗi lần chạy |
| **World Bank WDI** | `per_page=20000` chạy; **502 liên tục** lúc kiểm tra; metadata endpoint ổn; CC BY 4.0 | Retry + backoff mũ, fail nguyên batch nếu thiếu trang; cache metadata |
| **PhysioNet TPEHG / CTU-CHB** | Zip 245,5 MB / 38,3 MB, có `SHA256SUMS.txt`, ODC-By | Tải zip, kiểm từng file với SHA256SUMS; Bronze = header `.hea` dạng bảng + đường dẫn; `.dat` ở raw; là nguồn cho streaming |
| **UCI, Synthea** | Như kiểm chứng trước | Tag `demo` |
| **DHS VN 2002 / MICS VN** | DHS: `.dta`, `.sav`, `.sas7bdat`, flat (file 0,5–2 MB). MICS: `.sav` (2013–14: bh 15.479, ch 3.346, hh 10.200…; 2020–21: hh 14.000, wm 11.294, bh 18.899…) | `pyreadstat`, mã gốc dạng chuỗi, bảng nhãn giá trị riêng; namespace `restricted_*` |
| **MIMIC-III / PIC** | Credentialed; chi tiết file ❓ | Làm khi có quyền |

**Dung lượng ước tính:** raw ~5 GB (zip) · staging tối đa ~5,5 GB (1 năm) · Bronze NCHS ~10–20 GB (Parquet chuỗi, nén zstd — ❓ đo thực tế) · OpenSearch, log, Kafka ~10–20 GB.

---

## 6. Write–Audit–Publish (WAP)

- Áp dụng cho **mọi job batch** vào Bronze: tạo branch `audit_<batch_id>` → ghi → GX đọc branch → `CALL system.fast_forward(table, 'main', branch)` → xoá branch.
- Người dùng Trino/Superset chỉ thấy `main` → dữ liệu lỗi không bao giờ lộ ra.
- Streaming (Kafka Connect sink) **không** dùng WAP: kiểm tra DQ định kỳ sau khi ghi, cảnh báo nếu lỗi.
- ❓ Phụ thuộc `CALL` qua Spark Connect (mục 3.3).

---

## 7. Thứ tự triển khai (lát cắt dọc, có điểm kiểm tra)

Không dựng hết 30 service rồi mới thử — mỗi bước phải qua điểm kiểm tra trước khi sang bước sau.

| Bước | Nội dung | Điểm kiểm tra (phải đạt) |
|---|---|---|
| 0 | `.wslconfig`, hosts, `.gitattributes`, khung repo, `compose.yaml` gốc, `.env.example` | `docker info` ~26 GB; `pre-commit` pass |
| 1 | PostgreSQL, SeaweedFS, Polaris | Smoke S3 (multipart > 5 GB, list, batch delete); tạo catalog/namespace; RBAC Polaris |
| 2 | Spark (image, master, worker, connect, history), Trino | Spark ghi/đọc/xoá Iceberg; `CALL` bảo trì + branch/fast_forward qua Connect; Trino đọc cùng bảng |
| 3 | Airflow + image ingestion | DAG smoke gọi Spark Connect + Trino |
| 4 | Khung ingestion + WAP + GX, nguồn đầu tiên **UNICEF** (nhỏ) | End-to-end: raw → branch → DQ → main → log |
| 5 | NCHS 1 năm (2025) → backfill 2016–2024 | Số dòng khớp guide từng năm; không OOM |
| 6 | WHO, World Bank, Linked, PhysioNet, UCI, Synthea | Mỗi nguồn đạt tiêu chí "Bronze xong" |
| 7 | Kafka, Apicurio, Kafka Connect (+ sink), kafka-ui, signal-replayer | Tín hiệu TPEHG xuất hiện trong `bronze.stream__tpehg_signal` |
| 8 | Caddy + hostname (chưa SSO), Superset, Jupyter | Truy cập mọi UI qua HTTPS; Superset/Jupyter đọc Bronze |
| 9 | OpenMetadata + OpenSearch + ingestion | Catalog + mô tả cột + lineage Bronze |
| 10 | Keycloak SSO, phân quyền 3 lớp, group sync | Test phân quyền tự động pass |
| 11 | Monitoring + audit log | Dashboard + cảnh báo + log truy vấn trong Loki |
| 12 | Bảo trì Iceberg, backup/khôi phục, runbook | Diễn tập khôi phục thành công |
| — | Nguồn đăng ký (DHS, MICS, MIMIC/PIC) | Khi được cấp quyền |

Ghi chú: hostname và Caddy dựng sớm (bước 8) nhưng **cấu hình service đã đặt sẵn URL qua `.env` từ bước 1** để không phải sửa lại khi bật SSO.

---

## 8. Ngân sách RAM (sau khi thêm Kafka)

| Nhóm | Thành phần | Trần |
|---|---|---|
| storage + catalog | SeaweedFS 0,5 · PostgreSQL 1 · Polaris 1 | 2,5 GB |
| compute | Spark master 0,5 · worker 6 · connect 2,5 · history 0,5 · Trino 4 | 13,5 GB |
| streaming | Kafka 1,5 · Connect 2 · Apicurio 0,5 · kafka-ui 0,5 · replayer 0,25 | 4,75 GB |
| orchestration | Airflow ×4 | 2,5 GB |
| bi | Superset 1 · Valkey 0,25 · Jupyter 1,5 | 2,75 GB |
| governance | OM server 2 · OpenSearch 1,5 · OM ingestion 1,5 | 5 GB |
| security | Keycloak 1 · Caddy 0,1 | 1,1 GB |
| monitoring | Prometheus 0,5 · Grafana 0,3 · Loki 0,3 · Alloy 0,2 · cAdvisor 0,2 | 1,5 GB |
| **Tổng trần** | | **≈ 34 GB** |

Mức dùng thực tế ước tính 20–26 GB khi bật tất cả (trần ≠ mức dùng; JVM idle thấp hơn heap tối đa). **Lựa chọn (cần bạn chốt):**
- **A (đề xuất):** WSL `memory=26GB`, `swap=8GB`; đo thực tế ở bước 5–7; khi backfill NCHS tạm dừng nhóm `ml`/`streaming`/`governance` (`docker compose stop <service...>`).
- B: WSL `memory=28GB` — Windows chỉ còn ~3,6 GB, dễ chậm máy khi mở trình duyệt/IDE.
- C: Giảm heap các JVM (Trino 3→2,5 GB, Connect 1→0,75 GB…) sau khi đo.

---

## 9. Rủi ro còn lại (cần smoke test khi triển khai)

| Rủi ro | Kiểm ở bước | Dự phòng |
|---|---|---|
| SeaweedFS thiếu API S3 mà Iceberg/Trino cần | 1–2 | Cấu hình `s3.*` của Trino (chunked encoding, expect-continue); cuối cùng: Garage hoặc Ceph RGW |
| `CALL` Iceberg (WAP, bảo trì) qua Spark Connect | 2 | Chạy qua `spark-submit` |
| Iceberg sink (kafka-clients 3.9.2) trên Connect 4.3.1 | 7 | Build sink với kafka-clients khớp; hoặc chuyển Bronze streaming sang Spark Structured Streaming |
| OpenMetadata với Apicurio ccompat | 9 | Ingest topic không kèm schema; mô tả schema thủ công |
| Tên property OAuth2 của Trino (`auth-url`, `token-url`, `jwks-url`) | 10 | Dùng OIDC discovery qua URL nội bộ |
| Thiếu RAM khi bật tất cả | 5–7 | Mục 8 |
| Layout NCHS từng năm sai sót | 5 | So số dòng, độ dài dòng, phân bố trường với guide; YAML review |
| WHO đổi API, World Bank 502 | 6 | Endpoint cấu hình được, retry, cảnh báo độ tươi |
| Điều khoản nguyên văn NCHS DUA, UNICEF, MICS chưa đọc được (403) | trước bước 5 | Đọc thủ công bằng trình duyệt, ghi vào `docs/compliance.md` |

---

## 10. Quyết định cần chốt

1. **RAM:** A (26 GB + đo + tạm dừng nhóm, đề xuất) / B (28 GB) / C (giảm heap).
2. **Bước 0 thủ công:** bạn có quyền admin để sửa file `hosts` và import CA của Caddy vào Windows không? (nếu không: dùng `localhost` với cổng riêng, bỏ HTTPS cho UI — Trino OAuth2 khi đó phải dùng `allow-insecure-over-http`, kém an toàn hơn).
3. **Thứ tự triển khai** theo mục 7 (lát cắt dọc) — đồng ý?
