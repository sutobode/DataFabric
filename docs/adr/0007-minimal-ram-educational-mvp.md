# ADR 0007 — MVP giáo dục, RAM tối thiểu

- Trạng thái: Chấp nhận — 03/12/2026. **Thay thế** phần ngân sách RAM của ADR 0001 và cụm master/worker của ADR 0004.

## Bối cảnh
Người dùng xác định MVP mang tính **giáo dục**, cần **ít RAM nhất có thể**. Docker Desktop hiện có 15,4 GB (chưa cấu hình `.wslconfig`); mục tiêu là chạy toàn bộ MVP trong mức đó, không phải chỉnh WSL.

## Quyết định
| Thành phần | Trước | Sau |
|---|---|---|
| Spark | master 0,5 + worker 6 + connect 2,5 GB | **1 container `spark`**: Spark Connect server, `local[4]`, driver 2 GB, trần 3 GB |
| Trino | `-Xmx3G`, 4 GB | `-Xmx1G`, trần 1,5 GB, coordinator kiêm worker |
| Airflow | 4 container, 2,5 GB | `airflow standalone` 1 container, trần 2 GB (đo: rảnh 1,1 GB, đỉnh 1,6 GB khi chạy GX) |
| Polaris | 1 GB | 768 MB |
| PostgreSQL | 1 GB | 512 MB |
| Kafka | 1,5 GB | 768 MB (heap 512 MB) |
| kafka-ui | 512 MB | 384 MB |
| Superset / Jupyter | 1 / 1,5 GB | — (Sau MVP, ADR 0008) |
| SeaweedFS | 1 GB | 1 GB (thử 512 MB: OOM khi Spark ghi NCHS US 03/12/2026; `GOMEMLIMIT=768MiB`) |
| **Tổng trần** | ≈ 23 GB | **≈ 10 GB** (bỏ Superset/Jupyter, ADR 0008) |

- Job batch (kể cả NCHS) và Structured Streaming đều chạy qua Spark Connect trên container `spark`; không còn `spark-submit` vào cụm. Streaming dùng `trigger(availableNow=True)` do Airflow gọi định kỳ (không giữ query chạy liên tục).
- NCHS xử lý **từng năm một**, `spark.sql.shuffle.partitions` nhỏ (8).

## Image
Chỉ build image cho **dịch vụ** cần thêm thứ mà image chính thức không có: `spark` (Python 3.11 + JAR), `airflow` (7zip + Spark Connect client + GX + Trino client); `superset`, `jupyter` chuyển Sau MVP (ADR 0008). **Luồng dữ liệu là code** (`ingestion/`, `quality/`, `orchestration/dags/`, `streaming/`, `infra/scripts/`) mount vào container, không đóng image riêng. Image `airflow` dùng chung cho task ingestion, service khởi tạo một lần (`storage-init`, `polaris-init`), container test (`tests`, `e2e`) và sau này `signal-replayer`.

## Hệ quả
- Không minh hoạ được cụm phân tán thật; muốn mở rộng thì thêm lại master/worker (đổi `spark.master`), code job không đổi vì đi qua Spark Connect.
- Nạp NCHS chậm hơn (4 core, 2 GB) — chấp nhận cho mục đích giáo dục.
- Không cần `.wslconfig`; có thể dừng `kafka-ui`, `signal-replayer` khi không dùng.
