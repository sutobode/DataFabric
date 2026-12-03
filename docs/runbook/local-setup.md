# Runbook — Dựng MVP lakehouse trên máy cá nhân

Mục tiêu: người mới dựng xong stack và nạp đủ Bronze. Phần dựng stack mất khoảng 30 phút, nạp NCHS chạy nền vài giờ. Mọi lệnh chạy từ **thư mục gốc repo**.

## 1. Yêu cầu
- Docker Desktop (Windows/macOS) hoặc Docker Engine + Compose v2 (Linux). Để RAM mặc định của Docker Desktop (~15 GB): tổng `mem_limit` của stack ≈ 10 GB (ADR 0007, 0008).
- Đĩa trống ≥ 40 GB:
  - image ≈ 8 GB;
  - raw NCHS 2020–2025 ≈ 1,5 GB zip;
  - bảng Iceberg ≈ 10 GB;
  - staging tạm ≈ 5 GB mỗi năm NCHS.
- Python 3.11 + `pre-commit` (chỉ cần khi sửa code).
- Mạng ra Internet tới: `ftp.cdc.gov`, `ghoapi.azureedge.net`, `sdmx.data.unicef.org`, `api.worldbank.org`, `physionet.org` (chuyển hướng sang `physionet-open.s3.amazonaws.com`).

## 2. Cấu hình bí mật
```bash
cp .env.example .env
```
Thay **mọi** giá trị `change-me` trong `.env`:
- Mật khẩu, secret: `python -c "import secrets; print(secrets.token_urlsafe(24))"`.
- `AIRFLOW_FERNET_KEY`: `python -c "import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())"`.
- `KAFKA_CLUSTER_ID`: `docker run --rm apache/kafka:4.3.2 /opt/kafka/bin/kafka-storage.sh random-uuid`.

`.env` không bao giờ được commit (đã có trong `.gitignore`).

## 3. Dựng stack
```bash
docker compose up -d          # lần đầu tự build 2 image (spark, airflow): ~10–15 phút
docker compose ps             # chờ mọi service "healthy"; *-init phải "Exited (0)"
```

Các service khởi tạo chạy một lần (idempotent, chạy lại `up` không lỗi):

| Service | Việc |
|---|---|
| `storage-init` | Tạo bucket `raw-files`, `staging`, `warehouse`, `spark-checkpoints` |
| `polaris-bootstrap`, `polaris-init` | Catalog `lakehouse`, namespace `bronze`, principal cho Spark/Trino |
| `airflow-init` | Pool `spark_heavy` (1 slot) |
| `kafka-init` | Topic `physionet.tpehg.signal` |

Giao diện (chỉ bind `127.0.0.1`):

| Dịch vụ | URL |
|---|---|
| Airflow | http://127.0.0.1:8088 (MVP không đăng nhập) |
| Trino | http://127.0.0.1:8080 · CLI: `docker compose exec trino trino` |
| Spark UI / Spark Connect | http://127.0.0.1:4040 · `sc://localhost:15002` |
| kafka-ui | http://127.0.0.1:8089 |
| SeaweedFS: lưu file cục bộ, giao thức S3 nội bộ | http://127.0.0.1:8333 (path-style, key trong `.env`); xem file: `docker compose exec seaweedfs weed shell` |
| Polaris (Iceberg REST) | http://127.0.0.1:8181 |

Kiểm tra stack:
```bash
docker compose --profile test run --rm tests   # unit test, không cần dữ liệu
```

## 4. Nạp Bronze (lần đầu)
DAG mới tạo đều **paused**. Bật và chạy theo thứ tự từ nhẹ đến nặng:
```bash
A="docker compose exec airflow airflow"
$A dags unpause unicef_bronze;  $A dags unpause who_gho_bronze;  $A dags unpause worldbank_bronze
$A dags unpause physionet_tpehg_bronze          # @once: tự chạy khi bật
$A dags unpause nchs_natality_bronze
for y in 2025 2024 2023 2022 2021 2020; do $A dags trigger nchs_natality_bronze --conf "{\"data_year\": $y}"; done
$A dags unpause nchs_linked_bronze && $A dags trigger nchs_linked_bronze
$A dags unpause nchs_natality_release_check
$A dags unpause stream_tpehg_signal_bronze      # sau khi TPEHG xong (replayer cần file WFDB)
docker compose restart signal-replayer          # nếu replayer khởi động trước khi TPEHG được nạp
```
- DAG API (UNICEF, WHO, World Bank) khi bật sẽ tự chạy kỳ `@monthly` gần nhất.
- NCHS: mỗi năm mất khoảng 30–40 phút. Các load lớn xếp hàng qua pool `spark_heavy`, không chạy song song.
- `iceberg_maintenance` (Chủ nhật 03:00 UTC): bật khi cần. Mặc định chỉ **báo cáo**; muốn xoá snapshot/orphan thật thì đặt Variable `iceberg_maintenance_apply_deletes=true` (xem `operations.md`).

## 5. Kiểm tra kết quả
```bash
docker compose --profile test run --rm e2e     # đối chiếu số dòng với tài liệu nguồn + DQ
```
Truy vấn nhanh (Trino CLI):
```sql
-- lần nạp gần nhất của từng bảng
SELECT table_name, max(finished_at) AS last_load, max_by(rows_loaded, finished_at) AS rows
FROM lakehouse.bronze._ingestion_log GROUP BY 1 ORDER BY 1;
-- kiểm tra DQ thất bại
SELECT table_name, check_name, severity, observed, expected, checked_at
FROM lakehouse.bronze._dq_results WHERE NOT success ORDER BY checked_at DESC;
```
Tài liệu từng nguồn (cột, mã, bẫy, gợi ý Silver): `docs/sources/*.md`.

## 6. Tắt / bật lại
```bash
docker compose stop kafka-ui signal-replayer   # nhường RAM khi cần
docker compose down                            # tắt, GIỮ dữ liệu
docker compose up -d                           # bật lại
```
`docker compose down -v` **xoá sạch dữ liệu**: chỉ dùng khi đã chắc chắn.
