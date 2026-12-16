SELECT 'record_count' AS check_name
WHERE (SELECT COUNT(*) FROM {{ ref('fact_signal_record') }}) <> 300
UNION ALL
SELECT 'preterm_count'
WHERE (SELECT COUNT_IF(is_preterm) FROM {{ ref('fact_signal_record') }}) <> 38
UNION ALL
SELECT 'sample_frame_count'
WHERE (SELECT COUNT(*) FROM {{ ref('fact_signal_sample') }}) <> 63444
UNION ALL
SELECT 'channel_count'
WHERE (SELECT COUNT(*) FROM {{ ref('dim_signal_channel') }}) <> 12
