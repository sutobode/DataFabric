SELECT record_id
FROM {{ ref('mart_signal_quality_coverage') }}
WHERE (quality_status = 'complete' AND (
        missing_second_count <> 0
        OR missing_sample_point_count <> 0
        OR array_length_mismatch_count <> 0
        OR null_physical_value_count <> 0
    ))
    OR (quality_status = 'not_streamed' AND observed_frame_count <> 0)
    OR silver_contract_version <> '0.3.0'
    OR record_source_relation <> 'lakehouse.silver_030.signal_record'
    OR record_source_snapshot_id <> 2330340160857076772
    OR sample_source_relation <> 'lakehouse.silver_030.signal_sample'
    OR sample_source_snapshot_id <> 2064890195327157217
