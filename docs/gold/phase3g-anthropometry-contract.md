# Phase 3G - Contract mart thể trạng mẹ

## Phạm vi

`mart_maternal_anthropometry_outcome` là mart mô tả, chưa publish, cho NCHS Natality 2021–2024. Mart chỉ dùng hai recode do nguồn định nghĩa trong Silver 0.3.0:

| Factor | Silver | Nguồn | Mã hợp lệ | Semantics |
|---|---|---|---|---|
| `prepregnancy_bmi_recode6` | `bmi_recode6` | `BMI_R` | `1`–`6` | Nhóm BMI trước thai kỳ theo NCHS |
| `pregnancy_weight_gain_recode5` | `weight_gain_recode5` | `WTGAIN_REC` | `1`–`5` | Mức tăng cân tuyệt đối theo NCHS |

Không tự tính ngưỡng từ BMI/weight gain liên tục. `WTGAIN_REC` không biểu thị tuân thủ khuyến nghị tăng cân theo BMI, tuổi thai hoặc hướng dẫn lâm sàng.

## Grain và key

Một dòng là `publication_id × data_year × cohort_id × factor_name × stratum_key`. Ba cohort giữ nguyên pattern Gold: `us_all_exploratory_v1`, `us_resident_exploratory_v1`, `us_singleton_exploratory_v1`; không cộng giữa cohort hoặc factor.

Category eligible có `factor_status IN ('valid', 'imputed')`, code nguồn, thứ tự số, nhãn EN/VI và effective years từ snapshot-pinned `ref__nchs_code`. Các status khác tạo stratum `status:<status>`, mọi category/label là NULL. Contract Silver 0.3.0 bắt buộc missing status có value NULL.

## Measures

- `n_births`, `n_preterm`, `n_known_ga`, `n_missing_ga`, `n_lbw`, `n_known_bw`, `n_missing_bw` theo convention Gold hiện hành.
- `ptb_pct = 100 × n_preterm / n_known_ga`; `lbw_pct = 100 × n_lbw / n_known_bw`.
- Có đủ count cho `valid`, `imputed`, `unknown`, `not_reported`, `not_applicable`, `invalid`, `not_in_layout`, eligible/ineligible và retained ineligible value.
- `factor_eligible_pct`, `factor_missing_pct`, `stratum_pct_of_cohort` dùng tổng factor trong cùng năm/cohort làm mẫu số; roll-up bằng SUM count, không AVG rate.

## Lineage và governance

Contract `anthropometry_descriptive_0.1.0`, `analysis_kind='descriptive_association'`. Mart ghim Foundation fact, Silver maternal/reference snapshots và ghi `is_safe_for_public_serving=false`; suppression fields để NULL. M4 chưa phê duyệt riêng factor semantics/reference group; M6 chưa phê duyệt serving.
