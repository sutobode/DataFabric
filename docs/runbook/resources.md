# Runbook — Tài nguyên thực tế (RAM, CPU, đĩa)

Số đo trên máy phát triển ngày 03/12/2026:
- Docker Desktop 29.6.1 (Windows 11, WSL2), cấp cho Docker **15,4 GB RAM** (mặc định) và **16 CPU**.
- Toàn bộ chạy cục bộ trong container, không dùng cloud.

Đo lại: `docker stats --no-stream`, `docker system df`, và `fs.du` trong `weed shell` (mục 3).

## 1. RAM theo container

`mem_limit` là trần do Compose đặt (ADR 0007). "Đang nạp" là số đo khi Spark đang ghi một năm NCHS US (≈ 3,6 triệu dòng); container airflow lúc đó vừa chạy DAG vừa phục vụ UI.

| Container | `mem_limit` | Đang nạp NCHS | Rảnh (sau khi nạp) | Ghi chú |
|---|---|---|---|---|
| spark (Spark Connect, `local[4]`) | 3 GiB | 1,46 GiB (đỉnh quan sát 2,85 GiB) | 2,37 GiB | CPU ≈ 400% (4 core) khi nạp |
| trino | 1,5 GiB | 1,39 GiB | 1,44 GiB | JVM giữ heap `-Xmx1G` kể cả khi rảnh |
| airflow (standalone) | 2 GiB | 1,1–1,2 GiB | 1,29 GiB | Upload stream giới hạn 3 chunk × 32 MB |
| seaweedfs | 1 GiB | 0,88–0,91 GiB | 0,60 GiB | `GOMEMLIMIT=768MiB`; 512m từng bị OOM khi ghi NCHS |
| polaris | 768 MiB | 0,55 GiB | 0,57 GiB | |
| kafka | 768 MiB | 0,46 GiB | 0,47 GiB | heap 512m |
| kafka-ui | 384 MiB | 0,31 GiB | 0,32 GiB | Có thể tắt khi thiếu RAM |
| postgres | 512 MiB | 0,08 GiB | 0,07 GiB | |
| signal-replayer | 256 MiB | chưa bật | 0,15 GiB | Chờ sau khi phát lại xong |
| **Tổng** | **≈ 10 GiB** | **≈ 6,3 GiB** (đỉnh ≈ 7,7 GiB) | **≈ 7,3 GiB** | Còn dư so với 15,4 GB của Docker Desktop |

Lúc rảnh Spark vẫn giữ khoảng 2,4 GiB, vì JVM không trả heap lại sau các job (nạp NCHS, bảo trì). Đây không phải rò bộ nhớ: `docker compose restart spark` sẽ giải phóng.

Service chạy một lần (`storage-init`, `polaris-bootstrap`, `polaris-init`, `airflow-init`, `kafka-init`) và container test (`tests`, `e2e`) chỉ chiếm RAM trong lúc chạy.

**Khi thiếu RAM:**
- `docker compose stop kafka-ui signal-replayer` (tiết kiệm ≈ 0,5 GiB).
- Không chạy song song hai load NCHS: pool `spark_heavy` đã chặn việc này.

## 2. Thời gian nạp

| Việc | Thời gian |
|---|---|
| Lần đầu `docker compose up -d`, gồm build 2 image | 10–15 phút (tuỳ mạng) |
| Mỗi năm NCHS Natality (US + lãnh thổ) | 30–40 phút |
| NCHS Linked (8 file) | ≈ 2 giờ |
| UNICEF, WHO, World Bank, TPEHG | vài phút mỗi nguồn |
| Toàn bộ Bronze từ đầu | ≈ 6–7 giờ, chủ yếu là NCHS (chạy nền) |

## 3. Đĩa

### Image
| Image | Dung lượng |
|---|---|
| `datafabric/airflow:3.4.0` (tự build, dùng cho airflow, init, test, replayer; gồm dbt) | 4,06 GB |
| `datafabric/spark:4.1.4-py311` (tự build) | 2,65 GB |
| `trinodb/trino:484` | 2,59 GB |
| `apache/polaris:1.9.1` + `apache/polaris-admin-tool:1.9.1` | 1,17 + 0,85 GB |
| `chrislusf/seaweedfs:4.56` | 1,12 GB |
| `apache/kafka:4.3.2` · `ghcr.io/kafbat/kafka-ui:v1.5.1` · `postgres:17` | 0,69 · 0,62 · 0,67 GB |
| Image gốc để build (`apache/airflow:3.4.0-python3.11`, `apache/spark:4.1.4-…`) | 3,25 + 1,69 GB |

Tổng image ≈ 19 GB. Build cache ≈ 13 GB, giải phóng được bằng `docker builder prune`; lần build sau sẽ chậm hơn.

### Dữ liệu (Docker volume `datafabric_seaweedfs-data`)
| Bucket | Dung lượng | Nội dung |
|---|---|---|
| `raw-files` | 2,44 GB | Zip NCHS 2020–2025 (1,38 GB US + 9 MB lãnh thổ), Linked (435 MB), TPEHG (≈ 0,5 GB: zip + 600 file WFDB), JSON/CSV API (≈ 0,1 GB) |
| `warehouse` (Iceberg, Parquet ZSTD) | ≈ 1,0 GB | NCHS Natality US 561 MB (5 năm, đo khi 2021 đang nạp), Linked den US 229 MB, phần còn lại < 15 MB |
| `staging` | 0–5 GB | File txt giải nén **tạm thời** của một năm NCHS (≈ 4,9 GB), tự xoá sau khi validate |
| `spark-checkpoints` | vài MB | Checkpoint streaming |

Volume khác: Kafka ≈ 85 MB, PostgreSQL ≈ 87 MB, log Airflow ≈ 6 MB.

**Khuyến nghị đĩa trống ≥ 40 GB:** image + build cache ≈ 32 GB, dữ liệu ≈ 4 GB, staging tạm ≈ 5 GB.

Bảng Iceberg nén rất tốt: mỗi năm NCHS US ≈ 4,9 GB txt chỉ còn ≈ 110 MB Parquet. Snapshot Iceberg cũ (mỗi lần nạp lại) được DAG `iceberg_maintenance` dọn sau 60 ngày (`operations.md` mục 4).

Snapshot chia sẻ (`snapshot.md`): file `.tar` khoảng 3,6 GB trong `./backups/`. Khi xuất cần thêm chỗ trống tương đương.

## 4. Dọn dẹp an toàn (không mất dữ liệu)
```bash
docker builder prune          # xoá build cache (image vẫn còn)
docker image prune            # xoá image không tên (dangling)
```
**Không** dùng `docker volume prune` hay `docker compose down -v`: hai lệnh này xoá dữ liệu lakehouse.
