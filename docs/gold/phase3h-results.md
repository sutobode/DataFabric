# Phase 3H - Kết quả cross-tab thực tế

## Candidate

Namespace `gold_test_crosstab_2021_2024_01`, trạng thái `candidate_validated_not_published`:

| Bảng | Rows | Snapshot ID |
|---|---:|---:|
| `int_cross_tab_partial` | 18.264 | 2969293511706460305 |
| `mart_factor_cross_tab` | 1.372 | 3880686487869438654 |

Evidence cuối: `C:\Users\Asus\AppData\Local\Temp\opencode\gold_phase3h_2021_2024_validation_01\inputs.json`. Foundation, Silver và cả 8 release heads trước-sau giống hệt; không tạo publication/view/serving và không sửa candidate cũ.

## Validation

- Bounded preflight kiểm exact one-to-one Foundation-Silver join/count ở 64 year-buckets.
- Build 64 bounded writes và final roll-up: 98/98 dbt model/schema/invariant checks PASS. Validation-only sau sửa acceptance: 96/96 tests PASS.
- Acceptance đối chiếu trực tiếp từng bucket với hai pinned record-level inputs, rồi partial-to-final cho mọi năm/pair/cohort/stratum: PASS.
- Đối chiếu mỗi năm x cohort x pair với total mart Phase 3A cho births, PTB/LBW numerator và observed denominators: **0 mismatch**.
- Cả partial và final đều từ chối ghi lại bằng `Refusing existing mart candidate`; hai snapshot không đổi.
- Focused Python tests: 11 pass; toàn bộ unit suite trong image chuẩn: 129 pass; Ruff check/format và dbt parse pass.

Build đầu tạo dữ liệu thành công nhưng acceptance query ghép thiếu whitespace giữa các predicate, nên evidence build giữ `failed_not_published`. Chỉ SQL kiểm tra được sửa; validation-only chạy trên đúng hai snapshot candidate đã tạo, không rebuild hay overwrite dữ liệu.

## Coverage và suppression

US-all births của mỗi pair cộng đúng total: 3.669.928 / 3.676.029 / 3.605.081 / 3.638.436. Pair infant có 100% pair-eligible; ba pair maternal giữ riêng `unknown` và `not_reported` của factor phải, đồng thời tuổi imputed vẫn eligible theo M4 D-02.

Primary suppression profiling theo D-08 trên toàn bộ năm/cohort: infant sex x plurality 62/146 rows; age x diabetes 96/390; age x prior PTB 110/404; age x smoking 141/432. Tổng **409/1.372 rows** có ít nhất một count 1-9; complementary suppression chưa tính. Vì vậy candidate tuyệt đối chưa dùng trực tiếp cho public dashboard.
