# Gold Extension Handoff - M4/M6

## Trạng thái và nội dung

Package này chứa **validated analytical candidates nội bộ**, chưa publish, chưa business-approved và không public-serving. Bốn CSV có tổng 3.965 data rows; schema, snapshot, count, size và SHA-256 nằm trong `manifest.json`. SQL NULL được mã hóa `\N`.

| File | Nội dung | Grain |
|---|---|---|
| `aggregates/mart_extended_factor_outcome.csv` | 20 factor mẹ, PTB/LBW | năm x cohort x factor x stratum |
| `aggregates/mart_infant_factor_outcome.csv` | infant sex, plurality, PTB/LBW | năm x cohort x factor x stratum |
| `aggregates/mart_factor_cross_tab.csv` | 4 joint cross-tabs PTB/LBW | năm x cohort x pair x joint stratum |
| `aggregates/mart_birth_weight_outcome.csv` | annual/monthly LBW, VLBW, ELBW | năm x cohort x period |

Acceptance artifacts được lưu ở `evidence/`; checksum và snapshot của chúng nằm trong `evidence/manifest.json`. Không có partial tables hoặc birth-record microdata trong package.

## 22 factors và source codes

Phase 3E có 20 factors:

| Factor | Source |
|---|---|
| `mother_age_group9` | `mager9` |
| `mother_race6` | `mrace6` |
| `mother_hispanic` | `mhisp_r` |
| `mother_race_hispanic` | `mracehisp` |
| `marital_status` | `dmar` |
| `payment_source` | `pay_rec` |
| `prenatal_care_start_month` | `precare` |
| `prenatal_visits` | `previs` |
| `prepregnancy_diabetes` | `rf_pdiab` |
| `gestational_diabetes` | `rf_gdiab` |
| `prepregnancy_hypertension` | `rf_phype` |
| `gestational_hypertension` | `rf_ghype` |
| `eclampsia` | `rf_ehype` |
| `prior_preterm_birth` | `rf_ppterm` |
| `infertility_treatment` | `rf_inftr` |
| `fertility_drugs` | `rf_fedrg` |
| `assisted_reproduction` | `rf_artec` |
| `prior_cesarean` | `rf_cesar` |
| `smoked_during_pregnancy` | `cig_rec` |
| `wic` | `wic` |

Phase 3F bổ sung `infant_sex` (`sex`) và `plurality` (`dplural`). Giá trị boolean giữ `true`/`false`; không tự đổi mã nguồn hoặc tạo clinical bins.

## Cross-tabs

Bốn joint distributions được dựng từ record-level snapshots, không suy ra từ marginal tables:

- `mother_age_group6_x_smoked_during_pregnancy`: age6 (`mager`) x smoking (`cig_rec`).
- `mother_age_group6_x_prepregnancy_diabetes`: age6 (`mager`) x diabetes (`rf_pdiab`).
- `mother_age_group6_x_prior_preterm_birth`: age6 (`mager`) x prior PTB (`rf_ppterm`).
- `infant_sex_x_plurality`: `sex` x `dplural`.

Age6 theo M4 D-06: `<20`, `20-24`, `25-29`, `30-34`, `35-39`, `40+`. Dùng `left_*`/`right_*` và eligibility riêng cho từng trục.

## Status, filters và denominator

Status chuẩn được giữ riêng: `valid`, `imputed`, `unknown`, `not_reported`, `not_applicable`, `invalid`, `not_in_layout`. Eligibility chỉ đúng khi status là `valid`/`imputed` và value khác NULL. Không gộp missing statuses vào `false` hoặc một category quan sát được.

Recommended filters:

- Chọn đúng một `cohort_id`; ba cohort exploratory chồng lấn, không được cộng với nhau.
- Phân tích observed factor: `is_factor_eligible=true`; cross-tab: cả `is_left_eligible` và `is_right_eligible` true. Báo missingness ở block riêng.
- Chọn một `factor_name` hoặc `pair_name`; mỗi factor/pair lặp lại cohort total.
- Extended outcomes: dùng `period_type='annual'` hoặc `'monthly'`, không cộng annual với monthly.

PTB denominator là `n_known_ga`; LBW/VLBW/ELBW denominator là `n_known_bw`. Roll-up bằng `SUM(numerator) / SUM(observed denominator)`, không `AVG(rate)`. Luôn hiển thị numerator, observed denominator và missing count.

## Nested birth-weight outcomes

LBW `<2500 g`, VLBW `<1500 g`, ELBW `<1000 g`; vì nested nên `n_elbw <= n_vlbw <= n_lbw`. Không cộng ba outcomes. NULL weight không thuộc observed denominator.

## Suppression và approvals

Mọi file vẫn có `is_safe_for_public_serving=false`; suppression threshold/state chưa được áp trên candidates. Trước public dashboard/export, M6 phải áp ngưỡng 10 theo D-08 cho births, event/non-event và complementary suppression. Phase 3H có nhiều cell nhỏ; không dùng raw cross-tab CSV trực tiếp cho public serving.

M4 còn phải phê duyệt cohort headline, factor/reference labels, estimand, presentation VLBW/ELBW và cách diễn giải. Technical validation không cấp approval và không biến association thành causal/clinical claim.

## Dashboard nội bộ gợi ý

- Small multiples PTB/LBW theo năm cho từng factor, kèm missingness panel.
- Heatmap age6 x smoking/diabetes/prior PTB sau suppression; không dùng marginal products để tái tạo joint cells.
- Infant sex comparison và plurality profile; không dùng singleton cohort để kể câu chuyện plurality.
- Annual/monthly lines cho LBW/VLBW/ELBW, hiển thị counts và `n_known_bw`.
- Data-quality callouts cho eligibility/imputation trước khi so sánh rates.

Không upload public, không sửa approvals và không coi package này là frozen release hoặc consolidated publication.
