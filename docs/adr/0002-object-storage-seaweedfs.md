# ADR 0002 — Object storage: SeaweedFS (S3 API) thay MinIO

- Trạng thái: Chấp nhận — 03/12/2026

## Bối cảnh
MinIO bản cộng đồng đã ngừng phát hành image công khai, repo bị archive, còn CVE chưa vá. Cần object storage mã nguồn mở, chạy local, nói giao thức S3 để Iceberg/Spark/Trino dùng.

## Quyết định
- SeaweedFS 4.56 (Apache-2.0), chế độ `weed server -s3` (master + volume + filer + S3 gateway trong một container).
- Chỉ dùng API S3 chuẩn: path-style, static key, `region=us-east-1` (chỉ là cú pháp).
- Mỗi service một key (`admin`, `polaris`, `spark`, `trino`, `ingestion`), quyền giới hạn theo bucket. File `s3.json` sinh từ biến môi trường lúc khởi động (`infra/config/seaweedfs/entrypoint.sh`).
- Bucket: `raw-files`, `staging`, `warehouse`, `spark-checkpoints` (tạo bởi `storage-init`).

| Key | Bucket được đọc/ghi |
|---|---|
| polaris, trino | warehouse |
| spark | warehouse, raw-files, staging, spark-checkpoints |
| ingestion | raw-files, staging |
| admin | toàn quyền (chỉ dùng cho init) |

## Kiểm chứng (M1, 03/12/2026)
`tests/integration/test_m1_storage.py`: put/get, chặn ghi ngoài bucket cho phép, multipart (3×8 MB, SHA-256 khớp), ListObjectsV2 phân trang, DeleteObjects — đạt.

## Hệ quả / rủi ro
- Tương thích S3 với Iceberg S3FileIO / Trino native S3 cần kiểm tiếp ở M2.
- Multipart file > 5 GB (NCHS sau giải nén ~5 GB/năm) chưa thử ở M1 — kiểm ở M4.
- RAM SeaweedFS lúc rảnh ~330 MB / trần 512 MB; theo dõi khi nạp dữ liệu lớn.
