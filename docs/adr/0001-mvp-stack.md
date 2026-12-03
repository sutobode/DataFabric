# ADR 0001 — Stack MVP: 100% mã nguồn mở, Docker Compose một host

- Trạng thái: Chấp nhận — 03/12/2026
- Phạm vi: toàn dự án

## Bối cảnh
Lakehouse dữ liệu PTB/LBW cần chạy trên một máy cá nhân (32 GB, Windows + WSL2 `memory=26GB`, Docker Desktop). Yêu cầu: chỉ dùng phần mềm license OSI, không dùng dịch vụ cloud/SaaS, toàn bộ là code, bật bằng **một lệnh** `docker compose up -d`.

## Quyết định
- MVP: SeaweedFS 4.56, PostgreSQL 17, Apache Polaris 1.9.1, Iceberg 1.12.0 (format v2), Spark 4.1.4 (standalone + Spark Connect + Structured Streaming), Trino 484, Airflow 3.4.0 (LocalExecutor), GX Core 1.25.x, Kafka 4.3.2 KRaft + kafka-ui, Superset 6.1.0, JupyterLab 4.
- `compose.yaml` ở gốc repo `include` các file trong `infra/compose/`; service MVP không gắn profile; profile `test` chỉ cho container test.
- Khởi tạo (bucket, bootstrap Polaris, catalog/namespace, topic) là service chạy một lần, idempotent, nối bằng `depends_on: service_completed_successfully`.
- Secret trong `.env` (không commit); `.env.example` giá trị giả.
- Không dùng Makefile, CI server, MLflow, Kubernetes, Ranger.

## Hệ quả
- Một host ⇒ không có HA; chấp nhận cho MVP.
- Thành phần Sau MVP (OpenMetadata, Keycloak/Caddy, monitoring, Kafka Connect, WAP…) thêm sau bằng file compose riêng, không phải làm lại MVP.
- Mỗi service có `mem_limit`; tổng trần MVP ≈ 23 GB.
