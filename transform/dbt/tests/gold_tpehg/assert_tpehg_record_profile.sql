SELECT record_id
FROM {{ ref('mart_signal_record_profile') }}
WHERE (sample_frame_count = 0 AND stream_coverage_status <> 'not_streamed')
    OR (sample_frame_count > 0 AND stream_coverage_status NOT IN ('complete', 'partial'))
    OR observed_sample_points > expected_sample_points
    OR sample_coverage_percent > 100
    OR n_duplicate_replay_deliveries < 0
    OR silver_contract_version <> '0.3.0'
    OR record_source_relation <> 'lakehouse.silver_030.signal_record'
    OR record_source_snapshot_id <> 2330340160857076772
    OR sample_source_relation <> 'lakehouse.silver_030.signal_sample'
    OR sample_source_snapshot_id <> 2064890195327157217
