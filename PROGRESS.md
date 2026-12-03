# PROGRESS — trạng thái làm việc (bàn giao giữa các phiên Claude)

> **Phiên Claude mới: đọc file này trước tiên**, rồi `CLAUDE.md`, rồi `TASKS.md`.
> Cập nhật file này **mỗi khi** xong một bước, đổi kế hoạch, hoặc trước khi kết thúc phiên.
> Cập nhật lần cuối: 03/12/2026 ~18:30 UTC.

## 1. Mục tiêu và phạm vi (chủ dự án chốt)
- **Chỉ làm:** dựng lakehouse MVP (Docker Compose, 100% OSS, RAM tối thiểu) + **nạp các nguồn lõi vào Bronze**, mỗi nguồn có tài liệu `docs/sources/<source>.md` đầy đủ cho nhóm Silver.
- **Không làm:** Silver/Gold/dashboard/ML (nhóm khác). M6 Superset/JupyterLab **đã bỏ khỏi MVP** (ADR 0008).
- NCHS Natality: **chỉ 2020–2025** (không cần 2016–2019).
- Commit: chỉ khi chạy được. Message tiếng Anh, **không có Co-Authored-By hay ghi công AI**. Không commit `.env`, `u.xml`, dữ liệu tải về, file NBER `.dct` (GPL).
- Không xoá bucket/bảng/snapshot/volume khi chưa được xác nhận (`down -v` cấm).
- Trả lời người dùng bằng tiếng Việt.

## 2. Tiến độ theo milestone
**MVP hoàn tất 03/12/2026.** Mọi hạng mục MVP trong `TASKS.md` đều [x], đã commit.

| Milestone | Trạng thái |
|---|---|
| M0–M3: repo, compose, SeaweedFS, PostgreSQL, Polaris, Spark Connect, Trino, Airflow, khung ingestion, UNICEF | ✅ |
| M4 Bronze: NCHS Natality 2020–2025, NCHS Linked 2024PE2023CO, WHO, UNICEF, World Bank, TPEHG, lịch nạp | ✅ Số dòng khớp tài liệu nguồn, DQ đạt. Ngoại lệ có tài liệu: lãnh thổ 2021 23.458 dòng (guide 23.448) |
| M5 Streaming: Kafka, signal-replayer, Kafka → `bronze.stream__tpehg_signal` | ✅ 5.287 message, exactly-once |
| M6 Superset/Jupyter | ⛔ chuyển Sau MVP (ADR 0008) |
| M7 bảo trì Iceberg, e2e (34 test), runbook + tài liệu bàn giao | ✅ |

## 3. Trạng thái stack hiện tại
- Mọi service `healthy`. `signal-replayer` đã phát xong và đang chờ. Phát lại bằng `docker compose restart signal-replayer`: tạo session mới, Silver khử trùng theo session.
- DAG đang bật:
  - `nchs_natality_bronze`, `nchs_linked_bronze`: chạy thủ công.
  - `who_gho_bronze`, `worldbank_bronze`: `@monthly`.
  - `nchs_natality_release_check`: `@quarterly`.
  - `physionet_tpehg_bronze`: `@once`.
  - `stream_tpehg_signal_bronze`: 15 phút.
  - `iceberg_maintenance`: Chủ nhật, chỉ báo cáo.
- **`unicef_bronze` đang paused**, cần bật nếu muốn cập nhật hằng tháng: `docker compose exec airflow airflow dags unpause unicef_bronze`.
- Variable `iceberg_maintenance_apply_deletes` **chưa đặt**, nên DAG bảo trì không xoá gì.

## 4. Việc tiếp theo (cần chủ dự án quyết định)
1. Có xoá image cũ `datafabric/toolbox:0.1.0` (764 MB, không còn dùng) không?
2. Có bật xoá snapshot/orphan thật (`iceberg_maintenance_apply_deletes=true`) không? Lần chạy thử 03/12 báo 0 snapshot hết hạn và 0 orphan, vì dữ liệu còn mới.
3. Giai đoạn sau (nhóm khác): Silver/Gold theo `docs/handoff.md`; các hạng mục Sau MVP trong `CLAUDE.md` mục 2.2 chỉ làm khi được yêu cầu.

## 5. Quyết định và bẫy cần nhớ
- **RAM** (ADR 0007/0008): tổng `mem_limit` ≈ 10 GB. SeaweedFS 1g + `GOMEMLIMIT` (512m bị OOM khi Spark ghi NCHS). Spark 3g, 1 container `local[4]`. Airflow 2g: upload stream giới hạn `max_in_memory_upload_chunks=3`.
- **Image tự build: chỉ 2** (`datafabric/spark:4.1.4-py311`, `datafabric/airflow:3.4.0`). Image airflow dùng chung cho airflow, init, test, replayer; có `confluent-kafka 2.16.2`, `wfdb 5.16.0`.
- **SeaweedFS:** chạy cục bộ; "S3" chỉ là giao thức, **không có cloud** (người dùng nhấn mạnh). Mỗi service một key: Airflow không đọc được `warehouse`; replayer chỉ đọc `raw-files`.
- **Bảo trì Iceberg:** `remove_orphan_files` phải truyền `location` dạng `s3a://`, vì Hadoop chỉ có driver s3a, còn Iceberg ghi đường dẫn `s3://`.
- **Streaming:** Spark Connect + `trigger(availableNow=True)`, Airflow gọi 15 phút/lần (ADR 0007 thay phần `spark-submit` của ADR 0006). Checkpoint `s3a://spark-checkpoints/stream__tpehg_signal/`: không xoá.
- **NCHS Linked:** guide 24PE23CO có lỗi layout (FHISPX 159, cột `u*` 1330–1345 lấy từ guide 17PE16CO, ADDENDUM địa lý lãnh thổ, `UNDOC_1643`). Đã kiểm trên từng vị trí của cả 8 file thật. Chi tiết ở `docs/sources/nchs_linked.md` mục 7.
- **Kiểm chứng:** UNICEF `NT_BW_LBW` đã đối chiếu toàn bộ 6.573 dòng với API độc lập (khớp 100%). VN 2020 LBW = 6,3112.
- **Lệnh:** chạy test bằng container (`docker compose --profile test run --rm tests`), vì Python trên host thiếu boto3/numpy. Lint: `python -m ruff check . && python -m ruff format --check .`.
- **Windows Git Bash:** lệnh `docker ... exec` có đường dẫn `/opt/...` cần `MSYS_NO_PATHCONV=1`.

## 6. Lịch sử phiên
| Ngày | Việc chính |
|---|---|
| 03/12/2026 | NCHS 2025 + layout; WHO, World Bank, TPEHG; release check; NCHS Linked; Kafka; bỏ M6; backfill NCHS 2020–2024 (ngoại lệ 2021 lãnh thổ); bật streaming; bảo trì; e2e 34 pass; tài liệu bàn giao. **MVP xong** |
