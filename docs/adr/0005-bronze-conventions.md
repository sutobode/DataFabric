# ADR 0005 — Quy ước tầng Bronze

- Trạng thái: Chấp nhận — 03/12/2026

## Quyết định
- Tên bảng: `bronze.<source>__<table>` (vd `bronze.nchs__natality_us`). Dữ liệu hạn chế: namespace `restricted_<source>_<project>`.
- File gốc lưu nguyên vẹn ở `raw-files/<source>/<version>/` kèm SHA-256. `version` = định danh phát hành của nguồn (NCHS: tên file `.txt` bên trong zip, vì NCHS phát hành lại file).
- Giữ nguyên tên cột và **giá trị mã gốc**: fixed-width cắt theo layout YAML (`ingestion/schemas/`), mọi cột là chuỗi; không ép kiểu, không làm sạch, không lọc.
- Cột kỹ thuật: `_source`, `_source_file`, `_ingested_at`, `_batch_id`.
- Iceberg format v2; partition theo cách truy vấn (NCHS: `data_year`).
- Ghi idempotent: overwrite theo partition hoặc `MERGE INTO`; tham số `--data-year` / `--run-date`.
- Bảng vận hành: `bronze._ingestion_log` (mỗi lần nạp), `bronze._dq_results` (kết quả GX).
- File giải nén tạm ở `staging/`, xoá sau khi DQ đạt.

## "Bronze xong" cho một nguồn
File gốc + SHA-256; tên cột/mã gốc dạng chuỗi; số dòng khớp tài liệu nguồn; chạy lại không nhân bản dữ liệu; có DAG Airflow và kiểm tra DQ.

## Sau MVP
Ghi qua Write–Audit–Publish (branch Iceberg → GX → `fast_forward`).
