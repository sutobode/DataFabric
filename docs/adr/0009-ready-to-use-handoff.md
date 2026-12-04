# ADR 0009 — Lakehouse dùng ngay: tự nạp Bronze, dbt có sẵn cho Silver/Gold

- Trạng thái: Chấp nhận — 04/12/2026 (yêu cầu của chủ dự án)
- Thay đổi: image `airflow`, `infra/scripts/init_polaris.py`, `infra/compose/{orchestration,test}.yml`, DAG `bronze_bootstrap`, thư mục `transform/`, `infra/scripts/gen_env.py`

## Bối cảnh
Yêu cầu bàn giao: người tiếp theo chỉ cần `docker compose up -d` là có lakehouse đầy đủ cùng dữ liệu Bronze, rồi làm luôn ELT Silver/Gold mà **không phải cài đặt hay cấu hình gì thêm**. Trước ADR này, người mới vẫn phải:
1. Tự sinh khoảng 20 secret cho `.env`, trong đó Fernet key và Kafka cluster id có định dạng riêng.
2. Bật từng DAG (DAG mới tạo đều paused), rồi trigger NCHS Natality cho từng năm và NCHS Linked.
3. Tự chọn và cài công cụ ELT: dbt chưa có trong stack.
4. Tự mount thư mục code mới vào Airflow.

Ngoài ra, Trino không xoá được bảng (`DROP TABLE` của Trino luôn yêu cầu Polaris purge, mà Polaris mặc định cấm), nên dbt không thay thế hay xoá được bảng Silver/Gold.

## Quyết định
- **`.env` tự sinh:** `infra/scripts/gen_env.py` (chỉ dùng thư viện chuẩn) tạo `.env` từ `.env.example` với secret ngẫu nhiên. Chạy được bằng Docker, máy không cần Python. Không ghi đè `.env` đã có.
- **Tự nạp Bronze:**
  - Mọi DAG Bronze, streaming và bảo trì được tạo ở trạng thái **unpaused** (`is_paused_upon_creation=False`). Biến toàn cục `DAGS_ARE_PAUSED_AT_CREATION` giữ nguyên.
  - DAG `bronze_bootstrap` (`@once`) hỏi Trino xem đã nạp những gì (`ingestion/bootstrap.py`), rồi trigger đúng phần còn thiếu: NCHS Natality 2020–2025 (mỗi năm một run) và NCHS Linked.
  - Các DAG có lịch riêng tự chạy khi được bật lần đầu: WHO, World Bank, UNICEF (`@monthly`) và TPEHG (`@once`).
  - Máy đã có đủ dữ liệu thì bootstrap không làm gì.
- **`signal-replayer`** chờ file WFDB của TPEHG xuất hiện thay vì lỗi rồi khởi động lại liên tục.
- **dbt có sẵn:**
  - `dbt-core` 1.12.8 + `dbt-trino` 1.12.0 (Apache-2.0) cài trong virtualenv riêng `/opt/dbt-venv` của image `airflow`, để không xung đột phụ thuộc với Airflow. Lệnh `dbt` có trên PATH.
  - Project `transform/dbt/` đã cấu hình profile Trino, schema `silver`/`gold` và các bảng Bronze làm `source`.
  - Không gửi thống kê sử dụng ra ngoài (`DBT_SEND_ANONYMOUS_USAGE_STATS=false`).
- **`transform/` mount sẵn** (read-only) vào `airflow` và container test. Gồm `transform/dbt/` cho SQL và `transform/jobs/` cho PySpark.
- **Catalog `lakehouse` bật `polaris.config.drop-with-purge.enabled=true`.** `polaris-init` đặt thuộc tính này cho cả catalog mới lẫn catalog đã có (idempotent).

## Phương án đã cân nhắc
- **Bootstrap trigger cả DAG theo lịch:** bị loại, vì chạy thử thấy WHO/World Bank/UNICEF chạy 2 lần (một lần theo lịch, một lần do bootstrap).
- **Image dbt riêng:** bị loại, vì thêm image và RAM; dbt chỉ là CLI chạy ngắn.
- **Gửi kèm snapshot volume dữ liệu:** không làm mặc định, vì file khoảng 3,5 GB và chứa secret của máy nguồn. Nạp lại từ nguồn bảo đảm tái lập được, có kiểm checksum và số dòng.

## Hệ quả
- Máy mới: lệnh tạo `.env` rồi `docker compose up -d`. Stack lên trong khoảng 3 phút (image đã có sẵn); WHO, World Bank, UNICEF, TPEHG và streaming xong trong vài phút; NCHS tự nạp tuần tự khoảng 6–7 giờ. Đã kiểm chứng ngày 04/12/2026 bằng một bản clone sạch với volume trống.
- Image `airflow` tăng từ ≈ 3,6 GB lên ≈ 4,1 GB. RAM không đổi: dbt chạy trong container `airflow`, giới hạn 2g.
- Trino và dbt xoá được bảng, kể cả bảng Bronze. Quy tắc "không xoá khi chưa thống nhất" vẫn áp dụng cho người dùng.
