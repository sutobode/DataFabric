# ADR 0003 — Catalog: Apache Polaris (Iceberg REST) trên PostgreSQL

- Trạng thái: Chấp nhận — 03/12/2026

## Bối cảnh
Spark và Trino cần dùng chung một catalog Iceberg, chuẩn REST, có RBAC để mở rộng phân quyền sau MVP. Nessie đã cân nhắc nhưng Polaris là Iceberg REST "gốc" và có RBAC sẵn.

## Quyết định
- Apache Polaris 1.9.1 (Apache-2.0), persistence `relational-jdbc` trên PostgreSQL, database `polaris`, schema `polaris` (đặt qua `currentSchema` trong JDBC URL).
- Bootstrap realm `POLARIS` bằng `apache/polaris-admin-tool` (service một lần, idempotent — admin-tool bỏ qua realm đã tồn tại, exit 0).
- `polaris-init`: tạo catalog `lakehouse` (INTERNAL, `s3://warehouse/`, `pathStyleAccess=true`, `stsUnavailable=true`, endpoint SeaweedFS), cấp `CATALOG_MANAGE_CONTENT` cho `catalog_admin`, tạo namespace `bronze`, `silver`, `gold`.
- Không credential vending: Spark/Trino dùng key S3 riêng; header `X-Iceberg-Access-Delegation` không dùng.
- MVP: Spark và Trino xác thực bằng root principal; principal riêng theo engine + RBAC chi tiết là Sau MVP.
- Giữ mặc định `DROP_WITH_PURGE_ENABLED=false` (an toàn): drop bảng không xoá file; dọn file bằng `remove_orphan_files` hoặc thủ công có xác nhận.

## Phát hiện khi triển khai
- Polaris 1.9.1 đặt `currentSchema=POLARIS_SCHEMA` mặc định và **không tự tạo schema** → bootstrap lỗi `no schema has been selected to create in`. Khắc phục: script init PostgreSQL tạo `CREATE SCHEMA polaris AUTHORIZATION polaris`, JDBC URL thêm `?currentSchema=polaris`.
- Image Polaris không có `curl`/`wget`: healthcheck dùng `bash /dev/tcp` tới cổng quản trị 8182 `/q/health/ready`.

## Kiểm chứng
`tests/integration/test_m1_catalog.py`: cấu hình catalog, namespace, tạo bảng v2 qua REST (metadata ghi vào SeaweedFS bằng key của Polaris), drop — đạt.
