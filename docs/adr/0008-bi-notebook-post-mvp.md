# ADR 0008 — Superset và JupyterLab chuyển sang Sau MVP

- Trạng thái: Chấp nhận — 03/12/2026 (quyết định của chủ dự án)
- Thay đổi: CLAUDE.md mục 2 (bảng MVP, ngân sách RAM), TASKS.md M6, ADR 0007 (bảng RAM)

## Bối cảnh
Phạm vi hiện tại là **dựng lakehouse và nạp nguồn vào Bronze**. Dashboard phân tích và khai thác dữ liệu thuộc giai đoạn Silver/Gold do thành viên khác làm. Theo kế hoạch cũ, M6 gồm Superset (dashboard "Data inventory") và JupyterLab (notebook mẫu): tốn ~2 GB RAM và thêm 2 image tự build, nhưng không phục vụ việc nạp Bronze.

## Quyết định
- **Không** đưa Superset và JupyterLab vào MVP. Hai thành phần này chuyển sang bảng Sau MVP (CLAUDE.md mục 2.2).
- Khai thác Bronze trong MVP:
  - Trino CLI: `docker compose exec trino trino`.
  - Trino ở `127.0.0.1:8080` cho client trên máy (DBeaver, notebook cá nhân).
  - Spark Connect `sc://localhost:15002`.
- Theo dõi nạp/DQ: truy vấn `bronze._ingestion_log`, `bronze._dq_results` (có mẫu trong runbook).
- Database `superset` trong PostgreSQL giữ nguyên (đã tạo, không tốn RAM), để thêm Superset sau mà không phải đổi init.

## Hệ quả
- Ngân sách RAM MVP còn **≈ 10 GB** `mem_limit` (trước đó ≈ 12 GB).
- Image tự build còn 2: `spark`, `airflow`.
- Khi cần BI/notebook: thêm `infra/compose/bi.yml` + `infra/images/{superset,jupyter}`, kết nối `trino://<user>@trino:8080/lakehouse`. Không cần đổi gì ở các tầng khác.
