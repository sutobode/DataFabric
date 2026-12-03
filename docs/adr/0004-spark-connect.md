# ADR 0004 — Xử lý: Spark 4.1 standalone + Spark Connect

- Trạng thái: Chấp nhận — 03/12/2026 (triển khai ở M2)

## Bối cảnh
Airflow và Jupyter cần gửi job Spark mà không cài JVM/Spark đầy đủ trong image của mình. Spark 4.2/4.3 chưa có `iceberg-spark-runtime` tương thích tại thời điểm chọn.

## Quyết định
- Spark 4.1.4 (Scala 2.13, Java 17), image tự build từ `apache/spark:4.1.4-scala2.13-java17-ubuntu`, thêm Python 3.11 (image gốc là 3.10) để khớp client.
- JAR tải sẵn vào image: `iceberg-spark-runtime-4.1_2.13:1.12.0`, `iceberg-aws-bundle:1.12.0`, `hadoop-aws:3.4.2`, `spark-sql-kafka-0-10_2.13:4.1.4`.
- Cụm: `spark-master`, `spark-worker` (4 core, 6 GB), `spark-connect` (`start-connect-server.sh --master spark://spark-master:7077`, cổng 15002).
- Job tương tác/Airflow dùng `pyspark-client==4.1.4` + `SparkSession.builder.remote(...)`; job batch nặng (NCHS) và Structured Streaming dùng `spark-submit`.
- Catalog Spark `lakehouse` kiểu REST trỏ Polaris, `S3FileIO` tới SeaweedFS với key `spark`.

## Hệ quả / cần kiểm ở M2
- `CALL` procedure Iceberg (`rewrite_data_files`, `expire_snapshots`) và `CREATE BRANCH` qua Spark Connect.
- Tránh API không hỗ trợ trên Connect (`sparkContext`, RDD); WFDB xử lý bằng `mapInPandas`.
