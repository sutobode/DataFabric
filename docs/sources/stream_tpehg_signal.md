# Streaming TPEHG (Kafka `physionet.tpehg.signal`) — tài liệu Bronze

> Đối tượng đọc: nhóm Bronze → Silver. Kiểm chứng ngày 03/12/2026.
> Code:
> - phát: `streaming/signal_replayer.py`
> - nạp: `streaming/tpehg_signal_bronze.py`
> - DAG: `orchestration/dags/stream_tpehg_signal_bronze.py`
> - test: `tests/unit/test_streaming.py`
>
> Hạ tầng: `infra/compose/streaming.yml`. ADR 0006, 0007.

## 1. Tóm tắt
- **Mục đích:** minh hoạ luồng **streaming** vào Bronze. Tín hiệu EHG của PhysioNet TPEHG (xem `physionet_tpehg.md`) được **phát lại** như monitor đầu giường. Dữ liệu là bản ghi thật năm 1997–2005, không phải bệnh nhân đang theo dõi.
- **Luồng:**
  1. `signal-replayer` đọc file WFDB từ `raw-files`.
  2. Replayer gửi lên Kafka topic `physionet.tpehg.signal`, 1 message = 1 giây × 12 tín hiệu.
  3. Spark Structured Streaming chạy qua Spark Connect với `trigger(availableNow=True)`, do Airflow gọi 15 phút/lần, và ghi vào `lakehouse.bronze.stream__tpehg_signal`.
- **Exactly-once:** offset Kafka và commit Iceberg được theo dõi trong checkpoint `s3a://spark-checkpoints/stream__tpehg_signal/`. Chạy lại DAG không tạo dòng trùng.

## 2. Truy cập & cấu hình
| Mục | Giá trị |
|---|---|
| Topic | `physionet.tpehg.signal`: 3 partition, RF 1, retention 7 ngày (`kafka-init`). Tự tạo topic bị tắt |
| UI | kafka-ui: http://127.0.0.1:8089 |
| Replayer | `REPLAY_RECORDS` (mặc định `tpehg1007,tpehg1137,tpehg546`: 2 sinh non, 1 đủ tháng), `REPLAY_SPEED` (mặc định 10 = nhanh gấp 10 lần), `REPLAY_LOOP` (mặc định `false`: phát 1 lần rồi chờ) trong `.env` |
| S3 | Replayer dùng key riêng **chỉ đọc** `raw-files` (`S3_REPLAYER_*`) |
| Lịch nạp | DAG `stream_tpehg_signal_bronze`, `*/15 * * * *` |

Phát lại từ đầu:
```bash
docker compose restart signal-replayer
```
Mỗi lần phát lại có `session` mới.

## 3. Điều khoản
Theo dữ liệu gốc TPEHG: ODC-By 1.0, **phải ghi nguồn** (Fele-Žorž et al. 2008; PhysioNet). Xem `physionet_tpehg.md` mục 3.

## 4. Số dòng đối chiếu
Một bản ghi có `n_samples` mẫu ở 20 Hz ⇒ `ceil(n_samples / 20)` message.

| Bản ghi | `n_samples` (header) | Message kỳ vọng / lần phát | Bronze |
|---|---|---|---|
| tpehg1007 | 35.180 | 1.759 | 1.759 ✅ |
| tpehg1137 | 35.300 | 1.765 | 1.765 ✅ |
| tpehg546 | 35.260 | 1.763 | 1.763 ✅ |

Kiểm chứng ngày 03/12/2026:
- Lần phát đầu tiên: 5.287 message.
- Không trùng (`kafka_partition`, `kafka_offset`); mỗi bản ghi có đủ các giây 0…n−1.
- Chạy DAG lần 2 ghi **0 dòng** (`_ingestion_log`), chứng minh exactly-once theo checkpoint.
- Kiểm tra DQ đạt toàn bộ.

## 5. Từ điển cột
| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| `kafka_key` | STRING | Key Kafka = tên bản ghi TPEHG |
| `kafka_value` | STRING | **Payload JSON nguyên văn** (Bronze không parse), xem 5.1 |
| `kafka_topic`, `kafka_partition`, `kafka_offset` | STRING, INT, BIGINT | Vị trí message; (`kafka_topic`, `kafka_partition`, `kafka_offset`) là duy nhất |
| `kafka_timestamp` | TIMESTAMP | Thời điểm producer tạo message |
| `event_date` | DATE | Ngày của `kafka_timestamp`, dùng làm **partition** |
| `_source`, `_source_file`, `_source_version`, `_ingested_at`, `_batch_id` | | `physionet`, `kafka://kafka:9092/physionet.tpehg.signal`, `1.0.1` (bản TPEHG được phát), thời điểm ghi, mã lần chạy (mỗi lần chạy DAG = 1 `_batch_id`) |

### 5.1 Payload JSON (`schema: 1`)
```json
{"schema":1,"record":"tpehg546","session":"<uuid>","second":0,"start_sample":0,"fs":20,
 "n_samples":20,"signals":{"1":[...20 int],"1_DOCFILT-4-0.08-4":[...], "...": "12 tín hiệu"},
 "speed":10.0,"source":{"dataset":"physionet_tpehg","version":"1.0.1",
 "dat_file":"s3://raw-files/physionet/tpehgdb_files/1.0.1/tpehgdb/tpehg546.dat"},
 "sent_at":"2026-12-03T15:30:00.123+00:00"}
```
- `signals`: **số nguyên ADC gốc** của file `.dat` (format 16). Đổi sang mV: `(adc - 0) / 13107` (theo `adc_gain`/`adc_zero` trong `physionet__tpehg_signals`).
- `second` và `start_sample` cho biết vị trí trong bản ghi. Giây cuối có thể ít hơn 20 mẫu.
- `sent_at` là giờ phát lại, **không phải** giờ đo thật.

## 6. Biến cốt lõi cho PTB
Bảng này không có nhãn. Nhãn PTB lấy bằng cách nối `kafka_key` = `physionet__tpehg_records.record_name`, rồi dùng `Gestation < 37`.

## 7. Lưu ý & bẫy
1. **Trùng do phát lại:** mỗi lần restart replayer, dữ liệu của bản ghi được gửi lại với `session` khác. Silver chọn một `session` hoặc khử trùng theo (`record`, `second`).
2. **Thứ tự:** chỉ đảm bảo trong cùng partition, mà cùng bản ghi thì cùng partition (do key). Sắp xếp theo `second`, không theo `kafka_timestamp`.
3. **Không xoá checkpoint** khi chưa reset bảng, nếu không sẽ đọc lại từ đầu topic và tạo dòng trùng.
4. Nếu DAG dừng quá 7 ngày, Kafka có thể đã xoá offset chưa đọc. Job sẽ **lỗi** (`failOnDataLoss` mặc định) thay vì im lặng mất dữ liệu.
5. Nhiều file nhỏ (mỗi lần chạy 1 commit), nên DAG `iceberg_maintenance` compact hằng tuần.
6. Bỏ 180 giây đầu/cuối của tín hiệu đã lọc (xem `physionet_tpehg.md`).

## 8. Gợi ý ánh xạ Silver
| Bronze | Silver đề xuất |
|---|---|
| `kafka_key`, `$.second`, `$.signals.*` | `signal_record` dạng dài: (`record_id`, `second`, `signal_name`, `sample_index`, `adc_value`, `value_mv`) |
| `$.session` | `replay_session` (khử trùng) |

## 9. Kiểm tra DQ (mỗi lần chạy, trên các dòng của `_batch_id`)
| Kiểm tra | Mức |
|---|---|
| `payload_is_json_with_record` | error |
| `key_equals_payload_record` | error |
| `samples_per_message` (1 ≤ `n_samples` ≤ `fs`) | warning |

## 10. Lịch sử thay đổi
| Ngày | Thay đổi |
|---|---|
| 03/12/2026 | Tạo luồng streaming (M5) |
