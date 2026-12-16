# Bản ghi phê duyệt nghiệp vụ — Member 4 (Gold Release R2)

Bản ghi theo yêu cầu `docs/gold/phase4b-publication-design.md` §2.2 (có người, vai trò, thời điểm, phạm vi). Bản máy đọc: [`m4-business-approval.json`](m4-business-approval.json). Thay thế bản ghi R1 ngày 10/12/2026 ([`m4-business-approval-r1.md`](m4-business-approval-r1.md)).

| Trường | Giá trị |
|---|---|
| Vai trò | M4 — Business Analytics & EDA |
| Người phê duyệt | Nguyễn Nam Hoàng |
| Thẩm quyền | Nhóm 5 ủy quyền M4 chốt các điểm OPEN M4 |
| Ngày | 2026-12-16 |
| Trạng thái | **APPROVED** |
| Release | `gold_release_030_r2` (PREPARED_UNPUBLISHED) |
| Gói | `gold_release_030_r2_handoff_02`; `manifest.json` sha256 `c8fbd99263c8f9f4e89d239030c9c5122898c4b1851ea83c96031dd5d02b210d`; `release-manifest.json` sha256 `6a76960a5ffb1665ec08bea2fd9da249b2034394d5d390f5d40a5a5d651e91ab` |

## Phạm vi

Toàn bộ 26 file trong gói, mỗi file ghim product và snapshot theo `manifest.json` (danh sách đầy đủ trong bản JSON). Các product M4 dùng trực tiếp:

| Domain | Product | Snapshot |
|---|---|---:|
| Natality | `mart_ptb_lbw_rate` | 6650065257414936580 |
| Natality | `mart_birth_trend` | 7096396949359525120 |
| Natality | `mart_birth_weight_outcome` | 5147535669944620109 |
| Natality | `mart_maternal_risk` | 2690479012092841956 |
| Natality | `mart_extended_factor_outcome` | 5857403600838053299 |
| Natality | `mart_maternal_anthropometry_outcome` | 7105698562984080581 |
| Natality | `mart_infant_factor_outcome` | 8811480541724303150 |
| Natality | `mart_factor_cross_tab` | 8830469233030689596 |
| Natality | `mart_data_quality` | 1244924754921289275 |
| Infant mortality | `mart_infant_mortality_rate` | 748865993776871663 |
| Infant mortality | `mart_infant_death_trend` | 675419856554748871 |
| Infant mortality | `mart_infant_death_profile` | 3728617678169022811 |
| Country health | `mart_country_health_trend` | 7619147672260826432 |
| Country health | `mart_country_indicator_coverage` | 5250814249065480695 |
| TPEHG | `tpehg_overall_coverage_summary` (dẫn xuất, không có `record_id`) | — |

## Phê duyệt
- Quyết định D-01 đến D-16 trong [`m4-decisions.md`](m4-decisions.md): cohort, KPI, mẫu số, roll-up, nhóm hiển thị và nhóm tham chiếu, nhãn nhóm thiếu thông tin, làm tròn, quy tắc che ô nhỏ ở mức nghiệp vụ, phương pháp tỷ suất tử vong sơ sinh, quy tắc so sánh chuỗi quốc gia, phạm vi TPEHG.
- Diễn giải mô tả (không nhân quả) trong [`m4-report.md`](m4-report.md), dùng nội bộ nhóm.

## Không phê duyệt
- Publication, public serving, tải ra ngoài: cần M3 (governance) và M6 (serving).
- Hiện thực che ô nhỏ trên serving dataset: việc của M6.
- Truy cập `stat_birth_analysis`, kiểm định, mô hình: việc của M5.
- Nhãn nguyên nhân tử vong `UCODR130`; tỷ suất tử vong cho lãnh thổ.
- Diễn giải TPEHG ngoài con số độ phủ.

## Điều kiện hiệu lực
1. Chỉ áp dụng cho đúng gói có hai mã băm ở trên. Notebook `notebooks/analytics/m4_gold_eda.ipynb` tự kiểm tra (SC-01, SC-02). Nếu khác, các quyết định chuyển về trạng thái PROPOSED, phải chạy lại và phê duyệt lại.
2. Mọi kiểm tra trong `test_results.csv` phải PASS. Lần chạy ngày 16/12/2026: **169/169 PASS**.
3. Bản ghi này không sửa gói hay manifest; M3 tham chiếu khi cập nhật approval của release.
