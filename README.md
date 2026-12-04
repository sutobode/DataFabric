# DataFabric Lakehouse: Sức khỏe Bà mẹ & Trẻ sơ sinh (PTB / LBW)

Lakehouse **100% mã nguồn mở**, chạy bằng **Docker Compose trên một máy cá nhân**, không dùng dịch vụ cloud. Dự án tích hợp dữ liệu về **sinh non** (PTB, < 37 tuần) và **nhẹ cân khi sinh** (LBW, < 2500 g) từ CDC NCHS, WHO, UNICEF, World Bank và PhysioNet vào tầng **Bronze**, sẵn sàng để nhóm xây Silver, Gold, mô hình và dashboard.

| | |
|---|---|
| **Trạng thái** | MVP hoàn tất: 14 service, 18 bảng Bronze đã nạp và kiểm chứng (unit 63, e2e 38 test đạt) |
| **Dữ liệu** | 7 nguồn, ≈ 29,7 triệu dòng; NCHS 2020–2025 (21,8 triệu ca sinh) |
| **Tài nguyên** | Tổng `mem_limit` ≈ 10 GB, chạy với RAM mặc định của Docker Desktop; đĩa ≈ 40 GB |
| **Phạm vi repo** | Lakehouse + Bronze. Silver, Gold, mô hình, dashboard do các thành viên làm tiếp theo `docs/team-guide.md` |

## Kiến trúc

### Thành phần

```mermaid
flowchart TB
    subgraph SRC["Nguồn dữ liệu công khai"]
        direction LR
        NCHS["CDC NCHS<br/>Natality 2020–2025<br/>Linked Birth/Infant Death"]
        API["WHO GHO · UNICEF SDMX<br/>World Bank WDI"]
        PN["PhysioNet TPEHG<br/>tín hiệu EHG (WFDB)"]
    end

    subgraph HOST["Máy cá nhân · Docker Compose · mạng lakehouse-net"]
        direction TB
        subgraph ORCH["Điều phối"]
            AF["Airflow 3.4 · :8088<br/>code nạp ingestion/ · GX Core DQ · dbt"]
        end
        subgraph STREAM["Streaming"]
            direction LR
            RP["signal-replayer<br/>monitor giả lập"]
            KF["Kafka 4.3 KRaft<br/>physionet.tpehg.signal"]
            KUI["kafka-ui · :8089"]
        end
        subgraph COMPUTE["Xử lý và truy vấn"]
            direction LR
            SP["Spark 4.1.4 · Spark Connect<br/>:15002 · UI :4040<br/>batch + Structured Streaming"]
            TR["Trino 484 · :8080<br/>SQL engine"]
        end
        subgraph CAT["Catalog"]
            direction LR
            PO["Apache Polaris 1.9<br/>Iceberg REST · :8181"]
            PG[("PostgreSQL 17<br/>metadata Polaris, Airflow")]
        end
        subgraph STORE["SeaweedFS 4.56 · giao thức S3 nội bộ · :8333"]
            direction LR
            RAW[("raw-files<br/>file gốc + SHA-256")]
            STG[("staging<br/>file đã giải nén")]
            WH[("warehouse<br/>bảng Iceberg v2")]
            CK[("spark-checkpoints")]
        end
    end

    subgraph USE["Khai thác"]
        direction LR
        Q["DBeaver · Trino CLI<br/>Python"]
        ML["Model<br/>notebooks/ml"]
        BI["Visualization<br/>Superset (ADR 0008)"]
    end

    NCHS & API & PN -->|tải về| AF
    AF -->|lưu nguyên vẹn| RAW
    AF -->|giải nén NCHS| STG
    AF -->|Spark Connect: job nạp,<br/>dòng API và TPEHG| SP
    RAW -->|đọc .dat| RP --> KF
    KF --- KUI
    KF -->|availableNow, 15 phút| SP
    SP --> CK
    STG -->|đọc NCHS| SP
    SP -->|ghi bảng| WH
    TR <-->|đọc / ghi| WH
    SP & TR <-->|metadata bảng| PO
    PO --- PG
    AF --- PG
    AF -->|GX, dbt| TR
    TR --> Q & ML & BI

    classDef src fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef engine fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
    classDef store fill:#fff8e1,stroke:#f9a825,color:#5d4037
    classDef meta fill:#f3e5f5,stroke:#6a1b9a,color:#4a148c
    classDef use fill:#fafafa,stroke:#757575,color:#424242
    class NCHS,API,PN src
    class AF,RP,KF,KUI,SP,TR engine
    class RAW,STG,WH,CK store
    class PO,PG meta
    class Q,ML,BI use
```

### Luồng dữ liệu và các tầng

```mermaid
flowchart LR
    S["Nguồn"] --> R[("raw-files<br/>file gốc")]
    R --> B["bronze.*<br/>18 bảng · mã gốc<br/>ĐÃ NẠP"]
    R -.->|phát lại| K["Kafka"] -.-> B
    B -->|"dbt / PySpark"| SV["silver.*<br/>sạch · đúng kiểu<br/>đa nguồn"]
    SV -->|"dbt / PySpark"| GD["gold.*<br/>fact · dim · mart · ml"]
    GD --> M["Model"]
    GD --> V["Visualization"]

    classDef done fill:#d7ccc8,stroke:#6d4c41,color:#3e2723
    classDef next fill:#fafafa,stroke:#9e9e9e,color:#616161,stroke-dasharray: 5 5
    class R,B,K done
    class SV,GD,M,V next
```

| Luồng | Các bước |
|---|---|
| **Batch** (DAG Airflow) | Tải file/API → lưu nguyên vẹn vào `raw-files` kèm SHA-256 → NCHS: giải nén Deflate64 vào `staging`, Spark đọc và cắt cột theo layout; API, TPEHG: Airflow đọc file gốc, gửi dòng qua Spark Connect → Spark ghi bảng Iceberg `bronze.*` → GX Core kiểm tra qua Trino, ghi `bronze._dq_results`; lỗi mức `error` dừng DAG |
| **Streaming** | `signal-replayer` đọc tín hiệu EHG từ `raw-files`, phát vào Kafka như monitor đầu giường → cứ 15 phút Spark Structured Streaming (`availableNow`) ghi `bronze.stream__tpehg_signal`, exactly-once nhờ checkpoint |
| **Tầng sau** (nhóm làm tiếp) | `bronze` → `silver` → `gold` bằng dbt (trên Trino) hoặc PySpark (Spark Connect), DAG nối nhau bằng Airflow Asset. Model và Visualization đọc `gold.*` qua Trino |
| **Tự động** | Bảo trì Iceberg hằng tuần cho `bronze`, `silver`, `gold` (giữ lịch sử 60 ngày); kiểm tra năm NCHS mới hằng quý; WHO, UNICEF, World Bank nạp lại hằng tháng |

### Stack

| Thành phần | Version | License | `mem_limit` | Vai trò |
|---|---|---|---|---|
| SeaweedFS | 4.56 | Apache-2.0 | 1 GB | Lưu file trong Docker volume; giao thức S3 nội bộ, **không phải AWS** |
| PostgreSQL | 17 | PostgreSQL | 0,5 GB | Metadata của Polaris và Airflow |
| Apache Polaris | 1.9.1 | Apache-2.0 | 0,75 GB | Catalog Iceberg REST `lakehouse` |
| Apache Iceberg | 1.12.0 (format v2) | Apache-2.0 | — | Định dạng bảng: ACID, time travel, schema evolution |
| Apache Spark | 4.1.4 (`local[4]`, Spark Connect) | Apache-2.0 | 3 GB | Nạp batch, streaming, biến đổi nặng |
| Trino | 484 | Apache-2.0 | 1,5 GB | SQL engine cho truy vấn, dbt, GX, BI |
| Apache Airflow | 3.4.0 (standalone) | Apache-2.0 | 2 GB | Điều phối DAG; chứa code nạp, GX Core 1.25.0, dbt-core 1.12.8 + dbt-trino 1.12.0 |
| Apache Kafka + kafbat kafka-ui | 4.3.2 / v1.5.1 | Apache-2.0 | 0,75 + 0,375 GB | Streaming tín hiệu EHG |
| signal-replayer | (image Airflow) | Apache-2.0 / MIT | 0,25 GB | Phát lại tín hiệu TPEHG vào Kafka |

Ngoài ra có 5 service khởi tạo chạy một lần rồi tắt: `storage-init`, `polaris-bootstrap`, `polaris-init`, `airflow-init`, `kafka-init`. Chi tiết: `docs/architecture.md`, quyết định kiến trúc: `docs/adr/` (0001–0011).

## Bắt đầu nhanh

Cần **Docker Desktop** (hoặc Docker Engine + Compose v2) và **Git**; máy RAM ≥ 16 GB, đĩa trống ≥ 45 GB. Hướng dẫn từng bước, lệnh cho PowerShell / Git Bash / Linux, checklist và xử lý sự cố: **`docs/runbook/local-setup.md`**.

**Cách 1: có file snapshot từ nhóm (khuyên dùng, ≈ 25 phút có Bronze)**
```bash
git clone https://github.com/sutobode/DataFabric.git && cd DataFabric
# tạo thư mục backups/, chép 2 file nhận từ nhóm vào: <file>.tar và <file>.tar.sha256
docker compose --profile snapshot run --rm snapshot-import <file>.tar
docker compose up -d                              # lần đầu build 2 image, 10–15 phút
docker compose --profile test run --rm e2e        # kiểm tra: phải ra "38 passed"
```

**Cách 2: nạp từ đầu (stack ≈ 15 phút, Bronze tự nạp thêm ≈ 6–7 giờ)**
```bash
git clone https://github.com/sutobode/DataFabric.git && cd DataFabric
docker compose up -d
```
Sau `up` mọi thứ tự chạy (ADR 0009): các service khởi tạo bucket, catalog, namespace `bronze`/`silver`/`gold`, topic Kafka; WHO, World Bank, UNICEF, TPEHG và streaming nạp trong vài phút; DAG `bronze_bootstrap` nạp NCHS tuần tự ở chế độ nền.

`.env` đã có trong repo, khớp snapshot hiện hành (ADR 0011). Không cần cài thêm gì: dbt, Spark Connect, Trino đều sẵn sàng.

## Địa chỉ truy cập

Chỉ mở cho chính máy chạy lakehouse (`127.0.0.1`). MVP chưa bật xác thực. Đã mở thử từng giao diện ngày 04/12/2026.

| Dịch vụ | Địa chỉ | Đăng nhập | Dùng để |
|---|---|---|---|
| Airflow | http://127.0.0.1:8088 | Không cần | Xem, chạy DAG; lịch nạp, log, Assets |
| Trino (SQL) | `127.0.0.1:8080`, catalog `lakehouse` | User bất kỳ, không mật khẩu | DBeaver, Python, BI. CLI: `docker compose exec trino trino` |
| Trino Web UI | http://127.0.0.1:8080/ui/ | Gõ username bất kỳ | Theo dõi truy vấn đang chạy |
| Spark Connect | `sc://localhost:15002` | Không cần | PySpark (`pyspark-client==4.1.4`) |
| Spark UI | http://127.0.0.1:4040 | Không cần | Job Spark, Structured Streaming |
| kafka-ui | http://127.0.0.1:8089 | Không cần | Topic `physionet.tpehg.signal` và message |
| Polaris | http://127.0.0.1:8181 | OAuth2 (client trong `.env`) | Catalog Iceberg REST, không có giao diện web |
| SeaweedFS (S3) | http://127.0.0.1:8333 | Key S3 trong `.env` | File gốc; thường xem bằng `docker compose exec seaweedfs weed shell` |

Đổi cổng: sửa `*_HOST_PORT` trong `.env`. Service trong stack (ví dụ Superset) kết nối Trino nội bộ qua `trino:8080`. Truy vấn mẫu và quy ước khi đọc Bronze: `docs/runbook/data-access.md`.

## Dữ liệu trong Bronze

| Nguồn | Bảng `lakehouse.bronze.*` | Số dòng | Tài liệu |
|---|---|---:|---|
| CDC NCHS Natality 2020–2025 | `nchs__natality_us`, `nchs__natality_territories` | 21.829.290 · 137.428 | `docs/sources/nchs_natality.md` |
| NCHS Linked Birth/Infant Death (2024 period / 2023 cohort) | `nchs__linked_{den,num}_{us,territories}` | 7.325.182 | `docs/sources/nchs_linked.md` |
| WHO GHO (`LBW_PREVALENCE`, `PRETERMBIRTH_RATE`, `PRETERMBIRTH_NUMBER`) | `who_gho__observations`, `__countries`, `__indicators` | 14.368 quan sát (2 kỳ) | `docs/sources/who_gho.md` |
| UNICEF SDMX (`NT_BW_LBW`) | `unicef__nutrition_observations` | 13.146 (2 kỳ) | `docs/sources/unicef.md` |
| World Bank WDI (22 chỉ số) | `worldbank__wdi_observations`, `__countries`, `__indicators` | 386.232 quan sát | `docs/sources/worldbank.md` |
| PhysioNet TPEHG (300 bản ghi, 38 sinh non) | `physionet__tpehg_records`, `physionet__tpehg_signals` | 300 · 3.600 | `docs/sources/physionet_tpehg.md` |
| Streaming tín hiệu TPEHG | `stream__tpehg_signal` | tăng dần | `docs/sources/stream_tpehg_signal.md` |

- **Quy ước (ADR 0005):** cột nguồn là chuỗi giữ nguyên mã gốc; thêm cột kỹ thuật `_source`, `_source_file`, `_source_version`, `_ingested_at`, `_batch_id`. Bảng API giữ mọi kỳ nạp: luôn lọc `max(_source_version)`.
- **Nhật ký:** `bronze._ingestion_log` (mỗi lần nạp), `bronze._dq_results` (kết quả DQ).
- **Danh mục đầy đủ** (mọi cột đều có mô tả): `docs/bronze-catalog.md`.

## Tài liệu cho người mới

Nhận repo + file dữ liệu từ nhóm thì **đọc và làm theo thứ tự này** (mục lục đầy đủ: `docs/README.md`):

| Bước | Tài liệu | Để làm gì |
|---|---|---|
| 1 | `README.md` | Tổng quan, sơ đồ kiến trúc, địa chỉ truy cập |
| 2 | `docs/runbook/local-setup.md` mục 3A, 4 | **Cài đặt** từ repo + file snapshot nhận từ nhóm, kiểm tra cài thành công |
| 3 | `docs/architecture.md` mục 1–6 | **Lakehouse hoạt động ra sao**: các thành phần, dữ liệu được nạp vào Bronze thế nào (batch, streaming), các tầng |
| 4 | `docs/compliance.md` | Điều khoản dữ liệu, **bắt buộc trước khi dùng dữ liệu** |
| 5 | `docs/team-guide.md` | **Chuẩn làm việc** (đặt tên, công cụ, nối tầng, kiểm thử, Git) và hướng dẫn **theo vai trò**: Silver, Gold, Model, Visualization |
| 6 | `docs/handoff.md` mục 3–5, `docs/bronze-catalog.md`, `docs/sources/<nguồn>.md` | **Hiểu dữ liệu Bronze**: có gì, bẫy dữ liệu, từ điển cột, gợi ý ánh xạ Silver |
| 7 | `transform/README.md`, `docs/runbook/data-access.md` | **Dùng công cụ**: dbt / PySpark để xây Silver/Gold; Trino, DBeaver, Python, Spark để khai thác |

Tra cứu khi cần: `CLAUDE.md` (quy ước bắt buộc), `docs/adr/` (lý do các quyết định), `docs/runbook/operations.md` (vận hành, lỗi thường gặp), `docs/runbook/teamwork.md` (đồng bộ, khôi phục bảng), `docs/definitions.md`.

## Cấu trúc repo

| Thư mục | Nội dung |
|---|---|
| `compose.yaml`, `infra/compose/` | Docker Compose: storage, catalog, compute, orchestration, streaming; profile `test`, `snapshot` |
| `infra/images/` | Dockerfile của 2 image tự build: `spark`, `airflow` |
| `infra/config/`, `infra/scripts/` | Cấu hình mount và script khởi tạo, snapshot |
| `ingestion/` | Code nạp từng nguồn, layout fixed-width (YAML), sinh danh mục Bronze |
| `streaming/` | signal-replayer và job Kafka → Bronze |
| `orchestration/dags/` | DAG Airflow (mỗi file một DAG) |
| `quality/`, `common/` | DQ Bronze; cấu hình chung, Spark/Iceberg, bảo trì Iceberg |
| `transform/` | Silver/Gold: project dbt `transform/dbt/`, job PySpark `transform/jobs/` (đã mount vào Airflow) |
| `notebooks/` | Notebook của nhóm Model (`ml/`) và Visualization (`viz/`) |
| `tests/` | Unit test (fixture giả nhỏ), integration/e2e |
| `docs/` | Kiến trúc, ADR, nguồn dữ liệu, runbook, tuân thủ |

## Kiểm thử và chất lượng

```bash
docker compose --profile test run --rm tests   # unit test (63)
docker compose --profile test run --rm e2e     # e2e trên stack đang chạy (38): số dòng so với tài liệu nguồn, DQ, streaming, dbt
pre-commit run --all-files                     # ruff, sqlfluff, nbstripout, detect-secrets, yamllint
```

## Vận hành

```bash
docker compose up -d                           # bật (giữ nguyên dữ liệu)
docker compose down                            # tắt, GIỮ dữ liệu
docker compose stop kafka-ui signal-replayer   # nhường RAM khi máy chậm
docker compose ps                              # trạng thái, health
```
- ⚠️ `docker compose down -v` **xoá sạch dữ liệu**: chỉ dùng khi chắc chắn.
- Lịch DAG, nạp lại hoặc thêm năm NCHS, bảo trì Iceberg, lỗi thường gặp: `docs/runbook/operations.md`. Chia sẻ Bronze cho thành viên: `docs/runbook/snapshot.md`.
- Trạng thái công việc: `PROGRESS.md`. Kế hoạch: `TASKS.md`.

## Điều khoản dữ liệu

Đọc `docs/compliance.md` trước khi dùng dữ liệu.
- **NCHS:** cấm mọi nỗ lực tái định danh, cấm liên kết với dữ liệu định danh cá nhân.
- **Công bố (dashboard, mart):** chỉ số tổng hợp, ẩn ô có số đếm < 10.
- **Ghi nguồn:** CDC NCHS, WHO, UNICEF, World Bank (CC BY 4.0), PhysioNet TPEHG (ODC-By).
- **Snapshot** chứa dữ liệu cá thể NCHS: chỉ chia sẻ qua kênh nội bộ. Không commit dữ liệu hay credential (ngoài `.env` của stack local, ADR 0011).

## License

Mã nguồn: Apache-2.0 (`pyproject.toml`). Dữ liệu thuộc điều khoản của từng nguồn.
