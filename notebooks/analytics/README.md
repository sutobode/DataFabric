# notebooks/analytics/: Member 4 — Business Analytics & EDA

| Notebook | Dữ liệu | Vai trò |
|---|---|---|
| `m4_gold_eda.ipynb` | Gói Gold R2 `gold_release_030_r2_handoff_02` (26 CSV tổng hợp, 4 domain) | KPI, xu hướng, yếu tố mẹ/trẻ, tử vong sơ sinh, bối cảnh quốc tế, chất lượng dữ liệu, che ô nhỏ, quyết định và phê duyệt M4 |

## Chạy `m4_gold_eda.ipynb`
```bash
pip install pandas numpy matplotlib pytest
export GOLD_PACKAGE=/đường/dẫn/gold_release_030_r2_handoff_02   # thư mục chứa manifest.json (hoặc file .zip)
jupyter lab notebooks/analytics/m4_gold_eda.ipynb                 # Run All, vài phút, CPU
```
- Không đặt `GOLD_PACKAGE` thì notebook tìm gói trong `data/` của repo (đã Git-ignore) hoặc thư mục hiện tại.
- **Không commit gói dữ liệu**, không đưa lên Git, cloud hay kênh ngoài (`docs/gold/handoff/README.md`). Notebook chỉ đọc gói, không sửa.
- Notebook kiểm sha256 toàn bộ file và đối chiếu mã băm manifest với `APPROVED_SCOPE` trong `transform/analytics/m4_gold.py`; gói khác thì dừng ở kiểm tra phạm vi.
- Notebook import `transform/analytics/m4_gold.py` và chạy `tests/unit/test_m4_gold.py` trước khi phân tích.
- Notebook được commit **kèm output**: metadata `keep_output: true` báo nbstripout giữ output. Output chỉ gồm số tổng hợp, đã ẩn ô có số đếm 1–9, không có đường dẫn máy cá nhân.
- Kết quả ghi vào `backups/m4-analytics/outputs/` (Git-ignore): `uc*.csv`, `test_results.csv`, `insights.csv`, `m4_decisions.md`, `m4_business_approval.json`, `display_spec_for_m6.json`, `figures/`. Tài liệu cần chia sẻ đã có trong `docs/analytics/`.

## Tham số
| Tham số | Giá trị | Nguồn |
|---|---|---|
| Gói / release | `gold_release_030_r2_handoff_02` / `gold_release_030_r2`; mã băm manifest trong `APPROVED_SCOPE` | Phase 6G |
| Cohort chính / so sánh | `us_all_exploratory_v1` / `us_singleton_exploratory_v1` | D-01 |
| Ngưỡng đáng chú ý | \|RD\| ≥ 1 điểm %, RR ≥ 1,25, cùng hướng 4/4 năm; xu hướng ≥ 0,1 điểm % hoặc 2% tương đối | D-09 |
| Che ô nhỏ (đề xuất cho M6) | số đếm 1–9, che bổ sung; structural zero không che | D-08 |
| Dung sai đối chiếu CDC/NCHS | ±0,02 điểm % | D-10 |
| Tử vong sơ sinh | tỷ suất period, RECWT / số ca sinh cùng năm × 1.000 | D-14 |
