# Hướng dẫn bàn giao: làm tiếp Silver / Gold trên lakehouse

Đối tượng đọc: thành viên nhóm nhận tiếp dự án sau khi MVP (lakehouse + Bronze) hoàn tất. Lộ trình đọc cho thành viên mới: mục 2 (giống `docs/team-guide.md`). Mục lục toàn bộ tài liệu: `docs/README.md`. Mục tiêu: **dựng được stack bằng một lệnh, hiểu Bronze, rồi bắt đầu Silver/Gold mà không cần cài thêm gì hay hỏi lại người làm Bronze.**

## 0. Người bàn giao: gửi gì cho thành viên
Gửi **2 thứ**:

| Gửi | Qua kênh | Ghi chú |
|---|---|---|
| Link repo `https://github.com/sutobode/DataFabric` | Bất kỳ | Code, tài liệu, `.env` (ADR 0011) |
| `datafabric-snapshot-20261204T033805Z.tar` (3,6 GB) + `.tar.sha256` | **Chỉ kênh nội bộ** (ổ chung, USB) | Có dữ liệu cá thể NCHS: không đưa lên GitHub, email hay nơi công khai |

Tin nhắn mẫu:

> Lakehouse PTB/LBW đã sẵn sàng, Bronze đã nạp đủ. Cần Docker Desktop (RAM máy ≥ 16 GB, đĩa trống ≥ 45 GB) và Git.
> 1. `git clone https://github.com/sutobode/DataFabric.git && cd DataFabric`
> 2. Tạo thư mục `backups`, chép 2 file snapshot mình gửi vào đó.
> 3. `docker compose --profile snapshot run --rm snapshot-import datafabric-snapshot-20261204T033805Z.tar`
> 4. `docker compose up -d` (lần đầu ≈ 15 phút), rồi kiểm tra: `docker compose --profile test run --rm e2e` phải ra `38 passed`.
>
> Sau đó đọc mục "Tài liệu cho người mới" trong README (lộ trình 7 bước), phần vai trò của bạn trong `docs/team-guide.md`. Xem và truy vấn dữ liệu Bronze (Trino, DBeaver, Python, Spark; có ví dụ chạy sẵn): `docs/runbook/data-access.md`. Chi tiết cài đặt và xử lý sự cố: `docs/runbook/local-setup.md`.

Các thành viên tự tổ chức việc của mình theo `docs/team-guide.md`. Có Bronze mới (năm NCHS mới) thì xuất snapshot mới (`docs/runbook/snapshot.md`) và gửi lại.

## 1. Hiện trạng bàn giao

| Hạng mục | Trạng thái |
|---|---|
| Hạ tầng MVP | Docker Compose một máy, 100% OSS, tổng `mem_limit` ≈ 10 GB. Cài theo `docs/runbook/local-setup.md`: nhập snapshot (≈ 25 phút) hoặc nạp từ đầu bằng 2 lệnh. Gồm SeaweedFS (lưu file cục bộ, giao thức S3 nội bộ, không dùng cloud), PostgreSQL, Polaris (Iceberg REST), Spark Connect, Trino, Airflow, Kafka |
| Bronze | 7 nguồn lõi đã nạp (mục 3), mỗi nguồn có tài liệu `docs/sources/<nguồn>.md`. Máy mới **tự nạp** sau `up`: DAG `bronze_bootstrap` + các DAG có lịch (ADR 0009) |
| Sẵn sàng cho Silver/Gold | dbt-core 1.12.8 + dbt-trino 1.12.0 cài sẵn trong container `airflow`. Project `transform/dbt/` đã có source Bronze. `transform/jobs/` dành cho PySpark. Trino và dbt tạo, merge, xoá được bảng `silver`/`gold` (có e2e test) |
| Kiểm soát chất lượng | Mỗi lần nạp ghi `bronze._ingestion_log`; kiểm tra DQ ghi `bronze._dq_results`; lỗi mức `error` chặn DAG |
| Kiểm thử | Unit test: `docker compose --profile test run --rm tests`. End-to-end, đối chiếu số dòng với tài liệu nguồn: `docker compose --profile test run --rm e2e` |
| Namespace | `bronze` (đã có dữ liệu); `silver` và `gold` **đã được tạo sẵn, đang trống** |
| Chưa làm | Silver, Gold, dashboard, ML (Backlog), các hạng mục Sau MVP (mục 8) |

Trạng thái chi tiết, việc đang dở: `PROGRESS.md`. Kế hoạch: `TASKS.md`.

## 2. Đọc tài liệu theo thứ tự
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

## 3. Dữ liệu Bronze hiện có

| Nguồn | Bảng `lakehouse.bronze.*` | 1 dòng = | Partition | Quy mô |
|---|---|---|---|---|
| CDC NCHS Natality 2020–2025 | `nchs__natality_us`, `nchs__natality_territories` | 1 ca sinh | `data_year` | ≈ 3,6 triệu ca/năm (US); ≈ 23 nghìn ca/năm (lãnh thổ) |
| NCHS Linked Birth/Infant Death (2024 period / 2023 cohort) | `nchs__linked_den_{us,territories}` (ca sinh), `nchs__linked_num_{us,territories}` (ca tử vong < 1 tuổi) | 1 ca sinh / 1 ca tử vong | `data_year` | den ≈ 3,6 triệu/năm; num ≈ 20 nghìn/năm |
| WHO GHO | `who_gho__observations`, `__countries`, `__indicators` | 1 quan sát quốc gia × năm × chiều | `_source_version` | 7.184 quan sát/kỳ |
| UNICEF SDMX | `unicef__nutrition_observations` | 1 quan sát | `_source_version` | 6.573 dòng/kỳ |
| World Bank WDI | `worldbank__wdi_observations`, `__countries`, `__indicators` | 1 quốc gia × chỉ số × năm | `_source_version` | 386.232 dòng (22 chỉ số) |
| PhysioNet TPEHG | `physionet__tpehg_records` (thai phụ + kết cục), `physionet__tpehg_signals` (header kênh) | 1 bản ghi / 1 kênh | `_source_version` | 300 bản ghi (38 non), 3.600 kênh |
| Streaming TPEHG (Kafka) | `stream__tpehg_signal` | 1 message = 1 giây tín hiệu 3 bản ghi demo | `event_date` | xem `docs/sources/stream_tpehg_signal.md` |

Số dòng chính xác theo từng năm, file: mục 4 của từng `docs/sources/<nguồn>.md`. Cả 7 nguồn đã đối chiếu với tài liệu gốc.

### Quy ước Bronze (ADR 0005), cần nắm trước khi đọc
- **Cột nguồn đều là STRING, giữ nguyên mã gốc**:
  - fixed-width được cắt đúng vị trí và không trim;
  - giữ số 0 ở đầu;
  - ô trống là chuỗi dấu cách;
  - `NULL` chỉ có nghĩa "cột không tồn tại trong năm/phiên bản đó".
- **Cột kỹ thuật:**
  - `_source`
  - `_source_file`: URI file gốc trong `raw-files`
  - `_source_version`: tên file hoặc ngày phát hành
  - `_ingested_at`
  - `_batch_id`: tra trong `_ingestion_log` / `_dq_results`
- **Bảng API giữ mọi kỳ nạp.** Silver phải lấy kỳ mới nhất, `max(_source_version)`, nếu không sẽ nhân bản. WHO hiện đã có 2 kỳ.
- **Comment của cột** chứa mô tả theo tài liệu nguồn. Xem bằng `DESCRIBE` hoặc `SHOW CREATE TABLE` trên Trino.
- **Bronze không sửa dữ liệu.** Mọi làm sạch, ép kiểu, đổi mã thành nhãn đều thuộc Silver.

## 4. Bẫy dữ liệu quan trọng nhất (đọc kỹ)

1. **NCHS: điều khoản.** Cấm tái định danh, cấm liên kết bản ghi NCHS với nguồn cá thể khác. Khi công bố, ẩn các ô có dưới 10 ca.
2. **NCHS Linked `den` US trùng Natality US cùng năm** (cùng 3.638.436 ca năm 2024). **Không UNION hai bảng.** Dùng Natality làm `birth_event` chính; Linked dùng cho kết cục tử vong (`num`) và mẫu số.
3. **Tuổi thai NCHS:**
   - Dùng `OEGest_Comb` (ước tính sản khoa, `99` = không rõ) và `OEGest_R3` (`1` = < 37 tuần, `2` = ≥ 37, `3` = không rõ).
   - `COMBGEST` là theo LMP, **không gộp** với OE (`ga_method` khác nhau).
   - Tỷ lệ PTB US đã kiểm: 10,41% (2025), 10,40% (2024).
4. **Cân nặng NCHS:** `DBWT` 4 chữ số, gram; `9999` = không rõ.
5. **Lãnh thổ:**
   - Natality lãnh thổ có PR, Guam, VI, AS, MP. Linked lãnh thổ chỉ có PR và Guam.
   - Năm 2021 Natality lãnh thổ có 23.458 dòng, nhiều hơn User Guide 10 dòng `RESTATUS = 4`. Đây là ngoại lệ đã kiểm chứng (`docs/sources/nchs_natality.md` mục 4).
6. **Cờ báo cáo `F_*`:** khi tính tỷ lệ một mục (hút thuốc, tiểu đường…), chỉ lấy khu vực có cờ tương ứng = `1`.
7. **Chỉ số quốc gia là ước tính mô hình:**
   - WHO PTB/LBW và UNICEF LBW không phải số đo trực tiếp.
   - LBW của World Bank trùng UNICEF và dừng ở 2020. Chọn **một** nguồn cho mỗi chỉ số, đừng cộng hoặc trung bình chéo.
8. **UNICEF / World Bank có dòng vùng/nhóm** (khu vực, nhóm thu nhập) lẫn với quốc gia. Lọc theo `REPORTING_LVL` (UNICEF) hoặc danh sách quốc gia (`worldbank__countries`, bỏ `trim(region__value) = 'Aggregates'`; giá trị vùng có dấu cách thừa).
9. **TPEHG:**
   - `gestation` là tuổi thai lúc sinh, dùng để xác định PTB; `rectime` là tuổi thai lúc ghi tín hiệu.
   - Giá trị `None` là thiếu.
   - Tín hiệu gốc là file WFDB trong `raw-files`; Bronze chỉ giữ header.
10. **Streaming:** mỗi lần phát lại có `session` mới. Silver khử trùng theo (`record`, `session`, `second`).

Danh sách đầy đủ: mục 7 trong từng `docs/sources/<nguồn>.md`.

## 5. Bắt đầu Silver

### 5.1 Mô hình đích (CLAUDE.md mục 3)
- `silver.birth_event`, `silver.maternal_factor`, `silver.infant_outcome`, `silver.country_indicator`, `silver.signal_record`, `silver.ref__*` (bảng mã → nhãn).
- `birth_event` luôn có `ga_method` (obstetric_estimate / lmp / unknown), `bw_method` (measured / card / recall / unknown), `sample_weight`, `strata`, `cluster` (cho khảo sát), `quality_flags`.
- **Gợi ý ánh xạ từng cột** đã có trong mục 8 của mỗi `docs/sources/<nguồn>.md`: bắt đầu từ đó.
- Gold: `gold.fact_birth_outcome`, `gold.dim_*`, `gold.mart_*`, `gold.ml_features_*`.

### 5.2 Công cụ: chọn trước khi code
- **PySpark qua Spark Connect:** có sẵn, phù hợp với NCHS (lớn) và tín hiệu (`mapInPandas`).
- **SQL trên Trino:** có sẵn, ghi được vào `silver`/`gold`.
- **dbt** (`dbt-core` 1.12.8 + `dbt-trino` 1.12.0, Apache-2.0): **có sẵn** (ADR 0009). Chạy bằng `docker compose exec airflow dbt build`. Project ở `transform/dbt/`; model đặt trong `models/silver/` hoặc `models/gold/` sẽ tự ghi vào namespace tương ứng. Quy ước: CLAUDE.md mục 5 (`schema.yml`, test `not_null`/`unique`, incremental `merge`). Hướng dẫn nhanh: `transform/README.md`.
- Gợi ý chia việc: bảng mã và chỉ số quốc gia (nhỏ) viết bằng dbt; NCHS từng năm và tín hiệu viết bằng PySpark.

### 5.3 Mẫu job Silver (PySpark, idempotent)
Đặt logic trong `transform/jobs/<entity>.py` (đã mount sẵn vào `airflow`, import bằng `from transform.jobs import …`), DAG chỉ gọi hàm.
```python
"""silver.country_indicator from the latest WHO GHO version (example skeleton)."""

from common.config import Settings
from common.spark import get_spark


def run(run_date: str) -> None:
    settings = Settings.from_env()
    spark = get_spark(settings)
    src = settings.table("who_gho__observations")
    spark.sql(f"""
        MERGE INTO {settings.catalog}.silver.country_indicator t
        USING (
            SELECT spatialdim AS country_iso3, CAST(timedim AS INT) AS year,
                   indicatorcode AS indicator_code, CAST(numericvalue AS DECIMAL(12,4)) AS value,
                   'who_gho' AS source, _source_version AS lineage_version
            FROM {src}
            WHERE _source_version = (SELECT max(_source_version) FROM {src})
              AND spatialdimtype = 'COUNTRY'
        ) s
        ON t.source = s.source AND t.country_iso3 = s.country_iso3
           AND t.indicator_code = s.indicator_code AND t.year = s.year
        WHEN MATCHED THEN UPDATE SET *
        WHEN NOT MATCHED THEN INSERT *
    """)
```
- Mẫu trên chỉ minh hoạ. Kiểm tra khoá duy nhất (có các chiều `dim1`/`dim2` không) theo `docs/sources/who_gho.md` trước khi dùng.
- Tạo bảng trước bằng `CREATE TABLE IF NOT EXISTS … USING iceberg PARTITIONED BY (...)`, format v2.
- Nguyên tắc bắt buộc (CLAUDE.md mục 5):
  - Chỉ dùng Spark Connect: không `sparkContext`, không RDD.
  - Không `collect()` / `toPandas()` trên dữ liệu lớn.
  - Xử lý NCHS **từng năm một**: `WHERE data_year = …`, ghi bằng `overwritePartitions` hoặc `MERGE`.
  - Endpoint, bucket, credential đọc qua `common/config.py`, không hardcode.
- **Partition theo cách truy vấn thật**: NCHS theo `data_year`; chỉ số quốc gia theo `year` hoặc không partition (dữ liệu nhỏ). Tránh cột cardinality cao.

### 5.4 DAG Airflow
- Mẫu: `orchestration/dags/who_gho_bronze.py`. Quy ước:
  - Import từ `airflow.sdk`; khai báo `catchup`, `max_active_runs`, `retries`, `on_failure_callback`.
  - Một DAG một file.
  - Task chỉ gọi hàm trong `transform/…`.
  - Load NCHS nặng thì đặt `pool="spark_heavy"`.
- **Nối tầng bằng Asset.** Task `validate_*` của Bronze phát `Asset("iceberg://lakehouse/bronze/<table>")`. DAG Silver đặt `schedule=[Asset(...)]` để tự chạy khi Bronze có dữ liệu mới, và task cuối phát `Asset("iceberg://lakehouse/silver/<entity>")` cho Gold (bảng đầy đủ: `docs/team-guide.md` A5).
- **Code đã mount sẵn:** `transform/` có trong `airflow` và container test, không cần sửa compose. Task dbt dùng `BashOperator(bash_command="dbt build -s <selector>")`: biến `DBT_*` đã được đặt sẵn.

### 5.5 Kiểm thử, DQ và tài liệu
- Unit test với dữ liệu giả nhỏ trong `tests/fixtures/`; e2e trong `tests/integration/`.
- DQ Silver: `not_null` và `unique` cho khoá; số dòng Silver so với Bronze sau lọc; tỷ lệ PTB/LBW so với số công bố (ví dụ US 2024 PTB 10,40%). Dùng lại `quality/bronze_dq.py` (GX qua Trino) và ghi vào bảng kết quả DQ.
- Mỗi bảng Silver/Gold cần mô tả cột, nguồn, quy tắc biến đổi. Đề xuất đặt ở `docs/silver/<entity>.md`.

## 6. Quy trình làm việc trong repo
- **Lint, test trước khi commit:**
  - `pre-commit run --all-files`: ruff, sqlfluff (SQL dbt), nbstripout (notebook), detect-secrets…; Python trên host cần `pip install pre-commit ruff`.
  - Test chạy trong container: `docker compose --profile test run --rm tests`.
- **Commit:** message tiếng Anh, chỉ commit code đã chạy được.
- **Không bao giờ commit:** credential (ngoài `.env` của stack local, ADR 0011), dữ liệu tải về (`data/`, `*.zip`, `*.parquet`), file NBER `.dct` (GPL).
- **Đổi kiến trúc** (engine, catalog, storage, partition, thêm công cụ) → viết ADR trước. Thêm service mới → kiểm tra license OSI, đặt `mem_limit`, cập nhật bảng RAM trong `CLAUDE.md`.
- **Không xoá:**
  - Bucket, bảng, snapshot, volume khi chưa thống nhất với nhóm.
  - Không dùng `docker compose down -v`: lệnh này xoá sạch toàn bộ dữ liệu, phải nạp lại NCHS mất vài giờ.
- **Tài liệu viết tiếng Việt;** tên biến, code tiếng Anh.
- **Dùng Claude Code:** `CLAUDE.md` và `PROGRESS.md` được đọc tự động. Cập nhật `PROGRESS.md` khi kết thúc phiên để phiên sau làm tiếp được.

## 7. Vận hành nhanh

| Việc | Lệnh / tài liệu |
|---|---|
| Bật/tắt stack (giữ dữ liệu) | `docker compose up -d` / `docker compose down` |
| Xem trạng thái, RAM | `docker compose ps`, `docker stats` |
| Thiếu RAM | `docker compose stop kafka-ui signal-replayer` |
| Nạp lại / thêm năm NCHS | `docs/runbook/operations.md` mục 2 |
| Thêm nguồn Bronze mới | `docs/runbook/operations.md` mục 3 + `docs/sources/_template.md` |
| CDC phát hành năm mới | DAG `nchs_natality_release_check` (hằng quý) sẽ fail để báo |
| Bảo trì Iceberg | DAG `iceberg_maintenance` (mọi bảng `bronze`, `silver`, `gold`): xoá snapshot/file thừa > 60 ngày, giữ 5 gần nhất (`operations.md` mục 4) |
| Chia sẻ Bronze cho thành viên mới | `docs/runbook/snapshot.md` |
| Lỗi thường gặp | `docs/runbook/operations.md` mục 6 |

## 8. Việc tiếp theo đề xuất
**Phân tích** (Backlog trong `TASKS.md`):
1. `silver.ref__*` (bảng mã NCHS → nhãn theo User Guide) và `silver.country_indicator` (WHO + UNICEF + WB): dễ nhất, nên làm đầu.
2. `silver.birth_event` / `maternal_factor` / `infant_outcome` từ NCHS (từng năm).
3. `silver.signal_record` từ TPEHG và streaming.
4. Gold: `fact_birth_outcome`, `mart_*` (ẩn ô < 10), `ml_features_*`.

**Hạ tầng Sau MVP** (`CLAUDE.md` mục 2.2; chỉ làm khi nhóm thống nhất):
- Máy chủ dùng chung cho cả nhóm (cách B trong `docs/runbook/teamwork.md`): cần xác thực và phân quyền trước.
- Superset/JupyterLab (ADR 0008).
- Keycloak + phân quyền: **bắt buộc trước khi nạp dữ liệu hạn chế** (DHS, MICS, MIMIC).
- OpenMetadata, monitoring, Write–Audit–Publish.

**Nguồn mở rộng cần đăng ký** (DHS VN, MICS VN, MIMIC-III…): xem `docs/data-sources.md`. Dữ liệu này vào namespace `restricted_<source>_<project>` và **chỉ nạp sau khi có phân quyền**.
