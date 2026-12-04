# transform/: Silver và Gold (giai đoạn tiếp theo)

Mọi thứ đã sẵn sàng: dbt đã cài trong container `airflow` (ADR 0009), thư mục này được mount vào `/opt/datafabric/transform`, và namespace `silver`, `gold` đã có. Không cần cài thêm gì.

| Thư mục | Dùng cho |
|---|---|
| `dbt/` | ELT bằng SQL trên Trino (dbt-trino). Bảng Bronze đã khai báo làm source trong `dbt/models/bronze_sources.yml` |
| `dbt/models/silver/`, `dbt/models/gold/` | Model Silver và Gold. Tự ghi vào `lakehouse.silver.*` và `lakehouse.gold.*` |
| `jobs/` | Job PySpark qua Spark Connect, cho NCHS lớn và tín hiệu `mapInPandas`. Mẫu ở `docs/handoff.md` mục 5.3 |

## dbt: bắt đầu trong 1 phút
```bash
docker compose exec airflow dbt debug          # kiểm tra kết nối Trino
docker compose exec airflow dbt build          # chạy model + test
docker compose exec airflow dbt build -s silver   # chỉ các model trong models/silver/
```
Ví dụ model `dbt/models/silver/country_indicator_who.sql`:
```sql
WITH src AS (
    SELECT * FROM {{ source('bronze', 'who_gho__observations') }}
)

SELECT
    src.spatialdim AS country_iso3,
    CAST(src.timedim AS INTEGER) AS obs_year,
    src.indicatorcode AS indicator_code,
    CAST(src.numericvalue AS DOUBLE) AS obs_value
FROM src
WHERE src._source_version = (SELECT max(latest._source_version) FROM src AS latest)
```
(Đã chạy thử bằng `dbt build` và qua sqlfluff. Chỉ minh hoạ: kiểm tra khoá duy nhất và loại dòng vùng/nhóm theo `docs/sources/who_gho.md`.)
- Mặc định `materialized: table` (CREATE OR REPLACE). Bảng lớn thì dùng `incremental` + `incremental_strategy: merge` + `unique_key`.
- Mỗi model cần một `schema.yml` (mô tả + test `not_null`/`unique` cho khoá), theo CLAUDE.md mục 5.
- SQL: keyword và kiểu dữ liệu viết HOA, `snake_case`; lint bằng sqlfluff dialect `trino` (`.sqlfluff`, chạy trong `pre-commit run --all-files`).
- Mart công bố ẩn ô nhỏ bằng macro `{{ suppress_small_cell('n_births') }}`; ngưỡng là biến `small_cell_threshold` (mặc định 10) trong `dbt_project.yml`.
- Project được mount read-only. File build (`target/`, log) nằm trong `/tmp/dbt` của container.
- Lên lịch: viết DAG trong `orchestration/dags/`, task gọi `dbt build -s <selector>` (BashOperator). Dùng `schedule=[Asset("iceberg://lakehouse/bronze/<table>")]` để DAG chạy khi Bronze có dữ liệu mới; task cuối phát `Asset("iceberg://lakehouse/silver/<entity>")` (hoặc `gold/<name>`) cho tầng sau.
- Quy ước đầy đủ cho Silver/Gold/Model/Visualization: **`docs/team-guide.md`**.

## Lưu ý
- Đọc `docs/handoff.md` (bẫy dữ liệu, mô hình đích) và `docs/sources/<nguồn>.md` mục 8 (gợi ý ánh xạ Silver) trước khi viết model.
- NCHS lớn (≈ 3,6 triệu dòng/năm): lọc theo `data_year`; Trino chỉ có 1 GB heap. Biến đổi nặng thì dùng PySpark (`jobs/`).
- Không gộp chỉ số đo theo phương pháp khác nhau (`docs/definitions.md`). Bảng công bố phải ẩn ô < 10.
