# PROGRESS — trạng thái làm việc (bàn giao giữa các phiên Claude)

> **Phiên Claude mới: đọc file này trước tiên**, rồi `CLAUDE.md`, rồi `TASKS.md`.
> Cập nhật file này **mỗi khi** xong một bước, đổi kế hoạch, hoặc trước khi kết thúc phiên.
> Cập nhật lần cuối: 03/12/2026 ~17:00 UTC.

## 1. Mục tiêu và phạm vi (chủ dự án chốt)
- **Chỉ làm:** dựng lakehouse MVP (Docker Compose, 100% OSS, RAM tối thiểu) + **nạp các nguồn lõi vào Bronze**, mỗi nguồn có tài liệu `docs/sources/<source>.md` đầy đủ cho nhóm Silver.
- **Không làm:** Silver/Gold/dashboard/ML (nhóm khác). M6 Superset/JupyterLab **đã bỏ khỏi MVP** (ADR 0008).
- NCHS Natality: **chỉ 2020–2025** (không cần 2016–2019).
- Commit: chỉ khi chạy được. Message tiếng Anh, **không có Co-Authored-By hay ghi công AI**. Không commit `.env`, `u.xml`, dữ liệu tải về, file NBER `.dct` (GPL).
- Không xoá bucket/bảng/snapshot/volume khi chưa được xác nhận (`down -v` cấm).
- Trả lời người dùng bằng tiếng Việt.

## 2. Tiến độ theo milestone
| Milestone | Trạng thái |
|---|---|
| M0–M3: repo, compose, SeaweedFS, PostgreSQL, Polaris, Spark Connect, Trino, Airflow, khung ingestion, UNICEF | ✅ đã commit |
| M4.1 layout NCHS, M4.4 WHO, M4.5 World Bank, M4.6 TPEHG, M4.7 lịch nạp | ✅ đã commit |
| M4.2 NCHS Natality 2020–2025 | 🔄 2025, 2024, 2023, 2022 ✅ (DQ đạt). 2021 đang chạy (run `manual__2026-12-03T13:20:47.852576+00:00`), 2020 xếp hàng (`manual__2026-12-03T13:21:09.460458+00:00`) |
| M4.3 NCHS Linked 2024PE2023CO (8 file, 4 bảng) | ✅ 8/8 file khớp guide, DQ đạt, đã commit (đợt 1) |
| M5 Streaming | 🔄 Kafka + kafka-ui + topic **đang chạy**. Code replayer, job Spark, DAG, tài liệu đã xong, **chưa commit**. Chưa bật `signal-replayer` (xem mục 4) |
| M6 Superset/Jupyter | ⛔ bỏ (ADR 0008) |
| M7.1 bảo trì Iceberg | 🔄 code DAG `iceberg_maintenance` xong (mặc định chỉ báo cáo), chưa chạy thử, chưa commit |
| M7.2 e2e | 🔄 đã viết `tests/integration/test_m4_bronze.py`, `test_m5_streaming.py`, chưa chạy |
| M7.3 runbook + đo tài nguyên | 🔄 `docs/runbook/local-setup.md`, `operations.md` xong; **còn `docs/runbook/resources.md`** (đo RAM/đĩa thực tế) |

## 3. Đang chạy nền (kiểm tra trước khi làm gì nặng)
```bash
docker compose exec airflow airflow dags list-runs nchs_natality_bronze -o table
docker compose exec airflow airflow tasks states-for-dag-run nchs_linked_bronze "manual__2026-12-03T14:53:04.734485+00:00"
docker stats --no-stream
```
- Load lớn xếp hàng qua pool Airflow `spark_heavy` (1 slot). Riêng natality 2022 `load_us` chạy song song với linked vì task được tạo trước khi có pool.
- Mỗi năm NCHS mất khoảng 30–40 phút; một file den Linked US cũng tương tự.

## 4. Việc tiếp theo (theo thứ tự)
1. **Chờ** natality 2021 và 2020 xong. Nếu DQ `uncovered_positions_blank` lỗi: xem `docs/sources/nchs_natality.md` mục 10, thêm `EXTRA_FIELDS`.
2. Điền bảng số dòng 2020–2024 trong `docs/sources/nchs_natality.md` mục 4, đánh dấu TASKS M4.2 → [x].
3. ✅ Commit đợt 1 (NCHS Linked, pool `spark_heavy`, ADR 0008, README). `orchestration.yml` chỉ commit phần `airflow-init`; phần Kafka env + mount `streaming/` vẫn chưa commit (đợt 2).
4. **Bật streaming**, chỉ sau khi **không còn load nào chạy**, vì bước này tạo lại 2 container:
   ```bash
   docker compose up -d seaweedfs airflow           # nạp key S3 replayer + mount streaming/ + image airflow mới
   docker compose up -d signal-replayer
   docker compose logs -f signal-replayer           # chờ "replay finished"
   docker compose exec airflow airflow dags unpause stream_tpehg_signal_bronze
   docker compose exec airflow airflow dags trigger stream_tpehg_signal_bronze
   ```
   Kiểm tra: mỗi bản ghi có đúng `ceil(n_samples/20)` message (1759 / 1765 / 1763), không trùng (partition, offset). Chạy DAG lần 2 phải ra 0 dòng mới (exactly-once). Điền placeholder `_STREAM_*_` trong `docs/sources/stream_tpehg_signal.md`.
5. **Chạy thử `iceberg_maintenance`** (unpause + trigger), xác nhận chỉ báo cáo, không xoá. Báo người dùng số snapshot/orphan; **hỏi** trước khi bật `iceberg_maintenance_apply_deletes=true`.
6. `docker compose --profile test run --rm tests` và `docker compose --profile test run --rm e2e`; sửa lỗi nếu có.
7. Viết `docs/runbook/resources.md`: `docker stats` lúc rảnh và lúc load NCHS, dung lượng bucket, kích thước image.
8. **Commit đợt 2** (streaming + maintenance + e2e + runbook), cập nhật TASKS M5/M7 → [x], cập nhật file này.
9. Còn treo: hỏi người dùng có xoá image cũ `datafabric/toolbox:0.1.0` (764 MB, không còn dùng) không.

## 5. Quyết định và bẫy cần nhớ
- **RAM** (ADR 0007/0008): tổng `mem_limit` ≈ 10 GB. SeaweedFS 1g + `GOMEMLIMIT` (512m bị OOM khi Spark ghi NCHS). Spark 3g, 1 container `local[4]`. Airflow 2g: upload stream giới hạn `max_in_memory_upload_chunks=3`.
- **Image tự build: chỉ 2** (`datafabric/spark:4.1.4-py311`, `datafabric/airflow:3.4.0`). Image airflow dùng chung cho init/test/replayer. Đã build lại để thêm `confluent-kafka 2.16.2`, `wfdb 5.16.0`; container airflow đang chạy **vẫn dùng image cũ** cho tới bước 4.
- **SeaweedFS:** `entrypoint.sh` chỉ thêm identity `replayer` (chỉ đọc `raw-files`) khi có biến `S3_REPLAYER_ACCESS_KEY`. Container hiện tại chưa có biến này, cho tới bước 4.
- **Streaming:** Spark Connect + `trigger(availableNow=True)`, Airflow gọi 15 phút/lần (ADR 0007 thay phần `spark-submit` của ADR 0006). Checkpoint `s3a://spark-checkpoints/stream__tpehg_signal/`: không xoá.
- **NCHS Linked:** guide 24PE23CO có lỗi layout (FHISPX 159, cột `u*` 1330–1345 lấy từ guide 17PE16CO, ADDENDUM địa lý lãnh thổ, `UNDOC_1643`). Đã kiểm trên từng vị trí của cả 8 file thật. Chi tiết ở `docs/sources/nchs_linked.md` mục 7.
- **Kiểm chứng:** UNICEF `NT_BW_LBW` đã đối chiếu toàn bộ 6.573 dòng với API độc lập (khớp 100%). VN 2020 LBW = 6,3112.
- **Lệnh:** chạy test bằng container (`docker compose --profile test run --rm tests`), vì Python trên host thiếu boto3/numpy. Lint: `python -m ruff check . && python -m ruff format --check .`.
- **Windows Git Bash:** lệnh `docker ... exec` có đường dẫn `/opt/...` cần `MSYS_NO_PATHCONV=1`.

## 6. Lịch sử phiên
| Ngày | Việc chính |
|---|---|
| 03/12/2026 | NCHS 2025 + layout; WHO, World Bank, TPEHG; release check; NCHS Linked; Kafka; bỏ M6; code streaming/bảo trì/e2e/runbook (chưa commit) |
