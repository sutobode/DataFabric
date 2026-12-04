# Runbook — Dựng MVP lakehouse trên máy cá nhân

Mục tiêu: người mới có lakehouse đầy đủ và Bronze được nạp **tự động**, không phải cài hay cấu hình gì thêm (ADR 0009). Chỉ cần **2 lệnh**, chạy từ **thư mục gốc repo**. Toàn bộ chạy trong container trên máy, không dùng cloud.

## 1. Yêu cầu
- Docker Desktop (Windows/macOS) hoặc Docker Engine + Compose v2 (Linux). Để RAM mặc định của Docker Desktop (~15 GB): tổng `mem_limit` của stack ≈ 10 GB (ADR 0007).
- Đĩa trống **≥ 40 GB**: image + build cache ≈ 32 GB, dữ liệu ≈ 4 GB, staging tạm ≈ 5 GB (chi tiết `resources.md`).
- Mạng ra Internet tới: `ftp.cdc.gov`, `ghoapi.azureedge.net`, `sdmx.data.unicef.org`, `api.worldbank.org`, `physionet.org` (chuyển hướng sang `physionet-open.s3.amazonaws.com`), PyPI và Docker Hub (lần build đầu).
- Không cần Python trên máy. Chỉ cần Python 3.11 + `pre-commit` khi sửa code.

## 2. Hai lệnh
> **Có file snapshot từ thành viên khác?** Làm theo `snapshot.md`: có Bronze ngay sau khoảng 10 phút, không phải nạp 6–7 giờ. Khi đó **không** chạy lệnh sinh `.env` dưới đây.

```bash
# 1) Tạo .env với secret ngẫu nhiên (không ghi đè .env đã có)
docker run --rm -v "${PWD}:/w" -w /w python:3.11-slim python infra/scripts/gen_env.py
#    Git Bash trên Windows: thêm MSYS_NO_PATHCONV=1 trước lệnh và dùng "$(pwd -W):/w"
#    Linux: thêm  -u "$(id -u):$(id -g)"  để .env thuộc user của bạn
#    Có Python trên máy thì chỉ cần: python infra/scripts/gen_env.py

# 2) Dựng toàn bộ stack (lần đầu tự build 2 image, ~10–15 phút) và tự nạp Bronze
docker compose up -d
docker compose ps             # mọi service "healthy"; các *-init "Exited (0)"
```
`.env` chứa secret của máy bạn và **không bao giờ** được commit (đã có trong `.gitignore`). Sinh xong thì giữ nguyên: mật khẩu đã ghi vào volume dữ liệu, đổi `.env` sau đó sẽ làm service không đăng nhập được.

## 3. Điều gì tự diễn ra sau `up`
| Thời điểm | Việc | Bởi |
|---|---|---|
| ~3 phút | Bucket `raw-files`, `staging`, `warehouse`, `spark-checkpoints` | `storage-init` |
| | Catalog `lakehouse` (Polaris), namespace `bronze`/`silver`/`gold`, cho phép Trino/dbt xoá bảng | `polaris-bootstrap`, `polaris-init` |
| | Pool `spark_heavy` (1 slot), topic Kafka `physionet.tpehg.signal` | `airflow-init`, `kafka-init` |
| ~5–10 phút | WHO, World Bank, UNICEF, PhysioNet TPEHG được nạp | DAG có lịch, tự chạy khi Airflow thấy lần đầu |
| | `signal-replayer` chờ file TPEHG rồi phát tín hiệu; DAG streaming nạp 15 phút/lần | `signal-replayer`, `stream_tpehg_signal_bronze` |
| ~6–7 giờ (chạy nền) | NCHS Natality 2020–2025 (từng năm) + NCHS Linked, lần lượt qua pool `spark_heavy` | DAG `bronze_bootstrap` trigger phần còn thiếu |

Theo dõi tiến độ trên Airflow http://127.0.0.1:8088 (Grid view). Có thể tắt máy giữa chừng: sau `docker compose up -d`, Airflow chạy tiếp các run đang xếp hàng. Nếu một lượt nạp lỗi (ví dụ mất mạng), trigger lại DAG `bronze_bootstrap`: nó chỉ nạp phần còn thiếu.
```bash
docker compose exec airflow airflow dags trigger bronze_bootstrap
```

Giao diện (chỉ bind `127.0.0.1`):

| Dịch vụ | URL |
|---|---|
| Airflow | http://127.0.0.1:8088 (MVP không đăng nhập) |
| Trino | http://127.0.0.1:8080 · CLI: `docker compose exec trino trino` |
| Spark UI / Spark Connect | http://127.0.0.1:4040 · `sc://localhost:15002` |
| kafka-ui | http://127.0.0.1:8089 |
| SeaweedFS: lưu file cục bộ, giao thức S3 nội bộ | http://127.0.0.1:8333 (path-style, key trong `.env`); xem file: `docker compose exec seaweedfs weed shell` |
| Polaris (Iceberg REST) | http://127.0.0.1:8181 |

## 4. Bắt đầu Silver / Gold ngay
Không cần cài gì thêm: dbt (Trino) có sẵn trong container `airflow`, thư mục `transform/` đã được mount.
```bash
docker compose exec airflow dbt debug     # kết nối Trino: "All checks passed!"
```
Xem `transform/README.md` và `docs/handoff.md` mục 5.

- `iceberg_maintenance` (Chủ nhật 03:00 UTC) dọn snapshot và file thừa **cũ hơn 60 ngày**, luôn giữ 5 snapshot gần nhất (`operations.md` mục 4).

## 5. Kiểm tra kết quả
```bash
docker compose --profile test run --rm e2e     # đối chiếu số dòng với tài liệu nguồn + DQ
```
Test e2e chỉ đạt hết khi Bronze đã nạp xong, kể cả NCHS (khoảng 6–7 giờ sau lần `up` đầu tiên).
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
