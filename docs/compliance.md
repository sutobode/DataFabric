# Tuân thủ pháp lý & điều khoản dữ liệu

Đây là ràng buộc bắt buộc, không phải khuyến nghị. Khi chưa rõ điều khoản của một nguồn: **dừng và hỏi** trước khi nạp.

## 1. Pháp lý Việt Nam (áp dụng khi có dữ liệu trong nước)
- Luật Bảo vệ dữ liệu cá nhân **91/2025/QH15** và **Nghị định 356/2025/NĐ-CP** (hiệu lực 01/01/2026, thay Nghị định 13/2023).
- Nghị định **102/2025/NĐ-CP** về dữ liệu y tế.
- Luật Khám bệnh, chữa bệnh **15/2023/QH15** (hồ sơ bệnh án).
- Dữ liệu sức khỏe là **dữ liệu cá nhân nhạy cảm** → cần cơ sở pháp lý, tối thiểu hoá, phân quyền, ghi log truy cập.

## 2. Điều khoản theo nguồn

| Nguồn | Điều khoản chính | Cách thực thi trong lakehouse |
|---|---|---|
| CDC NCHS | Cấm mọi nỗ lực tái định danh; cấm liên kết với dữ liệu định danh cá nhân | Không join NCHS với nguồn cá thể khác ở mức bản ghi; không thêm cột địa lý suy luận |
| DHS, IHME, NICHD DASH | Cấm phân phối lại; chỉ dùng cho dự án đã đăng ký | Namespace `restricted_<source>_<project>`; chỉ user được duyệt; không lên dashboard dùng chung |
| MIMIC, PIC (PhysioNet credentialed) | DUA, đào tạo CITI | Như trên |
| PhysioNet open (TPEHG, CTU-CHB) | ODC-By | Ghi nguồn khi sử dụng/công bố |
| UCI | CC BY 4.0 | Ghi nguồn |
| World Bank | CC BY 4.0 | Ghi nguồn |
| WHO, UNICEF | Điều khoản sử dụng của tổ chức | Ghi nguồn |

## 3. Công bố kết quả
- Dashboard / mart công bố: **ẩn ô có số đếm nhỏ** (< 10, cấu hình được).
- Không xuất dữ liệu cá thể ra ngoài lakehouse.

## 4. Repo & secret
- `.env` của stack local được commit theo ADR 0011 (secret chỉ dùng nội bộ, cổng bind `127.0.0.1`; phải thay và bỏ khỏi Git trước khi mở cổng ra mạng). Không commit credential khác, keytab, chứng chỉ, dữ liệu tải về (`data/`, `*.zip`, `*.parquet`). `.gitignore` + `detect-secrets` (pre-commit).
- Test chỉ dùng dữ liệu giả nhỏ trong `tests/fixtures/`.
- Key S3 riêng cho từng service, quyền giới hạn theo bucket (ADR 0002).

## 5. Chia sẻ dữ liệu trong nhóm (snapshot)
- File snapshot (`docs/runbook/snapshot.md`) chứa **toàn bộ dữ liệu Bronze cấp cá thể** (NCHS) và **secret** (`.env`).
- Chỉ chuyển giữa thành viên trong nhóm qua kênh nội bộ (ổ chung, USB). Không đưa lên GitHub, email, cloud hay nơi công khai.
- Người nhận phải tuân thủ toàn bộ mục 2–3. Ai rời nhóm thì xoá bản sao của mình (file `.tar`, `.env`, volume Docker).
- Quy trình làm việc nhóm: `docs/runbook/teamwork.md` mục 2.

## 6. Trạng thái MVP
MVP chỉ nạp nguồn công khai (mục 1 `docs/data-sources.md`). Trino MVP chưa có xác thực và chỉ bind `127.0.0.1` — **không nạp dữ liệu hạn chế** trước khi có Keycloak + phân quyền (Sau MVP).
