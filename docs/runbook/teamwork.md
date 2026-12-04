# Runbook — Làm việc nhóm trên lakehouse

Nhiều thành viên cùng khai thác lakehouse, cùng xây Silver/Gold.

> **Phạm vi bàn giao:** lakehouse chạy được và có sẵn Bronze, gồm mục 1.1 (nhận hệ thống + dữ liệu), 1.3 (đồng bộ Bronze), 1.4 (khôi phục bảng), mục 2 (quy tắc dữ liệu). Silver, Gold, khai thác model, BI do các thành viên phụ trách tự quyết. Quy trình Git (mục 1.2) và vai trò (mục 3) chỉ là **gợi ý**.

Có hai cách tổ chức:
- **Cách A** dùng được ngay với MVP.
- **Cách B** cần làm thêm phần xác thực (Sau MVP), chỉ triển khai khi nhóm thống nhất.

| | A. Mỗi người một bản (hiện hành) | B. Một máy chủ dùng chung (Sau MVP) |
|---|---|---|
| Dữ liệu | Mỗi máy một lakehouse, Bronze giống nhau nhờ snapshot | Một lakehouse, mọi người truy cập qua mạng nội bộ |
| Chia sẻ kết quả | Qua **Git**: model dbt, job, DAG. Ai chạy cũng ra cùng bảng | Bảng Silver/Gold dùng chung ngay |
| Yêu cầu mỗi máy | Docker, ≈ 16 GB RAM, ≥ 40 GB đĩa trống | Chỉ cần client (DBeaver, Python) |
| Bảo mật | Mọi cổng chỉ bind `127.0.0.1` nên an toàn | Phải bật đăng nhập và mã hoá trước khi mở cổng |
| Trạng thái | ✅ Sẵn sàng | ⏳ Chưa làm (mục 4) |

## 1. Cách A: mỗi người một bản

### 1.1 Thành viên mới vào nhóm
1. Clone repo: `git clone https://github.com/sutobode/DataFabric.git`.
2. Nhận file snapshot mới nhất từ người giữ dữ liệu, qua ổ chung hoặc USB. **Không** dùng GitHub, email hay kênh công khai, vì file chứa dữ liệu cá thể NCHS.
3. Nhập snapshot theo `docs/runbook/snapshot.md` mục 2. Sau khoảng 10 phút là có đủ Bronze.
   - Không có snapshot thì dựng từ đầu theo `docs/runbook/local-setup.md`: Bronze tự nạp trong khoảng 6–7 giờ.
4. Kiểm tra: `docker compose --profile test run --rm e2e`, phải đạt hết.
5. Đọc `docs/handoff.md` (bẫy dữ liệu) và `transform/README.md` (viết model dbt).

### 1.2 Quy trình Git cho Silver/Gold
- Nhánh mặc định là `master`. Mỗi việc làm trên **một nhánh riêng**, ví dụ `silver/country-indicator` hay `gold/mart-ptb-rate`. Gộp vào `master` qua Pull Request, có ít nhất 1 người review.
- Trước khi mở PR:
  - `docker compose exec airflow dbt build -s <model>+` chạy đạt, gồm cả test;
  - `docker compose --profile test run --rm tests` đạt;
  - lint đạt (`pre-commit run --all-files`, hoặc `ruff check` và `ruff format --check`).
- **Chia việc theo bảng** để tránh sửa trùng file. Mỗi bảng Silver/Gold có một người chịu trách nhiệm. Ghi phân công vào Backlog trong `TASKS.md`.
- **Đặt tên** theo CLAUDE.md mục 3: `silver.<entity>`, `gold.<fact|dim|mart|ml>_<name>`. Bảng thử nghiệm cá nhân đặt tiền tố `zz_<tên>_`, không merge vào `master`.
- **Đổi tên/xoá cột** của bảng đã có người dùng: viết ADR, báo cả nhóm.
- **Không commit:** `backups/`, file `.tar`, dữ liệu tải về, kết quả chứa số liệu cá thể.
- Mỗi bảng mới có tài liệu: mô tả cột trong `schema.yml` của dbt, và `docs/silver/<entity>.md` nếu cần giải thích nghiệp vụ.

### 1.3 Giữ dữ liệu đồng bộ giữa các máy
- **Bronze:** chỉ **một người giữ dữ liệu**, thường là người chạy máy mạnh nhất, nạp và xuất snapshot. Làm lại sau mỗi lần nạp quan trọng (năm NCHS mới, kỳ WHO/UNICEF mới) và báo nhóm tên file mới.
  - Các DAG hằng tháng vẫn chạy trên từng máy, nên số version API (`_source_version`) có thể khác nhau giữa các máy. Silver luôn lấy `max(_source_version)` nên kết quả vẫn thống nhất nếu cùng kỳ.
  - Muốn số liệu khớp tuyệt đối khi đối chiếu báo cáo, ghi rõ tên snapshot đã dùng.
- **Silver/Gold:** không chép giữa các máy. Mỗi người `git pull` rồi chạy `dbt build`: cùng code + cùng Bronze sẽ ra cùng kết quả.
- **Nhận snapshot mới khi máy đã có dữ liệu:** lệnh nhập từ chối ghi đè. Phải xoá dữ liệu cũ của **máy mình**:
  ```bash
  docker compose down -v     # xoá TOÀN BỘ dữ liệu trên máy này
  ```
  Sau đó nhập lại theo `snapshot.md` mục 2. Silver/Gold được dựng lại bằng `dbt build` từ code trên Git. Chỉ làm vậy khi trên máy không còn gì chưa commit.

### 1.4 Khôi phục khi lỡ làm hỏng bảng
Iceberg giữ lịch sử phiên bản bảng **60 ngày** (DAG `iceberg_maintenance`, giữ tối thiểu 5 snapshot gần nhất):
```sql
-- Trino: xem lịch sử, rồi đọc bảng tại một thời điểm
SELECT snapshot_id, committed_at, operation FROM lakehouse.silver."birth_event$snapshots" ORDER BY committed_at DESC;
SELECT * FROM lakehouse.silver.birth_event FOR TIMESTAMP AS OF TIMESTAMP '2026-12-04 08:00:00 UTC';
SELECT * FROM lakehouse.silver.birth_event FOR VERSION AS OF <snapshot_id>;
-- Quay bảng về một snapshot cũ (đã thử trên Trino 484)
ALTER TABLE lakehouse.silver.birth_event EXECUTE rollback_to_snapshot(<snapshot_id>);
```
Với Silver/Gold, cách đơn giản nhất thường là chạy lại `dbt build` từ code đúng.

## 2. Quy tắc dữ liệu khi làm nhóm (bắt buộc)
- Mọi thành viên đọc `docs/compliance.md` trước khi dùng dữ liệu.
- NCHS: cấm tái định danh, cấm liên kết bản ghi với nguồn cá thể khác.
- Snapshot và `.env` chỉ lưu trên máy của thành viên trong nhóm. Ai rời nhóm thì xoá bản sao của mình.
- Kết quả đưa ra ngoài nhóm (báo cáo, slide, dashboard): chỉ là số tổng hợp, **ẩn ô < 10**, ghi nguồn (PhysioNet ODC-By, World Bank CC BY 4.0, WHO, UNICEF).
- Dữ liệu hạn chế (DHS, MICS, MIMIC…) **chưa được nạp** trong MVP. Khi nạp phải có phân quyền (cách B) và namespace `restricted_*`.

## 3. Vai trò gợi ý
Hướng dẫn chi tiết cho từng vai trò Silver, Gold, Model, Visualization: `docs/team-guide.md`.

| Vai trò | Việc |
|---|---|
| Người giữ dữ liệu | Theo dõi DAG Bronze và cảnh báo `DATAFABRIC ALERT`; xuất snapshot; nạp năm NCHS mới (`operations.md` mục 2) |
| Người phụ trách bảng | Model dbt hoặc job Spark, test, tài liệu cho bảng của mình |
| Reviewer | Review PR: đúng định nghĩa (`definitions.md`), không gộp chỉ số khác phương pháp, có test, có ghi nguồn |

## 4. Cách B: máy chủ dùng chung (chưa làm, cần nhóm thống nhất)
Một máy mạnh chạy stack, các thành viên kết nối qua mạng nội bộ. **Không chỉ đổi `127.0.0.1` thành `0.0.0.0`**, vì Trino và Airflow MVP không có đăng nhập: ai trong mạng cũng đọc được và xoá được dữ liệu NCHS. Cần làm theo CLAUDE.md mục 2.2:
1. Xác thực: Keycloak, cùng Caddy làm HTTPS và cửa ngõ duy nhất. Bản tối thiểu là password file cho Trino và tài khoản cho Airflow.
2. Phân quyền: Trino file-based access control (ai được ghi `silver`/`gold`, ai chỉ đọc), Polaris RBAC.
3. Audit truy cập (log). Bắt buộc trước khi có dữ liệu hạn chế.
4. Viết ADR, cập nhật ngân sách RAM, thêm e2e kiểm tra người không đăng nhập bị từ chối.

Khi nhóm chọn cách B, yêu cầu làm hạng mục "Xác thực / HTTPS" và "Phân quyền" trong `TASKS.md` mục Sau MVP.
