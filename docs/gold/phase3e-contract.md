# Phase 3E - Extended Gold analytical factors

**Candidate mô tả, chưa publish, không prediction-ready.** Contract `extended_factor_descriptive_0.1.0` chỉ tính liên hệ PTB/LBW thô theo từng factor; không cross-tab factor, regression, suy luận nhân quả hay tuyên bố nguy cơ lâm sàng.

## Input và grain

- Foundation: `gold_test_history_2021_2024_01.fact_birth_outcome` snapshot `804635036927490179`.
- Silver: `silver.maternal_factor` snapshot `4595227908151560540`.
- Năm 2021-2024; ba cohort Phase 3A giữ nguyên và chồng lấn.
- Grain mart: `(publication_id, data_year, cohort_id, factor_name, stratum_key)`.
- Eligibility chỉ khi status là `valid`/`imputed` và value khác NULL. Value của nhóm ineligible không lộ thành category; được đếm ở `n_retained_ineligible_value`.

## Factors

Danh mục tập trung trong `extended_factor_definitions`: age group nguồn; race6, Hispanic, race-Hispanic; marital; payer; prenatal start month/visits; pre/gestational diabetes; pre/gestational hypertension; eclampsia; prior PTB; infertility treatment, fertility drugs, ART; prior cesarean; smoking; WIC.

Giữ riêng `valid`, `imputed`, `unknown`, `not_reported`, `not_applicable`, `invalid`, `not_in_layout`. Boolean dùng giá trị nguồn `true/false`; fertility component giữ `not_applicable`. Không tạo clinical bins.

## Measures và lineage

Mart lưu births, PTB/LBW numerator, observed GA/BW denominator, outcome missing, factor eligible/ineligible và từng nhóm missing status; rate = numerator / observed denominator. Mỗi row mang Foundation publication/snapshot, Silver maternal snapshot, source variable, factor type, contract/version và serving flags. Suppression NULL, `is_safe_for_public_serving=FALSE`, approvals giữ OPEN.

Join được chia 16 bucket khóa cho mỗi năm để dưới 512 MB. `int_extended_factor_partial` là candidate kỹ thuật bất biến; `mart_extended_factor_outcome` là bảng dùng cho phân tích.

## Ngoài phạm vi

BMI, height/weight/weight-gain và cigarette counts bị loại vì chưa có grouping được M4 duyệt; giữ raw continuous levels sẽ gây cardinality/misleading dashboard. Prior live births/live/total birth order bị loại vì Silver hiện không có cột status tương ứng, không thể bảo toàn missing semantics. Không thêm infant sex/plurality/age/education đã có Gold.
