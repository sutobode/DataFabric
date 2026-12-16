SELECT window_key
FROM {{ ref('mart_signal_window_summary') }}
WHERE window_duration_seconds <> 60
    OR observed_second_count <> 60
    OR signal_sample_count <> 1200
    OR window_start_second % 60 <> 0
    OR window_end_second - window_start_second <> 60
    OR sample_min_mv > sample_mean_mv
    OR sample_mean_mv > sample_max_mv
    OR sample_stddev_pop_mv < 0
    OR (is_filtered AND window_start_second < 180)
    OR silver_contract_version <> '0.3.0'
    OR record_source_relation <> 'lakehouse.silver_030.signal_record'
    OR record_source_snapshot_id <> 2330340160857076772
    OR sample_source_relation <> 'lakehouse.silver_030.signal_sample'
    OR sample_source_snapshot_id <> 2064890195327157217
