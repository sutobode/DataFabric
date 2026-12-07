{#- The latest dq_metrics run of each source_system must not contain a failed check. -#}
WITH latest AS (
    SELECT
        source_system,
        max_by(run_id, measured_at) AS run_id
    FROM {{ ref('dq_metrics') }}
    GROUP BY source_system
)

SELECT
    d.source_system,
    d.data_year,
    d.source_file_kind,
    d.variable,
    d.metric,
    d.metric_value,
    d.threshold
FROM {{ ref('dq_metrics') }} AS d
INNER JOIN latest AS l
    ON d.source_system = l.source_system AND d.run_id = l.run_id
WHERE d.status = 'fail'
