# Phase 3H - Contract cross-tab PTB/LBW hai chiều

**Candidate mô tả, chưa publish, không prediction-ready.** Contract `cross_tab_descriptive_0.1.0` chỉ mô tả PTB/LBW thô theo bốn cặp factor đã duyệt; không phải mô hình tương tác, hồi quy, suy luận nhân quả hay nhãn nguy cơ lâm sàng.

## Input và grain

- Foundation: `gold_test_history_2021_2024_01.fact_birth_outcome` snapshot `804635036927490179`.
- Silver: `silver.maternal_factor` snapshot `4595227908151560540`.
- Năm 2021-2024; ba cohort Phase 3A giữ nguyên và chồng lấn.
- Grain mart: `(publication_id, data_year, cohort_id, pair_name, stratum_key)`.
- Mỗi cross-tab được dựng từ record-level rows đã pin snapshot. Tuyệt đối không join hoặc nhân các marginal mart Phase 3E/3F để suy ra joint distribution.

## Bốn cặp factor

| `pair_name` | Trục trái | Trục phải | Nguồn |
|---|---|---|---|
| `mother_age_group6_x_smoked_during_pregnancy` | `mother_age_group6` | `smoked_during_pregnancy` | Foundation `mother_age_years` + Silver `cig_rec` |
| `mother_age_group6_x_prepregnancy_diabetes` | `mother_age_group6` | `prepregnancy_diabetes` | Foundation `mother_age_years` + Silver `rf_pdiab` |
| `mother_age_group6_x_prior_preterm_birth` | `mother_age_group6` | `prior_preterm_birth` | Foundation `mother_age_years` + Silver `rf_ppterm` |
| `infant_sex_x_plurality` | `infant_sex` | `plurality` | Foundation `sex` + `dplural` |

Nhóm tuổi theo M4 D-06: `<20`, `20-24`, `25-29`, `30-34`, `35-39`, `40+`; mã biên 12 thuộc `<20`, mã 50 thuộc `40+`. Đây là nhóm mô tả. Không dùng nhóm tuổi 9 mức của Silver cho cross-tab này.

## Status, eligibility và measures

Mỗi trục có riêng `*_value`, `*_status`, `is_*_eligible`, source variable và type. Eligibility = status `valid`/`imputed` và source value khác NULL. Mart giữ riêng `valid`, `imputed`, `unknown`, `not_reported`, `not_applicable`, `invalid`, `not_in_layout`; value ineligible không lộ thành category nhưng được đếm bằng `n_*_retained_ineligible_value`.

Measures gồm births, PTB/LBW numerator, observed GA/BW denominator, outcome missing, pair/left/right eligibility và các missing-status counts. `ptb_pct` và `lbw_pct` dùng observed denominator. Roll-up phải theo M4 D-05: `SUM(numerator) / SUM(observed denominator)`, không `AVG(rate)`, không cộng các pair hoặc cohort.

## Vận hành và public serving

Join Foundation-Silver được kiểm one-to-one rồi chia 16 bucket khóa cho từng năm để giữ dưới 512 MB. `int_cross_tab_partial` là partial candidate bất biến; `mart_factor_cross_tab` là mart tiêu thụ.

Suppression chưa áp dụng trong candidate: threshold/is_suppressed vẫn NULL và `is_safe_for_public_serving=FALSE`. M6 phải áp M4 D-08, gồm primary và complementary suppression, trước khi public. Không diễn giải các liên hệ là causal, predictive hoặc khuyến nghị lâm sàng.
