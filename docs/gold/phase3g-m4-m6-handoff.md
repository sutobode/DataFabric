# Phase 3G - Bàn giao M4/M6

## M4

Candidate đủ dữ liệu cho phân tích mô tả chưa publish, nhưng **không có phê duyệt M4 mới**. Approval ngày 10/12/2026 chỉ bao phủ release/snapshots cũ và loại các factor ngoài tuổi/học vấn khỏi phạm vi. D-01, D-03, D-05 và D-08 được tái sử dụng như convention kỹ thuật, không được ghi thành approval cho BMI/weight gain.

M4 cần quyết định trước publication:

1. Có đưa hai factor nguồn vào báo cáo hay không, cohort so sánh và category tham chiếu.
2. Cách diễn giải missing strata; không xếp hạng `unknown`/`not_reported` như category lâm sàng.
3. Xác nhận `WTGAIN_REC` chỉ là tăng cân tuyệt đối, không phải đạt/không đạt khuyến nghị.
4. Diễn giải chỉ là association mô tả, không causal, predictive hoặc clinical.

## M6

Mart đã có code/order/nhãn song ngữ, counts, observed denominators, missingness và rates. Hiện `is_safe_for_public_serving=false`, `suppression_threshold=NULL`, `is_suppressed=NULL`. Profiling theo D-08 không tìm thấy ô 1–9, nhưng M6 vẫn phải hiện thực và kiểm complementary suppression nếu product được duyệt phục vụ.

Không dùng trực tiếp candidate cho dashboard công khai; không AVG rate khi roll-up và không cộng giữa cohort/factor.
