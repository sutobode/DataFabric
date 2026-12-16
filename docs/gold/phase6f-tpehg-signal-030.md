# Gold Phase 6F — TPEHG signal 0.3.0

**Trạng thái:** `COMPLETED_EXPLORATORY_NOT_PUBLISHED`. Candidate
`lakehouse.gold_test_tpehg_signal_030_03` đã qua dbt build và read-only acceptance.
Không tạo publication/serving/export; mọi sản phẩm có `is_safe_for_public_serving=false`.

## Đầu vào đã ghim

| Silver input | Snapshot |
|---|---:|
| `lakehouse.silver_030.signal_record` | `2330340160857076772` |
| `lakehouse.silver_030.signal_sample` | `2064890195327157217` |

Contract `0.3.0`; Silver package SHA-256
`994c4d95def5a02ab62a30d6c688e537b058685ba0bd7546e2601a7eb1931850`.
Chỉ đọc snapshot đã ghim, không sửa Silver.

## Grain và sản phẩm

| Bảng | Grain | Rows | Snapshot |
|---|---|---:|---:|
| `dim_signal_channel` | Một trong 12 kênh raw/DOCFILT | 12 | `4345657938555487332` |
| `fact_signal_record` | Một recording của nguồn | 300 | `2763135761094330721` |
| `fact_signal_sample` | Recording × giây logic × kênh; giữ mảng gốc | 63.444 | `5732148635341523728` |
| `mart_signal_record_profile` | Một recording, phủ stream và replay | 300 | `1196484789884093545` |
| `mart_signal_quality_coverage` | Recording × kênh, kể cả chưa stream | 3.600 | `4334911632065256007` |
| `mart_signal_window_summary` | Recording × kênh × cửa sổ 60 giây đầy đủ | 882 | `4813387961473039449` |

`fact_signal_sample` giữ 20 giá trị ADC và mV mỗi frame, `start_sample`,
`second_index`, `n_deliveries`, replay session và thời điểm nhận Kafka. Mảng mV theo
gain WFDB của nguồn; sample stream dùng đúng 20 Hz. Header recording có tần số
20,0–20,00011 Hz, không được thay bằng tần số stream. Timestamp Kafka là thời điểm
replay, không phải thời gian sinh lý. 12 kênh gồm 3 kênh thô và 9 bộ lọc DOCFILT;
mapping kênh/điện cực theo [tài liệu nguồn TPEHG](../sources/physionet_tpehg.md).

## Coverage, replay và window

- Nguồn có 300 thai kỳ/recording: 38 nhãn sinh non, 262 đủ tháng. Silver có 3 recording
  phát sample: `tpehg1007` và `tpehg546` mang nhãn sinh non; `tpehg1137` đủ tháng.
  Cả 3 có đủ 12 kênh và đầy đủ 1.268.880 sample points; 297 recording còn lại không
  được stream. Không có recording partial trong snapshot này.
- Tổng kỳ vọng từ metadata là 127.870.812 sample points; stream quan sát 1.268.880
  (0,9923%). Đây là **coverage của dữ liệu đã stream**, không phải bằng chứng rằng
  các recording còn lại bị mất trong file nguồn.
- Coverage mart có 36 ô complete, 3.564 `not_streamed`, 0 `partial_or_irregular`.
  Có 9.720 frame thuộc transient của kênh đã lọc; window summary bỏ transient và chỉ
  giữ cửa sổ không chồng lấp đủ 60 giây/1.200 giá trị. Có 882 window, 0 window chứa
  transient, 0 sai khác khi tính lại các thống kê.
- 5.287 giây logic nhận tổng cộng 21.148 deliveries: mỗi giây có 4 lần delivery;
  15.861 lần lặp được biểu diễn bằng `n_deliveries`, không nhân thành sample/pregnancy.
  Không kết luận payload các lần replay giống nhau: `bronze.stream__tpehg_signal`
  không có trong catalog Trino hiện tại nên nội dung các lần bị loại không đối chiếu được.

## Acceptance và bảo toàn

- dbt `--threads 1`: 6/6 model thành công, 84/84 test pass. Runner acceptance: đối chiếu
  chính xác 300 record và 63.444 frame với Silver; khóa sample duy nhất; dimension join
  không mồ côi; payload arrays/order đầy đủ; lineage FQ relation, contract và snapshot
  đúng; label, missingness, coverage, replay và window checks đều đạt.
- Candidate được build trong 35,239 giây (dbt: 14,18 giây); read-only acceptance ban đầu
  mất 21,319 giây, final revalidation mất 11,911 giây. 128 Iceberg heads có trước candidate không đổi; Silver heads còn đúng
  hai snapshot đã ghim. Candidate không publish.
- Evidence authoritative, ghi hash implementation cuối:
  `backups/phase6f-tpehg-signal-030-validation-03/acceptance.json`.
  Các lần lỗi được giữ nguyên: `...030-01` preflight; `...030-02` dbt; `...030-03`
  build thành công nhưng runner acceptance ban đầu lỗi; `...validation-01` lỗi
  expectation/sort trong acceptance. `...validation-02` và `...validation-03` là
  read-only acceptance; validation-03 xác nhận implementation hash cuối, không build
  hoặc thay đổi bảng.

## OLAP mẫu

Phân bố recording và coverage theo nhãn:

```sql
SELECT recording_group, is_preterm, stream_coverage_status, COUNT(*) AS recordings,
       SUM(observed_sample_points) AS observed_points,
       SUM(expected_sample_points) AS expected_points
FROM lakehouse.gold_test_tpehg_signal_030_03.mart_signal_record_profile
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;
```

Độ phủ theo kênh, bao gồm cả recording chưa stream:

```sql
SELECT signal_name, quality_status, COUNT(*) AS recording_channel_cells,
       SUM(observed_sample_points) AS observed_points,
       SUM(missing_sample_point_count) AS missing_points
FROM lakehouse.gold_test_tpehg_signal_030_03.mart_signal_quality_coverage
GROUP BY 1, 2
ORDER BY 1, 2;
```

So sánh coverage giữa kênh raw và DOCFILT:

```sql
SELECT c.channel_number, c.channel_label, c.is_filtered,
       COUNT(*) AS recording_channel_cells,
       COUNT_IF(q.quality_status = 'complete') AS complete_recordings,
       SUM(q.observed_sample_points) AS observed_points,
       SUM(q.missing_sample_point_count) AS missing_points
FROM lakehouse.gold_test_tpehg_signal_030_03.dim_signal_channel AS c
JOIN lakehouse.gold_test_tpehg_signal_030_03.mart_signal_quality_coverage AS q
    ON q.channel_key = c.channel_key
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;
```

Chuỗi sample để vẽ tín hiệu của một recording/kênh:

```sql
SELECT s.record_id, s.signal_name,
       s.start_sample + u.sample_ordinality - 1 AS sample_index,
       s.sampling_frequency_hz, u.value_mv
FROM lakehouse.gold_test_tpehg_signal_030_03.fact_signal_sample AS s
CROSS JOIN UNNEST(s.values_mv) WITH ORDINALITY AS u(value_mv, sample_ordinality)
WHERE s.record_id = 'tpehg1007' AND s.signal_name = '1'
ORDER BY sample_index;
```

M6 có thể dùng profile/coverage cho dashboard completeness và dùng truy vấn sample để
vẽ waveform theo recording/kênh; window summary hỗ trợ thống kê mô tả. Các mẫu không
phải quan sát độc lập ở mức thai kỳ; không join với Natality, không diễn giải chẩn đoán
hay nguy cơ nhân quả. Nguồn TPEHG là mẫu có chọn lọc, không ước lượng tỷ lệ PTB quần thể.
Ghi nguồn PhysioNet theo license ODC-By trước mọi sử dụng/công bố; mặc định hạn chế
truy cập sample và recording-level products.

## Handoff và attempts

- M4: xác nhận semantics nhãn, đơn vị mV/ADC, transient/window policy và giới hạn
  coverage trước khi dùng trong phân tích.
- M6: chưa duyệt quyền phục vụ, dashboard công khai hoặc suppression. Không dùng flag
  candidate để cấp quyền.
- Giữ nguyên các attempts và evidence; không overwrite, drop, purge, publish hay export.
