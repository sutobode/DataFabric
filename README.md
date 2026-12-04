# DataFabric Lakehouse: Sức khỏe Bà mẹ & Trẻ sơ sinh (PTB / LBW)

Lakehouse **100% mã nguồn mở**, chạy bằng **Docker Compose trên một máy cá nhân**. Dự án tích hợp dữ liệu về **sinh non (PTB, < 37 tuần)** và **nhẹ cân khi sinh (LBW, < 2500 g)** vào tầng **Bronze**. Đây là MVP phục vụ giáo dục, nên cấu hình RAM ở mức tối thiểu: tổng `mem_limit` khoảng 10 GB, chạy được với RAM mặc định của Docker Desktop.

> Phạm vi repo: dựng lakehouse và nạp Bronze, kèm tài liệu từng nguồn cho nhóm Silver. Silver, Gold, dashboard và ML do thành viên khác làm (xem `TASKS.md`).

## Kiến trúc

```mermaid
flowchart TB
    subgraph SRC["Nguồn dữ liệu (tải qua Internet)"]
        NCHS["CDC NCHS<br/>Natality 2020–2025<br/>Linked Birth/Death"]
        API["WHO GHO · UNICEF SDMX<br/>World Bank WDI"]
        PN["PhysioNet TPEHG<br/>(300 bản ghi EHG)"]
    end

    subgraph HOST["Máy cá nhân: Docker Compose (mạng lakehouse-net)"]
        AF["Airflow 3.4 · :8088<br/>DAG nạp · GX DQ · dbt"]
        subgraph STREAM["Streaming"]
            RP["signal-replayer<br/>phát lại EHG"]
            KF["Kafka 4.3 (KRaft)<br/>physionet.tpehg.signal"]
            KUI["kafka-ui · :8089"]
        end
        SP["Spark 4.1 Connect<br/>:15002 · UI :4040"]
        TR["Trino 484 · :8080"]
        PO["Polaris 1.9<br/>Iceberg REST · :8181"]
        PG[("PostgreSQL 17<br/>metadata")]
        subgraph STORE["SeaweedFS 4.56 (giao thức S3 nội bộ)"]
            RAW[("raw-files<br/>file gốc + SHA-256")]
            WH[("warehouse<br/>bảng Iceberg v2")]
        end
    end

    subgraph LAYERS["Medallion"]
        BR["bronze.*<br/>18 bảng (đã nạp)"]
        SV["silver.*<br/>(nhóm Silver)"]
        GD["gold.*<br/>(nhóm Gold)"]
    end

    subgraph USERS["Người dùng"]
        ML["Model / ML"]
        BI["Visualization"]
        SQL["DBeaver · Trino CLI"]
    end

    NCHS & API & PN --> AF
    AF -->|file gốc| RAW
    AF -->|job PySpark| SP
    RAW --> RP --> KF -->|Structured Streaming| SP
    KF --- KUI
    SP & TR <-->|Iceberg REST| PO --> PG
    AF --> PG
    SP & TR <-->|S3 API| WH
    WH --- BR
    BR -->|dbt / Spark| SV -->|dbt / Spark| GD
    AF -->|dbt build| TR
    GD --> ML & BI
    TR --> SQL & BI & ML
```

- **Luồng batch:** Airflow tải file nguồn → lưu nguyên vẹn vào `raw-files` → Spark ghi bảng Iceberg `bronze.*` → GX kiểm tra chất lượng qua Trino (`bronze._dq_results`).
- **Luồng streaming:** `signal-replayer` phát lại tín hiệu EHG vào Kafka → Spark Structured Streaming ghi `bronze.stream__tpehg_signal`.
- **Tầng sau:** Silver/Gold do nhóm dựng tiếp bằng dbt hoặc Spark; Model và Visualization đọc `gold.*` qua Trino (`docs/team-guide.md`).

| Thành phần | Version | License |
|---|---|---|
| SeaweedFS: lưu file trong Docker volume, giao thức S3 nội bộ (không phải AWS) | 4.56 | Apache-2.0 |
| PostgreSQL | 17 | PostgreSQL |
| Apache Polaris (Iceberg REST) | 1.9.1 | Apache-2.0 |
| Apache Iceberg (format v2) | 1.12.0 | Apache-2.0 |
| Apache Spark (Spark Connect, `local[4]`) | 4.1.4 | Apache-2.0 |
| Trino | 484 | Apache-2.0 |
| Apache Airflow (standalone) | 3.4.0 | Apache-2.0 |
| GX Core | 1.25.0 | Apache-2.0 |
| Apache Kafka (KRaft) + kafbat kafka-ui | 4.3.2 / v1.5.1 | Apache-2.0 |
| dbt-core + dbt-trino (ELT Silver/Gold, trong container Airflow) | 1.12.8 / 1.12.0 | Apache-2.0 |

Chi tiết: `docs/architecture.md`, `docs/implementation-analysis.md`, các quyết định kiến trúc trong `docs/adr/`.

## Bắt đầu nhanh

Chỉ cần **Docker Desktop** (hoặc Docker Engine) và **Git**. Hướng dẫn từng bước cho người mới, gồm chuẩn bị máy, lệnh cho PowerShell/Git Bash/Linux, checklist kiểm tra và xử lý sự cố: **`docs/runbook/local-setup.md`**.

**Cách 1: có file snapshot từ nhóm (khuyên dùng, ≈ 25 phút có Bronze).** Chép 2 file (`.tar` + `.tar.sha256`) vào thư mục `backups/`, rồi (`.env` khớp snapshot đã có trong repo, ADR 0011):
```bash
docker compose --profile snapshot run --rm snapshot-import <file>.tar
docker compose up -d
docker compose --profile test run --rm e2e      # kiểm tra: phải ra "38 passed"
```

**Cách 2: nạp từ đầu (stack ≈ 15 phút, Bronze tự nạp thêm ≈ 6–7 giờ).**
```bash
docker compose up -d      # .env đã có trong repo (ADR 0011); xoá .env thì sinh lại bằng infra/scripts/gen_env.py
```
Sau `up`, mọi thứ tự chạy (ADR 0009):
- Các service khởi tạo bucket, catalog, namespace `bronze`/`silver`/`gold`, topic Kafka.
- WHO, World Bank, UNICEF, TPEHG và streaming được nạp trong vài phút.
- DAG `bronze_bootstrap` nạp NCHS tuần tự, chạy nền.

Kiểm tra: `docker compose --profile test run --rm e2e` → `38 passed`.

Người tiếp theo **không phải cài hay cấu hình thêm gì**: dbt (Trino) có sẵn cho Silver/Gold (`transform/README.md`).

## Địa chỉ truy cập

Chỉ mở cho chính máy chạy lakehouse (`127.0.0.1`). MVP chưa bật xác thực. Đã mở thử từng giao diện ngày 04/12/2026.

| Dịch vụ | Địa chỉ | Đăng nhập | Dùng để |
|---|---|---|---|
| Airflow | http://127.0.0.1:8088 | Không cần (vào thẳng quyền admin) | Xem/chạy DAG, lịch nạp, log, Assets |
| Trino Web UI | http://127.0.0.1:8080/ui/ | Gõ username bất kỳ, không có mật khẩu | Theo dõi truy vấn đang chạy |
| Trino (SQL) | `127.0.0.1:8080`, catalog `lakehouse` | User bất kỳ, không mật khẩu | DBeaver, Python, công cụ BI; CLI: `docker compose exec trino trino` |
| Spark UI | http://127.0.0.1:4040 | Không cần | Job Spark, Structured Streaming |
| Spark Connect | `sc://localhost:15002` | Không cần | PySpark (`pyspark-client==4.1.4`) |
| kafka-ui | http://127.0.0.1:8089 | Không cần | Xem topic `physionet.tpehg.signal` và message |
| Polaris | http://127.0.0.1:8181 | OAuth2 (client trong `.env`) | Catalog Iceberg REST, không có giao diện web |

Service trong stack (ví dụ Superset Sau MVP, ADR 0008) kết nối Trino nội bộ qua `trino:8080`. Đổi cổng: sửa `*_HOST_PORT` trong `.env`. Hướng dẫn truy vấn: `docs/runbook/data-access.md`.

## Dữ liệu trong Bronze

| Nguồn | Bảng `lakehouse.bronze.*` | Tài liệu |
|---|---|---|
| CDC NCHS Natality 2020–2025 | `nchs__natality_us`, `nchs__natality_territories` | `docs/sources/nchs_natality.md` |
| NCHS Linked Birth/Infant Death (2024 period / 2023 cohort) | `nchs__linked_{den,num}_{us,territories}` | `docs/sources/nchs_linked.md` |
| WHO GHO (`LBW_PREVALENCE`, `PRETERMBIRTH_RATE`…) | `who_gho__*` | `docs/sources/who_gho.md` |
| UNICEF SDMX (`NT_BW_LBW`) | `unicef__nutrition_observations` | `docs/sources/unicef.md` |
| World Bank WDI | `worldbank__*` | `docs/sources/worldbank.md` |
| PhysioNet TPEHG (300 bản ghi EHG) | `physionet__tpehg_records`, `physionet__tpehg_signals` | `docs/sources/physionet_tpehg.md` |
| Streaming tín hiệu TPEHG (Kafka) | `stream__tpehg_signal` | `docs/sources/stream_tpehg_signal.md` |

Quy ước Bronze (ADR 0005):
- Cột nguồn để dạng chuỗi, giữ nguyên mã gốc.
- Mỗi bảng có thêm cột kỹ thuật `_source`, `_source_file`, `_source_version`, `_ingested_at`, `_batch_id`.
- Nhật ký nạp ghi vào `bronze._ingestion_log`, kết quả DQ ghi vào `bronze._dq_results`.

## Cấu trúc repo

| Thư mục | Nội dung |
|---|---|
| `compose.yaml`, `infra/compose/` | Docker Compose (storage, catalog, compute, orchestration, streaming, test) |
| `infra/images/` | Dockerfile của 2 image tự build: `spark`, `airflow` |
| `infra/config/`, `infra/scripts/` | Cấu hình mount và script khởi tạo |
| `ingestion/` | Code nạp từng nguồn, layout fixed-width (YAML), công cụ sinh layout |
| `streaming/` | signal-replayer và job Kafka → Bronze |
| `orchestration/dags/` | DAG Airflow (mỗi file một DAG) |
| `quality/`, `common/` | DQ Bronze, cấu hình chung, bảo trì Iceberg (bronze, silver, gold) |
| `transform/` | Silver/Gold (giai đoạn sau): project dbt `transform/dbt/`, job PySpark `transform/jobs/`. Đã mount sẵn vào Airflow |
| `notebooks/` | Notebook khám phá của nhóm Model (`ml/`) và Visualization (`viz/`); output tự xoá khi commit |
| `tests/` | Unit test (fixture giả nhỏ) và integration/e2e |
| `docs/` | Kiến trúc, ADR, nguồn dữ liệu, runbook, tuân thủ |

## Kiểm thử và chất lượng

```bash
docker compose --profile test run --rm tests   # unit test
docker compose --profile test run --rm e2e     # đối chiếu số dòng với tài liệu nguồn + DQ
pre-commit run --all-files                     # ruff, sqlfluff, nbstripout, detect-secrets…
```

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

## Vận hành

- Lịch DAG, cách nạp lại hoặc thêm năm NCHS, bảo trì Iceberg, streaming và các lỗi thường gặp: `docs/runbook/operations.md`.
- Trạng thái công việc hiện tại: `PROGRESS.md`. Kế hoạch: `TASKS.md`.

## Điều khoản dữ liệu

- Đọc `docs/compliance.md` trước khi dùng dữ liệu.
- **NCHS:** cấm mọi nỗ lực tái định danh và cấm liên kết với dữ liệu định danh cá nhân.
- **PhysioNet TPEHG (ODC-By):** phải ghi nguồn khi sử dụng hoặc công bố.
- **Dashboard và bảng công bố:** ẩn các ô có số đếm nhỏ (< 10).
- **Không commit:** credential (ngoài `.env` của stack local, ADR 0011), dữ liệu tải về.

## License

Mã nguồn: Apache-2.0 (`pyproject.toml`). Dữ liệu thuộc điều khoản của từng nguồn.
