# Runbook — Truy cập và xem dữ liệu trong lakehouse

Đối tượng đọc: thành viên cần xem hoặc phân tích dữ liệu Bronze (sau này là Silver/Gold). Điều kiện: stack đang chạy (`docker compose ps` đều `healthy`), xem `local-setup.md`.

> **Mọi thứ chạy cục bộ trên máy, trong các container Docker. Không có dịch vụ cloud nào.** Dữ liệu nằm trong Docker volume `datafabric_seaweedfs-data`. "S3" trong tài liệu này chỉ là **tên giao thức** mà container SeaweedFS cung cấp nội bộ, để Spark, Trino và Iceberg đọc ghi file. Không liên quan tới Amazon S3/AWS.

## 1. Tổng quan điểm truy cập

| Cách | Địa chỉ | Dùng khi |
|---|---|---|
| **Trino** (SQL) | `127.0.0.1:8080`, catalog `lakehouse` | Xem và truy vấn bảng: cách chính |
| Spark Connect (PySpark) | `sc://localhost:15002` | Viết job biến đổi (Silver/Gold), xử lý tín hiệu |
| dbt (trong container Airflow) | `docker compose exec airflow dbt build` | ELT Silver/Gold bằng SQL, xem `transform/README.md` |
| SeaweedFS (container lưu trữ file) | `docker compose exec seaweedfs weed shell` | Xem file gốc (zip, JSON, WFDB) trong `raw-files` |
| Airflow UI | http://127.0.0.1:8088 | Xem lịch nạp, log task |
| kafka-ui | http://127.0.0.1:8089 | Xem message streaming trong topic `physionet.tpehg.signal` |

- MVP **chưa có xác thực**: Trino nhận user bất kỳ, không cần mật khẩu.
- Mọi cổng chỉ bind `127.0.0.1`, nên **chỉ truy cập được từ chính máy chạy stack**. Muốn nhóm cùng làm thì mỗi người chạy một bản (snapshot + Git), xem `teamwork.md`.
- Xác thực (Keycloak) và phân quyền là hạng mục Sau MVP.
- Trang http://127.0.0.1:8080 là giao diện **giám sát truy vấn** của Trino, không dùng để xem dữ liệu.

## 2. Trino CLI (có sẵn, không cần cài)
```bash
docker compose exec trino trino --catalog lakehouse --schema bronze
```
```sql
SHOW TABLES;
DESCRIBE nchs__natality_us;              -- cột + comment (mô tả theo tài liệu nguồn)
SHOW CREATE TABLE who_gho__observations; -- partition, vị trí lưu
SELECT * FROM unicef__nutrition_observations WHERE ref_area = 'VNM' LIMIT 20;
```
Chạy một câu lệnh rồi xuất ra CSV:
```bash
docker compose exec -T trino trino --catalog lakehouse --schema bronze --output-format CSV_HEADER \
  --execute "SELECT * FROM who_gho__observations WHERE spatialdim = 'VNM'" > vn_who.csv
```
Thoát CLI bằng `quit`.

## 3. DBeaver Community (giao diện đồ hoạ, Apache-2.0)
1. Cài DBeaver Community, tạo kết nối mới loại **Trino**.
2. Điền thông số:

   | Mục | Giá trị |
   |---|---|
   | Host | `127.0.0.1` |
   | Port | `8080` |
   | Database/Catalog | `lakehouse` |
   | Username | tên bất kỳ, ví dụ `analyst` (hiện trong log truy vấn) |
   | Password | để trống |

3. DBeaver tự tải driver JDBC. Mở `lakehouse → bronze` để duyệt bảng, xem dữ liệu, chạy SQL, xuất CSV/Excel.

Dùng JDBC trực tiếp: `jdbc:trino://127.0.0.1:8080/lakehouse/bronze`.

## 4. Python

**Đọc bằng SQL qua Trino**: hợp với phân tích và notebook.
```python
# pip install trino pandas
import pandas as pd
import trino

conn = trino.dbapi.connect(
    host="127.0.0.1", port=8080, user="analyst", catalog="lakehouse", schema="bronze"
)
df = pd.read_sql("SELECT * FROM worldbank__wdi_observations WHERE countryiso3code = 'VNM'", conn)
```

**PySpark qua Spark Connect**: hợp với job biến đổi dữ liệu lớn.
- Cài `pyspark-client==4.1.4`, đúng bản của server.
- Không dùng `sparkContext` hay RDD, vì Spark Connect không hỗ trợ.
- Không `toPandas()` trên bảng NCHS đầy đủ.
```python
# pip install pyspark-client==4.1.4
from pyspark.sql import SparkSession

spark = SparkSession.builder.remote("sc://localhost:15002").getOrCreate()
df = spark.table("lakehouse.bronze.nchs__natality_us").where("data_year = 2024")
df.groupBy("oegest_r3").count().show()
```

## 5. File gốc (container SeaweedFS)
- Bucket `raw-files/<source>/<dataset>/<version>/` chứa file nguyên vẹn kèm `manifest.json` (SHA-256, URL nguồn, ngày tải). "Bucket" ở đây chỉ là thư mục gốc trong SeaweedFS.
- Xem bằng `weed shell` ngay trong container, không cần cài gì:
  ```bash
  echo "fs.ls /buckets/raw-files/nchs" | docker compose exec -T seaweedfs weed shell                 # liệt kê thư mục
  echo "fs.du /buckets/raw-files" | docker compose exec -T seaweedfs weed shell                      # dung lượng
  echo "fs.cat /buckets/raw-files/<đường dẫn>/manifest.json" | docker compose exec -T seaweedfs weed shell
  ```
- **Chỉ đọc.**
  - Không sửa, không xoá file trong `raw-files` hay `warehouse`. Iceberg quản lý file trong `warehouse`, xoá tay sẽ làm hỏng bảng.
  - Thông thường chỉ cần đọc bảng qua Trino (mục 2–4).
- **Quyền giữa các service:** mỗi service dùng một key truy cập riêng, giới hạn theo bucket (khai báo trong `.env`). Ví dụ Airflow không đọc được `warehouse`, còn signal-replayer chỉ đọc được `raw-files`.

## 6. Bảng vận hành: kiểm tra độ tin cậy trước khi dùng
```sql
-- lần nạp gần nhất của từng bảng
SELECT table_name, max(finished_at) AS last_load, max_by(rows_loaded, finished_at) AS rows,
       max_by(source_version, finished_at) AS version
FROM bronze._ingestion_log GROUP BY 1 ORDER BY 1;

-- kiểm tra DQ thất bại (error = đã chặn DAG; warning = chỉ cảnh báo nội dung)
SELECT table_name, check_name, severity, observed, expected, checked_at
FROM bronze._dq_results WHERE NOT success ORDER BY checked_at DESC;
```

## 7. Lưu ý khi truy vấn
- **Bảng NCHS rất lớn**: khoảng 3,6 triệu dòng mỗi năm, hơn 240 cột.
  - Luôn lọc `WHERE data_year = …` (cột partition) và dùng `LIMIT` khi xem thử.
  - Trino chỉ có 1,5 GB RAM, nên `SELECT *` cả bảng sẽ lỗi hết bộ nhớ.
- **Bảng API nạp theo kỳ** (WHO, UNICEF, World Bank): mỗi lần nạp hằng tháng là một partition `_source_version` mới, các kỳ cũ được giữ lại. **Luôn lọc kỳ mới nhất**, nếu không số liệu sẽ bị nhân bản:
  ```sql
  WHERE _source_version = (SELECT max(_source_version) FROM bronze.who_gho__observations)
  ```
- **Cột nguồn đều là chuỗi giữ mã gốc**:
  - giữ số 0 ở đầu (`dbwt = '0850'`);
  - ô trống là chuỗi dấu cách, không phải NULL;
  - mã đặc biệt như `9999` hay `99` nghĩa là "không rõ".
  - Ép kiểu bằng `CAST` hoặc `TRY_CAST` khi phân tích. Ý nghĩa từng mã xem `docs/sources/<nguồn>.md` mục 5–7.
- **Điều khoản dữ liệu** (`docs/compliance.md`):
  - NCHS: cấm tái định danh, cấm liên kết bản ghi NCHS với nguồn cá thể khác.
  - Khi công bố, ẩn các ô có dưới 10 ca.
  - PhysioNet, World Bank: ghi nguồn.
  - Không xuất dữ liệu cá thể ra ngoài máy.

## 8. Ví dụ đầu tiên trên Bronze (đã chạy thử ngày 04/12/2026)
Hai truy vấn dưới đây cho thấy cách dùng đúng quy ước Bronze (mục 7). Kết quả dùng để tự kiểm tra máy mình đã có dữ liệu đúng. Chạy trong Trino CLI, DBeaver hoặc Python (mục 2–4).

**Tỷ lệ sinh non (PTB) và nhẹ cân (LBW) ở Mỹ theo năm** (NCHS, lọc theo mã gốc, bỏ mã "không rõ"):
```sql
SELECT
    data_year,
    count(*) AS n_births,
    round(100.0 * count_if(oegest_r3 = '1') / count_if(oegest_r3 IN ('1', '2')), 2) AS ptb_pct,
    round(100.0 * count_if(CAST(dbwt AS INTEGER) < 2500) / count_if(dbwt <> '9999'), 2) AS lbw_pct
FROM lakehouse.bronze.nchs__natality_us
GROUP BY data_year
ORDER BY data_year;
```
| data_year | n_births | ptb_pct | lbw_pct |
|---|---|---|---|
| 2020 | 3.619.826 | 10,09 | 8,24 |
| 2021 | 3.669.928 | 10,48 | 8,52 |
| 2022 | 3.676.029 | 10,38 | 8,60 |
| 2023 | 3.605.081 | 10,40 | 8,58 |
| 2024 | 3.638.436 | 10,40 | 8,52 |
| 2025 | 3.619.990 | 10,41 | 8,42 |

- `oegest_r3`: `1` = < 37 tuần, `2` = ≥ 37 tuần, `3` = không rõ (`docs/sources/nchs_natality.md`). `dbwt = '9999'` = không rõ cân nặng.
- Truy vấn quét 21,8 triệu dòng nhưng chỉ đọc 3 cột nên chạy khoảng 15 giây.

**Tỷ lệ LBW của Việt Nam theo WHO** (bảng API: **luôn lọc kỳ nạp mới nhất**):
```sql
SELECT indicatorcode, timedim AS year, numericvalue
FROM lakehouse.bronze.who_gho__observations
WHERE _source_version = (SELECT max(_source_version) FROM lakehouse.bronze.who_gho__observations)
  AND spatialdim = 'VNM'
ORDER BY indicatorcode, timedim DESC;
```
Kết quả đầu: `LBW_PREVALENCE` 2020 = 6,3; 2019 = 6,4; 2018 = 6,6 (%; ước tính mô hình của WHO, không so trực tiếp với số NCHS).

Đây là khám phá trên Bronze. Bảng dùng lâu dài (ép kiểu, giải mã, hợp nhất nguồn) thuộc Silver: làm theo `docs/team-guide.md`.

