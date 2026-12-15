# Phase 3E - Kết quả thực tế

## Candidate

Namespace `gold_test_phase3e_2021_2024_02`, trạng thái `candidate_validated_not_published`:

| Bảng | Rows | Snapshot ID |
|---|---:|---:|
| `int_extended_factor_partial` | 32.576 | 1578346349723808674 |
| `mart_extended_factor_outcome` | 2.341 | 4572185368583926010 |

Evidence cuối: `C:\Users\Asus\AppData\Local\Temp\opencode\gold_phase3e_2021_2024_final_03\inputs.json`. Input/release heads trước-sau giống hệt; cả 8 sản phẩm `gold_release_2021_2024_r1` giữ nguyên snapshot. Không tạo publication/view/serving và không sửa Phase 5.

## Profiling và validation

- Một profiling scan snapshot-pinned xác nhận type, status và coverage 2021-2024 cho 20 factors. Prenatal visits có 78-88 valid levels/năm; fertility drugs/ART chủ yếu `not_applicable`; retained values tồn tại trong `not_reported` và được đếm riêng.
- Bounded preflight kiểm exact Foundation-Silver join/count ở 64 year-buckets.
- Build: 64 bounded writes, sau đó roll-up; **66/66 dbt schema tests PASS**. PK, type, not-null, status, rate, denominator, serving và non-negative invariants đạt.
- Acceptance đối chiếu trực tiếp từng bucket với pinned inputs, rồi partial-to-final cho mọi năm/factor/cohort/stratum; PASS. US-all births lặp đúng theo mỗi factor: 3.669.928 / 3.676.029 / 3.605.081 / 3.638.436.
- Đối chiếu mọi năm × cohort × factor với mart M4 Phase 3A cho births, PTB/LBW numerator và observed denominators: **0 mismatch**.
- Immutability: validation-only giữ mart snapshot `4572185368583926010`; release heads và Silver/Foundation snapshots không đổi.
- Hai thử nghiệm ghi lại partial/mart đều bị từ chối với `Refusing existing mart candidate`; snapshots không đổi.
- Unit mục tiêu: 8 tests + 10 subtests PASS; Ruff check/format và dbt parse PASS.

Lần preflight toàn năm ban đầu OOM 512 MB trước DDL; kiến trúc bucket thay thế đã giải quyết, không tăng RAM. Các lỗi acceptance sau đó chỉ là SQL test/reporting và được final hóa read-only; candidate data không bị overwrite.
