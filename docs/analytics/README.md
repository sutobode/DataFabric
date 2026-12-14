# docs/analytics/: Member 4 — Business Analytics & EDA

| Tài liệu | Nội dung |
|---|---|
| [`m4-report.md`](m4-report.md) | Báo cáo M4: use case, cách làm, kiểm chứng, kết quả, insight → hành động, bàn giao |
| [`m4-decisions.md`](m4-decisions.md) | Quyết định D-01..D-11 cho các điểm OPEN M4 (cohort, KPI, roll-up, nhóm, nhãn, làm tròn, suppression, dung sai), kèm bằng chứng |
| [`m4-business-approval.md`](m4-business-approval.md), [`.json`](m4-business-approval.json) | Bản ghi phê duyệt nghiệp vụ M4 cho release `gold_release_2021_2024_r1` (Phase 4B §2.2) |
| [`m4-kpi-catalog.csv`](m4-kpi-catalog.csv), [`m4-use-cases.csv`](m4-use-cases.csv) | Định nghĩa KPI (tử số, mẫu số, roll-up) và use case / persona / tiêu chí nghiệm thu |
| [`m4-display-spec-m6.json`](m4-display-spec-m6.json) | Đặc tả hiển thị cho M6: nhãn, làm tròn, cohort mặc định, quy tắc không cộng, suppression |

Code: `transform/analytics/m4_gold.py` (test: `tests/unit/test_m4_gold.py`). Notebook: `notebooks/analytics/`.
Các file trong thư mục này sinh từ notebook trên đúng snapshot đã duyệt; nếu chạy lại trên release khác thì cập nhật cùng lúc và phê duyệt lại.
