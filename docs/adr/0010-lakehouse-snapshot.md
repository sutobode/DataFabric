# ADR 0010 — Snapshot lakehouse để chia sẻ Bronze trong nhóm; bảo trì giữ 2 tháng

- Trạng thái: Chấp nhận — 04/12/2026 (chủ dự án duyệt)
- Thay đổi: `infra/compose/snapshot.yml`, `infra/scripts/snapshot.sh`, `compose.yaml`, `.gitignore`, `infra/compose/orchestration.yml` (`airflow-init`), `common/iceberg_maintenance.py`

## Bối cảnh
- Nhóm cùng khai thác lakehouse. Máy mới tự nạp Bronze (ADR 0009), nhưng mất 6–7 giờ và phụ thuộc vào việc nguồn còn truy cập được. Ví dụ, endpoint OData của WHO đang trong lộ trình ngừng.
- Dữ liệu không được đưa vào Git (CLAUDE.md mục 6).
- Volume dữ liệu gắn với secret trong `.env`: mật khẩu PostgreSQL, principal Polaris, key S3 trong cấu hình SeaweedFS, Kafka cluster id. Chép volume sang máy khác mà dùng `.env` khác thì service không khởi động được.

## Quyết định
- **Snapshot = volume `pg-data` + `seaweedfs-data` + `kafka-data` + `.env`**, đóng thành một file `tar` kèm SHA-256, ghi vào `./backups/` (git-ignored).
  - Không gồm log Airflow.
  - Kafka đi cùng checkpoint streaming, để không phát sinh lỗi mất offset.
- Hai service một lần chạy, profile `snapshot`: `snapshot-export` và `snapshot-import`.
  - Image `${PYTHON_IMAGE}` (đã pin), `network_mode: none`, chạy với quyền root để giữ owner của file.
  - Không cần cài công cụ nào ngoài Docker.
- **An toàn:**
  - Lệnh xuất từ chối chạy khi PostgreSQL đang chạy (còn `postmaster.pid`), vì như vậy snapshot sẽ hỏng.
  - Lệnh nhập kiểm checksum và từ chối khi volume đích đã có dữ liệu, nên không bao giờ ghi đè.
  - Lệnh nhập bắt buộc `.env` trùng với snapshot, chỉ được khác `COMPOSE_PROJECT_NAME`.
- **Bảo trì Iceberg:** xoá thật được bật (`airflow-init` đặt `iceberg_maintenance_apply_deletes=true` nếu chưa có). Thời gian giữ là **60 ngày** (`RETENTION_DAYS`), luôn giữ 5 snapshot gần nhất. File mồ côi chỉ xoá khi cũ hơn 60 ngày. Nhóm có thể time travel hoặc rollback một bảng về trạng thái bất kỳ trong khoảng 2 tháng gần nhất.

## Phương án đã cân nhắc
- **Đưa snapshot lên GitHub Release hoặc LFS:** bị loại. File có secret, vượt giới hạn 2 GB mỗi file, và là dịch vụ ngoài.
- **`pg_dump` cùng `weed backup` theo từng service:** bị loại. Nhiều bước hơn, dễ lệch giữa catalog và file. Chép nguyên volume khi stack đã dừng là nhất quán và đơn giản.

## Hệ quả
- Đo ngày 04/12/2026: xuất mất khoảng 10 phút, file 3,6 GB; nhập mất khoảng 7 phút. Stack khôi phục từ snapshot đạt 38/38 e2e.
- Người giữ snapshot giữ secret của máy nguồn. Lộ file thì phải coi các secret đó là đã lộ. Ở MVP, mọi cổng chỉ bind `127.0.0.1`, nên rủi ro thấp.
- Snapshot là ảnh tĩnh: sau khi nhập, mỗi máy chạy độc lập và không đồng bộ với nhau.
