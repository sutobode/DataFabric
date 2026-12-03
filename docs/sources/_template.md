# <Tên nguồn> — tài liệu Bronze

> Đối tượng đọc: nhóm làm Bronze → Silver. Mục tiêu: đọc xong file này là dùng được dữ liệu Bronze **mà không cần hỏi lại** người nạp.
> Bắt buộc cho tiêu chí "Bronze xong" (TASKS.md). Cập nhật mỗi khi nguồn phát hành phiên bản mới.

## 1. Tóm tắt
- Tổ chức phát hành, mô tả ngắn, vai trò với PTB / LBW.
- Đơn vị quan sát (cá thể ca sinh / quốc gia–năm / bản ghi tín hiệu…), phạm vi thời gian, phạm vi địa lý.
- Bảng Bronze: `bronze.<source>__<table>` — 1 dòng = …

## 2. Truy cập & phiên bản
| Mục | Giá trị |
|---|---|
| URL / endpoint | |
| Định dạng gốc | |
| Phiên bản đã nạp (`<version>`) | |
| Đường dẫn raw | `raw-files/<source>/<version>/…` |
| SHA-256 file gốc | |
| Ngày tải | |
| Tài liệu gốc (User Guide, codebook…) | link + trang |

## 3. Điều khoản sử dụng
License, nghĩa vụ ghi nguồn, hạn chế (tái định danh, liên kết, phân phối lại). Namespace (`bronze` hay `restricted_*`).

## 4. Số dòng đối chiếu
| Phân vùng (năm / file) | Số dòng theo tài liệu nguồn | Số dòng Bronze | Khớp |
|---|---|---|---|

## 5. Từ điển cột
Mọi cột nguồn là **chuỗi, giữ mã gốc**. Cột kỹ thuật: `_source`, `_source_file`, `_ingested_at`, `_batch_id` (+ partition nếu có).

| Cột | Vị trí (fixed-width) / đường dẫn JSON | Ý nghĩa | Bảng mã / đơn vị | Giá trị thiếu / "không rõ" | Năm có hiệu lực |
|---|---|---|---|---|---|

Bảng mã dài → tách mục 5.x hoặc trỏ tới `ingestion/schemas/<source>*.yaml`.

## 6. Biến cốt lõi cho PTB / LBW
Tuổi thai (biến nào, phương pháp ước tính), cân nặng khi sinh (đơn vị, cách đo), cách tính PTB/LBW/SGA từ Bronze, kết quả kiểm tra hợp lý (vd tỷ lệ PTB so với số công bố).

## 7. Lưu ý chất lượng & bẫy
Thay đổi định nghĩa / mã theo năm, giá trị đặc biệt (9999, 99…), dòng tổng hợp vùng lẫn quốc gia, ước tính mô hình vs số đo, khác biệt với nguồn khác.

## 8. Gợi ý ánh xạ Silver
| Cột Bronze | Thực thể / cột Silver đề xuất | Biến đổi | Ghi chú (`ga_method`, `bw_method`, quality_flags…) |
|---|---|---|---|

## 9. Kiểm tra DQ đang chạy
Danh sách kiểm tra GX, mức `error` / `warning`.

## 10. Lịch sử thay đổi
| Ngày | Phiên bản | Thay đổi |
|---|---|---|
