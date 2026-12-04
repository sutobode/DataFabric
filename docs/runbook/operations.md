# Runbook — Vận hành MVP

## 1. DAG và lịch
Mọi DAG được tạo ở trạng thái **unpaused** (ADR 0009).

| DAG | Lịch | Ghi chú |
|---|---|---|
| `bronze_bootstrap` | `@once` (tự chạy sau lần `up` đầu tiên) | Trigger phần NCHS còn thiếu (Natality 2020–2025, Linked). Máy đã đủ dữ liệu thì không làm gì. Trigger lại để lấp chỗ trống sau một lượt nạp lỗi |
| `unicef_bronze`, `who_gho_bronze`, `worldbank_bronze` | `@monthly` | Mỗi lần chạy = 1 partition `_source_version` (ngày) |
| `physionet_tpehg_bronze` | `@once` | Bản phát hành tĩnh 1.0.1 |
| `nchs_natality_bronze` | thủ công, `--conf '{"data_year": Y}'` | Ghi đè partition `data_year` (idempotent) |
| `nchs_linked_bronze` | thủ công | Release `2024PE2023CO`, 8 file |
| `nchs_natality_release_check` | `@quarterly` | Chỉ HEAD; **fail = có việc cần làm**: năm mới hoặc file bị CDC phát hành lại |
| `stream_tpehg_signal_bronze` | 15 phút | Kafka → Bronze, `availableNow`, exactly-once theo checkpoint |
| `iceberg_maintenance` | Chủ nhật 03:00 UTC | Compact bảng streaming, rewrite manifests; xoá có điều kiện (mục 4) |

Cảnh báo: mọi task lỗi ghi log `DATAFABRIC ALERT` (`docker compose logs airflow | grep "DATAFABRIC ALERT"`).

## 2. Nạp lại / thêm năm NCHS
- **Nạp lại một năm:** `docker compose exec airflow airflow dags trigger nchs_natality_bronze --conf '{"data_year": 2024}'`. Zip raw được dùng lại nếu CDC chưa đổi file. Partition bị ghi đè, không trùng dòng.
- **Năm mới** (khi `nchs_natality_release_check` báo `new_year`):
  1. Tải User Guide năm mới, chạy `pdftotext -layout`.
  2. Sinh layout bằng `python -m ingestion.tools.nchs_layout …` (lệnh đầy đủ ở `docs/sources/nchs_natality.md` mục 10).
  3. Thêm năm vào `ZIP_NAMES`/`EXPECTED_ROWS` (`ingestion/tools/nchs_layout.py`) và `YEARS` (`ingestion/sources/nchs_natality.py`).
  4. Chạy unit test, commit, trigger DAG.
- Nếu DQ `uncovered_positions_blank` lỗi, file có dữ liệu ở vị trí ngoài layout. Tra User Guide các năm trước rồi bổ sung `EXTRA_FIELDS`. **Không** tắt kiểm tra này.

## 3. Thêm nguồn mới (Bronze)
1. Kiểm tra **điều khoản** (CLAUDE.md mục 6). Nguồn hạn chế vào namespace `restricted_<source>_<project>`.
2. Viết `ingestion/sources/<source>.py` theo mẫu có sẵn:
   - `extract` lưu raw và manifest SHA-256;
   - `load` dùng cột STRING giữ nguyên mã gốc + cột kỹ thuật;
   - `validate` chạy GX/DQ.
3. Một DAG một file trong `orchestration/dags/`. Load nặng thì dùng `pool="spark_heavy"`.
4. Unit test với fixture giả nhỏ trong `tests/fixtures/`, rồi bổ sung test e2e đối chiếu số dòng **theo tài liệu nguồn**.
5. Viết `docs/sources/<source>.md` theo `docs/sources/_template.md`.
6. Sinh lại danh mục Bronze (cũng làm sau khi nạp năm/kỳ mới):
   ```bash
   docker compose exec airflow python -m ingestion.bronze_catalog
   docker compose cp airflow:/tmp/bronze-catalog.md docs/bronze-catalog.md
   ```

## 4. Bảo trì Iceberg
- DAG `iceberg_maintenance` (Chủ nhật 03:00 UTC) bảo trì **mọi bảng trong `bronze`, `silver`, `gold`**: bảng Silver/Gold do nhóm tạo sau được bảo trì tự động, không cần sửa code.
- DAG `iceberg_maintenance` (Chủ nhật 03:00 UTC) **có xoá thật** (chủ dự án duyệt 04/12/2026): `airflow-init` đặt Variable `iceberg_maintenance_apply_deletes=true` nếu biến chưa có. Chỉ xoá snapshot cũ hơn 60 ngày, luôn giữ tối thiểu 5 snapshot.
- Muốn tạm dừng xoá (chỉ báo cáo, file mồ côi chạy dry-run):
  ```bash
  docker compose exec airflow airflow variables set iceberg_maintenance_apply_deletes false
  ```
  `airflow-init` không ghi đè giá trị đã đặt.
- File mồ côi trẻ hơn 60 ngày không bao giờ bị xoá (có thể là lần ghi đang chạy).
- **Thời gian lưu giữ khoảng 2 tháng** (chủ dự án chốt 04/12/2026, `RETENTION_DAYS = 60` trong `common/iceberg_maintenance.py`): time travel và rollback về bất kỳ phiên bản nào trong 60 ngày gần nhất.

## 5. Streaming
- Phát lại từ đầu: `docker compose restart signal-replayer`. Lần phát mới có `session` mới; Silver khử trùng theo session.
- Đổi bản ghi/tốc độ: sửa `REPLAY_RECORDS`, `REPLAY_SPEED`, `REPLAY_LOOP` trong `.env`, rồi chạy `docker compose up -d signal-replayer`.
- **Không xoá** `s3://spark-checkpoints/stream__tpehg_signal/` khi chưa reset bảng, nếu không sẽ đọc lại toàn bộ topic và tạo dòng trùng.
- DAG dừng quá 7 ngày (retention Kafka) thì job lỗi vì mất offset. Xử lý: xác nhận chấp nhận mất dữ liệu, rồi reset checkpoint và bảng.

## 6. Lỗi thường gặp
| Triệu chứng | Nguyên nhân | Xử lý |
|---|---|---|
| `Connection refused` tới `seaweedfs:8333` khi Spark ghi NCHS | SeaweedFS bị OOM (exit 137) | Đã đặt `mem_limit` 1g + `GOMEMLIMIT`. Kiểm tra `docker inspect -f '{{.State.OOMKilled}}' datafabric-seaweedfs-1`; không chạy 2 load NCHS song song (pool `spark_heavy`) |
| Task Airflow `stage_*` bị kill | RAM airflow 2g | Không tăng `max_in_memory_upload_chunks`; kiểm tra `docker stats` |
| Task kẹt ở `scheduled` | Pool `spark_heavy` chưa tạo | `docker compose up -d airflow-init` |
| DQ `row_count_matches_user_guide` lỗi | CDC phát hành lại file | Kiểm tra guide mới, cập nhật `EXPECTED_ROWS`/layout |
| Bảng streaming không có dòng mới | Replayer đang chờ file WFDB (log `waiting for … TPEHG files`) hoặc đã phát xong | Chờ DAG `physionet_tpehg_bronze` chạy xong, replayer tự phát. Muốn phát lại: `docker compose restart signal-replayer`. Xem `docker compose logs signal-replayer` |
| Airflow hiện 1 lần chạy đỏ của `iceberg_maintenance` (03/12/2026) | Lần chạy thử khi phát triển, trước khi sửa: `remove_orphan_files` liệt kê file qua Hadoop, không có driver cho scheme `s3` (`UnsupportedFileSystemException: No FileSystem for scheme "s3"`). Code hiện tại liệt kê qua `s3a://` (`_listing_location` trong `common/iceberg_maintenance.py`) | Không cần làm gì: các lần chạy sau đều thành công. Nếu lỗi này xuất hiện lại, kiểm tra `iceberg_maintenance.py` còn truyền `location => 's3a://…'` |
| Thiếu RAM | Docker Desktop < 12 GB | `docker compose stop kafka-ui signal-replayer`; nạp NCHS từng năm |
