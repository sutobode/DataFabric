# Kiến trúc DataFabric Lakehouse — Sức khỏe Bà mẹ & Trẻ sơ sinh (PTB / LBW)

100% mã nguồn mở, không dùng dịch vụ cloud, chạy bằng Docker Compose trên máy cá nhân — MVP giáo dục, RAM tối thiểu (~11 GB trần, ADR 0007).
**Phạm vi:** MVP + dữ liệu đến tầng **Bronze**. Nét liền = MVP · Nét đứt = Sau MVP / giai đoạn sau.
Chi tiết cấu hình: `docs/implementation-analysis.md`. Danh sách task: `TASKS.md`.

## 1. Kiến trúc tổng thể

```mermaid
flowchart LR
    subgraph SRC["Nguồn dữ liệu (tải về máy)"]
        direction TB
        NCHS["CDC NCHS Natality 2016–2025<br/>+ Linked Birth/Infant Death<br/>(zip fixed-width)"]
        API["WHO GHO · UNICEF SDMX<br/>World Bank WDI (API)"]
        PHYS["PhysioNet TPEHG<br/>(tín hiệu WFDB)"]
        REG["DHS · MICS · MIMIC<br/>(đăng ký — sau MVP)"]
    end

    subgraph ING["Ingestion"]
        direction TB
        BATCH["Batch: Python + 7z<br/>tải · checksum · giải nén"]
        REPLAY["signal-replayer<br/>(monitor đầu giường giả lập)"]
        KAFKA["Kafka 4.3 KRaft<br/>+ kafka-ui"]
    end

    subgraph LAKE["Lakehouse"]
        direction TB
        SW[("SeaweedFS (S3 API)<br/>raw-files · staging<br/>warehouse · checkpoints")]
        POL["Apache Polaris<br/>Iceberg REST catalog"]
        subgraph ICE["Iceberg v2"]
            BRZ[("BRONZE")]
            SLV[("Silver")]
            GLD[("Gold")]
        end
    end

    subgraph PROC["Xử lý & truy vấn"]
        direction TB
        SPARK["Spark 4.1 (local[4])<br/>Spark Connect<br/>batch + Structured Streaming"]
        TRINO["Trino 484"]
        GX["GX Core<br/>(DQ Bronze)"]
    end

    subgraph USE["Khai thác"]
        direction TB
        SUP["Superset"]
        JUP["JupyterLab"]
    end

    subgraph PLAT["Nền tảng"]
        direction TB
        AF["Airflow 3.4<br/>(LocalExecutor)"]
        PG[("PostgreSQL 17")]
    end

    subgraph POST["Sau MVP"]
        direction TB
        OM["OpenMetadata + OpenSearch"]
        KC["Keycloak + Caddy HTTPS"]
        MON["Prometheus · Grafana · Loki"]
        KC2["Kafka Connect + Apicurio"]
        MLF["Spark History"]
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
    GX -. kiểm tra .-> BRZ

    BRZ --> TRINO
    TRINO --> SUP
    TRINO --> JUP
    SPARK --> JUP

    AF -->|điều phối| BATCH
    AF -->|điều phối| SPARK
    AF -->|điều phối| GX
    PG --- POL
    PG --- AF
    PG --- SUP

    OM -.-> TRINO
    KC -.-> TRINO
    MON -.-> SPARK
    KC2 -.-> KAFKA
    MLF -.-> SPARK

    classDef src fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef bronze fill:#d7ccc8,stroke:#6d4c41,color:#3e2723
    classDef later fill:#fafafa,stroke:#9e9e9e,color:#757575,stroke-dasharray: 5 5
    classDef engine fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
    classDef core fill:#f3e5f5,stroke:#6a1b9a,color:#4a148c

    class NCHS,API,PHYS src
    class REG,SLV,GLD,OM,KC,MON,KC2,MLF later
    class BRZ bronze
    class BATCH,REPLAY,KAFKA,SPARK,TRINO,GX engine
    class SW,POL,AF,PG,SUP,JUP core
```

## 2. Triển khai Docker Compose (MVP)

```mermaid
flowchart TB
    USER["Người dùng — trình duyệt / IDE<br/>http://localhost:&lt;port&gt;"]

    subgraph HOST["Docker host (Docker Desktop ~15 GB) — network lakehouse-net — cổng bind 127.0.0.1"]
        direction TB

        subgraph G_STO["storage · catalog"]
            SW[("seaweedfs<br/>S3 :8333 · 0,5g")]
            PG[("postgres 17<br/>0,5g")]
            POL["polaris :8181<br/>0,75g"]
            POLB["polaris-bootstrap<br/>(chạy 1 lần)"]
        end

        subgraph G_CMP["compute · query"]
            SC["spark :15002 · UI :4040<br/>Spark Connect, local[4] · 3g"]
            TR["trino :8080<br/>1,5g"]
        end

        subgraph G_ORC["orchestration"]
            AFA["airflow standalone :8088<br/>1,5g"]
        end

        subgraph G_STR["streaming"]
            KF["kafka :9092 (KRaft)<br/>0,75g"]
            KUI["kafka-ui :8086<br/>0,375g"]
            RP["signal-replayer<br/>0,25g"]
        end

        subgraph G_BI["bi"]
            SUP["superset :8089<br/>1g"]
            JP["jupyterlab :8888<br/>1g"]
        end

        V1[("vol: seaweedfs-data")]
        V2[("vol: pg-data")]
        V3[("vol: kafka-data")]
    end

    USER --> AFA
    USER --> TR
    USER --> SUP
    USER --> JP
    USER --> KUI

    POLB --> POL
    POL --> PG
    POL --> SW
    AFA -->|Spark Connect| SC
    AFA -->|SQL| TR
    SC --> POL
    SC --> SW
    SC --> KF
    TR --> POL
    TR --> SW
    RP --> SW
    RP --> KF
    KUI --> KF
    SUP --> TR
    SUP --> PG
    JP --> SC
    JP --> TR
    AFA --> PG

    SW --- V1
    PG --- V2
    KF --- V3
```

> Cổng là giá trị gợi ý, cấu hình trong `.env`. Sau MVP, truy cập UI chuyển sang `https://*.lakehouse.local` qua Caddy + Keycloak.

## 3. Luồng nạp batch vào Bronze (một lần chạy DAG)

```mermaid
sequenceDiagram
    autonumber
    participant AF as Airflow
    participant IN as Ingestion task
    participant S3 as SeaweedFS
    participant SP as Spark
    participant PO as Polaris
    participant GX as GX Core

    AF->>IN: Chạy (source, version / data_year)
    IN->>S3: Tải file gốc → raw-files/<source>/<version>/ + SHA-256
    opt Nguồn nén (NCHS)
        IN->>S3: 7z giải nén → staging/
    end
    AF->>SP: Job Bronze (Spark Connect)
    SP->>S3: Đọc raw/staging
    SP->>PO: Commit snapshot bronze.<source>__<table>
    AF->>GX: Kiểm tra (số dòng, schema, checksum, trùng)
    alt Lỗi mức error
        GX-->>AF: FAIL → dừng DAG, cảnh báo
    else Đạt
        GX-->>AF: PASS
        AF->>S3: Xoá staging
    end
    AF->>SP: Ghi bronze._ingestion_log, bronze._dq_results
```

*Sau MVP:* bước ghi chuyển sang Write–Audit–Publish (ghi vào branch Iceberg → GX → `fast_forward` vào `main`).

## 4. Luồng streaming (tín hiệu monitor giả lập)

```mermaid
flowchart LR
    RAW[("raw-files/physionet/tpehgdb<br/>.hea + .dat")] --> RP["signal-replayer<br/>1 message = 1 giây, mọi kênh<br/>tốc độ x1 / x10 / x100"]
    RP -->|JSON, key = record id| T["Kafka topic<br/>physionet.tpehg.signal"]
    T --> SS["Spark Structured Streaming<br/>(Spark Connect, trigger availableNow do Airflow gọi)<br/>checkpoint s3a://spark-checkpoints"]
    SS --> B[("bronze.stream__tpehg_signal<br/>payload + key/partition/offset/timestamp")]
    B --> TR["Trino / Jupyter"]
    B -. compaction hàng tuần .-> M["rewrite_data_files"]
```

## 5. Tầng dữ liệu (thiết kế đích — MVP chỉ làm Bronze)

```mermaid
flowchart LR
    subgraph B["BRONZE — MVP"]
        direction TB
        b1["nchs__natality_us / _territories"]
        b2["nchs__linked_den_* / _num_*"]
        b3["who_gho__observations"]
        b4["unicef__nutrition_observations"]
        b5["worldbank__wdi_observations"]
        b6["physionet__tpehg_records"]
        b7["stream__tpehg_signal"]
        b8["_ingestion_log · _dq_results"]
    end
    subgraph S["SILVER — giai đoạn sau"]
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

## 6. Ngân sách RAM MVP (ADR 0007 — RAM tối thiểu)

| Nhóm | Thành phần | Trần |
|---|---|---|
| storage + catalog | SeaweedFS 0,5 · PostgreSQL 0,5 · Polaris 0,75 | 1,75 GB |
| compute + query | Spark (1 container) 3 · Trino 1,5 | 4,5 GB |
| orchestration | Airflow standalone | 1,5 GB |
| streaming | Kafka 0,75 · kafka-ui 0,375 · replayer 0,25 | 1,4 GB |
| bi | Superset 1 · JupyterLab 1 | 2 GB |
| **Tổng** | | **≈ 11 GB** |
