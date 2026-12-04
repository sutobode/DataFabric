# Hướng dẫn cho cả nhóm — Silver · Gold · Model · Visualization

Tài liệu chung cho mọi thành viên khai thác lakehouse. Mọi quy định ở đây lấy từ kiến trúc đã chốt: `CLAUDE.md` mục 1–3, 5–7, `docs/architecture.md`, ADR trong `docs/adr/`. Khi hai tài liệu lệch nhau thì **`CLAUDE.md` và ADR là chuẩn**.

Đọc **Phần A** (chung), rồi phần vai trò của mình ở **Phần B**.

## Lộ trình cho thành viên mới (nhận repo + file dữ liệu)
| Bước | Tài liệu | Để làm gì |
|---|---|---|
| 1 | `README.md` | Tổng quan, sơ đồ kiến trúc, địa chỉ truy cập |
| 2 | `docs/runbook/local-setup.md` mục 3A, 4 | **Cài đặt** từ repo + file snapshot nhận từ nhóm, kiểm tra cài thành công |
| 3 | `docs/architecture.md` mục 1–6 | **Lakehouse hoạt động ra sao**: các thành phần, dữ liệu được nạp vào Bronze thế nào (batch, streaming), các tầng |
| 4 | `docs/compliance.md` | Điều khoản dữ liệu, **bắt buộc trước khi dùng dữ liệu** |
| 5 | `docs/team-guide.md` | **Chuẩn làm việc** (đặt tên, công cụ, nối tầng, kiểm thử, Git) và hướng dẫn **theo vai trò**: Silver, Gold, Model, Visualization |
| 6 | `docs/handoff.md` mục 3–5, `docs/bronze-catalog.md`, `docs/sources/<nguồn>.md` | **Hiểu dữ liệu Bronze**: có gì, bẫy dữ liệu, từ điển cột, gợi ý ánh xạ Silver |
| 7 | `transform/README.md`, `docs/runbook/data-access.md` | **Dùng công cụ**: dbt / PySpark để xây Silver/Gold; Trino, DBeaver, Python, Spark để khai thác |

Tra cứu khi cần: `CLAUDE.md` (quy ước bắt buộc), `docs/adr/` (lý do các quyết định), `docs/runbook/operations.md` (vận hành, lỗi thường gặp), `docs/runbook/teamwork.md` (đồng bộ, khôi phục bảng), `docs/definitions.md`.

| Vai trò | Làm gì | Đọc từ | Ghi ra |
|---|---|---|---|
| **Silver** | Làm sạch, ép kiểu, giải mã, hợp nhất Bronze thành mô hình chung đa nguồn | `bronze.*` | `silver.<entity>`, `silver.ref__*` |
| **Gold** | Bảng phân tích: fact/dim, mart theo domain, bảng đặc trưng cho model | `silver.*` (và fact/dim của chính Gold) | `gold.fact_*`, `gold.dim_*`, `gold.mart_*`, `gold.ml_*` |
| **Model** | Huấn luyện, đánh giá mô hình dự đoán PTB/LBW | `gold.ml_features_*` | Code trong `notebooks/ml/`; dự đoán (tuỳ chọn) `gold.ml_predictions_*` |
| **Visualization** | Dashboard theo domain | `gold.mart_*`, `gold.dim_*` | Dashboard (Superset theo ADR 0008) |

---

# Phần A — Chung cho mọi người

## A1. Kiến trúc bạn đang làm việc trên đó
Chi tiết từng thành phần và luồng nạp Bronze: `docs/architecture.md` mục 1–6.

```mermaid
flowchart TB
    subgraph L["Lakehouse trên máy bạn (Docker Compose)"]
        BR["bronze.*<br/>dữ liệu thô, mã gốc<br/>(đã nạp, không sửa)"]
        SV["silver.* (entity)<br/>sạch, đúng kiểu, đa nguồn"]
        GD["gold.fact_* · dim_* · mart_* · ml_*"]
        BR -->|"dbt (Trino) hoặc PySpark (Spark Connect)<br/>DAG Airflow, kích hoạt bằng Asset"| SV
        SV -->|"dbt (Trino) hoặc PySpark"| GD
    end
    GD -->|"Trino 127.0.0.1:8080"| ML["Model<br/>notebooks/ml"]
    GD -->|"Trino"| BI["Visualization<br/>Superset (ADR 0008)"]
    ML -.->|"gold.ml_predictions_*"| GD
```

| Thành phần | Vai trò với Silver/Gold | Địa chỉ |
|---|---|---|
| **Iceberg v2** trên SeaweedFS, catalog **Polaris** | Mọi bảng Silver/Gold là bảng Iceberg format v2 trong catalog `lakehouse` | (nội bộ) |
| **Trino 484** | Engine SQL: dbt chạy qua Trino; Model và BI đọc Gold qua Trino | `127.0.0.1:8080`, catalog `lakehouse`, user bất kỳ, không mật khẩu |
| **dbt-core 1.12.8 + dbt-trino 1.12.0** | ELT bằng SQL, có test. Cài sẵn trong container `airflow` (ADR 0009) | `docker compose exec airflow dbt build` |
| **Spark 4.1.4 (Spark Connect)** | Biến đổi nặng, tín hiệu EHG (`mapInPandas`) | `sc://localhost:15002` (`pyspark-client==4.1.4`) |
| **Airflow 3.4** | Lên lịch Silver/Gold, nối tầng bằng Asset | http://127.0.0.1:8088 |

Những thứ **không** dùng trong kiến trúc (CLAUDE.md mục 1–2): dịch vụ cloud, S3 của AWS, MLflow, CI server, Kubernetes, công cụ có license không phải OSI. Thêm công cụ hay service mới phải kiểm tra license OSI, đặt `mem_limit`, cập nhật bảng RAM và **viết ADR trước** (CLAUDE.md mục 9).

## A2. Cài lakehouse trên máy của bạn (một lần, ≈ 25 phút)
Mỗi người chạy **một bản lakehouse đầy đủ trên máy mình** (cách A trong `docs/runbook/teamwork.md`).
1. Cài Docker Desktop + Git; máy RAM ≥ 16 GB, đĩa trống ≥ 45 GB.
2. Nhận file snapshot (`datafabric-snapshot-*.tar` + `.sha256`) từ người giữ dữ liệu, qua kênh nội bộ.
3. Làm theo **`docs/runbook/local-setup.md` mục 3A**, rồi kiểm tra theo **mục 4**. Phải ra `38 passed`.

Từ lần sau chỉ cần mở Docker Desktop rồi chạy `docker compose up -d`. Không sửa `compose.yaml`, `infra/` hay `.env` (trừ cổng) cho việc Silver/Gold: mọi thứ cần thiết đã có.

## A3. Nguyên tắc 1: các tầng giao nhau bằng **code trên Git**
Mỗi người có lakehouse riêng, nên **không chép bảng** giữa các máy. Mỗi tầng giao cho tầng sau bằng code biến đổi ("mọi thứ là code", CLAUDE.md mục 1):

```
Silver: push model/job  →  Gold: git pull + dựng lại Silver → push model Gold
                        →  Model / Visualization: git pull + dựng lại Silver + Gold → dùng gold.*
```
- **Bắt buộc:** Silver và Gold dựng lại được bằng **một lệnh** trên bất kỳ máy nào:
  ```bash
  git pull
  docker compose exec airflow dbt build      # toàn bộ model dbt silver + gold, theo thứ tự phụ thuộc, kèm test
  ```
  Phần viết bằng PySpark: có DAG Airflow riêng (A5), trigger bằng `docker compose exec airflow airflow dags trigger <dag_id>`.
- **Mỗi tầng chỉ đọc tầng ngay dưới:** Silver ← Bronze; Gold ← Silver (mart được đọc fact/dim của Gold); Model, Visualization ← Gold. Cần cột chưa có thì yêu cầu tầng dưới bổ sung, không đọc vượt tầng.
- Bảng là **hợp đồng** giữa các tầng: tên, cột, kiểu, khoá, ý nghĩa ghi trong `schema.yml`. Schema chỉ được thay đổi **tương thích ngược** (thêm cột). **Đổi tên hoặc xoá cột cần ADR** và báo trước cho tầng sau (CLAUDE.md mục 5 "Iceberg").

## A4. Quy ước đặt tên và lưu trữ (CLAUDE.md mục 3, 5)
| Hạng mục | Quy ước |
|---|---|
| Bảng Silver | `silver.<entity>` (`birth_event`, `maternal_factor`, `infant_outcome`, `country_indicator`, `signal_record`), bảng mã `silver.ref__<tên>` |
| Bảng Gold | `gold.<fact\|dim\|mart\|ml>_<name>` |
| Dữ liệu hạn chế (DHS, MICS, MIMIC, DASH…) | Namespace riêng `restricted_<source>_<project>`, **không** đặt trong `silver`/`gold` |
| Tên cột, tên model | `snake_case`, tiếng Anh |
| Table format | Iceberg **format v2** (không dùng v3) |
| Partition | Theo cách truy vấn thật: NCHS theo `data_year`; bảng nhỏ (chỉ số quốc gia, bảng mã) không partition. Tránh cột cardinality cao |
| Bảng thử nghiệm cá nhân | Tiền tố `zz_<tên>_`, không merge vào `master` |

Bảo trì Iceberg (gộp file nhỏ, xoá snapshot > 60 ngày, file mồ côi) chạy **tự động hằng tuần cho mọi bảng trong `bronze`, `silver`, `gold`** (DAG `iceberg_maintenance`), không cần tự làm.

## A5. Quy ước code theo công cụ (CLAUDE.md mục 5)

**dbt (SQL trên Trino), lựa chọn mặc định**
- Model đặt trong `transform/dbt/models/silver/` hoặc `models/gold/`, tự ghi vào namespace tương ứng. Đọc Bronze bằng `{{ source('bronze', '<bảng>') }}`, đọc model khác bằng `{{ ref('<model>') }}`.
- Mỗi model có **`schema.yml`**: mô tả bảng và mọi cột; test `not_null` + `unique` cho khoá; `accepted_values` cho cột mã.
- Bảng lớn: `materialized='incremental'`, `incremental_strategy='merge'`, khai báo `unique_key`.
- SQL: keyword và kiểu dữ liệu viết HOA, `snake_case`; lint bằng **sqlfluff dialect `trino`** (cấu hình `.sqlfluff`, chạy trong `pre-commit`).
- Hướng dẫn nhanh: `transform/README.md`.

**PySpark (Spark Connect), cho biến đổi nặng hoặc tín hiệu**
- Logic trong `transform/jobs/<silver|gold>_<name>.py`, chỉ dùng `SparkSession.builder.remote(...)` qua `common.spark.get_spark`. Không `sparkContext`, không RDD.
- Không hardcode endpoint/credential/bucket: đọc qua `common/config.py`.
- **Idempotent:** tham số `--run-date`/`--data-year`; ghi bằng `MERGE INTO` hoặc overwrite theo partition. NCHS xử lý **từng năm một**.
- Không `collect()` / `toPandas()` trên dữ liệu lớn. Tín hiệu WFDB xử lý bằng `mapInPandas`.
- Mẫu job: `docs/handoff.md` mục 5.3.

**Airflow 3 (lịch chạy và nối tầng)**
- Một DAG một file: `orchestration/dags/silver_<entity>.py`, `gold_<name>.py`. Mẫu: `orchestration/dags/who_gho_bronze.py`.
- Import từ `airflow.sdk`; khai báo `catchup=False`, `max_active_runs`, `retries`, `on_failure_callback`; không truy cập metadata DB trong task.
- Task **chỉ gọi** dbt / Spark Connect / script, không chứa logic dữ liệu. dbt: `BashOperator(bash_command="dbt build -s <selector>")` (biến `DBT_*` đặt sẵn). Job Spark nặng: `pool="spark_heavy"`.
- **Nối tầng bằng Asset**:

| Tầng | `schedule` | `outlets` của task cuối |
|---|---|---|
| Bronze (có sẵn) | lịch nguồn | `Asset("iceberg://lakehouse/bronze/<table>")` |
| Silver | `[Asset("iceberg://lakehouse/bronze/<table>"), ...]` | `Asset("iceberg://lakehouse/silver/<entity>")` |
| Gold | `[Asset("iceberg://lakehouse/silver/<entity>"), ...]` | `Asset("iceberg://lakehouse/gold/<name>")` |

**Kiểm thử và chất lượng (CLAUDE.md mục 7)**
- dbt test cho mọi model; unit test pytest cho job PySpark với dữ liệu giả nhỏ trong `tests/fixtures/`; e2e trong `tests/integration/`.
- DQ: số dòng so với tầng dưới sau lọc; tỷ lệ PTB/LBW so với số kiểm chứng (A8). Có thể dùng GX qua Trino như Bronze (`quality/bronze_dq.py`).
- Trước khi báo "xong": `dbt build` đạt, `docker compose --profile test run --rm tests` đạt, `pre-commit run --all-files` đạt.

## A6. Git và thư mục theo vai trò
- Repo: https://github.com/sutobode/DataFabric (**public**: ai cũng xem được code). Muốn push thì nhờ chủ repo thêm làm collaborator.
- Mỗi việc một nhánh (`silver/birth-event`, `gold/mart-ptb-lbw-rate`, `ml/ptb-ehg-baseline`, `viz/domain-country`), gộp vào `master` qua Pull Request có ít nhất 1 người review. Commit message tiếng Anh; tài liệu tiếng Việt.

| Vai trò | Thư mục |
|---|---|
| Silver | `transform/dbt/models/silver/`, `transform/jobs/silver_*.py`, `orchestration/dags/silver_*.py`, `docs/silver/<entity>.md` |
| Gold | `transform/dbt/models/gold/`, `transform/jobs/gold_*.py`, `orchestration/dags/gold_*.py`, `docs/gold/<name>.md` |
| Model | `notebooks/ml/` (notebook, script, `requirements.txt` pin version). Job ghi `gold.ml_predictions_*` đặt ở `transform/jobs/gold_ml_*.py` |
| Visualization | `notebooks/viz/` (khám phá). Dashboard Superset: `infra/config/superset/` khi `bi.yml` được dựng (B4) |

- **Không bao giờ commit** (repo public): credential ngoài `.env` của stack local (ADR 0011), `backups/`, file `.tar`, dữ liệu, file mô hình đã train (`*.pkl`, `*.joblib`, `*.onnx`, thư mục `artifacts/`), ảnh hoặc bảng có số liệu cá thể hay ô nhỏ. Output notebook được `pre-commit` (nbstripout) xoá tự động.

## A7. Quy tắc dữ liệu (bắt buộc, CLAUDE.md mục 6)
Đọc `docs/compliance.md` trước khi dùng dữ liệu.
- **NCHS:** cấm tái định danh, cấm liên kết bản ghi với dữ liệu định danh cá nhân. Không đưa dữ liệu cá thể ra khỏi lakehouse.
- **Công bố hoặc chia sẻ ra ngoài nhóm:** chỉ số tổng hợp, **ẩn ô có số đếm < 10** (ngưỡng cấu hình được: biến dbt `small_cell_threshold`).
- **DHS, IHME, NICHD DASH:** cấm phân phối lại; chỉ trong `restricted_*`, chỉ người được duyệt, không lên dashboard dùng chung.
- **Ghi nguồn:** CDC NCHS, WHO, UNICEF, World Bank (CC BY 4.0), PhysioNet TPEHG (ODC-By, trích Fele-Žorž et al. 2008).
- **Không gộp chỉ số đo khác phương pháp** mà không ghi rõ (`ga_method`, `bw_method`; số đo thực và ước tính mô hình).
- Snapshot và `.env` chỉ lưu trên máy thành viên; ai rời nhóm thì xoá.

## A8. Định nghĩa dùng chung (`docs/definitions.md`)
- **PTB:** < 37 tuần (cực non < 28; rất non 28–31; trung bình 32–33; muộn 34–36).
- **LBW:** < 2500 g (VLBW < 1500 g; ELBW < 1000 g).
- **SGA:** < bách phân vị 10 theo INTERGROWTH-21st (24–42 tuần). Bảng chuẩn chưa nạp, do Silver bổ sung.
- **Số kiểm chứng** (NCHS Mỹ, ước tính sản khoa), dùng để tự kiểm tra kết quả mỗi tầng:

| Năm | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|
| PTB (%) | 10,09 | 10,48 | 10,38 | 10,40 | 10,40 | 10,41 |
| LBW (%) | 8,24 | 8,52 | 8,60 | 8,58 | 8,52 | 8,42 |

PTB khớp số CDC công bố; LBW tính từ Bronze ngày 04/12/2026 (mẫu số: ca có giá trị đã biết).

---

# Phần B — Theo vai trò

## B1. Silver
**Mục tiêu:** biến Bronze (chuỗi, mã gốc, mỗi nguồn một kiểu) thành các thực thể chung, đúng kiểu, mã đã giải nghĩa. Silver **có** làm sạch và ép kiểu, nhưng không sửa Bronze.

**Đọc trước:**
- `docs/handoff.md` mục 3–5: Bronze có gì, **10 bẫy dữ liệu**, mẫu job.
- `docs/bronze-catalog.md`: danh mục toàn bộ bảng/cột Bronze.
- `docs/sources/<nguồn>.md`: từ điển cột, bảng mã; **mục 8 là gợi ý ánh xạ sang Silver**.

**Mô hình đích** (CLAUDE.md mục 3):

| Bảng | Từ Bronze | Bắt buộc / lưu ý |
|---|---|---|
| `silver.ref__*` | Bảng mã trong `docs/sources/*.md` | Mã → nhãn. Nên làm đầu tiên |
| `silver.birth_event` | `nchs__natality_*` | Luôn có `ga_method` (obstetric_estimate / lmp / unknown), `bw_method` (measured / card / recall / unknown), `sample_weight`, `strata`, `cluster` (cho khảo sát; NCHS là toàn bộ ca sinh nên để trống/hằng số và ghi rõ), `quality_flags` |
| `silver.maternal_factor` | `nchs__natality_*` | Tuổi mẹ, hút thuốc, bệnh lý, khám thai… Lưu ý cờ báo cáo `F_*` |
| `silver.infant_outcome` | `nchs__linked_*` | **Không UNION** với Natality (trùng ca sinh) |
| `silver.country_indicator` | `who_gho__*`, `unicef__*`, `worldbank__*` | Lấy kỳ mới nhất `max(_source_version)`; loại dòng vùng/nhóm; giữ cột nguồn và phương pháp |
| `silver.signal_record` | `physionet__tpehg_*`, `stream__tpehg_signal` | Khử trùng streaming theo `session` |
| `silver.ref__intergrowth21_birthweight` | Nguồn ngoài, chưa nạp | Cho SGA. Nạp như một nguồn Bronze mới (`docs/runbook/operations.md` mục 3), ghi nguồn + license |

**Lưu ý kỹ thuật:**
- Toàn bộ NCHS (21,8 triệu dòng) xử lý được bằng dbt/SQL trên Trino. Đã thử ngày 04/12/2026: tạo bảng có ép kiểu 4 cột mất **77 giây**, tổng hợp 6 năm mất 15 giây. Biến đổi rất nặng (join lớn, nhiều cửa sổ) thì dùng `incremental` theo `data_year` hoặc PySpark từng năm.
- Mã gốc là chuỗi chưa trim: `CAST(NULLIF(trim(col), '<mã không rõ>') AS INTEGER)`. Mã "không rõ" của từng cột ghi trong tài liệu nguồn (ví dụ `OEGest_Comb` dùng `99`, `DBWT` dùng `9999`).
- Giữ lại cột truy vết `_source`, `_source_version`, `_batch_id` từ Bronze để lần ngược.
- Tự kiểm: tỷ lệ PTB/LBW tính từ `silver.birth_event` khớp bảng A8.

**Giao cho Gold:** PR đã merge, `schema.yml` đầy đủ, `docs/silver/<entity>.md` (quy tắc biến đổi, nguồn), DAG phát Asset `iceberg://lakehouse/silver/<entity>`.

## B2. Gold
**Mục tiêu:** bảng sẵn dùng cho phân tích, dashboard, model. Không làm sạch ở tầng này.

**Đọc trước:** `schema.yml` và `docs/silver/*.md` của Silver, `docs/definitions.md`, phần B3–B4.

| Loại | Ví dụ (CLAUDE.md mục 3) | Cho ai |
|---|---|---|
| `gold.fact_*`, `gold.dim_*` | `fact_birth_outcome`; `dim_time`, `dim_country`, `dim_mother_age_group` | Phân tích chung |
| `gold.mart_<domain>_*` | `mart_ptb_lbw_rate`, `mart_risk_factor`, `mart_infant_mortality`, `mart_country_indicator` | Visualization |
| `gold.ml_features_*` | `ml_features_ptb_birth` (NCHS), `ml_features_ptb_ehg` (TPEHG) | Model |

**Quy tắc:**
- **Mart là dữ liệu công bố nên đã ẩn ô nhỏ** bằng macro có sẵn, ngưỡng lấy từ biến `small_cell_threshold` (mặc định 10):
  ```sql
  {{ suppress_small_cell('n_preterm') }} AS n_preterm,
  n_preterm < {{ var('small_cell_threshold') }} AS n_preterm_suppressed
  ```
  Visualization dùng thẳng, không tự xử lý lại.
- Mart lưu **cả tử số và mẫu số** (`n_preterm`, `n_births_known_ga`), không chỉ tỷ lệ, để cộng dồn đúng. Ghi rõ phương pháp đo (`ga_method`…) khi mart có nhiều nguồn.
- `ml_features_*`: một dòng một đơn vị dự đoán; cột nhãn rõ (`label_ptb`); cột `split` (train/valid/test) cố định, sinh bằng hash của khoá; **không chứa biến rò rỉ nhãn** (biến đo sau sinh, hay tuổi thai khi nhãn là PTB).
- Mọi bảng có `schema.yml`; tỷ lệ trong mart khớp bảng A8.

**Giao:** báo Model và Visualization tên bảng, cột, nghĩa (`docs/gold/<name>.md`); DAG phát Asset `iceberg://lakehouse/gold/<name>`; thay đổi cột đi qua PR (A3).

## B3. Model (đọc Gold để xây mô hình)
**Mục tiêu:** mô hình dự đoán PTB/LBW, đánh giá trung thực, tái lập được.

**Đọc dữ liệu** (từ máy bạn, Python 3.11+):
```python
# pip install "trino[sqlalchemy]" pandas scikit-learn
import pandas as pd
from sqlalchemy import create_engine

engine = create_engine("trino://ml@127.0.0.1:8080/lakehouse")
df = pd.read_sql("SELECT * FROM gold.ml_features_ptb_ehg", engine)
```
- Bảng lớn (NCHS): **không kéo hết về pandas** (CLAUDE.md mục 5). Lọc/lấy mẫu bằng SQL (`WHERE split = 'train' AND data_year = 2024`, `TABLESAMPLE BERNOULLI (5)`), hoặc dùng Spark Connect `sc://localhost:15002`.
- Chỉ đọc `gold.ml_features_*`. Cần đặc trưng mới thì yêu cầu Gold bổ sung, không tự join Silver/Bronze.

**Lưu ý chuyên môn:**
- **TPEHG:** 300 bản ghi, chỉ 38 ca sinh non, mất cân bằng lớp. Dùng stratified CV, báo cáo AUC-PR, sensitivity/specificity. Dữ liệu 1997–2005, cỡ mẫu nhỏ: nói rõ giới hạn.
- **NCHS:** dữ liệu Mỹ, không có địa lý. Không suy rộng trực tiếp cho Việt Nam.
- Dùng đúng `split` có sẵn. Kiểm tra rò rỉ nhãn trước khi train.
- **MLflow không thuộc kiến trúc.** Ghi tham số, chỉ số, phiên bản dữ liệu (tên snapshot, commit Git) vào `notebooks/ml/README.md` hoặc file kết quả trong `notebooks/ml/`.
- Đưa dự đoán vào lakehouse: job PySpark `transform/jobs/gold_ml_predictions_<tên>.py` + DAG, ghi `gold.ml_predictions_<tên>` (có cột phiên bản mô hình), theo đúng quy ước Gold (A5).
- JupyterLab trong stack là thành phần Sau MVP (ADR 0008); hiện chạy notebook trên máy bạn, kết nối Trino/Spark như trên.

**Commit:** code, `requirements.txt` (pin version), notebook (output tự xoá). **Không** commit dữ liệu hay file mô hình đã train.

## B4. Visualization theo domain
**Mục tiêu:** dashboard cho từng domain. Chỉ đọc `gold.mart_*` và `gold.dim_*`. **Không đặt logic tính toán trong dashboard**: phép tổng hợp, tỷ lệ, ẩn ô nhỏ đều nằm trong mart do Gold làm.

**Domain gợi ý** (thống nhất với Gold):

| Domain | Câu hỏi chính | Mart |
|---|---|---|
| Sinh non & nhẹ cân | Tỷ lệ PTB/LBW theo năm, mức độ, giới, đa thai | `mart_ptb_lbw_rate` |
| Yếu tố nguy cơ của mẹ | PTB/LBW theo tuổi mẹ, hút thuốc, tiểu đường, tăng huyết áp, khám thai, BMI | `mart_risk_factor` |
| Tử vong sơ sinh | Tỷ suất tử vong sơ sinh theo tuổi thai, cân nặng, nguyên nhân | `mart_infant_mortality` |
| Quốc tế & Việt Nam | LBW/PTB các nước, Việt Nam so với khu vực; bối cảnh kinh tế–y tế | `mart_country_indicator` |
| Tín hiệu & mô hình | Minh hoạ tín hiệu EHG, kết quả mô hình | `mart_ehg_*`, `ml_predictions_*` |

**Công cụ theo kiến trúc (ADR 0008):**
- **Chuẩn của dự án là Apache Superset 6.1.0** (Apache-2.0), thành phần Sau MVP: dựng bằng `infra/compose/bi.yml` + `infra/images/superset/` (image từ `6.1.0-py311` thêm `trino`, `psycopg2-binary`), dùng database `superset` đã có sẵn trong PostgreSQL, kết nối nội bộ `trino://<user>@trino:8080/lakehouse`, có `mem_limit` và cập nhật bảng RAM. **Người làm Visualization tự quyết định và tự dựng** theo ADR 0008 khi cần dashboard dùng chung. Export dashboard lưu ở `infra/config/superset/`.
- **Trước khi có `bi.yml`:** khám phá bằng client trên máy (DBeaver, notebook trong `notebooks/viz/` dùng Plotly) kết nối `127.0.0.1:8080`, catalog `lakehouse`, schema `gold`. Đây là công cụ cá nhân, không phải thành phần của hệ thống.

**Quy tắc hiển thị:**
- Ô đã ẩn (`*_suppressed = true`) hiển thị "< 10", không hiển thị 0.
- Mỗi biểu đồ ghi nguồn và năm dữ liệu.
- Chỉ số quốc gia của WHO/UNICEF là **ước tính mô hình**, mới đến 2020: ghi chú trên chart.
- Không đặt cạnh nhau như cùng thước đo các chỉ số khác phương pháp (PTB NCHS là ước tính sản khoa, PTB WHO là ước tính mô hình).
- Không đưa dữ liệu `restricted_*` lên dashboard dùng chung.

---

# Phần C — Khi gặp vấn đề
| Vấn đề | Xem |
|---|---|
| Cài đặt, stack không lên | `docs/runbook/local-setup.md` mục 7 |
| Bảng hoặc cột Bronze có nghĩa gì, mã gì | `docs/bronze-catalog.md`, `docs/sources/<nguồn>.md` |
| Lỡ làm hỏng một bảng Silver/Gold | `docs/runbook/teamwork.md` mục 1.4 (Iceberg giữ lịch sử 60 ngày); hoặc chạy lại `dbt build` |
| Cần Bronze mới (năm NCHS mới, kỳ WHO mới) | Người giữ dữ liệu xuất snapshot mới (`docs/runbook/snapshot.md`) |
| Muốn thêm công cụ / service / đổi kiến trúc | Viết ADR trước (`docs/adr/`), kiểm tra license OSI, `mem_limit` (CLAUDE.md mục 9) |
| Máy chậm, thiếu RAM | `docker compose stop kafka-ui signal-replayer`; `docs/runbook/resources.md` |
| Mục lục toàn bộ tài liệu | `docs/README.md` |
