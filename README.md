# DataFabric Lakehouse: Sức khỏe Bà mẹ & Trẻ sơ sinh (PTB / LBW)

Lakehouse **100% mã nguồn mở**, chạy bằng **Docker Compose trên một máy cá nhân**. Dự án tích hợp dữ liệu về **sinh non (PTB, < 37 tuần)** và **nhẹ cân khi sinh (LBW, < 2500 g)** vào tầng **Bronze**. Đây là MVP phục vụ giáo dục, nên cấu hình RAM ở mức tối thiểu: tổng `mem_limit` khoảng 10 GB, chạy được với RAM mặc định của Docker Desktop.

> Phạm vi repo: dựng lakehouse và nạp Bronze, kèm tài liệu từng nguồn cho nhóm Silver. Silver, Gold, dashboard và ML do thành viên khác làm (xem `TASKS.md`).

## Kiến trúc

```
Nguồn (CDC NCHS, WHO, UNICEF, World Bank, PhysioNet)
  │  Airflow 3.4 (ingestion code trong ingestion/)
  ▼
SeaweedFS (lưu file cục bộ)  raw-files/<source>/…  + manifest SHA-256
  │  Spark 4.1.4 (Spark Connect)          Kafka 4.3 ← signal-replayer (EHG TPEHG)
  ▼                                          │ Structured Streaming (availableNow)
Iceberg v2 tables (catalog Polaris REST) ◄───┘
  │
  ▼
Trino 484 (truy vấn) · GX Core (DQ → bronze._dq_results)
```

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

**Cách 1: có file snapshot từ nhóm (khuyên dùng, ≈ 25 phút có Bronze).** Chép file vào `backups/`, rồi:
```bash
docker run --rm -v "${PWD}:/w" -w /w python:3.11-slim tar -xf backups/<file>.tar .env
docker compose --profile snapshot run --rm snapshot-import <file>.tar
docker compose up -d
```

**Cách 2: nạp từ đầu (stack ≈ 15 phút, Bronze tự nạp thêm ≈ 6–7 giờ).**
```bash
docker run --rm -v "${PWD}:/w" -w /w python:3.11-slim python infra/scripts/gen_env.py   # tạo .env, secret ngẫu nhiên
docker compose up -d
```
Sau `up`, mọi thứ tự chạy (ADR 0009):
- Các service khởi tạo bucket, catalog, namespace `bronze`/`silver`/`gold`, topic Kafka.
- WHO, World Bank, UNICEF, TPEHG và streaming được nạp trong vài phút.
- DAG `bronze_bootstrap` nạp NCHS tuần tự, chạy nền.

Kiểm tra: `docker compose --profile test run --rm e2e` → `38 passed`.

Người tiếp theo **không phải cài hay cấu hình thêm gì**: dbt (Trino) có sẵn cho Silver/Gold (`transform/README.md`).

| Giao diện (chỉ bind `127.0.0.1`) | URL |
|---|---|
| Airflow | http://127.0.0.1:8088 |
| Trino | http://127.0.0.1:8080 |
| Spark UI | http://127.0.0.1:4040 |
| kafka-ui | http://127.0.0.1:8089 |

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
| `quality/`, `common/` | DQ Bronze, cấu hình chung, bảo trì Iceberg |
| `transform/` | Silver/Gold (giai đoạn sau): project dbt `transform/dbt/`, job PySpark `transform/jobs/`. Đã mount sẵn vào Airflow |
| `tests/` | Unit test (fixture giả nhỏ) và integration/e2e |
| `docs/` | Kiến trúc, ADR, nguồn dữ liệu, runbook, tuân thủ |

## Kiểm thử và chất lượng

```bash
docker compose --profile test run --rm tests   # unit test
docker compose --profile test run --rm e2e     # đối chiếu số dòng với tài liệu nguồn + DQ
pre-commit run --all-files                     # ruff, detect-secrets…
```

## Tài liệu cho người mới
Mục lục đầy đủ: **`docs/README.md`**.
- **`docs/handoff.md`**: bắt đầu từ đây. Hiện trạng, đọc gì theo thứ tự nào, bẫy dữ liệu, cách làm tiếp Silver/Gold.
- `transform/README.md`: viết model dbt Silver/Gold ngay.
- `docs/runbook/snapshot.md`: xuất/nhập snapshot để chia sẻ Bronze trong nhóm.
- **`docs/team-guide.md`**: hướng dẫn cho cả nhóm theo vai trò (Silver, Gold, Model, Visualization theo domain).
- `docs/runbook/teamwork.md`: làm việc nhóm (Git, đồng bộ dữ liệu, khôi phục bảng).
- `docs/runbook/data-access.md`: xem và truy vấn dữ liệu (Trino CLI, DBeaver, Python, Spark Connect).
- `docs/definitions.md`: định nghĩa PTB / LBW / SGA / tử vong sơ sinh.
- `docs/sources/*.md`: từ điển cột, bảng mã, gợi ý ánh xạ Silver của từng nguồn.

## Vận hành

- Lịch DAG, cách nạp lại hoặc thêm năm NCHS, bảo trì Iceberg, streaming và các lỗi thường gặp: `docs/runbook/operations.md`.
- Trạng thái công việc hiện tại: `PROGRESS.md`. Kế hoạch: `TASKS.md`.

## Điều khoản dữ liệu

- Đọc `docs/compliance.md` trước khi dùng dữ liệu.
- **NCHS:** cấm mọi nỗ lực tái định danh và cấm liên kết với dữ liệu định danh cá nhân.
- **PhysioNet TPEHG (ODC-By):** phải ghi nguồn khi sử dụng hoặc công bố.
- **Dashboard và bảng công bố:** ẩn các ô có số đếm nhỏ (< 10).
- **Không commit:** `.env`, credential, dữ liệu tải về.

## License

Mã nguồn: Apache-2.0 (`pyproject.toml`). Dữ liệu thuộc điều khoản của từng nguồn.
