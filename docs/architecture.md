# Kiến trúc DataFabric Lakehouse — Sức khỏe Bà mẹ & Trẻ sơ sinh (PTB / LBW)

Mô tả **hệ thống đã dựng** (cập nhật 04/12/2026).
- 100% mã nguồn mở, không dùng dịch vụ cloud. Chạy bằng Docker Compose trên một máy cá nhân; tổng `mem_limit` ≈ 10 GB (ADR 0007).
- "S3" chỉ là giao thức do SeaweedFS cung cấp trong container, dữ liệu nằm trong Docker volume trên máy.
- **Phạm vi đã làm:** lakehouse + Bronze. Silver và Gold đã có sẵn công cụ (dbt, Spark) và namespace, nội dung do giai đoạn sau làm.
- Nét liền là thành phần đang chạy, nét đứt là Sau MVP hoặc giai đoạn sau.

Quyết định và lý do: `docs/adr/` (0001–0011). Phân tích trước triển khai, có giá trị lịch sử: `docs/implementation-analysis.md`.

## 1. Kiến trúc tổng thể

Tổng quan (mã nguồn `docs/diagrams/architecture.mmd`):

<p align="center"><img src="images/architecture.png" alt="Kiến trúc tổng quan" width="100%"></p>

Chi tiết từng thành phần, gồm các hạng mục Sau MVP:

```mermaid
flowchart LR
    subgraph SRC["Nguồn dữ liệu công khai (tải qua Internet)"]
        direction TB
        NCHS["CDC NCHS Natality 2020–2025<br/>+ Linked Birth/Infant Death<br/>(zip fixed-width)"]
        API["WHO GHO · UNICEF SDMX<br/>World Bank WDI (API)"]
        PHYS["PhysioNet TPEHG<br/>(tín hiệu WFDB)"]
        REG["DHS · MICS · MIMIC<br/>(cần đăng ký — sau MVP)"]
    end

    subgraph ING["Ingestion (code trong ingestion/, chạy trong Airflow)"]
        direction TB
        BATCH["Batch: Python + 7z<br/>tải · SHA-256 · giải nén"]
        REPLAY["signal-replayer<br/>(monitor đầu giường giả lập)"]
        KAFKA["Kafka 4.3 KRaft<br/>+ kafka-ui"]
    end

    subgraph LAKE["Lakehouse (Docker volume trên máy)"]
        direction TB
        SW[("SeaweedFS<br/>raw-files · staging<br/>warehouse · spark-checkpoints")]
        POL["Apache Polaris<br/>Iceberg REST catalog"]
        subgraph ICE["Iceberg v2 — catalog lakehouse"]
            BRZ[("bronze<br/>(đã nạp)")]
            SLV[("silver<br/>(trống)")]
            GLD[("gold<br/>(trống)")]
        end
    end

    subgraph PROC["Xử lý & truy vấn"]
        direction TB
        SPARK["Spark 4.1 (local[4])<br/>Spark Connect<br/>batch + Structured Streaming"]
        TRINO["Trino 484"]
        DBT["dbt-core + dbt-trino<br/>(ELT Silver/Gold)"]
        GX["GX Core<br/>(DQ Bronze)"]
    end

    subgraph USE["Khai thác (MVP)"]
        direction TB
        CLI["Trino CLI · DBeaver<br/>Python (trino, pyspark-client)"]
    end

    subgraph PLAT["Nền tảng"]
        direction TB
        AF["Airflow 3.4 standalone<br/>(LocalExecutor)"]
        PG[("PostgreSQL 17")]
    end

    subgraph POST["Sau MVP"]
        direction TB
        BI["Superset · JupyterLab"]
        OM["OpenMetadata"]
        KC["Keycloak + Caddy HTTPS"]
        MON["Prometheus · Grafana · Loki"]
    end

    NCHS --> BATCH
    API --> BATCH
    PHYS --> BATCH
    REG -.-> BATCH
    BATCH --> SW
    SW --> REPLAY
    REPLAY --> KAFKA
    KAFKA --> SPARK

    SW --> SPARK
    SPARK --> BRZ
    BRZ -.-> SLV
    SLV -.-> GLD
    POL --- ICE
    ICE --- SW
    SPARK <--> POL
    TRINO <--> POL
    DBT --> TRINO
    GX -. kiểm tra .-> BRZ

    TRINO --> CLI
    SPARK --> CLI

    AF -->|điều phối| BATCH
    AF -->|điều phối| SPARK
    AF -->|điều phối| GX
    AF -.->|điều phối| DBT
    PG --- POL
    PG --- AF

    BI -.-> TRINO
    OM -.-> TRINO
    KC -.-> TRINO
    MON -.-> SPARK

    classDef src fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef bronze fill:#d7ccc8,stroke:#6d4c41,color:#3e2723
    classDef later fill:#fafafa,stroke:#9e9e9e,color:#757575,stroke-dasharray: 5 5
    classDef engine fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
    classDef core fill:#f3e5f5,stroke:#6a1b9a,color:#4a148c

    class NCHS,API,PHYS src
    class REG,SLV,GLD,BI,OM,KC,MON later
    class BRZ bronze
    class BATCH,REPLAY,KAFKA,SPARK,TRINO,GX,DBT engine
    class SW,POL,AF,PG,CLI core
```

## 2. Triển khai Docker Compose

`compose.yaml` ở thư mục gốc `include` các file trong `infra/compose/`: `storage`, `catalog`, `compute`, `orchestration`, `streaming`, và hai profile không tự chạy là `test`, `snapshot`.

```mermaid
flowchart TB
    USER["Người dùng trên chính máy này<br/>trình duyệt · DBeaver · terminal"]

    subgraph HOST["Docker host — network lakehouse-net — mọi cổng bind 127.0.0.1"]
        direction TB

        subgraph G_INIT["chạy 1 lần (idempotent)"]
            SI["storage-init<br/>bucket"]
            PB["polaris-bootstrap<br/>polaris-init<br/>catalog · namespace"]
            AI["airflow-init<br/>pool · variable"]
            KI["kafka-init<br/>topic"]
        end

        subgraph G_STO["storage · catalog"]
            SW[("seaweedfs :8333 · 1g")]
            PG[("postgres 17 · 0,5g")]
            POL["polaris :8181 · 0,75g"]
        end

        subgraph G_CMP["compute · query"]
            SC["spark :15002 · UI :4040<br/>Spark Connect, local[4] · 3g"]
            TR["trino :8080 · 1,5g"]
        end

        subgraph G_ORC["orchestration"]
            AFA["airflow :8088 · 2g<br/>DAG · ingestion · dbt"]
        end

        subgraph G_STR["streaming"]
            KF["kafka :9092 (KRaft) · 0,75g"]
            KUI["kafka-ui :8089 · 0,375g"]
            RP["signal-replayer · 0,25g"]
        end

        subgraph G_PROF["profile (chạy khi gọi)"]
            TST["tests · e2e"]
            SNP["snapshot-export<br/>snapshot-import"]
        end

        V1[("vol: seaweedfs-data")]
        V2[("vol: pg-data")]
        V3[("vol: kafka-data")]
        V4[("vol: airflow-logs")]
    end

    USER --> AFA
    USER --> TR
    USER --> SC
    USER --> KUI

    PB --> POL
    POL --> PG
    POL --> SW
    AFA -->|Spark Connect| SC
    AFA -->|SQL, dbt| TR
    SC --> POL
    SC --> SW
    SC --> KF
    TR --> POL
    TR --> SW
    RP --> SW
    RP --> KF
    KUI --> KF
    AFA --> PG

    SW --- V1
    PG --- V2
    KF --- V3
    AFA --- V4
    SNP -.-> V1
    SNP -.-> V2
    SNP -.-> V3
```

- **Image tự build: chỉ 2.** `datafabric/spark:4.1.4-py311` và `datafabric/airflow:3.4.0`. Image airflow dùng chung cho airflow, các service init, test, replayer, dbt.
- **Code mount read-only** vào container airflow: `common/`, `ingestion/`, `quality/`, `streaming/`, `transform/`, `orchestration/dags/`. Không có image riêng cho từng pipeline.
- **Mỗi service một key S3**, quyền giới hạn theo bucket (ADR 0002). Airflow không đọc được `warehouse`; replayer chỉ đọc được `raw-files`.
- **MVP chưa có xác thực**, nên mọi cổng chỉ mở cho chính máy chạy stack. Cách làm việc nhóm: `docs/runbook/teamwork.md`.

## 3. Khởi động lần đầu và tự nạp Bronze (ADR 0009)

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant DC as docker compose
    participant AF as Airflow
    participant BS as bronze_bootstrap
    participant TR as Trino

    U->>U: gen_env.py → .env (secret ngẫu nhiên)
    U->>DC: docker compose up -d
    DC->>DC: init: bucket, catalog, namespace, pool, variable, topic
    DC->>AF: airflow healthy, DAG tạo ở trạng thái unpaused
    AF->>AF: WHO · World Bank · UNICEF (@monthly), TPEHG (@once), streaming (15')
    AF->>BS: @once
    BS->>TR: Bronze đã có gì? (information_schema, data_year)
    TR-->>BS: danh sách thiếu
    BS->>AF: trigger NCHS Natality từng năm + NCHS Linked
    AF->>AF: chạy tuần tự qua pool spark_heavy (~6–7 giờ)
```

Cách nhanh hơn: nhập snapshot của máy đã nạp (khoảng 10 phút, ADR 0010, `docs/runbook/snapshot.md`).

## 4. Luồng nạp batch vào Bronze (một lần chạy DAG)

```mermaid
sequenceDiagram
    autonumber
    participant AF as Airflow
    participant IN as Ingestion task
    participant S3 as SeaweedFS
    participant SP as Spark
    participant PO as Polaris
    participant GX as GX Core (qua Trino)

    AF->>IN: extract (source, version / data_year)
    IN->>S3: Tải file gốc → raw-files/<source>/<version>/ + SHA-256 (dùng lại nếu không đổi)
    opt Nguồn nén (NCHS)
        IN->>S3: stage: 7z giải nén stream → staging/
    end
    AF->>SP: load (Spark Connect, pool spark_heavy cho NCHS)
    SP->>S3: Đọc raw/staging
    SP->>PO: Commit snapshot bronze.<source>__<table> (ghi đè partition)
    AF->>GX: validate: số dòng theo tài liệu nguồn, schema, trùng, vị trí ngoài layout
    alt Lỗi mức error
        GX-->>AF: FAIL → task lỗi, log "DATAFABRIC ALERT"
    else Đạt
        GX-->>AF: PASS → phát Asset iceberg://lakehouse/bronze/<table>
        AF->>S3: Xoá staging
    end
    AF->>SP: Ghi bronze._ingestion_log, bronze._dq_results
```

*Sau MVP:* bước ghi chuyển sang Write–Audit–Publish (ghi vào branch Iceberg → GX → `fast_forward` vào `main`).

## 5. Luồng streaming (tín hiệu monitor giả lập)

```mermaid
flowchart LR
    RAW[("raw-files/physionet/tpehgdb<br/>.hea + .dat")] --> RP["signal-replayer<br/>1 message = 1 giây × 12 tín hiệu<br/>tốc độ x10 (REPLAY_SPEED)"]
    RP -->|JSON, key = record| T["Kafka topic<br/>physionet.tpehg.signal (3 partition, 7 ngày)"]
    T --> SS["Spark Structured Streaming<br/>(Spark Connect, availableNow, Airflow gọi 15 phút/lần)<br/>checkpoint s3a://spark-checkpoints"]
    SS --> B[("bronze.stream__tpehg_signal<br/>payload JSON + key/partition/offset/timestamp")]
    B --> TR["Trino / Spark"]
    B -. compaction hằng tuần .-> M["iceberg_maintenance"]
```

Exactly-once theo checkpoint. Mỗi lần replayer khởi động lại sẽ phát một `session` mới, Silver khử trùng theo `session`.

## 6. Tầng dữ liệu

```mermaid
flowchart LR
    subgraph B["BRONZE — đã nạp"]
        direction TB
        b1["nchs__natality_us / _territories"]
        b2["nchs__linked_den_* / _num_*"]
        b3["who_gho__observations"]
        b4["unicef__nutrition_observations"]
        b5["worldbank__wdi_observations"]
        b6["physionet__tpehg_records / _signals"]
        b7["stream__tpehg_signal"]
        b8["_ingestion_log · _dq_results"]
    end
    subgraph S["SILVER — giai đoạn sau (dbt / Spark)"]
        direction TB
        s1["birth_event · maternal_factor<br/>infant_outcome"]
        s2["country_indicator · ref__*"]
        s3["signal_record"]
    end
    subgraph G["GOLD — giai đoạn sau"]
        direction TB
        g1["fact_birth_outcome · dim_*"]
        g2["mart_ptb_lbw_rate · mart_risk_factor"]
        g3["ml_features_*"]
    end
    b1 -.-> s1
    b2 -.-> s1
    b3 -.-> s2
    b4 -.-> s2
    b5 -.-> s2
    b6 -.-> s3
    b7 -.-> s3
    s1 -.-> g1
    s2 -.-> g2
    g1 -.-> g2
    s3 -.-> g3

    classDef bronze fill:#d7ccc8,stroke:#6d4c41,color:#3e2723
    classDef later fill:#fafafa,stroke:#9e9e9e,color:#757575,stroke-dasharray: 5 5
    class b1,b2,b3,b4,b5,b6,b7,b8 bronze
    class s1,s2,s3,g1,g2,g3 later
```

Quy ước Bronze: ADR 0005. Định nghĩa PTB/LBW/SGA: `docs/definitions.md`. Gợi ý ánh xạ Silver: mục 8 của mỗi `docs/sources/<nguồn>.md`.

## 7. Vận hành tự động

| Cơ chế | Chi tiết |
|---|---|
| Lịch nạp | WHO, World Bank, UNICEF `@monthly`; kiểm tra phát hành NCHS `@quarterly`; streaming 15 phút (`docs/runbook/operations.md` mục 1) |
| Bảo trì Iceberg | Chủ nhật 03:00 UTC, mọi bảng trong `bronze`, `silver`, `gold`: compact bảng streaming, rewrite manifests, xoá snapshot và file thừa **cũ hơn 60 ngày** (giữ 5 snapshot gần nhất) |
| Chia sẻ dữ liệu | Snapshot volume + `.env` → `./backups/*.tar` (ADR 0010) |
| Kiểm thử | Unit (`tests`), e2e (`e2e`) chạy trong container, profile `test` |

## 8. Ngân sách RAM (ADR 0007, đo thực tế trong `docs/runbook/resources.md`)

| Nhóm | Thành phần (`mem_limit`) | Trần |
|---|---|---|
| storage + catalog | SeaweedFS 1 · PostgreSQL 0,5 · Polaris 0,75 | 2,25 GB |
| compute + query | Spark (1 container) 3 · Trino 1,5 | 4,5 GB |
| orchestration | Airflow standalone (gồm dbt) | 2 GB |
| streaming | Kafka 0,75 · kafka-ui 0,375 · replayer 0,25 | 1,4 GB |
| **Tổng** | | **≈ 10 GB**. Đo thực tế: ≈ 6,3 GiB khi nạp, ≈ 7,3 GiB khi rảnh |
