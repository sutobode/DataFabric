SELECT record_id
FROM {{ ref('fact_signal_sample') }}
WHERE CARDINALITY(adc_values) <> n_samples
    OR CARDINALITY(values_mv) <> n_samples
    OR CARDINALITY(FILTER(values_mv, value -> value IS NULL)) > 0
    OR start_sample <> second_index * sampling_frequency_hz
    OR sampling_frequency_hz <> 20
    OR n_deliveries < 1
    OR replay_session IS NULL
    OR source_relation <> 'lakehouse.silver_030.signal_sample'
    OR source_snapshot_id <> 2064890195327157217
