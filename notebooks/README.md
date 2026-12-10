# notebooks/: khám phá dữ liệu và mô hình

| Thư mục | Ai dùng |
|---|---|
| `ml/` | Nhóm Model: notebook, script, `requirements.txt` (pin version), `README.md` ghi tham số, chỉ số, phiên bản dữ liệu |
| `viz/` | Nhóm Visualization: khám phá trước khi đưa lên Superset |
| `analytics/` | Member 4 (Business Analytics & EDA): KPI, EDA trên Gold; xem `analytics/README.md` |

- Notebook chạy trên máy bạn, kết nối Trino `127.0.0.1:8080` (catalog `lakehouse`) hoặc Spark Connect `sc://localhost:15002`. JupyterLab trong stack là thành phần Sau MVP (ADR 0008).
- Chỉ đọc `gold.*`. Logic biến đổi dùng lại được thì đưa vào `transform/` (dbt hoặc job PySpark), không để trong notebook.
- Output notebook được `pre-commit` (nbstripout) xoá trước khi commit. **Không** commit dữ liệu, ảnh có số liệu cá thể hay ô nhỏ, file mô hình (`*.pkl`, `*.joblib`, `*.onnx`, `artifacts/`).
- Hướng dẫn đầy đủ: `docs/team-guide.md`.
