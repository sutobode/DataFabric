# Hướng dẫn cho cả nhóm — Silver · Gold · Model · Visualization

Tài liệu chung cho mọi thành viên. Đọc **Phần A** (chung cho tất cả), rồi phần của vai trò mình ở **Phần B**.

| Vai trò | Làm gì | Đọc từ | Ghi ra |
|---|---|---|---|
| **Silver** | Làm sạch, ép kiểu, chuẩn hoá Bronze thành mô hình chung đa nguồn | `bronze.*` | `silver.*` |
| **Gold** | Bảng phân tích: fact/dim, mart theo domain, bảng đặc trưng cho model | `silver.*` | `gold.fact_*`, `gold.dim_*`, `gold.mart_*`, `gold.ml_features_*` |
| **Model** | Huấn luyện và đánh giá mô hình dự đoán PTB/LBW | `gold.ml_features_*` | Mã mô hình; kết quả dự đoán (tuỳ chọn) `gold.ml_predictions_*` |
| **Visualization** | Dashboard theo domain | `gold.mart_*` (và `dim_*`) | Dashboard / báo cáo |

---

# Phần A — Chung cho mọi người

## A1. Cài lakehouse trên máy của bạn (một lần, ≈ 25 phút)
Mỗi người chạy **một bản lakehouse đầy đủ trên máy mình**. Mọi thứ nằm trong Docker, không dùng cloud.
1. Cài Docker Desktop + Git; máy RAM ≥ 16 GB, đĩa trống ≥ 45 GB.
2. Nhận file snapshot (`datafabric-snapshot-*.tar` + `.sha256`) từ người giữ dữ liệu, qua kênh nội bộ.
3. Làm theo **`docs/runbook/local-setup.md` mục 3A**, rồi kiểm tra theo **mục 4**. Phải ra `38 passed`.

Từ lần sau chỉ cần mở Docker Desktop rồi chạy `docker compose up -d`.

## A2. Công cụ có sẵn, không cần cài thêm vào hệ thống
| Công cụ | Cách dùng | Dùng cho |
|---|---|---|
| **Trino** (SQL) | `127.0.0.1:8080`, catalog `lakehouse`, user bất kỳ, không mật khẩu. CLI: `docker compose exec trino trino` | Truy vấn, kết nối DBeaver / Python / công cụ BI |
| **dbt** (SQL ELT) | `docker compose exec airflow dbt build` | Biến đổi Silver/Gold bằng SQL, có test |
| **Spark** (PySpark) | `sc://localhost:15002` (`pyspark-client==4.1.4`) | Biến đổi nặng, tín hiệu EHG |
| **Airflow** | http://127.0.0.1:8088 | Lên lịch; xem lịch sử nạp |

Hướng dẫn kết nối chi tiết: `docs/runbook/data-access.md`. Trên máy bạn có thể dùng thêm công cụ client riêng (DBeaver, Jupyter, VS Code, công cụ BI) kết nối tới Trino hoặc Spark; không cần sửa gì trong lakehouse.

## A3. Nguyên tắc quan trọng nhất: bàn giao giữa các tầng bằng **code trên Git**
Mỗi người có lakehouse riêng, nên **không chép bảng** giữa các máy. Mỗi tầng giao cho tầng sau bằng code biến đổi:

```
Silver push model  →  Gold git pull + dbt build (dựng lại Silver) → push model Gold
                   →  Model / Visualization git pull + dbt build (dựng lại Silver + Gold) → dùng gold.*
```
- **Bắt buộc:** mọi biến đổi Silver/Gold phải dựng lại được bằng **một lệnh**, trên bất kỳ máy nào:
  ```bash
  git pull
  docker compose exec airflow dbt build      # dựng toàn bộ silver + gold theo thứ tự phụ thuộc
  ```
- Nếu tầng của bạn dùng PySpark thay vì dbt: đóng gói thành DAG Airflow (`orchestration/dags/silver_<entity>.py` hoặc `gold_<name>.py`, logic trong `transform/jobs/`). Ghi lệnh chạy vào phần đầu của DAG và vào `transform/README.md`.
- **Mỗi tầng chỉ đọc tầng ngay dưới nó:**
  - Silver đọc Bronze;
  - Gold đọc Silver;
  - Model và Visualization đọc Gold.
  - Cần cột chưa có thì yêu cầu tầng dưới bổ sung. Đừng đọc vượt tầng.
- Bảng là **"hợp đồng"** giữa các tầng: tên bảng, tên cột, kiểu, khoá, ý nghĩa ghi trong `schema.yml` của dbt. Đổi tên hoặc xoá cột mà tầng sau đang dùng thì phải báo trước và cập nhật cùng lúc.

## A4. Git
- Repo: https://github.com/sutobode/DataFabric (**public**: ai cũng xem được code). Muốn push thì nhờ chủ repo thêm làm collaborator.
- Mỗi việc một nhánh, ví dụ `silver/birth-event`, `gold/mart-ptb-rate`, `ml/ptb-ehg-baseline`, `viz/domain-country`. Gộp vào `master` qua Pull Request, có ít nhất 1 người review.
- Trước khi mở PR: `dbt build` đạt (gồm test); `docker compose --profile test run --rm tests` đạt; lint đạt (`pre-commit run --all-files`).
- **Thư mục theo vai trò** (tránh sửa trùng file):

| Vai trò | Thư mục |
|---|---|
| Silver | `transform/dbt/models/silver/`, `transform/jobs/silver_*.py` |
| Gold | `transform/dbt/models/gold/`, `transform/jobs/gold_*.py` |
| Model | `ml/` (tạo mới: script, notebook **đã xoá output**, `requirements.txt`) |
| Visualization | `viz/` (tạo mới: SQL của chart, file export dashboard, ảnh chụp mô tả) |

- **Không bao giờ commit** (repo public): `.env`, `backups/`, file `.tar`, dữ liệu, output notebook, file mô hình đã train, ảnh hoặc bảng có số liệu cá thể hay ô nhỏ.

## A5. Quy tắc dữ liệu (bắt buộc cho mọi người)
Đọc `docs/compliance.md` trước khi dùng dữ liệu.
- **NCHS:** cấm tái định danh, cấm liên kết bản ghi với nguồn cá thể khác. Không đưa dữ liệu cá thể ra khỏi lakehouse.
- **Công bố hoặc chia sẻ ra ngoài nhóm:** chỉ số tổng hợp, **ẩn ô có số đếm < 10**.
- **Ghi nguồn:** CDC NCHS, WHO, UNICEF, World Bank (CC BY 4.0), PhysioNet TPEHG (ODC-By, trích Fele-Žorž et al. 2008).
- **Không gộp chỉ số đo khác phương pháp:** tuổi thai theo ước tính sản khoa và theo LMP; số đo trực tiếp và ước tính mô hình (`docs/definitions.md`).
- Snapshot và `.env` chỉ lưu trên máy thành viên; ai rời nhóm thì xoá.

## A6. Định nghĩa dùng chung (`docs/definitions.md`)
- **PTB:** < 37 tuần (cực non < 28; rất non 28–31; trung bình 32–33; muộn 34–36).
- **LBW:** < 2500 g (VLBW < 1500 g; ELBW < 1000 g).
- **SGA:** < bách phân vị 10 theo INTERGROWTH-21st (24–42 tuần). Bảng chuẩn chưa nạp, do Silver bổ sung.
- **Số kiểm chứng** (NCHS Mỹ, ước tính sản khoa), dùng để tự kiểm tra kết quả của mỗi tầng:

| Năm | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|
| PTB (%) | 10,09 | 10,48 | 10,38 | 10,40 | 10,40 | 10,41 |
| LBW (%) | 8,24 | 8,52 | 8,60 | 8,58 | 8,52 | 8,42 |

PTB khớp số CDC công bố; LBW tính từ Bronze ngày 04/12/2026 (mẫu số: ca có giá trị đã biết).

---

# Phần B — Theo vai trò

## B1. Silver
**Mục tiêu:** biến Bronze (chuỗi, mã gốc, mỗi nguồn một kiểu) thành các thực thể chung, đúng kiểu, mã đã giải nghĩa.

**Đọc trước:**
- `docs/handoff.md` mục 3–4: Bronze có gì, **10 bẫy dữ liệu**.
- `docs/bronze-catalog.md`: danh mục toàn bộ bảng/cột Bronze (sinh tự động từ lakehouse).
- `docs/sources/<nguồn>.md`: từ điển cột, bảng mã; **mục 8 là gợi ý ánh xạ sang Silver**.
- `transform/README.md`: cách viết model dbt.

**Bảng Silver dự kiến** (CLAUDE.md mục 3):

| Bảng | Từ Bronze | Ghi chú |
|---|---|---|
| `silver.ref__*` | Bảng mã trong `docs/sources/*.md` | Bảng mã → nhãn. Nên làm đầu tiên |
| `silver.birth_event` | `nchs__natality_*` | Phải có `ga_method`, `bw_method`, `quality_flags` |
| `silver.maternal_factor` | `nchs__natality_*` | Tuổi mẹ, hút thuốc, bệnh lý, khám thai… Lưu ý cờ báo cáo `F_*` |
| `silver.infant_outcome` | `nchs__linked_*` | **Không UNION** với Natality (trùng ca sinh) |
| `silver.country_indicator` | `who_gho__*`, `unicef__*`, `worldbank__*` | Chỉ lấy kỳ mới nhất `max(_source_version)`; loại dòng vùng/nhóm |
| `silver.signal_record` | `physionet__tpehg_*`, `stream__tpehg_signal` | Khử trùng streaming theo `session` |
| `silver.ref__intergrowth21_birthweight` | (nguồn ngoài, cần nạp) | Cho SGA; ghi nguồn + license |

**Lưu ý kỹ thuật:**
- Bronze có `source('bronze', '<bảng>')` sẵn trong dbt (`transform/dbt/models/bronze_sources.yml`).
- Toàn bộ NCHS (21,8 triệu dòng) xử lý được bằng SQL trên Trino. Đã thử ngày 04/12/2026: tạo bảng có ép kiểu 4 cột mất **77 giây**, tổng hợp 6 năm mất 15 giây. Giữ partition theo `data_year`. Biến đổi rất nặng (join lớn, nhiều cửa sổ) thì dùng `incremental` theo `data_year` hoặc PySpark.
- Mã gốc là chuỗi chưa trim: ép kiểu bằng `CAST(NULLIF(trim(col), '<mã không rõ>') AS integer)`. Mã "không rõ" của từng cột ghi trong tài liệu nguồn (ví dụ `OEGest_Comb` dùng `99`, `DBWT` dùng `9999`).
- Mỗi bảng có `schema.yml`: mô tả bảng và **mọi cột**, test `not_null` + `unique` cho khoá, `accepted_values` cho cột mã.
- Tự kiểm: tỷ lệ PTB/LBW tính từ `silver.birth_event` phải khớp bảng A6.

**Giao cho Gold:** PR đã merge, kèm danh sách bảng/cột trong `schema.yml`. Báo nhóm khi bảng ổn định.

## B2. Gold
**Mục tiêu:** bảng sẵn dùng cho phân tích, dashboard và model. Không còn bước làm sạch ở tầng này.

**Đọc trước:** `schema.yml` của Silver, `docs/definitions.md`, phần B3–B4 (nhu cầu của Model và Visualization).

**Bảng Gold dự kiến:**

| Loại | Ví dụ | Cho ai |
|---|---|---|
| `gold.fact_*`, `gold.dim_*` | `fact_birth_outcome`; `dim_time`, `dim_country`, `dim_mother_age_group` | Phân tích chung |
| `gold.mart_<domain>_*` | `mart_ptb_lbw_rate` (theo năm, nhóm), `mart_risk_factor`, `mart_infant_mortality`, `mart_country_indicator` | Visualization |
| `gold.ml_features_*` | `ml_features_ptb_birth` (NCHS), `ml_features_ptb_ehg` (TPEHG) | Model |

**Quy tắc:**
- **Mart đã ẩn ô nhỏ:** cột số đếm < 10 thì để `NULL` và có cờ `suppressed = true`. Visualization dùng thẳng, không tự xử lý lại.
- Mart lưu **cả tử số và mẫu số** (ví dụ `n_preterm`, `n_births_known_ga`), không chỉ tỷ lệ, để BI cộng dồn đúng.
- `ml_features_*`:
  - một dòng là một đơn vị dự đoán (ca sinh hoặc bản ghi EHG);
  - có cột nhãn rõ ràng (`label_ptb`);
  - có cột chia tập (`split` = train/valid/test) cố định, sinh bằng hash của khoá để chia tách tái lập được;
  - **không chứa biến rò rỉ nhãn**, ví dụ biến đo sau khi sinh, hay tuổi thai khi nhãn là PTB.
- Mỗi bảng có `schema.yml` (mô tả, test). Tỷ lệ trong mart phải khớp bảng A6.

**Giao:** báo Model và Visualization tên bảng, cột, nghĩa; mọi thay đổi cột đi qua PR.

## B3. Model (load Gold để build model)
**Mục tiêu:** mô hình dự đoán PTB/LBW, đánh giá trung thực, tái lập được.

**Đọc dữ liệu từ máy bạn:**
- Đọc bằng Python qua Trino:
  ```python
  # pip install "trino[sqlalchemy]" pandas scikit-learn
  import pandas as pd
  from sqlalchemy import create_engine

  engine = create_engine("trino://ml@127.0.0.1:8080/lakehouse")
  df = pd.read_sql("SELECT * FROM gold.ml_features_ptb_ehg", engine)
  ```
- Bảng lớn (NCHS, hàng triệu dòng): **không kéo hết về pandas**. Lọc hoặc lấy mẫu bằng SQL (`WHERE split = 'train' AND data_year = 2024`, `TABLESAMPLE BERNOULLI (5)`), hoặc dùng Spark Connect (`sc://localhost:15002`).

**Lưu ý chuyên môn:**
- **TPEHG:** 300 bản ghi, chỉ 38 ca sinh non, nên mất cân bằng lớp. Dùng stratified CV, báo cáo AUC-PR, sensitivity/specificity, không chỉ accuracy. Dữ liệu thu năm 1997–2005, cỡ mẫu nhỏ: nói rõ giới hạn khi diễn giải.
- **NCHS:** dữ liệu Mỹ, không có địa lý. Kết quả không suy rộng trực tiếp cho Việt Nam.
- Dùng đúng `split` có sẵn trong Gold, không tự chia lại. Kiểm tra rò rỉ nhãn trước khi train.
- MLflow không thuộc phạm vi dự án: ghi tham số, chỉ số, phiên bản dữ liệu (tên snapshot, commit Git) vào `ml/README.md` hoặc file kết quả trong `ml/`.
- Muốn đưa dự đoán vào lakehouse cho Visualization dùng: ghi vào `gold.ml_predictions_<tên>` qua Spark hoặc Trino, có cột phiên bản mô hình.

**Commit:** code, `requirements.txt` (pin version), notebook đã xoá output. **Không** commit dữ liệu hay file mô hình đã train.

## B4. Visualization theo domain
**Mục tiêu:** dashboard cho từng domain. Chỉ đọc `gold.mart_*` và `gold.dim_*`, không đọc Silver hay Bronze.

**Domain gợi ý** (thống nhất với người làm Gold):

| Domain | Câu hỏi chính | Mart |
|---|---|---|
| Sinh non & nhẹ cân | Tỷ lệ PTB/LBW theo năm, mức độ (cực non…), giới, đa thai | `mart_ptb_lbw_rate` |
| Yếu tố nguy cơ của mẹ | PTB/LBW theo tuổi mẹ, hút thuốc, tiểu đường, tăng huyết áp, khám thai, BMI | `mart_risk_factor` |
| Tử vong sơ sinh | Tỷ suất tử vong sơ sinh theo tuổi thai, cân nặng, nguyên nhân | `mart_infant_mortality` |
| Quốc tế & Việt Nam | LBW/PTB các nước, Việt Nam so với khu vực; bối cảnh kinh tế–y tế | `mart_country_indicator` |
| Tín hiệu & mô hình | Minh hoạ tín hiệu EHG, kết quả mô hình | `mart_ehg_*`, `ml_predictions_*` |

**Kết nối công cụ BI tới Trino:** host `127.0.0.1`, cổng `8080`, catalog `lakehouse`, schema `gold`, user bất kỳ, không mật khẩu.
- Ưu tiên công cụ mã nguồn mở: Apache Superset (phương án đã có trong ADR 0008), Metabase, hoặc Python (Plotly/Streamlit).
- Công cụ BI chạy trong Docker thì dùng host `host.docker.internal` thay cho `127.0.0.1`. Ví dụ chuỗi kết nối SQLAlchemy cho Superset: `trino://viz@host.docker.internal:8080/lakehouse`.
- Không thêm service BI vào `compose.yaml` của lakehouse khi chưa thống nhất với nhóm (tác động RAM, ADR 0008).

**Quy tắc hiển thị:**
- Ô đã ẩn (`suppressed = true`) hiển thị "< 10", không hiển thị 0.
- Mỗi biểu đồ ghi nguồn và năm dữ liệu.
- Chỉ số quốc gia của WHO/UNICEF là **ước tính mô hình**, mới đến 2020: ghi chú trên chart.
- Không đặt cạnh nhau như cùng một thước đo các chỉ số đo khác phương pháp: PTB của NCHS là ước tính sản khoa, còn PTB của WHO là ước tính mô hình.

**Commit vào `viz/`:** SQL của từng chart, file export dashboard (nếu công cụ hỗ trợ), mô tả domain. Không commit ảnh hay số liệu có ô nhỏ.

---

# Phần C — Khi gặp vấn đề
| Vấn đề | Xem |
|---|---|
| Cài đặt, stack không lên | `docs/runbook/local-setup.md` mục 7 |
| Bảng hoặc cột Bronze có nghĩa gì, mã gì | `docs/bronze-catalog.md`, `docs/sources/<nguồn>.md` |
| Lỡ làm hỏng một bảng Silver/Gold | `docs/runbook/teamwork.md` mục 1.4 (Iceberg giữ lịch sử 60 ngày); hoặc chạy lại `dbt build` |
| Cần Bronze mới (năm NCHS mới, kỳ WHO mới) | Người giữ dữ liệu xuất snapshot mới (`docs/runbook/snapshot.md`) |
| Máy chậm, thiếu RAM | `docker compose stop kafka-ui signal-replayer`; `docs/runbook/resources.md` |
| Mục lục toàn bộ tài liệu | `docs/README.md` |
