{#- signal_record: 300 recordings, 38 preterm (docs/sources/physionet_tpehg.md section 4);
    every streamed record is complete after de-duplication. -#}
SELECT
    'records' AS check_name,
    count(*) AS actual,
    300 AS expected
FROM {{ ref('signal_record') }}
HAVING count(*) <> 300
UNION ALL
SELECT
    'preterm' AS check_name,
    count_if(is_preterm) AS actual,
    38 AS expected
FROM {{ ref('signal_record') }}
HAVING count_if(is_preterm) <> 38
UNION ALL
SELECT
    'incomplete_stream_' || record_id AS check_name,
    streamed_seconds AS actual,
    CAST(ceiling(duration_seconds) AS BIGINT) AS expected
FROM {{ ref('signal_record') }}
WHERE streamed_seconds > 0 AND NOT is_stream_complete
