# ADR 0005 — Quy ước tầng Bronze

- Trạng thái: Chấp nhận — 03/12/2026

## Quyết định
- Tên bảng: `bronze.<source>__<table>` (vd `bronze.nchs__natality_us`). Dữ liệu hạn chế: namespace `restricted_<source>_<project>`.
- File gốc lưu nguyên vẹn ở `raw-files/<source>/<version>/` kèm SHA-256. `version` = định danh phát hành của nguồn (NCHS: tên file `.txt` bên trong zip, vì NCHS phát hành lại file).
- Giữ nguyên tên cột và **giá trị mã gốc**: fixed-width cắt theo layout YAML (`ingestion/schemas/`), mọi cột là chuỗi; không ép kiểu, không làm sạch, không lọc.
- Cột kỹ thuật: `_source`, `_source_file`, `_source_version` (partition), `_ingested_at`, `_batch_id`.
- **Tên cột phải duy nhất khi không phân biệt hoa/thường** (Spark, Trino đều case-insensitive; Trino hiển thị chữ thường). Khi nguồn có hai cột chỉ khác hoa/thường hoặc header không hợp lệ (vd SDMX `labels=both`: `SEX` + `Sex`), cột nhãn đổi thành `<MÃ>__label`; header gốc lưu trong **comment cột** Iceberg và trong `docs/sources/<source>.md`.
- Nguồn API không có số phát hành: `version` = ngày logic của lần chạy DAG (`YYYY-MM-DD`); mỗi version là một ảnh chụp đầy đủ, partition theo `_source_version`, ghi bằng overwrite partition (chạy lại cùng version không nhân bản).
- Iceberg format v2; partition mặc định `_source_version`; nguồn lớn partition theo cách truy vấn (NCHS: `data_year`).
- Ghi idempotent: overwrite theo partition hoặc `MERGE INTO`; tham số `--data-year` / `--run-date`.
- Bảng vận hành: `bronze._ingestion_log` (mỗi lần nạp), `bronze._dq_results` (kết quả GX).
- File giải nén tạm ở `staging/`, xoá sau khi DQ đạt.

## "Bronze xong" cho một nguồn
File gốc + SHA-256; tên cột/mã gốc dạng chuỗi; số dòng khớp tài liệu nguồn; chạy lại không nhân bản dữ liệu; có DAG Airflow và kiểm tra DQ.

## Sau MVP
Ghi qua Write–Audit–Publish (branch Iceberg → GX → `fast_forward`).
