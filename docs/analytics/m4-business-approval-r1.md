# Bản ghi phê duyệt nghiệp vụ — Member 4 (R1, đã được thay thế)

> Đã được thay thế bởi [`m4-business-approval.md`](m4-business-approval.md) cho Gold Release R2 (16/12/2026). Giữ lại làm lịch sử.

Bản ghi theo yêu cầu `docs/gold/phase4b-publication-design.md` §2.2: có người, vai trò, thời điểm và phạm vi product/contract. Bản máy đọc: [`m4-business-approval.json`](m4-business-approval-r1.json).

| Trường | Giá trị |
|---|---|
| Vai trò | M4 — Business Analytics & EDA |
| Người phê duyệt | Nguyễn Nam Hoàng |
| Thẩm quyền | Nhóm 5 ủy quyền M4 chốt các điểm OPEN M4 (10/12/2026) |
| Ngày | 2026-12-10 |
| Trạng thái | **APPROVED** |
| Release | `gold_release_2021_2024_r1` (Phase 4A, PREPARED_UNPUBLISHED) |

## Phạm vi

| Product | Publication | Snapshot | Contract |
|---|---|---:|---|
| `core.mart_ptb_lbw_rate` | `gold_test_marts_2021_2024_01` | 9065534424054956328 | `kpi_contract_version = exploratory_0.1.0` |
| `core.mart_birth_trend` | `gold_test_marts_2021_2024_01` | 1577082761990391575 | `kpi_contract_version = exploratory_0.1.0` |
| `maternal.mart_maternal_risk` | `gold_test_maternal_2021_2024_01` | 3066056493354283186 | `kpi_contract_version = exploratory_0.1.0`, `factor_contract_version = maternal_descriptive_0.1.0` |
| `dq.mart_data_quality` | `gold_test_dq_2021_2024_01` | 8869597602217907275 | `metric_contract_version = dq_exploratory_0.1.0` |

## Phê duyệt
- Quyết định D-01 đến D-11 trong [`m4-decisions.md`](m4-decisions.md):
  - Cohort chính thức, KPI, estimand, mẫu số, roll-up.
  - Nhóm tuổi và nhóm học vấn, nhãn nhóm thiếu thông tin, làm tròn.
  - Tiêu chí "chênh lệch đáng chú ý", dung sai đối chiếu.
  - Quy tắc suppression ở mức nghiệp vụ.
  - Cách xử lý các yếu tố mẹ chưa có trên Gold.
- Diễn giải mô tả (không nhân quả) trong báo cáo [`m4-report.md`](m4-report.md), dùng nội bộ nhóm.

## Không phê duyệt
- Public serving hoặc activation: cần M3 (governance) và M6 (serving, suppression).
- Hiện thực suppression trên dashboard: việc của M6. M4 chỉ chốt quy tắc (D-08).
- Dùng cho kiểm định, mô hình, dự báo: M5 phê duyệt riêng.
- Foundation fact và `stat_birth_analysis`.
- Cohort lãnh thổ.
- Các yếu tố mẹ ngoài tuổi và học vấn (D-11).

## Điều kiện hiệu lực
1. Chỉ áp dụng cho đúng snapshot và contract trong bảng phạm vi. Notebook `notebooks/analytics/m4_gold_eda.ipynb` tự kiểm tra (SC-01..SC-03). Nếu khác, quyết định tự chuyển về trạng thái PROPOSED, phải chạy lại và phê duyệt lại.
2. Mọi kiểm tra trong `test_results_gold.csv` phải PASS. Lần chạy ngày 10/12/2026: **84/84 PASS**.
3. Bản ghi này không sửa manifest Phase 4A, vì tool release không nhận approval mutation. M3 tham chiếu bản ghi này khi làm Phase 4B.
