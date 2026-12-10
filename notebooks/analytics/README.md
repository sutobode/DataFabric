# notebooks/analytics/: Member 4 — Business Analytics & EDA

| Notebook | Dữ liệu | Vai trò |
|---|---|---|
| `m4_gold_eda.ipynb` | Gói export Gold (`docs/gold/handoff/export-tools`, `--aggregates-only`): `manifest.json` + 4 mart CSV | KPI, xu hướng năm/tháng, tuổi mẹ, học vấn, DQ, quyết định và phê duyệt M4 |

## Chạy `m4_gold_eda.ipynb`
```bash
pip install pandas numpy matplotlib pytest      # đã có trong môi trường phân tích
export GOLD_INPUT=/đường/dẫn/tới/thư-mục-export # chứa manifest.json (+ aggregates/ hoặc zip)
jupyter lab notebooks/analytics/m4_gold_eda.ipynb   # Run All, < 1 phút, CPU
```
- Notebook import `transform/analytics/m4_gold.py` và chạy `tests/unit/test_m4_gold.py` trước khi phân tích.
- Notebook được commit **kèm output** để xem kết quả trực tiếp trên GitHub: metadata `keep_output: true` báo nbstripout giữ output của riêng notebook này. Output chỉ gồm số liệu tổng hợp, không có ô < 10 ca. Chạy lại trên release khác thì commit lại cùng output mới.
- Kết quả ghi vào `backups/m4-analytics/outputs/` (Git-ignore): `uc*.csv`, `test_results_gold.csv`, `m4_decisions.md`, `m4_business_approval.json`, `figures/`. **Không commit** các file này. Các tài liệu cần chia sẻ đã có trong `docs/analytics/`.

## Tham số và phiên bản
| Tham số | Giá trị | Nguồn |
|---|---|---|
| Release / snapshot | `gold_release_2021_2024_r1`; snapshot từng mart trong `transform/analytics/m4_gold.py` (`APPROVED_SCOPE`) | Phase 4A |
| Cohort chính / so sánh | `us_all_exploratory_v1` / `us_singleton_exploratory_v1` | D-01 |
| Ngưỡng đáng chú ý | \|RD\| ≥ 1 điểm %, RR ≥ 1,25, nhất quán 4/4 năm; xu hướng ≥ 0,1 điểm % hoặc 2% tương đối | D-09 |
| Suppression (đề xuất cho M6) | ngưỡng 10, che bổ sung | D-08, `docs/compliance.md` |
| Dung sai đối chiếu | ±0,02 điểm % so với `ref__kpi_reference` | D-10 |
