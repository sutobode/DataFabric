# Phase 3G - BMI và gestational weight gain handoff

## Trạng thái

**Lịch sử blocker đã đóng về kỹ thuật ngày 16/12/2026.** Silver 0.3.0 đã bổ sung recode, status và reference mapping; Phase 3G đã tạo candidate descriptive chưa publish. Contract/kết quả/handoff hiện hành: `phase3g-anthropometry-contract.md`, `phase3g-results.md`, `phase3g-m4-m6-handoff.md`.

Blocker ban đầu: NCHS có recode nguồn `BMI_R` (vị trí 287) và `WTGAIN_REC` (306), xuất hiện trong layout Bronze 2016-2025. Tuy nhiên Silver snapshot đã duyệt `4595227908151560540` chỉ expose `bmi`, `bmi_status`, `weight_gain_lb`, `weight_gain_lb_status`:

- `nchs_raw_columns()` không mang `bmi_r`/`wtgain_rec` vào staging.
- `silver.maternal_factor` và schema contract không có hai recode.
- `ref__nchs_code` không có code/label/effective-year cho hai recode.
- Foundation snapshot `804635036927490179` không có BMI/weight-gain fields.

Vì vậy Gold không thể dùng recode nguồn với lineage/status đã kiểm chứng mà không thay đổi Silver contract và tạo snapshot mới. Không được tự dựng ngưỡng từ continuous values.

## Profiling read-only 2021-2024

BMI valid có 565-569 mức/năm (13,0-69,9), unknown 74.471-89.358. Weight gain valid có 99 mức (0-98 lb; 98 = >=98), unknown 101.583-109.109. `not_reported` có 5.638-9.474 rows/năm và vẫn giữ raw value ở phần lớn rows. Raw-value mart sẽ có cardinality cao và dễ diễn giải sai.

## Quyết định còn cần trước publication

M4 phải duyệt:

1. Dùng đúng recode NCHS nào, code/label/order và effective years; source-defined không đồng nghĩa business-approved.
2. Eligibility và cách hiển thị `unknown`, `not_reported`, retained raw value; không biến missing thành category lâm sàng.
3. Diễn giải `WTGAIN_REC` là tăng cân tuyệt đối nguồn, không phải khuyến nghị tăng cân theo BMI/tuổi thai.
4. Cohort, suppression và dashboard use case; không causal/predictive/clinical claim.

M2/Silver đã hoàn tất recode, status/reporting semantics, reference codebook và snapshot 0.3.0 mà không sửa snapshot cũ. Gold đã dùng pattern create-only và exact reconciliation; các quyết định M4 ở trên vẫn mở trước publication/serving.
