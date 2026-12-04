# ADR 0011 — Commit `.env` của stack local vào Git

- Trạng thái: Chấp nhận — 04/12/2026 (quyết định của chủ dự án)
- Thay thế một phần: ADR 0001 ("Secret trong `.env`, không commit"), CLAUDE.md mục 2 (dòng Secret) và mục 6

## Bối cảnh
Mỗi thành viên chạy lakehouse trên máy mình (cách A, `docs/runbook/teamwork.md`) và nhận Bronze qua snapshot (ADR 0010). Dữ liệu trong snapshot chỉ mở được với đúng bộ secret đã tạo ra nó, nên trước đây thành viên phải lấy `.env` ra khỏi snapshot trước khi nhập. Chủ dự án muốn repo chạy được ngay sau khi clone, bớt bước thủ công.

Các secret trong `.env` đều sinh ngẫu nhiên (`infra/scripts/gen_env.py`) và chỉ dùng cho các service nội bộ của stack. Mọi cổng chỉ bind `127.0.0.1`, MVP không mở ra mạng. File không chứa token dịch vụ ngoài hay thông tin cá nhân.

## Quyết định
- Commit `.env` (bộ secret khớp snapshot hiện hành `datafabric-snapshot-20261204T033805Z.tar`) vào repo.
- `detect-secrets` bỏ qua `.env`; mọi credential khác (token dịch vụ ngoài, keytab, chứng chỉ, mật khẩu cá nhân) vẫn **cấm** commit.
- `gen_env.py` không ghi đè `.env` đã có, nên cách nạp từ đầu (`local-setup.md` 3B) dùng luôn `.env` trong repo.

## Hệ quả
- Thành viên: clone → chép snapshot vào `backups/` → `snapshot-import` → `docker compose up -d`. Bước lấy `.env` từ snapshot thành tuỳ chọn.
- Repo public nên ai cũng đọc được các secret này. Chấp nhận được **chỉ khi** stack chạy local, cổng bind `127.0.0.1`.
- **Bắt buộc trước khi mở cổng ra mạng hoặc dựng máy chủ dùng chung (cách B, Sau MVP):** sinh bộ secret mới, xuất snapshot mới, đưa `.env` ra khỏi Git (`git rm --cached .env`) và thêm lại vào `.gitignore`. Lịch sử Git vẫn giữ bộ secret cũ, nên bộ cũ coi như đã lộ, không được dùng lại.
- Xuất snapshot từ máy có `.env` khác repo thì phải commit `.env` mới cùng lúc, nếu không lệnh nhập sẽ báo secret không khớp.
