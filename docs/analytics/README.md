# docs/analytics/: Member 4 — Business Analytics & EDA

Phiên bản hiện hành: **Gold Release R2** (`gold_release_030_r2`, gói `gold_release_030_r2_handoff_02`), ngày 16/12/2026.

| Tài liệu | Nội dung |
|---|---|
| [`m4-report.md`](m4-report.md) | Báo cáo M4: use case UC1–UC6, cách làm, kiểm chứng, kết quả, insight → hành động, bàn giao |
| [`m4-decisions.md`](m4-decisions.md) | Quyết định D-01..D-16 cho các điểm OPEN M4 trong `docs/gold/handoff/member4-eda.md`, kèm bằng chứng |
| [`m4-business-approval.md`](m4-business-approval.md), [`.json`](m4-business-approval.json) | Bản ghi phê duyệt nghiệp vụ M4 cho release R2 (Phase 4B §2.2) |
| [`m4-business-approval-r1.md`](m4-business-approval-r1.md), [`.json`](m4-business-approval-r1.json) | Bản ghi R1 (10/12/2026), đã được thay thế, giữ làm lịch sử |
| [`m4-kpi-catalog.csv`](m4-kpi-catalog.csv), [`m4-use-cases.csv`](m4-use-cases.csv) | Định nghĩa KPI (tử số, mẫu số, roll-up) và use case / persona / tiêu chí nghiệm thu |
| [`m4-display-spec-m6.json`](m4-display-spec-m6.json) | Đặc tả hiển thị cho M6: nhãn, nhóm tham chiếu, làm tròn, cohort mặc định, quy tắc không cộng, suppression |

Code: `transform/analytics/m4_gold.py` (test: `tests/unit/test_m4_gold.py`). Notebook: `notebooks/analytics/`.
Các file trong thư mục này sinh từ notebook trên đúng gói đã duyệt; nếu chạy lại trên release khác thì cập nhật cùng lúc và phê duyệt lại.
