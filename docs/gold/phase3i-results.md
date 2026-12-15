# Phase 3I - Kết quả extended birth-weight outcomes

## Candidate

`gold_test_outcomes_2021_2024_01.mart_birth_weight_outcome`: **156 rows**, snapshot **3458737697412989114**, trạng thái `candidate_validated_not_published`.

Grain gồm 12 annual rows và 144 monthly rows cho 2021-2024 x ba cohort. Contract `birth_weight_outcome_descriptive_0.1.0`; Foundation fact snapshot `804635036927490179`.

## Validation

- Threshold/NULL mask kiểm trực tiếp với `birth_weight_g`: LBW `<2500`, VLBW `<1500`, ELBW `<1000`; PASS cả bốn năm.
- Invariant `n_elbw <= n_vlbw <= n_lbw <= n_known_bw <= n_births`, rate và lineage: PASS.
- Exact source reconciliation annual/monthly theo từng năm/cohort; monthly SUM counts khớp annual; PASS.
- 25/25 dbt schema/invariant tests; unique grain PASS.
- LBW births/known/missing counts đối chiếu Phase 3A annual và monthly snapshots: **0 mismatch**.
- Overwrite bị từ chối; candidate snapshot và 8 frozen release heads trước/sau không đổi.
- Focused Python: 11 tests PASS; Ruff check/format và dbt parse PASS.

Evidence cuối: `C:\Users\Asus\AppData\Local\Temp\opencode\gold_phase3i_2021_2024_validation_03\inputs.json`.

Build và acceptance dữ liệu đầu tiên thành công; hai query hậu kiểm dùng qualifier trên cột `... JOIN ... USING` nên lỗi sau các kiểm tra chính. Qualifier được bỏ và validation-only cuối chạy trên đúng snapshot, không rebuild/overwrite.

## Profiling

US-all VLBW: 50.611 / 49.954 / 48.922 / 48.198; ELBW: 23.161 / 23.005 / 22.646 / 22.394 cho 2021-2024. Tỷ lệ dùng cùng observed-BW denominator như LBW.

Theo D-08, 0/12 annual và 0/144 monthly rows hiện chạm primary threshold 1-9 khi kiểm births và event/non-event của cả ba outcomes. Đây không phải miễn suppression: M6 vẫn phải áp primary và complementary policy trong serving, đặc biệt nếu thêm filter hoặc scope mới.
