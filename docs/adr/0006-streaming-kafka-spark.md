# ADR 0006 — Streaming: Kafka KRaft + Spark Structured Streaming

- Trạng thái: Chấp nhận — 03/12/2026 (triển khai ở M5). **Một phần được thay bởi ADR 0007**: job Spark chạy qua Spark Connect với `trigger(availableNow=True)` do Airflow gọi 15 phút/lần (DAG `stream_tpehg_signal_bronze`), không dùng `spark-submit`/query chạy liên tục; Kafka heap 512 MB.

## Bối cảnh
Cần minh hoạ luồng streaming (tín hiệu monitor đầu giường) vào Bronze. Nguồn thực: PhysioNet TPEHG (tín hiệu EHG, ODC-By) được phát lại.

## Quyết định
- Apache Kafka 4.3.2, KRaft một node (Apache-2.0); UI: kafbat kafka-ui v1.5.1 (Apache-2.0).
- `signal-replayer` (Python 3.11, `confluent-kafka` 2.16.2, `wfdb`) đọc bản ghi từ `raw-files/physionet/tpehgdb/`, phát topic `physionet.tpehg.signal`: 1 message = 1 giây tín hiệu mọi kênh, JSON, key = record id, tốc độ x1/x10/x100.
- Spark Structured Streaming (`spark-submit`, trigger 1 phút) ghi `bronze.stream__tpehg_signal` (payload + key/partition/offset/timestamp), checkpoint `s3a://spark-checkpoints/`.
- Không dùng Kafka Connect / Schema Registry ở MVP (Sau MVP: Debezium + Iceberg sink + Apicurio, Avro). Không dùng Confluent Schema Registry (license không phải OSI).

## Hệ quả
- Nhiều file nhỏ ⇒ compaction định kỳ `rewrite_data_files`.
