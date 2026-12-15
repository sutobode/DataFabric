# Phase 3I - Contract extended birth-weight outcomes

**Candidate mô tả, chưa publish, không prediction-ready.** Contract `birth_weight_outcome_descriptive_0.1.0` mở rộng KPI cân nặng với VLBW/ELBW; không thay đổi Foundation, không tạo định nghĩa mới và không cấp phê duyệt M4.

## Định nghĩa và mẫu số

- LBW: `birth_weight_g < 2500` g.
- VLBW: `birth_weight_g < 1500` g.
- ELBW: `birth_weight_g < 1000` g.
- Ba flags lồng nhau: `ELBW <= VLBW <= LBW` trong cùng scope.
- Khi `birth_weight_g` NULL, cả ba flags NULL. Mẫu số chung `n_known_bw = COUNT(is_lbw)` phải bằng số bản ghi có cân nặng quan sát được; `n_missing_bw = n_births - n_known_bw`.
- Rate = `100 * event_count / NULLIF(n_known_bw, 0)`. Không dùng births làm mẫu số và không `AVG(rate)` khi roll-up.

Đây là semantics đã có trong Silver/Foundation và được Foundation acceptance kiểm bằng threshold trực tiếp. Phase 3I chỉ aggregate các flags đã validated.

## Input và grain

- Foundation `gold_test_history_2021_2024_01.fact_birth_outcome` snapshot `804635036927490179`.
- Month dimension snapshot `5382557955535977871`; education dimension snapshot `5602034750738763806` được giữ trong bundle lineage dù mart không stratify theo education.
- Ba cohort Phase 3A giữ nguyên, chồng lấn và còn trạng thái `OPEN_M4`.
- Grain: `(publication_id, data_year, cohort_id, period_type, period_key)`.
- `period_type='annual'`, `period_key='ANNUAL'`; hoặc `period_type='monthly'`, `period_key=CAST(birth_month_key AS VARCHAR)`.

Một scan Foundation mỗi năm tạo đồng thời annual/monthly aggregates; month spine giữ đủ 12 tháng. Counts gồm births, known/missing BW, LBW/VLBW/ELBW. Mỗi row mang Foundation publication/snapshots, contract version và serving flags.

## Phạm vi phê duyệt

M4 còn phải phê duyệt cohort headline/sensitivity, cách gọi và vị trí VLBW/ELBW trong KPI catalog, precision/diễn giải xu hướng và việc dùng singleton như sensitivity. Không suy diễn causal, clinical risk hoặc chất lượng chăm sóc từ rate mô tả.

M6 phải áp D-08 trên births, mỗi event và non-event tương ứng, cùng complementary suppression trước public serving. Candidate giữ `suppression_threshold=NULL`, `is_suppressed=NULL`, `is_safe_for_public_serving=FALSE`.
